// Small XAudio2 player for the Pelican's Halo sounds (loop-ready mono WAVs made by converter/convert_sounds.py).
// Loops run all the time and are steered every frame (gain / stereo pan / pitch); one-shots get their own voice.
#pragma once

namespace hpaudio {

enum Loop { ENGINE, ENGINE_FAR, HOVER, BANK, N_LOOPS };
enum Once { HATCH_OPEN, HATCH_CLOSE, START, CRASH, N_ONCE };

// dir = folder holding engine.wav, engine_far.wav, ... ; log = printf-style logger. False if audio is unavailable.
bool init(const char* dir, void (*log)(const char*, ...));
// gain 0..1+, pan -1 (left) .. 1 (right), pitch = frequency ratio (1 = original)
void setLoop(Loop which, float gain, float pan, float pitch);
void playOnce(Once which, float gain, float pan);
void stopOnce(Once which);
void update();  // reaps finished one-shots
void shutdown();

}  // namespace hpaudio
