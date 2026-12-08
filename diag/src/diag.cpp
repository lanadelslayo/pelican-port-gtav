// HaloPelicanDiag.asi: a ScriptHookV test harness for the halopelican add-on (story mode only).
//   F9   spawn halopelican on flat ground ahead, put the player in the pilot seat, engine on
//   F10  same with the vanilla avenger (baseline)
//   F11  toggle every door 0-7 (ramp = boot, upper hatch = side-hatch bone)
//   F12  delete the test vehicle
//   F7   bisect: spawn hpel_b, hpel_c, halopelican, avenger in turn and log seats/entry points
//   F8   entry diagnostics + order the player into the pilot seat
//   F6   warp into the pilot seat
//   F5   force VTOL nozzles hover <-> forward flight
// Every second while a test vehicle exists, one line of state goes to HaloPelicanDiag.log in the game folder.
// Off unless HaloPelican.ini [Debug] DiagTools=1 (re-read every second): no keys, no log file.
#include <windows.h>
#include <cstdio>
#include <share.h>
#include <cmath>
#include "main.h"
#include "natives.h"

static FILE* g_log = nullptr;
static Vehicle g_veh = 0;
static const char* g_name = "";
static bool g_doorsOpen = false;
static char g_logPath[MAX_PATH] = "", g_iniPath[MAX_PATH] = "";
static bool g_on = false;

static void logf(const char* fmt, ...) {
    if (!g_on) return;
    if (!g_log) g_log = _fsopen(g_logPath, "a", _SH_DENYNO);  // readable while the game runs
    if (!g_log) return;
    SYSTEMTIME t; GetLocalTime(&t);
    fprintf(g_log, "[%02d:%02d:%02d.%03d] ", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds);
    va_list a; va_start(a, fmt); vfprintf(g_log, fmt, a); va_end(a);
    fputc('\n', g_log); fflush(g_log);
}

static bool pressed(int vk) {  // edge-triggered, only while GTA has focus
    static bool down[256] = {};
    bool now = (GetAsyncKeyState(vk) & 0x8000) != 0;
    bool edge = now && !down[vk];
    down[vk] = now;
    return edge;
}

static void spawn(const char* model) {
    Ped me = PLAYER::PLAYER_PED_ID();
    Hash h = GAMEPLAY::GET_HASH_KEY((char*)model);
    logf("spawn %s hash=0x%08X in_cdimage=%d is_heli=%d", model, h, STREAMING::IS_MODEL_IN_CDIMAGE(h),
         VEHICLE::IS_THIS_MODEL_A_HELI(h));
    if (!STREAMING::IS_MODEL_IN_CDIMAGE(h)) return;
    STREAMING::REQUEST_MODEL(h);
    DWORD start = GetTickCount();
    while (!STREAMING::HAS_MODEL_LOADED(h)) {
        if (GetTickCount() - start > 15000) { logf("model load TIMEOUT"); return; }
        WAIT(0);
    }
    logf("model loaded in %lu ms", GetTickCount() - start);
    if (g_veh && ENTITY::DOES_ENTITY_EXIST(g_veh)) VEHICLE::DELETE_VEHICLE(&g_veh);
    Vector3 p = ENTITY::GET_OFFSET_FROM_ENTITY_IN_WORLD_COORDS(me, 0.0f, 30.0f, 0.0f);
    float gz = p.z;
    GAMEPLAY::GET_GROUND_Z_FOR_3D_COORD(p.x, p.y, p.z + 50.0f, &gz, 0);
    g_veh = VEHICLE::CREATE_VEHICLE(h, p.x, p.y, gz + 4.0f, ENTITY::GET_ENTITY_HEADING(me), 1, 1);
    g_name = model;
    logf("CREATE_VEHICLE -> %d at %.1f %.1f %.1f (ground %.1f)", g_veh, p.x, p.y, gz + 4.0f, gz);
    if (!g_veh) return;
    ENTITY::SET_ENTITY_AS_MISSION_ENTITY(g_veh, 1, 1);
    STREAMING::SET_MODEL_AS_NO_LONGER_NEEDED(h);
    WAIT(500);
    logf("on_ground_properly=%d", VEHICLE::SET_VEHICLE_ON_GROUND_PROPERLY(g_veh));
    logf("seats max_passengers=%d model_max_passengers=%d", VEHICLE::GET_VEHICLE_MAX_NUMBER_OF_PASSENGERS(g_veh),
         VEHICLE::_GET_VEHICLE_MODEL_MAX_NUMBER_OF_PASSENGERS(h));
    VEHICLE::SET_VEHICLE_ENGINE_ON(g_veh, 1, 1, 0);
    logf("spawned without warping (F6 = warp into pilot seat, F8 = entry diagnostics)");
}

