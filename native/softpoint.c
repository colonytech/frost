/* softpoint.c: the window, the keys, the pointer and the clock of a game, at the boundary of windows.
 *
 * the game asks for these through 128 names. behind them is one closed world, point, written in glean: what the machine
 * says comes in as touch records laid in a ring, the game is handed them in their order, and every setting is a register
 * taken from what it was to what it is. this file is the boundary alone: it turns a message of the machine into a record,
 * hands a record to the game, and asks the machine for what only it can do. it keeps no state of its own that the game
 * can see. while the device is still the gpu's own, the context for it is asked for here too. */
#include "point.inc"
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long long u64; typedef long long i64;
typedef unsigned short wchar;
#define NULL ((void *)0)
#define IMP __declspec(dllimport)
typedef struct { int left, top, right, bottom; } RECT;
typedef struct { int x, y; } POINT;
typedef struct { void *hwnd; u32 message; u64 wp; i64 lp; u32 time; POINT pt; u32 extra; } MSG;
typedef struct { u32 size, style; void *proc; int cls, wnd; void *instance, *icon, *cursor, *brush; const wchar *menu, *name; void *small; } WNDCLASS;
typedef struct { u16 size, version; u32 flags; u8 type, colour, bits[13], depth, stencil, aux, layer, reserved; u32 masks[3]; } PFD;
/* kernel32 */
IMP void *GetModuleHandleW(const wchar *); IMP void *GetModuleHandleA(const char *); IMP void *GetProcAddress(void *, const char *);
IMP int QueryPerformanceCounter(i64 *); IMP int QueryPerformanceFrequency(i64 *); IMP void Sleep(u32);
IMP void *VirtualAlloc(void *, u64, u32, u32); IMP u32 GetEnvironmentVariableA(const char *, char *, u32);
IMP void *CreateFileA(const char *, u32, u32, void *, u32, u32, void *); IMP int WriteFile(void *, const void *, u32, u32 *, void *);
IMP int ReadFile(void *, void *, u32, u32 *, void *); IMP int CloseHandle(void *);
IMP int MultiByteToWideChar(u32, u32, const char *, int, wchar *, int); IMP int WideCharToMultiByte(u32, u32, const wchar *, int, char *, int, const char *, int *);
IMP u32 GetModuleFileNameA(void *, char *, u32); IMP void *AddVectoredExceptionHandler(u32, void *); IMP int GetModuleHandleExA(u32, const char *, void **); IMP int VirtualFree(void *, u64, u32);
IMP void *GlobalAlloc(u32, u64); IMP void *GlobalLock(void *); IMP int GlobalUnlock(void *);
/* user32 */
IMP u16 RegisterClassExW(const WNDCLASS *); IMP void *CreateWindowExW(u32, const wchar *, const wchar *, u32, int, int, int, int, void *, void *, void *, void *);
IMP int DestroyWindow(void *); IMP i64 DefWindowProcW(void *, u32, u64, i64); IMP int ShowWindow(void *, int);
IMP int PeekMessageW(MSG *, void *, u32, u32, u32); IMP int TranslateMessage(const MSG *); IMP i64 DispatchMessageW(const MSG *); IMP int PostMessageW(void *, u32, u64, i64);
IMP int GetClientRect(void *, RECT *); IMP int GetWindowRect(void *, RECT *); IMP int ClientToScreen(void *, POINT *); IMP int ScreenToClient(void *, POINT *);
IMP int SetWindowTextW(void *, const wchar *); IMP int SetWindowPos(void *, void *, int, int, int, int, u32); IMP int AdjustWindowRectEx(RECT *, u32, int, u32);
IMP void *GetDC(void *); IMP void *SetCursor(void *); IMP void *LoadCursorW(void *, const wchar *); IMP int ClipCursor(const RECT *);
IMP int SetCursorPos(int, int); IMP int GetCursorPos(POINT *); IMP void *SetCapture(void *); IMP int ReleaseCapture(void);
IMP int RegisterRawInputDevices(const void *, u32, u32); IMP u32 GetRawInputData(void *, u32, void *, u32 *, u32); IMP int TrackMouseEvent(void *);
IMP short GetKeyState(int); IMP u32 MapVirtualKeyW(u32, u32); IMP int GetSystemMetrics(int);
IMP int EnumDisplaySettingsW(const wchar *, u32, void *); IMP int ChangeDisplaySettingsExW(const wchar *, void *, void *, u32, void *);
IMP int SetForegroundWindow(void *); IMP void *SetFocus(void *); IMP void *GetForegroundWindow(void); IMP int IsIconic(void *); IMP int FlashWindow(void *, int);
IMP u32 MsgWaitForMultipleObjects(u32, void *, int, u32, u32); IMP int SetProcessDPIAware(void); IMP u32 SendInput(u32, void *, int);
IMP void *CreateIconFromResourceEx(u8 *, u32, int, u32, int, int, u32); IMP i64 SendMessageW(void *, u32, u64, i64); IMP int DestroyIcon(void *);
IMP i64 SetWindowLongPtrW(void *, int, i64); IMP i64 GetWindowLongPtrW(void *, int);
IMP int OpenClipboard(void *); IMP int CloseClipboard(void); IMP void *GetClipboardData(u32); IMP void *SetClipboardData(u32, void *); IMP int EmptyClipboard(void);
/* gdi32, and the gpu's own library for as long as the device is the gpu's */
IMP int ChoosePixelFormat(void *, const PFD *); IMP int SetPixelFormat(void *, int, const PFD *); IMP int SwapBuffers(void *);
IMP void *wglCreateContext(void *); IMP int wglDeleteContext(void *); IMP int wglMakeCurrent(void *, void *); IMP void *wglGetProcAddress(const char *);

int _fltused = 1;
void *memset(void *d, int c, u64 n) { u8 *p = d; while (n--) *p++ = (u8)c; return d; }
void *memcpy(void *d, const void *s, u64 n) { u8 *p = d; const u8 *q = s; while (n--) *p++ = *q++; return d; }
typedef struct { char *p; u32 n, cap; } buf;
static void bs(buf *b, const char *s) { while (s && *s && b->n + 1 < b->cap) b->p[b->n++] = *s++; }
static void bi(buf *b, i64 v) { char t[24]; int i = 0; u64 u = v < 0 ? (u64)-v : (u64)v; if (v < 0) bs(b, "-"); do { t[i++] = (char)('0' + u % 10); u /= 10; } while (u); while (i && b->n + 1 < b->cap) b->p[b->n++] = t[--i]; }

/* ---- the world, and the few things only this side of the boundary knows ---- */
static point W;
enum { P_W, P_H, P_X, P_Y, P_FOCUS, P_ICON, P_CLOSE, P_CURSOR, P_RAW, P_STICKY, P_STICKYB, P_LOCKS, P_SWAP, P_FULL, P_SX, P_SY, P_SW, P_SH,
       P_MINW, P_MINH, P_MAXW, P_MAXH, P_USER, P_HOVER, P_MAXED, P_SHOWN, P_READY, P_MAJOR = 32, P_MINOR, P_PROFILE, P_FORWARD, P_DEBUG, P_REFRESH, P_VISIBLE, P_RESIZE, P_DECOR, P_OTHER };
