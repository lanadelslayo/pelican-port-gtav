#include "audio.h"

#include <windows.h>
#include <xaudio2.h>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <thread>
#include <vector>

namespace hpaudio {
namespace {

const char* LOOP_FILES[N_LOOPS] = {"engine.wav", "engine_far.wav", "hover.wav", "bank.wav"};
const char* ONCE_FILES[N_ONCE] = {"hatch_open.wav", "hatch_close.wav", "start.wav", "crash.wav"};

struct Clip {
    WAVEFORMATEX fmt = {};
    std::vector<BYTE> data;
};

IXAudio2* g_xa = nullptr;
IXAudio2MasteringVoice* g_master = nullptr;
UINT32 g_outCh = 2;
Clip g_loopClip[N_LOOPS], g_onceClip[N_ONCE];
IXAudio2SourceVoice* g_loop[N_LOOPS] = {};
struct Playing { Once which; IXAudio2SourceVoice* v; };
std::vector<Playing> g_once;
void (*g_log)(const char*, ...) = nullptr;

bool loadWav(const char* path, Clip& c) {
    FILE* f = nullptr;
    if (fopen_s(&f, path, "rb") || !f) return false;
    std::vector<BYTE> b;
    fseek(f, 0, SEEK_END); b.resize(ftell(f)); fseek(f, 0, SEEK_SET);
    fread(b.data(), 1, b.size(), f); fclose(f);
    if (b.size() < 12 || memcmp(b.data(), "RIFF", 4) || memcmp(b.data() + 8, "WAVE", 4)) return false;
    bool haveFmt = false;
    for (size_t p = 12; p + 8 <= b.size();) {
        DWORD len = *(DWORD*)(b.data() + p + 4);
        const BYTE* body = b.data() + p + 8;
        if (p + 8 + len > b.size()) break;
        if (!memcmp(b.data() + p, "fmt ", 4)) { memcpy(&c.fmt, body, len < sizeof(WAVEFORMATEX) ? len : sizeof(WAVEFORMATEX)); c.fmt.cbSize = 0; haveFmt = true; }
        else if (!memcmp(b.data() + p, "data", 4)) c.data.assign(body, body + len);
        p += 8 + len + (len & 1);
    }
    return haveFmt && c.fmt.wFormatTag == WAVE_FORMAT_PCM && !c.data.empty();
}

void applyPan(IXAudio2SourceVoice* v, float gain, float pan) {
    // equal-power stereo pan of a mono source onto the front left / right speakers
    float a = (pan < -1 ? -1 : (pan > 1 ? 1 : pan)) * 0.25f * 3.14159265f + 0.25f * 3.14159265f;
    std::vector<float> m(g_outCh, 0.0f);
    m[0] = cosf(a) * gain;
    if (g_outCh > 1) m[1] = sinf(a) * gain;
    else m[0] = gain;
    v->SetOutputMatrix(g_master, 1, g_outCh, m.data());
}

IXAudio2SourceVoice* makeVoice(const Clip& c, bool loop) {
    IXAudio2SourceVoice* v = nullptr;
    if (FAILED(g_xa->CreateSourceVoice(&v, &c.fmt, 0, 4.0f))) return nullptr;
    XAUDIO2_BUFFER buf = {};
    buf.AudioBytes = (UINT32)c.data.size();
    buf.pAudioData = c.data.data();
    buf.Flags = XAUDIO2_END_OF_STREAM;
    if (loop) buf.LoopCount = XAUDIO2_LOOP_INFINITE;
    v->SubmitSourceBuffer(&buf);
    return v;
}

}  // namespace

bool init(const char* dir, void (*log)(const char*, ...)) {
    g_log = log;
    // XAudio2 + COM on a thread of our own: the script fiber runs on the game's main thread, whose COM
    // apartment is the game's business. Voices are free-threaded once made.
    bool ok = false;
    std::thread([&] {
        if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) return;
        if (FAILED(XAudio2Create(&g_xa, 0, XAUDIO2_DEFAULT_PROCESSOR))) return;
        if (FAILED(g_xa->CreateMasteringVoice(&g_master))) return;
        XAUDIO2_VOICE_DETAILS d; g_master->GetVoiceDetails(&d); g_outCh = d.InputChannels;
        ok = true;
    }).join();
    if (!ok) { if (g_log) g_log("audio: XAudio2 unavailable"); return false; }
    char path[MAX_PATH];
    for (int i = 0; i < N_LOOPS; i++) {
        sprintf_s(path, "%s\\%s", dir, LOOP_FILES[i]);
        if (!loadWav(path, g_loopClip[i])) { if (g_log) g_log("audio: missing %s", path); continue; }
        g_loop[i] = makeVoice(g_loopClip[i], true);
        if (g_loop[i]) { g_loop[i]->SetVolume(0); g_loop[i]->Start(); }
    }
    for (int i = 0; i < N_ONCE; i++) {
        sprintf_s(path, "%s\\%s", dir, ONCE_FILES[i]);
        if (!loadWav(path, g_onceClip[i]) && g_log) g_log("audio: missing %s", path);
    }
    if (g_log) g_log("audio: XAudio2 ready, %u output channels", g_outCh);
    return true;
}

void setLoop(Loop which, float gain, float pan, float pitch) {
    IXAudio2SourceVoice* v = g_loop[which];
    if (!v) return;
    v->SetVolume(1.0f);
    applyPan(v, gain, pan);
    v->SetFrequencyRatio(pitch < 0.25f ? 0.25f : (pitch > 4 ? 4 : pitch));
}

void playOnce(Once which, float gain, float pan) {
    if (!g_xa || g_onceClip[which].data.empty()) return;
    IXAudio2SourceVoice* v = makeVoice(g_onceClip[which], false);
    if (!v) return;
    applyPan(v, gain, pan);
    v->Start();
    g_once.push_back({which, v});
}

void stopOnce(Once which) {
    for (auto& p : g_once)
        if (p.which == which) p.v->FlushSourceBuffers();  // drops the queued buffer -> reaped by update()
}

void update() {
    for (size_t i = 0; i < g_once.size();) {
        XAUDIO2_VOICE_STATE st; g_once[i].v->GetState(&st);
        if (st.BuffersQueued == 0) {
            g_once[i].v->DestroyVoice();
            g_once.erase(g_once.begin() + i);
        } else {
            ++i;
        }
    }
}

void shutdown() {
    for (auto& p : g_once) p.v->DestroyVoice();
    g_once.clear();
    for (auto& v : g_loop) if (v) { v->DestroyVoice(); v = nullptr; }
    if (g_master) { g_master->DestroyVoice(); g_master = nullptr; }
    if (g_xa) { g_xa->Release(); g_xa = nullptr; }
}

}  // namespace hpaudio