static void entryDiag() {
    if (!g_veh || !ENTITY::DOES_ENTITY_EXIST(g_veh)) return;
    Ped me = PLAYER::PLAYER_PED_ID();
    Vector3 pc = ENTITY::GET_ENTITY_COORDS(me, 1);
    Vector3 vc = ENTITY::GET_ENTITY_COORDS(g_veh, 1);
    float gz = 0; GAMEPLAY::GET_GROUND_Z_FOR_3D_COORD(vc.x, vc.y, vc.z + 20.0f, &gz, 0);
    logf("ENTRY %s veh=(%.2f %.2f %.2f) ground=%.2f player=(%.2f %.2f %.2f) dist=%.1f", g_name, vc.x, vc.y, vc.z, gz,
         pc.x, pc.y, pc.z, GAMEPLAY::GET_DISTANCE_BETWEEN_COORDS(pc.x, pc.y, pc.z, vc.x, vc.y, vc.z, 1));
    for (int d = 0; d < 8; d++) {
        Vector3 e = invoke<Vector3>(0xC0572928C0ABFDA3, g_veh, d);   // GET_ENTRY_POINT_POSITION
        Vector3 lo = ENTITY::GET_OFFSET_FROM_ENTITY_GIVEN_WORLD_COORDS(g_veh, e.x, e.y, e.z);
        float egz = 0; GAMEPLAY::GET_GROUND_Z_FOR_3D_COORD(e.x, e.y, e.z + 5.0f, &egz, 0);
        logf("  door %d entry world=(%.2f %.2f %.2f) local=(%.2f %.2f %.2f) above_ground=%.2f", d, e.x, e.y, e.z,
             lo.x, lo.y, lo.z, e.z - egz);
    }
    for (int seat = -1; seat <= 2; seat++)
        logf("  seat %d free=%d", seat, VEHICLE::IS_VEHICLE_SEAT_FREE(g_veh, seat));
    if (GetAsyncKeyState(VK_F8) & 0x8000) {
        AI::TASK_ENTER_VEHICLE(me, g_veh, 10000, -1, 1.0f, 1, 0);
        logf("  TASK_ENTER_VEHICLE(driver) issued");
    }
}

static void report() {
    if (!g_veh || !ENTITY::DOES_ENTITY_EXIST(g_veh)) return;
    Ped me = PLAYER::PLAYER_PED_ID();
    Vector3 c = ENTITY::GET_ENTITY_COORDS(g_veh, 1);
    int gear = invoke<int>(0x9B0F3DCA3DB0F4CD, g_veh);            // GET_LANDING_GEAR_STATE
    float nozzle = invoke<float>(0xDA62027C8BDB326E, g_veh);      // GET_VEHICLE_FLIGHT_NOZZLE_POSITION
    Ped mePed = PLAYER::PLAYER_PED_ID();
    logf("enter_task_status=%d in_any=%d", AI::GET_SCRIPT_TASK_STATUS(mePed, 0x950B6492), PED::IS_PED_IN_ANY_VEHICLE(mePed, 0));
    logf("gear_state=%d nozzle=%.2f door0..7 %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.2f", gear, nozzle,
         VEHICLE::GET_VEHICLE_DOOR_ANGLE_RATIO(g_veh, 0), VEHICLE::GET_VEHICLE_DOOR_ANGLE_RATIO(g_veh, 1),
         VEHICLE::GET_VEHICLE_DOOR_ANGLE_RATIO(g_veh, 2), VEHICLE::GET_VEHICLE_DOOR_ANGLE_RATIO(g_veh, 3),
         VEHICLE::GET_VEHICLE_DOOR_ANGLE_RATIO(g_veh, 4), VEHICLE::GET_VEHICLE_DOOR_ANGLE_RATIO(g_veh, 5),
         VEHICLE::GET_VEHICLE_DOOR_ANGLE_RATIO(g_veh, 6), VEHICLE::GET_VEHICLE_DOOR_ANGLE_RATIO(g_veh, 7));
    logf("%s drv=%d dead=%d engine_on=%d eng=%.0f body=%.0f tank=%.0f heli_eng=%.0f main_rotor=%.0f tail_rotor=%.0f "
         "speed=%.1f agl=%.1f z=%.1f ramp=%.2f boot=%.2f in_veh=%d throttle_in=%.2f",
         g_name, VEHICLE::IS_VEHICLE_DRIVEABLE(g_veh, 0), ENTITY::IS_ENTITY_DEAD(g_veh),
         VEHICLE::_IS_VEHICLE_ENGINE_ON(g_veh), VEHICLE::GET_VEHICLE_ENGINE_HEALTH(g_veh),
         VEHICLE::GET_VEHICLE_BODY_HEALTH(g_veh), VEHICLE::GET_VEHICLE_PETROL_TANK_HEALTH(g_veh),
         VEHICLE::_GET_HELI_ENGINE_HEALTH(g_veh), VEHICLE::_GET_HELI_MAIN_ROTOR_HEALTH(g_veh),
         VEHICLE::_GET_HELI_TAIL_ROTOR_HEALTH(g_veh), ENTITY::GET_ENTITY_SPEED(g_veh),
         ENTITY::GET_ENTITY_HEIGHT_ABOVE_GROUND(g_veh), c.z, VEHICLE::GET_VEHICLE_DOOR_ANGLE_RATIO(g_veh, 2),
         VEHICLE::GET_VEHICLE_DOOR_ANGLE_RATIO(g_veh, 5), PED::IS_PED_IN_VEHICLE(me, g_veh, 0),
         CONTROLS::GET_CONTROL_NORMAL(0, 87 /* INPUT_VEH_FLY_THROTTLE_UP */));
}