enum { K_KEY = 1, K_CHAR, K_BUTTON, K_POINT, K_WHEEL, K_ENTER, K_FOCUS, K_SIZE, K_POS, K_CLOSE, K_ICON, K_REFRESH, K_FRAME, K_MAX };
enum { H_ERROR, H_MONITOR, H_JOY, H_POS, H_SIZE, H_CLOSE, H_REFRESH, H_FOCUS, H_ICON, H_MAX, H_FRAME, H_SCALE, H_KEY, H_CHAR, H_CHARMODS, H_BUTTON, H_POINT, H_ENTER, H_WHEEL, H_DROP };
static void *hwnd, *hdc, *ctx, *arrow;
static i64 freq = 1, began, offset;
static short keyof[512]; static short scanof[512];
static int lastx, lasty, tracked, captured, modew, modeh, moderate, changed;
static i64 vx, vy;                                           /* the pointer while the game has taken it */
typedef struct { int width, height, red, green, blue, refresh; } vidmode;
static vidmode modes[256]; static int moden; static vidmode current;
static int mon, cursor;  static void *monitors[1] = { &mon };
static char outdir[300]; static int ready;
static u64 frames;
#define SET(f, v) sets(&W, f, W.pane[f], (i64)(v))
static i64 ticks(void) { i64 t; QueryPerformanceCounter(&t); return t - began; }
static void lay(i64 kind, i64 a, i64 b, i64 c, i64 d) {
    if (W.laid[0] - W.gone[0] >= 1024) { tells(&W, 2, 1); return; }
    touches(&W, kind, a, b, c, d, ticks());
}

/* ---- what is written down, so a night's run can be read in the morning ---- */
static void *open_out(const char *leaf) {
    char path[512]; buf p = { path, 0, sizeof path - 1 };
    bs(&p, outdir); bs(&p, "\\"); bs(&p, leaf); path[p.n] = 0;
    return CreateFileA(path, 0x40000000u, 1, NULL, 2, 0x80, NULL);
}
static char note[4096]; static buf nb = { note, 0, sizeof note };
static void say(const char *what, i64 v) { bs(&nb, what); bs(&nb, " "); bi(&nb, v); bs(&nb, "\n"); }
static void says(const char *what, const char *s) { bs(&nb, what); bs(&nb, " "); bs(&nb, s ? s : "(none)"); bs(&nb, "\n"); }
static void report(void) {
    static char text[8192]; buf b = { text, 0, sizeof text };
    if (!outdir[0]) return;
    bs(&b, "frames "); bi(&b, (i64)frames); bs(&b, "\nrecords in "); bi(&b, W.laid[0]); bs(&b, " handed on "); bi(&b, W.gone[0]); bs(&b, " turned away "); bi(&b, W.told[2]);
    bs(&b, "\nwindow "); bi(&b, W.pane[P_W]); bs(&b, " by "); bi(&b, W.pane[P_H]); bs(&b, " focus "); bi(&b, W.pane[P_FOCUS]); bs(&b, " pointer mode "); bi(&b, W.pane[P_CURSOR] & 15);
    bs(&b, "\nscreen "); bi(&b, current.width); bs(&b, " by "); bi(&b, current.height); bs(&b, " at "); bi(&b, current.refresh); bs(&b, changed ? " (set by us)" : " (as found)");
    { static u64 f0; static i64 t0; const i64 t = ticks(); if (t > t0) { bs(&b, "\nframes a second "); bi(&b, (i64)(frames - f0) * freq / (t - t0)); } f0 = frames; t0 = t; }
    bs(&b, "\nkeys down"); for (int k = 0; k < 512; k++) if (W.key[k]) { bs(&b, " "); bi(&b, k); }
    bs(&b, "\npointer "); bi(&b, W.place[0]); bs(&b, " "); bi(&b, W.place[1]);
    bs(&b, "\nseconds "); bi(&b, ticks() / freq); bs(&b, "\n"); note[nb.n] = 0; bs(&b, note);
    void *h = open_out("softpoint.txt"); u32 w;
    if (h != (void *)-1) { WriteFile(h, text, b.n, &w, NULL); CloseHandle(h); }
}

/* ---- the screen's own modes ---- */
static void read_modes(void) {
    u8 dm[220];
    moden = 0;
    for (u32 i = 0; moden < 256; i++) {
        memset(dm, 0, sizeof dm); *(u16 *)(dm + 68) = 220;
        if (!EnumDisplaySettingsW(NULL, i, dm)) break;
        if (*(u32 *)(dm + 168) != 32) continue;
        vidmode m = { *(int *)(dm + 172), *(int *)(dm + 176), 8, 8, 8, *(int *)(dm + 184) };
        int seen = 0;
        for (int k = 0; k < moden; k++) seen |= modes[k].width == m.width && modes[k].height == m.height && modes[k].refresh == m.refresh;
        if (!seen) modes[moden++] = m;
    }
    memset(dm, 0, sizeof dm); *(u16 *)(dm + 68) = 220;
    EnumDisplaySettingsW(NULL, 0xFFFFFFFFu, dm);
    current = (vidmode){ *(int *)(dm + 172), *(int *)(dm + 176), 8, 8, 8, *(int *)(dm + 184) };
    if (!moden) modes[moden++] = current;
}
static int best_rate(int w, int h) { int r = 0; for (int k = 0; k < moden; k++) if (modes[k].width == w && modes[k].height == h && modes[k].refresh > r) r = modes[k].refresh; return r; }
/* the screen goes to a mode for as long as the game is up. windows puts it back by itself when the game is gone */
static void set_mode(int w, int h, int rate) {
    u8 dm[220]; memset(dm, 0, sizeof dm);
    if (rate <= 0) rate = best_rate(w, h);
    if (!rate || (w == current.width && h == current.height && rate == current.refresh)) return;
    *(u16 *)(dm + 68) = 220; *(u32 *)(dm + 72) = 0x80000 | 0x100000 | 0x40000 | 0x400000;
    *(u32 *)(dm + 168) = 32; *(int *)(dm + 172) = w; *(int *)(dm + 176) = h; *(int *)(dm + 184) = rate;
    if (ChangeDisplaySettingsExW(NULL, dm, NULL, 4, NULL) == 0) { changed = 1; current.width = w; current.height = h; current.refresh = rate; }
}
static void unset_mode(void) { if (changed) { ChangeDisplaySettingsExW(NULL, NULL, NULL, 4, NULL); changed = 0; read_modes(); } }