static void scriptMain() {
    GetModuleFileNameA(nullptr, g_logPath, MAX_PATH);
    char* slash = strrchr(g_logPath, '\\');
    if (slash) slash[1] = 0;
    strcpy_s(g_iniPath, g_logPath);
    strcat_s(g_logPath, "HaloPelicanDiag.log");
    strcat_s(g_iniPath, "HaloPelican.ini");
    DWORD last = 0, lastIni = 0;
    while (true) {
        if (!lastIni || GetTickCount() - lastIni > 1000) {
            lastIni = GetTickCount();
            bool on = GetPrivateProfileIntA("Debug", "DiagTools", 0, g_iniPath) != 0;
            if (on != g_on) {
                if (on) { g_on = true; logf("=== HaloPelicanDiag on ([Debug] DiagTools=1) ==="); }
                else { logf("=== HaloPelicanDiag off ==="); g_on = false; if (g_log) { fclose(g_log); g_log = nullptr; } }
            }
        }
        if (!g_on) { WAIT(250); continue; }
        HWND fg = GetForegroundWindow(); DWORD pid = 0; GetWindowThreadProcessId(fg, &pid);
        bool focused = pid == GetCurrentProcessId();
        if (focused) {
            if (pressed(VK_F9)) spawn("halopelican");
            if (pressed(VK_F10)) spawn("avenger");
            if (pressed(VK_F11) && g_veh) {
                g_doorsOpen = !g_doorsOpen;
                const int doors[] = {4, 5};  // hatch + ramp only (0-3 are the nacelles now)
                for (int d : doors) {
                    if (g_doorsOpen) VEHICLE::SET_VEHICLE_DOOR_OPEN(g_veh, d, 0, 0);
                    else VEHICLE::SET_VEHICLE_DOOR_SHUT(g_veh, d, 0);
                }
                logf("doors %s", g_doorsOpen ? "OPEN" : "SHUT");
            }
            if (pressed(VK_F8)) entryDiag();
            if (pressed(VK_F5) && g_veh) {  // force the VTOL nozzles: hover (1.0) <-> forward flight (0.0)
                float cur = invoke<float>(0xDA62027C8BDB326E, g_veh);
                float want = cur > 0.5f ? 0.0f : 1.0f;
                invoke<Void>(0x30D779DE7C4F6DD3, g_veh, want);   // SET_VEHICLE_FLIGHT_NOZZLE_POSITION
                logf("F5 nozzle %.2f -> %.2f", cur, want);
            }
            if (pressed(VK_F7)) {  // bisect: cycle the test variants, log seats + entry points for each
                static const char* models[] = {"hpel_b", "hpel_c", "halopelican", "avenger"};
                static int idx = 0;
                spawn(models[idx % 4]);
                WAIT(1000);
                entryDiag();
                idx++;
            }
            if (pressed(VK_F6) && g_veh) { PED::SET_PED_INTO_VEHICLE(PLAYER::PLAYER_PED_ID(), g_veh, -1); logf("warped into pilot seat"); }
            if (pressed(VK_F12) && g_veh) { VEHICLE::DELETE_VEHICLE(&g_veh); g_veh = 0; logf("deleted"); }
        }
        if (GetTickCount() - last > 1000) { last = GetTickCount(); report(); }
        WAIT(0);
    }
}

BOOL APIENTRY DllMain(HMODULE mod, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) scriptRegister(mod, scriptMain);
    else if (reason == DLL_PROCESS_DETACH) { scriptUnregister(mod); if (g_log) fclose(g_log); }
    return TRUE;
}