/* ---- keys ---- */
static void key_table(void) {
    static const short t[] = { 0x00B,48, 0x002,49, 0x003,50, 0x004,51, 0x005,52, 0x006,53, 0x007,54, 0x008,55, 0x009,56, 0x00A,57,
        0x01E,65, 0x030,66, 0x02E,67, 0x020,68, 0x012,69, 0x021,70, 0x022,71, 0x023,72, 0x017,73, 0x024,74, 0x025,75, 0x026,76, 0x032,77, 0x031,78, 0x018,79, 0x019,80, 0x010,81,
        0x013,82, 0x01F,83, 0x014,84, 0x016,85, 0x02F,86, 0x011,87, 0x02D,88, 0x015,89, 0x02C,90,
        0x028,39, 0x02B,92, 0x033,44, 0x00D,61, 0x029,96, 0x01A,91, 0x00C,45, 0x034,46, 0x01B,93, 0x027,59, 0x035,47, 0x056,162,
        0x00E,259, 0x153,261, 0x14F,269, 0x01C,257, 0x001,256, 0x147,268, 0x152,260, 0x15D,348, 0x151,267, 0x149,266, 0x045,284, 0x039,32, 0x00F,258, 0x03A,280, 0x145,282, 0x046,281,
        0x03B,290, 0x03C,291, 0x03D,292, 0x03E,293, 0x03F,294, 0x040,295, 0x041,296, 0x042,297, 0x043,298, 0x044,299, 0x057,300, 0x058,301,
        0x064,302, 0x065,303, 0x066,304, 0x067,305, 0x068,306, 0x069,307, 0x06A,308, 0x06B,309, 0x06C,310, 0x06D,311, 0x06E,312, 0x076,313,
        0x038,342, 0x01D,341, 0x02A,340, 0x15B,343, 0x137,283, 0x138,346, 0x11D,345, 0x036,344, 0x15C,347, 0x150,264, 0x14B,263, 0x14D,262, 0x148,265,
        0x052,320, 0x04F,321, 0x050,322, 0x051,323, 0x04B,324, 0x04C,325, 0x04D,326, 0x047,327, 0x048,328, 0x049,329, 0x04E,334, 0x053,330, 0x135,331, 0x11C,335, 0x059,336, 0x037,332, 0x04A,333 };
    for (int i = 0; i < 512; i++) keyof[i] = -1, scanof[i] = -1;
    for (u32 i = 0; i < sizeof t / sizeof *t; i += 2) { keyof[t[i]] = t[i + 1]; scanof[t[i + 1]] = t[i]; }
}
static int mods(void) {
    int m = 0;
    if (GetKeyState(0x10) & 0x8000) m |= 1;
    if (GetKeyState(0x11) & 0x8000) m |= 2;
    if (GetKeyState(0x12) & 0x8000) m |= 4;
    if ((GetKeyState(0x5B) | GetKeyState(0x5C)) & 0x8000) m |= 8;
    if (W.pane[P_LOCKS]) { if (GetKeyState(0x14) & 1) m |= 0x10; if (GetKeyState(0x90) & 1) m |= 0x20; }
    return m;
}
static void key_event(int key, int scan, int action, int m) {
    if (key >= 0 && key < 512) {
        const i64 was = W.key[key];
        if (!action && !was) return;
        presses(&W, key, was, action != 0);
        if (action && was) action = 2;
    }
    lay(K_KEY, key, scan, action, m);
}
static void button_event(int b, int action, int m) {
    if (b < 0 || b > 7) return;
    clicks(&W, b, W.button[b], action != 0);
    lay(K_BUTTON, b, action, m, 0);
}
static void point_event(i64 x, i64 y) {
    if (x == W.place[0] && y == W.place[1]) return;
    moves(&W, 0, x - W.place[0]); moves(&W, 1, y - W.place[1]);
    lay(K_POINT, x, y, 0, 0);
}

/* ---- the pointer, when the game takes it for looking around ---- */
static void centre(void) {
    POINT p = { (int)W.pane[P_W] / 2, (int)W.pane[P_H] / 2 };
    lastx = p.x; lasty = p.y; ClientToScreen(hwnd, &p); SetCursorPos(p.x, p.y);
}
static void clip(int on) {
    if (!on) { ClipCursor(NULL); return; }
    RECT r; POINT a = { 0, 0 }, b; GetClientRect(hwnd, &r); b.x = r.right; b.y = r.bottom;
    ClientToScreen(hwnd, &a); ClientToScreen(hwnd, &b); r.left = a.x; r.top = a.y; r.right = b.x; r.bottom = b.y; ClipCursor(&r);
}
static void raw(int on) {
    struct { u16 page, usage; u32 flags; void *target; } d = { 1, 2, on ? 0 : 1, on ? hwnd : NULL };
    RegisterRawInputDevices(&d, 1, sizeof d);
}
static POINT saved;
static void take_pointer(void) { GetCursorPos(&saved); vx = W.place[0]; vy = W.place[1]; centre(); clip(1); SetCursor(NULL); if (W.pane[P_RAW]) raw(1); }
static void give_pointer(void) {
    POINT p = saved;
    if (W.pane[P_RAW]) raw(0);
    clip(0); SetCursorPos(saved.x, saved.y); SetCursor(arrow);
    ScreenToClient(hwnd, &p); lastx = p.x; lasty = p.y;
    moves(&W, 0, p.x - W.place[0]); moves(&W, 1, p.y - W.place[1]);
}
#define TAKEN (W.pane[P_CURSOR] == 0x00034003)

/* ---- what the machine says ---- */
static i64 __stdcall proc(void *h, u32 msg, u64 wp, i64 lp) {
    switch (msg) {
    case 0x0100: case 0x0104: case 0x0101: case 0x0105: {                 /* keys down and up */
        int action = (lp >> 31) & 1 ? 0 : 1, scan = (int)((lp >> 16) & 0x1ff), m = mods();
        if (wp == 0xE5) break;
        if (!scan) scan = (int)MapVirtualKeyW((u32)wp, 0);
        if (scan == 0x54) scan = 0x137; if (scan == 0x146) scan = 0x45; if (scan == 0x136) scan = 0x36;
        int key = keyof[scan & 511];
        if (!action && wp == 0x10) { key_event(340, scan, 0, m); key_event(344, scan, 0, m); }
        else if (wp == 0x2C) { key_event(key, scan, 1, m); key_event(key, scan, 0, m); }
        else key_event(key, scan, action, m);
        break;
    }
    case 0x0102: case 0x0106: {                                           /* text */
        static u32 high;
        u32 c = (u32)wp;
        if (c >= 0xD800 && c <= 0xDBFF) { high = c; return 0; }
        if (c >= 0xDC00 && c <= 0xDFFF) { if (!high) return 0; c = 0x10000 + ((high - 0xD800) << 10) + (c - 0xDC00); }
        high = 0;
        if (c >= 32 && !(c >= 127 && c < 160)) lay(K_CHAR, c, mods(), 0, 0);
        return 0;
    }
    case 0x0109: if (wp == 0xFFFF) return 1; lay(K_CHAR, (i64)wp, mods(), 0, 0); return 0;
    case 0x0201: case 0x0204: case 0x0207: case 0x020B: case 0x0202: case 0x0205: case 0x0208: case 0x020C: {
        int b = msg <= 0x0202 ? 0 : msg <= 0x0205 ? 1 : msg <= 0x0208 ? 2 : ((wp >> 16) & 0xffff) == 1 ? 3 : 4;
        int down = msg == 0x0201 || msg == 0x0204 || msg == 0x0207 || msg == 0x020B, held = 0;
        for (int i = 0; i < 8; i++) held |= W.button[i] != 0;
        if (down && !held) SetCapture(h);
        button_event(b, down, mods());
        held = 0; for (int i = 0; i < 8; i++) held |= W.button[i] != 0;
        if (!held) ReleaseCapture();
        if (msg == 0x020B || msg == 0x020C) return 1;
        return 0;
    }
    case 0x0200: {                                                        /* the pointer moves */
        const int x = (short)(lp & 0xffff), y = (short)((lp >> 16) & 0xffff);
        if (!tracked) { struct { u32 size, flags; void *track; u32 hover; } t = { 24, 2, h, 0 }; TrackMouseEvent(&t); tracked = 1; SET(P_HOVER, 1); lay(K_ENTER, 1, 0, 0, 0); }
        if (TAKEN) { if (!W.pane[P_RAW]) { vx += x - lastx; vy += y - lasty; point_event(vx, vy); } }
        else point_event(x, y);
        lastx = x; lasty = y;
        return 0;
    }
    case 0x00FF: {                                                        /* the mouse itself, unsmoothed */
        u8 in[96]; u32 size = sizeof in;
        if (!TAKEN || !W.pane[P_RAW]) break;
        if (GetRawInputData((void *)lp, 0x10000003u, in, &size, 24) == (u32)-1 || *(u32 *)in != 0) break;
        if (!(*(u16 *)(in + 24) & 1)) { vx += *(int *)(in + 36); vy += *(int *)(in + 40); point_event(vx, vy); }
        break;
    }
    case 0x02A3: tracked = 0; SET(P_HOVER, 0); lay(K_ENTER, 0, 0, 0, 0); return 0;
    case 0x020A: lay(K_WHEEL, 0, (short)((wp >> 16) & 0xffff), 0, 0); return 0;
    case 0x020E: lay(K_WHEEL, -(short)((wp >> 16) & 0xffff), 0, 0, 0); return 0;
    case 0x0007: SET(P_FOCUS, 1); lay(K_FOCUS, 1, 0, 0, 0); if (TAKEN) take_pointer(); return 0;
    case 0x0008: {
        if (TAKEN) give_pointer();
        for (int k = 0; k < 512; k++) if (W.key[k]) key_event(k, scanof[k], 0, 0);
        for (int b = 0; b < 8; b++) if (W.button[b]) button_event(b, 0, 0);
        SET(P_FOCUS, 0); lay(K_FOCUS, 0, 0, 0, 0);
        return 0;
    }
    case 0x0005: {                                                        /* its size */
        const int w = (int)(lp & 0xffff), hgt = (int)((lp >> 16) & 0xffff), icon = wp == 1, maxed = wp == 2;
        if (icon != (int)W.pane[P_ICON]) { SET(P_ICON, icon); lay(K_ICON, icon, 0, 0, 0); }
        if (maxed != (int)W.pane[P_MAXED]) { SET(P_MAXED, maxed); lay(K_MAX, maxed, 0, 0, 0); }
        if (!icon && (w != (int)W.pane[P_W] || hgt != (int)W.pane[P_H])) { SET(P_W, w); SET(P_H, hgt); lay(K_FRAME, w, hgt, 0, 0); lay(K_SIZE, w, hgt, 0, 0); }
        if (TAKEN && W.pane[P_FOCUS]) clip(1);
        return 0;
    }
    case 0x0003: {
        const int x = (short)(lp & 0xffff), y = (short)((lp >> 16) & 0xffff);
        SET(P_X, x); SET(P_Y, y); lay(K_POS, x, y, 0, 0);
        if (TAKEN && W.pane[P_FOCUS]) clip(1);
        return 0;
    }
    case 0x0024: if (W.pane[P_MINW] > 0) { RECT r = { 0, 0, (int)W.pane[P_MINW], (int)W.pane[P_MINH] }; AdjustWindowRectEx(&r, (u32)GetWindowLongPtrW(h, -16), 0, (u32)GetWindowLongPtrW(h, -20)); ((POINT *)lp)[3].x = r.right - r.left; ((POINT *)lp)[3].y = r.bottom - r.top; } return 0;
    case 0x0010: SET(P_CLOSE, 1); lay(K_CLOSE, 0, 0, 0, 0); return 0;
    case 0x000F: lay(K_REFRESH, 0, 0, 0, 0); break;
    case 0x0014: return 1;
    case 0x0020: if ((lp & 0xffff) == 1) { SetCursor(W.pane[P_CURSOR] == 0x00034001 ? arrow : NULL); return 1; } break;
    case 0x0112: if ((wp & 0xfff0) == 0xF100 || (W.pane[P_FULL] && ((wp & 0xfff0) == 0xF140 || (wp & 0xfff0) == 0xF170))) return 0; break;
    }
    return DefWindowProcW(h, msg, wp, lp);
}

/* ---- the game is handed its records, oldest first ---- */
static void hand(void) {
    while (W.gone[0] < W.laid[0]) {
        const i64 r = W.gone[0] & 1023, k = W.ring[r][0], a = W.ring[r][1], b = W.ring[r][2], c = W.ring[r][3], d = W.ring[r][4], t = W.ring[r][5];
        leaves(&W, k, a, b, c, d, t);
#define TO(f, type) if (W.hook[f]) ((type)W.hook[f])
        switch (k) {
        case K_KEY: TO(H_KEY, void (*)(void *, int, int, int, int))(&W, (int)a, (int)b, (int)c, (int)d); break;
        case K_CHAR: TO(H_CHAR, void (*)(void *, u32))(&W, (u32)a); TO(H_CHARMODS, void (*)(void *, u32, int))(&W, (u32)a, (int)b); break;
        case K_BUTTON: TO(H_BUTTON, void (*)(void *, int, int, int))(&W, (int)a, (int)b, (int)c); break;
        case K_POINT: TO(H_POINT, void (*)(void *, double, double))(&W, (double)a, (double)b); break;
        case K_WHEEL: TO(H_WHEEL, void (*)(void *, double, double))(&W, (double)a / 120.0, (double)b / 120.0); break;
        case K_ENTER: TO(H_ENTER, void (*)(void *, int))(&W, (int)a); break;
        case K_FOCUS: TO(H_FOCUS, void (*)(void *, int))(&W, (int)a); break;
        case K_SIZE: TO(H_SIZE, void (*)(void *, int, int))(&W, (int)a, (int)b); break;
        case K_FRAME: TO(H_FRAME, void (*)(void *, int, int))(&W, (int)a, (int)b); break;
        case K_POS: TO(H_POS, void (*)(void *, int, int))(&W, (int)a, (int)b); break;
        case K_CLOSE: TO(H_CLOSE, void (*)(void *))(&W); break;
        case K_ICON: TO(H_ICON, void (*)(void *, int))(&W, (int)a); break;
        case K_MAX: TO(H_MAX, void (*)(void *, int))(&W, (int)a); break;
        case K_REFRESH: TO(H_REFRESH, void (*)(void *))(&W); break;
        }
    }
}

/* ---- a night's run can be steered and looked at without a hand on the machine: SOFTSPACE_SCRIPT, lines of "frame word numbers" ---- */
static char script[16384]; static u32 at, scriptn;
static char wanted[40];                                      /* a picture asked for is taken as the next frame goes out */
static void shot(const char *name);
static i64 number(void) { i64 v = 0; int neg = 0; while (at < scriptn && script[at] == ' ') at++; if (at < scriptn && script[at] == '-') neg = 1, at++; while (at < scriptn && script[at] >= '0' && script[at] <= '9') v = v * 10 + script[at++] - '0'; return neg ? -v : v; }
static void steer(void) {
    while (at < scriptn) {
        const u32 keep = at; char word[32]; int n = 0;
        if ((u64)number() > frames) { at = keep; return; }
        while (at < scriptn && script[at] == ' ') at++;
        while (at < scriptn && script[at] > ' ' && n < 31) word[n++] = script[at++];
        word[n] = 0;
        if (word[0] == 's') { char nm[40]; int k = 0; while (at < scriptn && script[at] == ' ') at++; while (at < scriptn && script[at] > ' ' && k < 39) nm[k++] = script[at++]; nm[k] = 0; memcpy(wanted, nm, 40); }
        else if (word[0] == 'p') { i64 x = number(), y = number(); if (TAKEN) { vx += x; vy += y; point_event(vx, vy); } else point_event(x, y); }
        else if (word[0] == 'd') button_event((int)number(), 1, 0);
        else if (word[0] == 'u') button_event((int)number(), 0, 0);
        else if (word[0] == 'k') { i64 k = number(), a = number(); key_event((int)k, scanof[k & 511], (int)a, 0); }
        else if (word[0] == 't') lay(K_CHAR, number(), 0, 0, 0);
        else if (word[0] == 'w') lay(K_WHEEL, 0, number(), 0, 0);
        else if (word[0] == 'o') { i64 vk = number(), down = number(); u32 sc = MapVirtualKeyW((u32)vk, 0); PostMessageW(hwnd, down ? 0x0100 : 0x0101, (u64)vk, (i64)(1 | (sc << 16) | (down ? 0 : 0xC0000000u))); }
        else if (word[0] == 'q') { SET(P_CLOSE, 1); lay(K_CLOSE, 0, 0, 0, 0); }
        else if (word[0] == 'i') {                                        /* through the machine itself, as a hand would: im dx dy, ib button down, ik scan down */
            u8 in[40]; memset(in, 0, sizeof in);
            i64 a = number(), b = number();
            if (word[1] == 'm') { *(int *)(in + 8) = (int)a; *(int *)(in + 12) = (int)b; *(u32 *)(in + 20) = 1; }
            else if (word[1] == 'b') { *(u32 *)(in + 20) = a == 0 ? (b ? 2 : 4) : a == 1 ? (b ? 8 : 0x10) : (b ? 0x20 : 0x40); }
            else { *(u32 *)in = 1; *(u16 *)(in + 10) = (u16)(a & 0xff); *(u32 *)(in + 12) = 8 | (b ? 0 : 2) | (a & 0x100 ? 1 : 0); }
            if (GetForegroundWindow() == hwnd) SendInput(1, in, 40);        /* only ever into this window */
        }
        while (at < scriptn && script[at] != '\n') at++;
        if (at < scriptn) at++;
    }
}
/* a frame as the screen will show it, read back from the device and kept as a picture */
static void shot(const char *name) {
    void *gl = GetModuleHandleA("opengl32.dll");
    void (*read)(int, int, int, int, int, int, void *) = gl ? GetProcAddress(gl, "glReadPixels") : NULL;
    void (*geti)(int, int *) = gl ? GetProcAddress(gl, "glGetIntegerv") : NULL;
    void (*store)(int, int) = gl ? GetProcAddress(gl, "glPixelStorei") : NULL;
    void (*bindf)(int, int) = wglGetProcAddress("glBindFramebuffer");
    void (*bindb)(int, int) = wglGetProcAddress("glBindBuffer");
    const int w = (int)W.pane[P_W], h = (int)W.pane[P_H], row = (w * 3 + 3) & ~3;
    int was = 0, pack = 0, align = 4; u32 n;
    if (!read || !geti || !store || !bindf || !bindb || w <= 0 || h <= 0) return;
    u8 *px = VirtualAlloc(NULL, (u64)row * h + 54, 0x3000, 4);
    if (!px) return;
    geti(0x8CAA, &was); geti(0x88ED, &pack); geti(0x0D05, &align);
    bindf(0x8CA8, 0); bindb(0x88EB, 0); store(0x0D05, 4);
    read(0, 0, w, h, 0x80E0, 0x1401, px + 54);
    store(0x0D05, align); bindb(0x88EB, pack); bindf(0x8CA8, was);
    memset(px, 0, 54); px[0] = 'B'; px[1] = 'M'; *(u32 *)(px + 2) = 54 + (u32)row * h; *(u32 *)(px + 10) = 54; *(u32 *)(px + 14) = 40;
    *(int *)(px + 18) = w; *(int *)(px + 22) = h; *(u16 *)(px + 26) = 1; *(u16 *)(px + 28) = 24; *(u32 *)(px + 34) = (u32)row * h;
    char leaf[64]; buf b = { leaf, 0, sizeof leaf - 1 }; bs(&b, name); bs(&b, ".bmp"); leaf[b.n] = 0;
    void *f = open_out(leaf);
    if (f != (void *)-1) { WriteFile(f, px, 54 + (u32)row * h, &n, NULL); CloseHandle(f); }
    say("picture kept at frame", (i64)frames);
}

static void read_script(const char *path) { void *f = CreateFileA(path, 0x80000000u, 1, NULL, 3, 0x80, NULL); if (f != (void *)-1) { ReadFile(f, script, sizeof script - 1, &scriptn, NULL); CloseHandle(f); } }
/* when the one who started the game said nothing, a file beside the library may: where to write, and on a second line what to follow */
static void beside(void) {
    char p[320], t[640], sc[300]; u32 n = GetModuleFileNameA(GetModuleHandleA("softpoint.dll"), p, 300), got = 0, i = 0, k = 0;
    if (!n || n >= 300) return;
    while (n && p[n - 1] != '.') n--;
    if (!n) return;
    p[n] = 'c'; p[n + 1] = 'f'; p[n + 2] = 'g'; p[n + 3] = 0;
    void *f = CreateFileA(p, 0x80000000u, 1, NULL, 3, 0x80, NULL);
    if (f == (void *)-1) return;
    ReadFile(f, t, sizeof t - 1, &got, NULL); CloseHandle(f);
    while (i < got && (u8)t[i] >= ' ' && k < sizeof outdir - 1) outdir[k++] = t[i++];
    outdir[k] = 0; k = 0;
    while (i < got && (u8)t[i] < ' ') i++;
    while (i < got && (u8)t[i] >= ' ' && k < 299) sc[k++] = t[i++];
    sc[k] = 0;
    if (k) read_script(sc);
}

/* ---- when the game falls over inside this library or the one that calls it, say where, so a night's run can be read in the morning ---- */
typedef struct { u32 code, flags; void *next, *address; u32 n, pad; u64 info[15]; } FAULT;
typedef struct { FAULT *rec; const u64 *ctx; } FAULTS;
static void *trail[32]; static u32 trailn; static int fell;
#ifdef TRACE
__attribute__((no_instrument_function)) void __cyg_profile_func_enter(void *fn, void *site) { trail[trailn++ & 31] = fn; }
__attribute__((no_instrument_function)) void __cyg_profile_func_exit(void *fn, void *site) { }
#endif
__attribute__((no_instrument_function)) static int fault(FAULTS *e) {
    void *m = NULL, *me = GetModuleHandleA("softpoint.dll"), *lw = GetModuleHandleA("lwjgl.dll"); void *was[32]; const u32 wn = trailn;
    if (e->rec->code != 0xC0000005u || fell) return 0;
    const u64 at = (u64)e->rec->address;
    GetModuleHandleExA(6, (const char *)at, &m);
    if (!m || (m != me && m != lw)) return 0;
    fell = 1;
    for (int i = 0; i < 32; i++) was[i] = trail[i];
    say(m == me ? "fell in softpoint at" : "fell in lwjgl at", (i64)(at - (u64)m));
    say("it touched", (i64)e->rec->info[1]); say("to write", (i64)e->rec->info[0]);
    say("rax", (i64)e->ctx[15]); say("rcx", (i64)e->ctx[16]); say("rdx", (i64)e->ctx[17]); say("rbx", (i64)e->ctx[18]); say("rsi", (i64)e->ctx[21]); say("rdi", (i64)e->ctx[22]); say("r8", (i64)e->ctx[23]); say("r9", (i64)e->ctx[24]);
    const u64 *sp = (const u64 *)e->ctx[19];
    for (int i = 0, k = 0; i < 300 && k < 10; i++) { const u64 v = sp[i]; if (v - (u64)me < 0x60000) { say("on the stack, softpoint at", (i64)(v - (u64)me)); k++; } else if (lw && v - (u64)lw < 0x80000) { say("on the stack, lwjgl at", (i64)(v - (u64)lw)); k++; } }
    for (u32 i = 0; i < 32 && i < wn; i++) say("before it, softpoint at", (i64)((u64)was[(wn - 1 - i) & 31] - (u64)me));
    report();
    return 0;
}

/* ---- the names the game asks for ---- */
int glfwInit(void) {
    if (ready) return 1;
    ready = 1; SetProcessDPIAware();
    QueryPerformanceFrequency(&freq); QueryPerformanceCounter(&began);
    key_table(); read_modes();
    arrow = LoadCursorW(NULL, (const wchar *)32512);
    u32 n = GetEnvironmentVariableA("SOFTSPACE_OUT", outdir, sizeof outdir - 1); if (!n || n >= sizeof outdir - 1) outdir[0] = 0;
    char path[300]; n = GetEnvironmentVariableA("SOFTSPACE_SCRIPT", path, sizeof path - 1);
    if (n && n < sizeof path - 1) read_script(path);
    if (!outdir[0]) beside();
    AddVectoredExceptionHandler(1, (void *)fault);
    SET(P_MAJOR, 1); SET(P_MINOR, 0); SET(P_VISIBLE, 1); SET(P_RESIZE, 1); SET(P_DECOR, 1); SET(P_REFRESH, -1); SET(P_CURSOR, 0x00034001);
    SET(P_MINW, -1); SET(P_MINH, -1); SET(P_READY, 1);
    return 1;
}
void glfwTerminate(void) { unset_mode(); report(); }
void glfwGetVersion(int *a, int *b, int *c) { if (a) *a = 3; if (b) *b = 4; if (c) *c = 0; }
const char *glfwGetVersionString(void) { return "3.4.0 softpoint"; }
int glfwGetError(const char **d) { if (d) *d = NULL; return 0; }
int glfwGetPlatform(void) { return 0x00060001; }
int glfwPlatformSupported(int p) { return p == 0x00060001; }
void *glfwSetErrorCallback(void *f) { void *o = (void *)W.hook[H_ERROR]; hooks(&W, H_ERROR, W.hook[H_ERROR], (i64)f); return o; }
void *glfwSetMonitorCallback(void *f) { void *o = (void *)W.hook[H_MONITOR]; hooks(&W, H_MONITOR, W.hook[H_MONITOR], (i64)f); return o; }
void *glfwSetJoystickCallback(void *f) { void *o = (void *)W.hook[H_JOY]; hooks(&W, H_JOY, W.hook[H_JOY], (i64)f); return o; }
#define HOOK(name, f) void *name(void *w, void *fn) { void *o = (void *)W.hook[f]; hooks(&W, f, W.hook[f], (i64)fn); return o; }
HOOK(glfwSetWindowPosCallback, H_POS) HOOK(glfwSetWindowSizeCallback, H_SIZE) HOOK(glfwSetWindowCloseCallback, H_CLOSE) HOOK(glfwSetWindowRefreshCallback, H_REFRESH)
HOOK(glfwSetWindowFocusCallback, H_FOCUS) HOOK(glfwSetWindowIconifyCallback, H_ICON) HOOK(glfwSetWindowMaximizeCallback, H_MAX) HOOK(glfwSetFramebufferSizeCallback, H_FRAME)
HOOK(glfwSetWindowContentScaleCallback, H_SCALE) HOOK(glfwSetKeyCallback, H_KEY) HOOK(glfwSetCharCallback, H_CHAR) HOOK(glfwSetCharModsCallback, H_CHARMODS)
HOOK(glfwSetMouseButtonCallback, H_BUTTON) HOOK(glfwSetCursorPosCallback, H_POINT) HOOK(glfwSetCursorEnterCallback, H_ENTER) HOOK(glfwSetScrollCallback, H_WHEEL) HOOK(glfwSetDropCallback, H_DROP)

void **glfwGetMonitors(int *count) { if (count) *count = 1; return monitors; }
void *glfwGetPrimaryMonitor(void) { return &mon; }
void glfwGetMonitorPos(void *m, int *x, int *y) { if (x) *x = 0; if (y) *y = 0; }
void glfwGetMonitorWorkarea(void *m, int *x, int *y, int *w, int *h) { if (x) *x = 0; if (y) *y = 0; if (w) *w = current.width; if (h) *h = current.height; }
void glfwGetMonitorPhysicalSize(void *m, int *w, int *h) { if (w) *w = current.width * 254 / 960; if (h) *h = current.height * 254 / 960; }
void glfwGetMonitorContentScale(void *m, float *x, float *y) { if (x) *x = 1.0f; if (y) *y = 1.0f; }
const char *glfwGetMonitorName(void *m) { return "softspace"; }
const vidmode *glfwGetVideoModes(void *m, int *count) { if (count) *count = moden; return modes; }
/* the mode the game is told it has is the screen's best at its size, so that is the one it asks for */
const vidmode *glfwGetVideoMode(void *m) { static vidmode v; v = current; { int r = best_rate(v.width, v.height); if (r > v.refresh) v.refresh = r; } return &v; }

void glfwDefaultWindowHints(void) { SET(P_MAJOR, 1); SET(P_MINOR, 0); SET(P_PROFILE, 0); SET(P_FORWARD, 0); SET(P_DEBUG, 0); SET(P_REFRESH, -1); SET(P_VISIBLE, 1); SET(P_RESIZE, 1); SET(P_DECOR, 1); }
void glfwWindowHint(int hint, int v) {
    switch (hint) {
    case 0x00022002: SET(P_MAJOR, v); break; case 0x00022003: SET(P_MINOR, v); break; case 0x00022008: SET(P_PROFILE, v); break; case 0x00022006: SET(P_FORWARD, v); break;
    case 0x00022007: SET(P_DEBUG, v); break; case 0x0002100F: SET(P_REFRESH, v); break; case 0x00020004: SET(P_VISIBLE, v); break; case 0x00020003: SET(P_RESIZE, v); break;
    case 0x00020005: SET(P_DECOR, v); break; default: SET(P_OTHER + (hint & 15), v); break;
    }
}
static u32 style(void) { return W.pane[P_FULL] ? 0x86000000u : 0x06CF0000u; }
static void wide(const char *s, wchar *out, int n) { if (!MultiByteToWideChar(65001, 0, s ? s : "", -1, out, n)) out[0] = 0; }
void *glfwCreateWindow(int w, int h, const char *title, void *monitor, void *share) {
    static const wchar name[] = { 's', 'o', 'f', 't', 'p', 'o', 'i', 'n', 't', 0 };
    WNDCLASS c; wchar t[256]; RECT r = { 0, 0, w, h };
    if (hwnd) return NULL;
    memset(&c, 0, sizeof c); c.size = sizeof c; c.style = 0x23; c.proc = (void *)proc; c.instance = GetModuleHandleW(NULL); c.cursor = arrow; c.name = name;
    RegisterClassExW(&c);
    wide(title, t, 256);
    SET(P_FULL, monitor != NULL);
    if (monitor) set_mode(w, h, (int)W.pane[P_REFRESH]); else set_mode(current.width, current.height, 0);
    AdjustWindowRectEx(&r, style(), 0, 0x00040000);
    const int ow = monitor ? w : r.right - r.left, oh = monitor ? h : r.bottom - r.top;
    const int x = monitor ? 0 : (current.width - ow) / 2, y = monitor ? 0 : (current.height - oh) / 2 > 0 ? (current.height - oh) / 2 : 0;
    hwnd = CreateWindowExW(0x00040000, name, t, style(), x, y, ow, oh, NULL, NULL, c.instance, NULL);
    if (!hwnd) { say("no window", 0); report(); return NULL; }
    hdc = GetDC(hwnd);
    PFD p; memset(&p, 0, sizeof p); p.size = sizeof p; p.version = 1; p.flags = 0x25; p.colour = 32; p.bits[6] = 8; p.depth = 24; p.stencil = 8;
    const int pf = ChoosePixelFormat(hdc, &p);
    if (!pf || !SetPixelFormat(hdc, pf, &p)) { say("no pixel format", pf); report(); return NULL; }
    void *first = wglCreateContext(hdc);
    if (!first || !wglMakeCurrent(hdc, first)) { say("no first context", 0); report(); return NULL; }
    void *(*make)(void *, void *, const int *) = wglGetProcAddress("wglCreateContextAttribsARB");
    const int want[] = { 0x2091, (int)W.pane[P_MAJOR], 0x2092, (int)W.pane[P_MINOR], 0x2094, (W.pane[P_FORWARD] ? 2 : 0) | (W.pane[P_DEBUG] ? 1 : 0),
                         0x9126, W.pane[P_PROFILE] == 0x00032002 ? 2 : 1, 0 };
    ctx = make ? make(hdc, NULL, W.pane[P_MAJOR] >= 3 ? want : NULL) : NULL;
    wglMakeCurrent(NULL, NULL);
    if (ctx) wglDeleteContext(first); else ctx = first;
    GetClientRect(hwnd, &r); SET(P_W, r.right); SET(P_H, r.bottom); SET(P_SW, w); SET(P_SH, h);
    if (W.pane[P_VISIBLE]) { ShowWindow(hwnd, 5); SetForegroundWindow(hwnd); SetFocus(hwnd); SET(P_SHOWN, 1); }
    say("window made, context version asked", W.pane[P_MAJOR] * 10 + W.pane[P_MINOR]); report();
    return &W;
}
void glfwDestroyWindow(void *w) { if (TAKEN) give_pointer(); if (ctx) { wglMakeCurrent(NULL, NULL); wglDeleteContext(ctx); ctx = NULL; } if (hwnd) { DestroyWindow(hwnd); hwnd = NULL; } unset_mode(); report(); }
int glfwWindowShouldClose(void *w) { return (int)W.pane[P_CLOSE]; }
void glfwSetWindowShouldClose(void *w, int v) { SET(P_CLOSE, v); }
void glfwSetWindowTitle(void *w, const char *title) { wchar t[512]; wide(title, t, 512); SetWindowTextW(hwnd, t); }
void glfwGetWindowPos(void *w, int *x, int *y) { POINT p = { 0, 0 }; ClientToScreen(hwnd, &p); if (x) *x = p.x; if (y) *y = p.y; }
void glfwSetWindowPos(void *w, int x, int y) { RECT r = { x, y, x, y }; AdjustWindowRectEx(&r, style(), 0, 0x00040000); SetWindowPos(hwnd, NULL, r.left, r.top, 0, 0, 0x15); }
void glfwGetWindowSize(void *w, int *x, int *y) { if (x) *x = (int)W.pane[P_W]; if (y) *y = (int)W.pane[P_H]; }
void glfwGetFramebufferSize(void *w, int *x, int *y) { if (x) *x = (int)W.pane[P_W]; if (y) *y = (int)W.pane[P_H]; }
void glfwSetWindowSize(void *w, int x, int y) { RECT r = { 0, 0, x, y }; AdjustWindowRectEx(&r, style(), 0, 0x00040000); SetWindowPos(hwnd, NULL, 0, 0, r.right - r.left, r.bottom - r.top, 0x16); }
void glfwSetWindowSizeLimits(void *w, int minw, int minh, int maxw, int maxh) { SET(P_MINW, minw); SET(P_MINH, minh); SET(P_MAXW, maxw); SET(P_MAXH, maxh); }
void glfwGetWindowFrameSize(void *w, int *l, int *t, int *r, int *b) { RECT q = { 0, 0, 0, 0 }; AdjustWindowRectEx(&q, style(), 0, 0x00040000); if (l) *l = -q.left; if (t) *t = -q.top; if (r) *r = q.right; if (b) *b = q.bottom; }
void glfwGetWindowContentScale(void *w, float *x, float *y) { if (x) *x = 1.0f; if (y) *y = 1.0f; }
float glfwGetWindowOpacity(void *w) { return 1.0f; }
void glfwIconifyWindow(void *w) { ShowWindow(hwnd, 6); }
void glfwRestoreWindow(void *w) { ShowWindow(hwnd, 9); }
void glfwMaximizeWindow(void *w) { ShowWindow(hwnd, 3); }
void glfwShowWindow(void *w) { ShowWindow(hwnd, 8); SET(P_SHOWN, 1); }
void glfwHideWindow(void *w) { ShowWindow(hwnd, 0); SET(P_SHOWN, 0); }
void glfwFocusWindow(void *w) { SetForegroundWindow(hwnd); SetFocus(hwnd); }
void glfwRequestWindowAttention(void *w) { FlashWindow(hwnd, 1); }
void *glfwGetWindowMonitor(void *w) { return W.pane[P_FULL] ? &mon : NULL; }
/* in and out of the whole screen. in, the screen takes the mode asked for at its best rate. out, it is put back */
void glfwSetWindowMonitor(void *w, void *monitor, int x, int y, int wd, int ht, int rate) {
    if (monitor) {
        if (!W.pane[P_FULL]) { RECT r; GetWindowRect(hwnd, &r); SET(P_SX, r.left); SET(P_SY, r.top); }
        SET(P_FULL, 1); set_mode(wd, ht, rate);
        SetWindowLongPtrW(hwnd, -16, (i64)(style() | 0x10000000u));
        SetWindowPos(hwnd, (void *)(i64)-1, 0, 0, wd, ht, 0x0130);
    } else {
        RECT r = { x, y, x + wd, y + ht };
        SET(P_FULL, 0); unset_mode(); set_mode(current.width, current.height, 0);
        SetWindowLongPtrW(hwnd, -16, (i64)(style() | 0x10000000u));
        AdjustWindowRectEx(&r, style(), 0, 0x00040000);
        SetWindowPos(hwnd, (void *)(i64)-2, r.left, r.top, r.right - r.left, r.bottom - r.top, 0x0130);
    }
}
int glfwGetWindowAttrib(void *w, int a) {
    switch (a) {
    case 0x00020001: return (int)W.pane[P_FOCUS]; case 0x00020002: return (int)W.pane[P_ICON]; case 0x00020003: return (int)W.pane[P_RESIZE];
    case 0x00020004: return (int)W.pane[P_SHOWN]; case 0x00020005: return (int)W.pane[P_DECOR]; case 0x00020008: return (int)W.pane[P_MAXED];
    case 0x0002000B: return (int)W.pane[P_HOVER]; default: return 0;
    }
}
void glfwSetWindowUserPointer(void *w, void *p) { SET(P_USER, (i64)p); }
void *glfwGetWindowUserPointer(void *w) { return (void *)W.pane[P_USER]; }
void glfwMakeContextCurrent(void *w) { if (w) wglMakeCurrent(hdc, ctx); else wglMakeCurrent(NULL, NULL); }
void *glfwGetCurrentContext(void) { return &W; }
void glfwSwapInterval(int n) { int (*f)(int) = wglGetProcAddress("wglSwapIntervalEXT"); SET(P_SWAP, n); if (f) f(n); }
int glfwExtensionSupported(const char *e) { return 0; }
void *glfwGetProcAddress(const char *name) { void *p = wglGetProcAddress(name); return p ? p : GetProcAddress(GetModuleHandleA("opengl32.dll"), name); }
void glfwSwapBuffers(void *w) {
    static i64 told_at;
    if (frames == 2) { void *gl = GetModuleHandleA("opengl32.dll"); const char *(*gs)(int) = gl ? GetProcAddress(gl, "glGetString") : NULL; if (gs) { says("device", gs(0x1F01)); says("device version", gs(0x1F02)); } }
    if (wanted[0]) { shot(wanted); wanted[0] = 0; }
    SwapBuffers(hdc); frames++; tells(&W, 0, 1);
    if (ticks() - told_at > 2 * freq) { told_at = ticks(); report(); }
}
void glfwPollEvents(void) {
    MSG m;
    tells(&W, 1, 1);
    while (PeekMessageW(&m, NULL, 0, 0, 1)) { if (m.message == 0x0012) { SET(P_CLOSE, 1); lay(K_CLOSE, 0, 0, 0, 0); } else { TranslateMessage(&m); DispatchMessageW(&m); } }
    if (hwnd && W.pane[P_FOCUS]) {                                       /* a shift let go while the other was held says nothing: ask */
        static const short both[4][2] = { { 0xA0, 340 }, { 0xA1, 344 }, { 0x5B, 343 }, { 0x5C, 347 } };
        for (int i = 0; i < 4; i++) if (W.key[both[i][1]] && !(GetKeyState(both[i][0]) & 0x8000)) key_event(both[i][1], scanof[both[i][1]], 0, mods());
        if (TAKEN) { if (lastx != (int)W.pane[P_W] / 2 || lasty != (int)W.pane[P_H] / 2) centre(); }
    }
    if (scriptn) steer();
    hand();
}
void glfwWaitEvents(void) { MsgWaitForMultipleObjects(0, NULL, 0, 0xFFFFFFFFu, 0x04FF); glfwPollEvents(); }
void glfwWaitEventsTimeout(double t) { MsgWaitForMultipleObjects(0, NULL, 0, (u32)(t * 1000.0), 0x04FF); glfwPollEvents(); }
void glfwPostEmptyEvent(void) { if (hwnd) PostMessageW(hwnd, 0, 0, 0); }
int glfwGetInputMode(void *w, int mode) {
    switch (mode) { case 0x00033001: return (int)W.pane[P_CURSOR]; case 0x00033002: return (int)W.pane[P_STICKY]; case 0x00033003: return (int)W.pane[P_STICKYB];
                    case 0x00033004: return (int)W.pane[P_LOCKS]; case 0x00033005: return (int)W.pane[P_RAW]; default: return 0; }
}
void glfwSetInputMode(void *w, int mode, int v) {
    switch (mode) {
    case 0x00033001: {
        const int was = TAKEN;
        if (v == (int)W.pane[P_CURSOR]) return;
        if (was && W.pane[P_FOCUS]) give_pointer();
        SET(P_CURSOR, v);
        if (TAKEN && W.pane[P_FOCUS]) take_pointer(); else if (!TAKEN) SetCursor(v == 0x00034001 ? arrow : NULL);
        break;
    }
    case 0x00033002: SET(P_STICKY, v); break; case 0x00033003: SET(P_STICKYB, v); break; case 0x00033004: SET(P_LOCKS, v); break;
    case 0x00033005: if ((v != 0) != (W.pane[P_RAW] != 0)) { if (TAKEN && W.pane[P_FOCUS]) raw(v != 0); SET(P_RAW, v != 0); } break;
    }
}
int glfwRawMouseMotionSupported(void) { return 1; }
const char *glfwGetKeyName(int key, int scan) { return NULL; }
/* the picture in the corner of the window and on the bar: the game hands its pixels over, the nearest sizes are given to the machine */
typedef struct { int w, h; const u8 *px; } IMAGE;
static void *icon_of(const IMAGE *im) {
    const u32 w = (u32)im->w, h = (u32)im->h, size = 40 + w * h * 4 + ((w + 31) / 32 * 4) * h;
    u8 *b = VirtualAlloc(NULL, size, 0x3000, 4); void *ic;
    if (!b) return NULL;
    *(u32 *)b = 40; *(int *)(b + 4) = (int)w; *(int *)(b + 8) = (int)h * 2; *(u16 *)(b + 12) = 1; *(u16 *)(b + 14) = 32;
    for (u32 y = 0; y < h; y++) for (u32 x = 0; x < w; x++) { const u8 *q = im->px + ((u64)(h - 1 - y) * w + x) * 4; u8 *d = b + 40 + ((u64)y * w + x) * 4; d[0] = q[2]; d[1] = q[1]; d[2] = q[0]; d[3] = q[3]; }
    ic = CreateIconFromResourceEx(b, size, 1, 0x00030000, (int)w, (int)h, 0);
    VirtualFree(b, 0, 0x8000);
    return ic;
}
static int far_from(int a, int b) { return a > b ? a - b : b - a; }
void glfwSetWindowIcon(void *win, int count, const IMAGE *im) {
    static void *big, *little;
    void *b = NULL, *l = NULL;
    if (count > 0 && im) {
        int ib = 0, il = 0; const int wb = GetSystemMetrics(11), wl = GetSystemMetrics(49);
        for (int i = 1; i < count; i++) { if (far_from(im[i].w, wb) < far_from(im[ib].w, wb)) ib = i; if (far_from(im[i].w, wl) < far_from(im[il].w, wl)) il = i; }
        b = icon_of(im + ib); l = icon_of(im + il);
    }
    SendMessageW(hwnd, 0x0080, 1, (i64)b); SendMessageW(hwnd, 0x0080, 0, (i64)l);
    if (big) DestroyIcon(big);
    if (little) DestroyIcon(little);
    big = b; little = l;
}
int glfwGetKeyScancode(int key) { return key >= 0 && key < 512 ? scanof[key] : -1; }
int glfwGetKey(void *w, int key) { return key >= 0 && key < 512 ? (int)W.key[key] : 0; }
int glfwGetMouseButton(void *w, int b) { return b >= 0 && b < 8 ? (int)W.button[b] : 0; }
void glfwGetCursorPos(void *w, double *x, double *y) { if (x) *x = (double)W.place[0]; if (y) *y = (double)W.place[1]; }
void glfwSetCursorPos(void *w, double x, double y) {
    const i64 ix = (i64)x, iy = (i64)y;
    moves(&W, 0, ix - W.place[0]); moves(&W, 1, iy - W.place[1]);
    if (TAKEN) { vx = ix; vy = iy; } else if (W.pane[P_FOCUS]) { POINT p = { (int)ix, (int)iy }; lastx = p.x; lasty = p.y; ClientToScreen(hwnd, &p); SetCursorPos(p.x, p.y); }
}
void *glfwCreateStandardCursor(int shape) { return &cursor; }
void *glfwCreateCursor(void *image, int x, int y) { return &cursor; }
const char *glfwGetClipboardString(void *w) {
    static char text[65536]; text[0] = 0;
    if (!OpenClipboard(hwnd)) return text;
    void *h = GetClipboardData(13); const wchar *s = h ? GlobalLock(h) : NULL;
    if (s) { if (!WideCharToMultiByte(65001, 0, s, -1, text, sizeof text, NULL, NULL)) text[0] = 0; GlobalUnlock(h); }
    CloseClipboard(); return text;
}
void glfwSetClipboardString(void *w, const char *s) {
    const int n = MultiByteToWideChar(65001, 0, s ? s : "", -1, NULL, 0);
    void *h = n ? GlobalAlloc(2, (u64)n * 2) : NULL; wchar *t = h ? GlobalLock(h) : NULL;
    if (!t) return;
    MultiByteToWideChar(65001, 0, s ? s : "", -1, t, n); GlobalUnlock(h);
    if (OpenClipboard(hwnd)) { EmptyClipboard(); SetClipboardData(13, h); CloseClipboard(); }
}
double glfwGetTime(void) { i64 t; QueryPerformanceCounter(&t); return (double)(t - began + offset) / (double)freq; }
void glfwSetTime(double t) { i64 now; QueryPerformanceCounter(&now); offset = (i64)(t * (double)freq) - (now - began); }
u64 glfwGetTimerValue(void) { i64 t; QueryPerformanceCounter(&t); return (u64)t; }
u64 glfwGetTimerFrequency(void) { return (u64)freq; }
int glfwUpdateGamepadMappings(const char *s) { return 1; }
void *glfwGetWin32Window(void *w) { return hwnd; }
void *glfwGetWGLContext(void *w) { return ctx; }

#include "pointstubs.h"
