/* probe.c: what the game asks of its hardware.
 *
 * this is a meter and nothing more. it stands where glfw.dll and the gpu driver stand, answers every question the game
 * puts to them with the least that is true of a 3.2 core device, draws nothing, and writes down every call: which, how
 * often, in what order they first came, every shader by its digest, every draw by its program. what it writes is the
 * list of what the driver has to do, measured on the game itself. the driver is written against that list, in glean. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long long u64; typedef long long i64;
#define NULL ((void *)0)
#define IMP __declspec(dllimport)
IMP void *CreateFileA(const char *, u32, u32, void *, u32, u32, void *);
IMP int WriteFile(void *, const void *, u32, u32 *, void *);
IMP int CloseHandle(void *);
IMP int QueryPerformanceCounter(i64 *);
IMP int QueryPerformanceFrequency(i64 *);
IMP void Sleep(u32);
IMP void *VirtualAlloc(void *, u64, u32, u32);
IMP u32 GetEnvironmentVariableA(const char *, char *, u32);
IMP int CreateDirectoryA(const char *, void *);

int _fltused = 1;
void *memset(void *d, int c, u64 n) { u8 *p = d; while (n--) *p++ = (u8)c; return d; }
void *memcpy(void *d, const void *s, u64 n) { u8 *p = d; const u8 *q = s; while (n--) *p++ = *q++; return d; }
static u32 slen(const char *s) { u32 n = 0; while (s[n]) n++; return n; }
static int same(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return *a == *b; }

typedef struct { char *p; u32 n, cap; } buf;
static void bs(buf *b, const char *s) { while (*s && b->n + 1 < b->cap) b->p[b->n++] = *s++; }
static void bu(buf *b, u64 v) { char t[24]; int i = 0; do { t[i++] = (char)('0' + v % 10); v /= 10; } while (v); while (i && b->n + 1 < b->cap) b->p[b->n++] = t[--i]; }
static void bx(buf *b, u64 v, int digits) { for (int i = digits - 1; i >= 0; i--) { u32 d = (u32)(v >> (4 * i)) & 15; if (b->n + 1 < b->cap) b->p[b->n++] = (char)(d < 10 ? '0' + d : 'a' + d - 10); } }

#include "ids.h"

static u64 hits[ID_COUNT];
static char outdir[300] = ".";
static i64 freq = 1, began, last;
static int ready;
static char evtext[1 << 20]; static buf evb = { evtext, 0, sizeof evtext };
static volatile long evlock;
__attribute__((noinline)) static void ev_put(const char *s, u32 n) {
    while (__sync_lock_test_and_set(&evlock, 1)) { }
    if (evb.n + n < evb.cap) { memcpy(evb.p + evb.n, s, n); evb.n += n; }
    __sync_lock_release(&evlock);
}
#define LINE(code) do { char t_[600]; buf l_ = { t_, 0, sizeof t_ - 2 }; code; t_[l_.n++] = '\n'; ev_put(t_, l_.n); } while (0)
#define S(x) bs(&l_, x)
#define U(x) bu(&l_, (u64)(x))
#define H(x, d) bx(&l_, (u64)(x), d)

static void *open_out(const char *leaf) {
    char path[512]; buf p = { path, 0, sizeof path - 1 };
    bs(&p, outdir); bs(&p, "\\"); bs(&p, leaf); path[p.n] = 0;
    return CreateFileA(path, 0x40000000u, 1, NULL, 2, 0x80, NULL);
}
static void put_file(const char *leaf, const char *data, u32 n) {
    void *h = open_out(leaf); u32 w;
    if (h == (void *)-1) return;
    WriteFile(h, data, n, &w, NULL); CloseHandle(h);
}
/* answers that can be changed without building again: SOFTSPACE_ANSWERS=0x8a34=256,0x0d33=8192  SOFTSPACE_GL=33  SOFTSPACE_SWAP_MS=13 */
static struct { int pname; i64 v; } over[64]; static int overn, vmajor = 3, vminor = 2; static u32 swap_ms = 13;
static char version[] = "3.2.0 softspace";
static i64 num(const char **s) {
    const char *p = *s; i64 v = 0; int hex = p[0] == '0' && p[1] == 'x';
    if (hex) p += 2;
    for (;; p++) { int d; char c = *p; if (c >= '0' && c <= '9') d = c - '0'; else if (hex && c >= 'a' && c <= 'f') d = c - 'a' + 10; else break; v = v * (hex ? 16 : 10) + d; }
    *s = p; return v;
}
static void init(void) {
    char path[400]; buf p = { path, 0, sizeof path - 1 };
    char t[1024]; const char *q;
    ready = 1;
    u32 k = GetEnvironmentVariableA("SOFTSPACE_ANSWERS", t, sizeof t - 1);
    if (k && k < sizeof t - 1) for (q = t; *q && overn < 64;) { over[overn].pname = (int)num(&q); if (*q == '=') { q++; over[overn].v = num(&q); overn++; } while (*q && *q != ',') q++; if (*q == ',') q++; }
    k = GetEnvironmentVariableA("SOFTSPACE_GL", t, sizeof t - 1);
    if (k == 2) { vmajor = t[0] - '0'; vminor = t[1] - '0'; version[0] = t[0]; version[2] = t[1]; }
    k = GetEnvironmentVariableA("SOFTSPACE_SWAP_MS", t, sizeof t - 1);
    if (k && k < 8) { q = t; swap_ms = (u32)num(&q); }
    QueryPerformanceFrequency(&freq); QueryPerformanceCounter(&began); last = began;
    u32 n = GetEnvironmentVariableA("SOFTSPACE_OUT", outdir, sizeof outdir - 1);
    if (!n || n >= sizeof outdir - 1) { outdir[0] = '.'; outdir[1] = 0; }
    bs(&p, outdir); bs(&p, "\\shaders"); path[p.n] = 0; CreateDirectoryA(path, NULL);
}
static void tick(void);
__attribute__((noinline)) static void first(int id) { if (!ready) init(); LINE(S("+ "); S(names[id])); tick(); }
__attribute__((noinline)) static i64 hit0(int id) { if (!hits[id]++) first(id); return 0; }
#define HIT(id) hit0(id)

/* what is counted */
static struct { int w, h, close; } win = { 1280, 720, 0 };
static u64 frames, draws, elems, fdraws, felems, ldraws, lelems, mdraws, melems;
static u64 texn, texels, subn, subtexels, bytes_up, shaders, links;
static int curprog; static u32 pdraws[1024]; static u64 pelems[1024];
static char sumtext[1 << 18];
static volatile long flushing;
static void flush(void) {
    if (__sync_lock_test_and_set(&flushing, 1)) return;
    buf b = { sumtext, 0, sizeof sumtext }; i64 t; QueryPerformanceCounter(&t);
    bs(&b, "seconds "); bu(&b, (u64)(t - began) / (u64)freq);
    bs(&b, "\nframes "); bu(&b, frames);
    bs(&b, "\ndraws "); bu(&b, draws); bs(&b, " elements "); bu(&b, elems);
    bs(&b, "\nlast frame draws "); bu(&b, ldraws); bs(&b, " elements "); bu(&b, lelems);
    bs(&b, "\nmost in a frame draws "); bu(&b, mdraws); bs(&b, " elements "); bu(&b, melems);
    bs(&b, "\ntextures "); bu(&b, texn); bs(&b, " texels "); bu(&b, texels); bs(&b, " updates "); bu(&b, subn); bs(&b, " texels "); bu(&b, subtexels);
    bs(&b, "\nbuffer bytes "); bu(&b, bytes_up);
    bs(&b, "\nshaders "); bu(&b, shaders); bs(&b, " programs linked "); bu(&b, links);
    bs(&b, "\n-- by program: draws elements\n");
    for (int i = 0; i < 1024; i++) if (pdraws[i]) { bu(&b, (u64)i); bs(&b, " "); bu(&b, pdraws[i]); bs(&b, " "); bu(&b, pelems[i]); bs(&b, "\n"); }
    bs(&b, "-- calls\n");
    for (int i = 0; i < ID_COUNT; i++) if (hits[i]) { bs(&b, names[i]); bs(&b, " "); bu(&b, hits[i]); bs(&b, "\n"); }
    put_file("probe.txt", sumtext, b.n);
    put_file("events.txt", evtext, evb.n);
    __sync_lock_release(&flushing);
}
__attribute__((noinline)) static void tick(void) { i64 t; QueryPerformanceCounter(&t); if ((u64)(t - last) < 2 * (u64)freq) return; last = t; flush(); }

/* names the game gives to uniforms, blocks and attributes: each gets a number and keeps it */
static char interned[1024][64]; static int internn;
static int intern(const char *s) {
    for (int i = 0; i < internn; i++) if (same(interned[i], s)) return i;
    if (internn == 1024) return 0;
    u32 n = slen(s); if (n > 63) n = 63;
    memcpy(interned[internn], s, n); interned[internn][n] = 0;
    return internn++;
}

void *wglGetProcAddress(const char *name);

/* ---- the window, the keys and the clock ---- */
typedef struct { int width, height, red, green, blue, refresh; } vidmode;
static vidmode modes[2] = { { 1280, 720, 8, 8, 8, 75 }, { 2560, 1080, 8, 8, 8, 75 } };
static int mon, cursor; static void *monitors[1] = { &mon };
int glfwInit(void) { HIT(ID_glfwInit); return 1; }
void glfwTerminate(void) { HIT(ID_glfwTerminate); flush(); }
void glfwGetVersion(int *a, int *b, int *c) { HIT(ID_glfwGetVersion); if (a) *a = 3; if (b) *b = 4; if (c) *c = 0; }
const char *glfwGetVersionString(void) { HIT(ID_glfwGetVersionString); return "3.4.0 softpoint"; }
int glfwGetError(const char **d) { HIT(ID_glfwGetError); if (d) *d = NULL; return 0; }
int glfwGetPlatform(void) { HIT(ID_glfwGetPlatform); return 0x00060001; }
int glfwPlatformSupported(int p) { HIT(ID_glfwPlatformSupported); return p == 0x00060001; }
void **glfwGetMonitors(int *count) { HIT(ID_glfwGetMonitors); if (count) *count = 1; return monitors; }
void *glfwGetPrimaryMonitor(void) { HIT(ID_glfwGetPrimaryMonitor); return &mon; }
void glfwGetMonitorPos(void *m, int *x, int *y) { HIT(ID_glfwGetMonitorPos); if (x) *x = 0; if (y) *y = 0; }
void glfwGetMonitorWorkarea(void *m, int *x, int *y, int *w, int *h) { HIT(ID_glfwGetMonitorWorkarea); if (x) *x = 0; if (y) *y = 0; if (w) *w = 2560; if (h) *h = 1080; }
void glfwGetMonitorPhysicalSize(void *m, int *w, int *h) { HIT(ID_glfwGetMonitorPhysicalSize); if (w) *w = 800; if (h) *h = 340; }
void glfwGetMonitorContentScale(void *m, float *x, float *y) { HIT(ID_glfwGetMonitorContentScale); if (x) *x = 1.0f; if (y) *y = 1.0f; }
const char *glfwGetMonitorName(void *m) { HIT(ID_glfwGetMonitorName); return "softspace"; }
const vidmode *glfwGetVideoModes(void *m, int *count) { HIT(ID_glfwGetVideoModes); if (count) *count = 2; return modes; }
const vidmode *glfwGetVideoMode(void *m) { HIT(ID_glfwGetVideoMode); return &modes[1]; }
void *glfwCreateWindow(int w, int h, const char *title, void *monitor, void *share) {
    HIT(ID_glfwCreateWindow); win.w = w; win.h = h;
    LINE(S("window "); U(w); S(" "); U(h)); flush(); return &win;
}
int glfwWindowShouldClose(void *w) { HIT(ID_glfwWindowShouldClose); return win.close; }
void glfwSetWindowShouldClose(void *w, int v) { HIT(ID_glfwSetWindowShouldClose); win.close = v; }
void glfwGetWindowPos(void *w, int *x, int *y) { HIT(ID_glfwGetWindowPos); if (x) *x = 0; if (y) *y = 0; }
void glfwGetWindowSize(void *w, int *x, int *y) { HIT(ID_glfwGetWindowSize); if (x) *x = win.w; if (y) *y = win.h; }
void glfwGetFramebufferSize(void *w, int *x, int *y) { HIT(ID_glfwGetFramebufferSize); if (x) *x = win.w; if (y) *y = win.h; }
void glfwGetWindowFrameSize(void *w, int *l, int *t, int *r, int *b) { HIT(ID_glfwGetWindowFrameSize); if (l) *l = 0; if (t) *t = 0; if (r) *r = 0; if (b) *b = 0; }
void glfwGetWindowContentScale(void *w, float *x, float *y) { HIT(ID_glfwGetWindowContentScale); if (x) *x = 1.0f; if (y) *y = 1.0f; }
float glfwGetWindowOpacity(void *w) { HIT(ID_glfwGetWindowOpacity); return 1.0f; }
int glfwGetWindowAttrib(void *w, int a) { HIT(ID_glfwGetWindowAttrib); return a == 0x00020001 || a == 0x00020004 || a == 0x0002000B; }
void *glfwGetCurrentContext(void) { HIT(ID_glfwGetCurrentContext); return &win; }
void glfwSwapBuffers(void *w) {
    HIT(ID_glfwSwapBuffers); frames++;
    ldraws = fdraws; lelems = felems; if (fdraws > mdraws) mdraws = fdraws; if (felems > melems) melems = felems;
    fdraws = felems = 0; Sleep(swap_ms); tick();
}
void glfwPollEvents(void) { HIT(ID_glfwPollEvents); tick(); }
void glfwWaitEvents(void) { HIT(ID_glfwWaitEvents); Sleep(10); tick(); }
void glfwWaitEventsTimeout(double t) { HIT(ID_glfwWaitEventsTimeout); Sleep(10); tick(); }
int glfwGetInputMode(void *w, int mode) { HIT(ID_glfwGetInputMode); return mode == 0x00033001 ? 0x00034001 : 0; }
int glfwRawMouseMotionSupported(void) { HIT(ID_glfwRawMouseMotionSupported); return 1; }
void glfwGetCursorPos(void *w, double *x, double *y) { HIT(ID_glfwGetCursorPos); if (x) *x = 0; if (y) *y = 0; }
void *glfwCreateStandardCursor(int shape) { HIT(ID_glfwCreateStandardCursor); return &cursor; }
void *glfwCreateCursor(void *image, int x, int y) { HIT(ID_glfwCreateCursor); return &cursor; }
const char *glfwGetClipboardString(void *w) { HIT(ID_glfwGetClipboardString); return ""; }
double glfwGetTime(void) { HIT(ID_glfwGetTime); i64 t; QueryPerformanceCounter(&t); return (double)(t - began) / (double)freq; }
u64 glfwGetTimerValue(void) { HIT(ID_glfwGetTimerValue); i64 t; QueryPerformanceCounter(&t); return (u64)t; }
u64 glfwGetTimerFrequency(void) { HIT(ID_glfwGetTimerFrequency); return (u64)freq; }
int glfwUpdateGamepadMappings(const char *s) { HIT(ID_glfwUpdateGamepadMappings); return 1; }
void *glfwGetProcAddress(const char *name) { HIT(ID_glfwGetProcAddress); return wglGetProcAddress(name); }

/* ---- the device ---- */
static int pnames[256], pnamen;
static void asked(int pname) {
    for (int i = 0; i < pnamen; i++) if (pnames[i] == pname) return;
    if (pnamen < 256) pnames[pnamen++] = pname;
    LINE(S("asked "); H(pname, 4));
}
static int answer(int pname, i64 v[4]) {
    v[0] = v[1] = v[2] = v[3] = 0;
    for (int i = 0; i < overn; i++) if (over[i].pname == pname) { v[0] = over[i].v; return 1; }
    switch (pname) {
    case 0x821B: v[0] = vmajor; return 1;
    case 0x821C: v[0] = vminor; return 1;
    case 0x821D: return 1;                            /* extensions: none */
    case 0x821E: v[0] = 1; return 1;                  /* forward compatible */
    case 0x9126: v[0] = 1; return 1;                  /* core */
    case 0x0D33: case 0x851C: case 0x84E8: v[0] = 16384; return 1;
    case 0x8073: v[0] = 2048; return 1;
    case 0x88FF: v[0] = 2048; return 1;               /* array layers */
    case 0x8872: v[0] = 16; return 1;
    case 0x8B4C: v[0] = 16; return 1;
    case 0x8B4D: v[0] = 48; return 1;
    case 0x8869: v[0] = 16; return 1;
    case 0x8A2F: v[0] = 36; return 1;
    case 0x8A30: v[0] = 65536; return 1;
    case 0x8A34: v[0] = 16; return 1;                 /* uniform buffer offset alignment */
    case 0x8D57: v[0] = 4; return 1;
    case 0x8CDF: case 0x8824: v[0] = 8; return 1;
    case 0x0D3A: v[0] = v[1] = 16384; return 2;
    case 0x0BA2: case 0x0C10: v[2] = win.w; v[3] = win.h; return 4;
    case 0x84E0: v[0] = 0x84C0; return 1;
    case 0x0D05: case 0x0CF5: v[0] = 4; return 1;
    case 0x8B8D: v[0] = curprog; return 1;
    default: asked(pname); return 1;
    }
}
int glGetError(void) { HIT(ID_glGetError); return 0; }
i64 glGetString(int name) {
    HIT(ID_glGetString);
    switch (name) { case 0x1F00: return (i64)"colony"; case 0x1F01: return (i64)"liquidlight"; case 0x1F02: return (i64)version; case 0x8B8C: return (i64)"1.50"; default: return (i64)""; }
}
i64 glGetStringi(int name, int i) { HIT(ID_glGetStringi); return (i64)""; }
void glGetIntegerv(int pname, i64 p) { HIT(ID_glGetIntegerv); i64 v[4]; int n = answer(pname, v); for (int i = 0; i < n; i++) ((int *)p)[i] = (int)v[i]; }
void glGetInteger64v(int pname, i64 p) { HIT(ID_glGetInteger64v); i64 v[4]; int n = answer(pname, v); for (int i = 0; i < n; i++) ((i64 *)p)[i] = v[i]; }
void glGetFloatv(int pname, i64 p) { HIT(ID_glGetFloatv); i64 v[4]; int n = answer(pname, v); for (int i = 0; i < n; i++) ((float *)p)[i] = (float)v[i]; if (pname == 0x846E || pname == 0x846D) { ((float *)p)[0] = 1.0f; ((float *)p)[1] = 1.0f; } if (pname == 0x84FF) ((float *)p)[0] = 1.0f; }
void glGetDoublev(int pname, i64 p) { HIT(ID_glGetDoublev); i64 v[4]; int n = answer(pname, v); for (int i = 0; i < n; i++) ((double *)p)[i] = (double)v[i]; }
void glGetBooleanv(int pname, i64 p) { HIT(ID_glGetBooleanv); i64 v[4]; int n = answer(pname, v); for (int i = 0; i < n; i++) ((u8 *)p)[i] = v[i] != 0; }
void glGetIntegeri_v(int pname, int index, i64 p) { HIT(ID_glGetIntegeri_v); asked(pname); *(int *)p = 0; }
void glGetInteger64i_v(int pname, int index, i64 p) { HIT(ID_glGetInteger64i_v); asked(pname); *(i64 *)p = 0; }

static u32 made[8];
static void gen(int kind, int n, i64 p) { u32 *o = (u32 *)p; for (int i = 0; i < n; i++) o[i] = ++made[kind]; }
void glGenTextures(int n, i64 p) { HIT(ID_glGenTextures); gen(0, n, p); }
void glGenBuffers(int n, i64 p) { HIT(ID_glGenBuffers); gen(1, n, p); }
void glGenQueries(int n, i64 p) { HIT(ID_glGenQueries); gen(2, n, p); }
void glGenRenderbuffers(int n, i64 p) { HIT(ID_glGenRenderbuffers); gen(3, n, p); }
void glGenFramebuffers(int n, i64 p) { HIT(ID_glGenFramebuffers); gen(4, n, p); }
void glGenVertexArrays(int n, i64 p) { HIT(ID_glGenVertexArrays); gen(5, n, p); }
void glGenSamplers(int n, i64 p) { HIT(ID_glGenSamplers); gen(6, n, p); }

static int shtype[4096]; static u64 shhash[4096]; static u32 shlen[4096];
int glCreateProgram(void) { HIT(ID_glCreateProgram); return (int)++made[7]; }
int glCreateShader(int type) { HIT(ID_glCreateShader); static u32 n; u32 id = ++n; if (id < 4096) shtype[id] = type; return (int)id; }
void glShaderSource(int shader, int count, i64 strings, i64 lengths) {
    HIT(ID_glShaderSource);
    const char **s = (const char **)strings; const int *len = (const int *)lengths;
    u64 h = 1469598103934665603ull; u32 total = 0;
    for (int c = 0; c < count; c++) { const char *t = s[c]; u32 n = (len && len[c] >= 0) ? (u32)len[c] : slen(t); for (u32 k = 0; k < n; k++) h = (h ^ (u8)t[k]) * 1099511628211ull; total += n; }
    int type = (u32)shader < 4096 ? shtype[shader] : 0;
    if ((u32)shader < 4096) { shhash[shader] = h; shlen[shader] = total; }
    char leaf[64]; buf b = { leaf, 0, sizeof leaf - 1 };
    bs(&b, "shaders\\"); bx(&b, h, 16); bs(&b, type == 0x8B31 ? ".vsh" : type == 0x8B30 ? ".fsh" : ".glsl"); leaf[b.n] = 0;
    void *f = open_out(leaf);
    if (f != (void *)-1) { for (int c = 0; c < count; c++) { u32 w, n = (len && len[c] >= 0) ? (u32)len[c] : slen(s[c]); WriteFile(f, s[c], n, &w, NULL); } CloseHandle(f); }
    shaders++;
    LINE(S("shader "); U(shader); S(type == 0x8B31 ? " vertex " : type == 0x8B30 ? " fragment " : " other "); U(total); S(" "); H(h, 16));
}
void glAttachShader(int program, int shader) { HIT(ID_glAttachShader); LINE(S("attach "); U(program); S(" "); H((u32)shader < 4096 ? shhash[shader] : 0, 16)); }
void glLinkProgram(int program) { HIT(ID_glLinkProgram); links++; LINE(S("link "); U(program)); tick(); }
void glUseProgram(int program) { HIT(ID_glUseProgram); curprog = program; }
void glBindAttribLocation(int program, int index, i64 name) { HIT(ID_glBindAttribLocation); LINE(S("attribute "); U(program); S(" "); U(index); S(" "); S((const char *)name)); }
int glGetUniformLocation(int program, i64 name) { HIT(ID_glGetUniformLocation); LINE(S("uniform "); U(program); S(" "); S((const char *)name)); return intern((const char *)name); }
int glGetUniformBlockIndex(int program, i64 name) { HIT(ID_glGetUniformBlockIndex); LINE(S("block "); U(program); S(" "); S((const char *)name)); return intern((const char *)name); }
int glGetAttribLocation(int program, i64 name) { HIT(ID_glGetAttribLocation); LINE(S("attribute? "); U(program); S(" "); S((const char *)name)); return intern((const char *)name) & 15; }
int glGetFragDataLocation(int program, i64 name) { HIT(ID_glGetFragDataLocation); return 0; }
void glGetShaderiv(int shader, int pname, i64 p) { HIT(ID_glGetShaderiv); *(int *)p = pname == 0x8B81; }
void glGetProgramiv(int program, int pname, i64 p) { HIT(ID_glGetProgramiv); *(int *)p = pname == 0x8B82 || pname == 0x8B83; if (pname != 0x8B82 && pname != 0x8B83 && pname != 0x8B84) LINE(S("program asked "); H(pname, 4)); }
void glGetShaderInfoLog(int shader, int max, i64 length, i64 log) { HIT(ID_glGetShaderInfoLog); if (length) *(int *)length = 0; if (log && max > 0) *(char *)log = 0; }
void glGetProgramInfoLog(int program, int max, i64 length, i64 log) { HIT(ID_glGetProgramInfoLog); if (length) *(int *)length = 0; if (log && max > 0) *(char *)log = 0; }
void glGetActiveUniform(int program, int index, int max, i64 length, i64 size, i64 type, i64 name) { HIT(ID_glGetActiveUniform); if (length) *(int *)length = 0; if (size) *(int *)size = 0; if (type) *(int *)type = 0; if (name && max > 0) *(char *)name = 0; }
void glGetActiveAttrib(int program, int index, int max, i64 length, i64 size, i64 type, i64 name) { HIT(ID_glGetActiveAttrib); if (length) *(int *)length = 0; if (size) *(int *)size = 0; if (type) *(int *)type = 0; if (name && max > 0) *(char *)name = 0; }
void glGetActiveUniformName(int program, int index, int max, i64 length, i64 name) { HIT(ID_glGetActiveUniformName); if (length) *(int *)length = 0; if (name && max > 0) *(char *)name = 0; }
void glGetActiveUniformBlockName(int program, int index, int max, i64 length, i64 name) { HIT(ID_glGetActiveUniformBlockName); if (length) *(int *)length = 0; if (name && max > 0) *(char *)name = 0; }
void glGetActiveUniformBlockiv(int program, int index, int pname, i64 p) { HIT(ID_glGetActiveUniformBlockiv); *(int *)p = 0; }
void glGetActiveUniformsiv(int program, int count, i64 indices, int pname, i64 p) { HIT(ID_glGetActiveUniformsiv); for (int i = 0; i < count; i++) ((int *)p)[i] = 0; }
void glGetUniformIndices(int program, int count, i64 names_, i64 indices) { HIT(ID_glGetUniformIndices); for (int i = 0; i < count; i++) ((u32 *)indices)[i] = (u32)intern(((const char **)names_)[i]); }
void glGetAttachedShaders(int program, int max, i64 count, i64 out) { HIT(ID_glGetAttachedShaders); if (count) *(int *)count = 0; }
void glGetShaderSource(int shader, int max, i64 length, i64 source) { HIT(ID_glGetShaderSource); if (length) *(int *)length = 0; if (source && max > 0) *(char *)source = 0; }
int glCheckFramebufferStatus(int target) { HIT(ID_glCheckFramebufferStatus); return 0x8CD5; }

static void *arena; static u64 arena_cap;
static void *scratch(u64 n) {
    if (n > arena_cap) { u64 c = (n + (1ull << 22)) & ~((1ull << 20) - 1); arena = VirtualAlloc(NULL, c, 0x3000, 4); arena_cap = arena ? c : 0; }
    return arena;
}
static u32 bound[8]; static u64 bufsize[65536];
static int slot(int target) { switch (target) { case 0x8892: return 0; case 0x8893: return 1; case 0x8A11: return 2; case 0x88EB: return 3; case 0x88EC: return 4; case 0x8F36: return 5; case 0x8F37: return 6; default: return 7; } }
void glBindBuffer(int target, int id) { HIT(ID_glBindBuffer); bound[slot(target)] = (u32)id; }
void glBufferData(int target, i64 size, i64 data, int usage) { HIT(ID_glBufferData); bufsize[bound[slot(target)] & 65535] = (u64)size; bytes_up += (u64)size; }
i64 glMapBuffer(int target, int access) { HIT(ID_glMapBuffer); return (i64)scratch(bufsize[bound[slot(target)] & 65535] + 64); }
i64 glMapBufferRange(int target, i64 offset, i64 length, int access) { HIT(ID_glMapBufferRange); return (i64)scratch((u64)length + 64); }
u8 glUnmapBuffer(int target) { HIT(ID_glUnmapBuffer); return 1; }
void glGetBufferParameteriv(int target, int pname, i64 p) { HIT(ID_glGetBufferParameteriv); *(int *)p = pname == 0x8764 ? (int)bufsize[bound[slot(target)] & 65535] : 0; }
i64 glFenceSync(int condition, int flags) { HIT(ID_glFenceSync); return 1; }
int glClientWaitSync(i64 sync, int flags, i64 timeout) { HIT(ID_glClientWaitSync); return 0x911A; }
void glGetSynciv(i64 sync, int pname, int max, i64 length, i64 values) { HIT(ID_glGetSynciv); if (length) *(int *)length = 1; if (values && max > 0) *(int *)values = 0x9119; }
void glGetQueryObjectiv(int id, int pname, i64 p) { HIT(ID_glGetQueryObjectiv); *(int *)p = 1; }
void glGetQueryObjectuiv(int id, int pname, i64 p) { HIT(ID_glGetQueryObjectuiv); *(u32 *)p = 1; }
void glGetQueryObjecti64v(int id, int pname, i64 p) { HIT(ID_glGetQueryObjecti64v); *(i64 *)p = 1; }
void glGetQueryObjectui64v(int id, int pname, i64 p) { HIT(ID_glGetQueryObjectui64v); *(u64 *)p = 1; }

static void drew(i64 n) { draws++; elems += (u64)n; fdraws++; felems += (u64)n; if ((u32)curprog < 1024) { pdraws[curprog]++; pelems[curprog] += (u64)n; } }
void glDrawArrays(int mode, int first_, int count) { HIT(ID_glDrawArrays); drew(count); }
void glDrawElements(int mode, int count, int type, i64 indices) { HIT(ID_glDrawElements); drew(count); }
void glDrawElementsBaseVertex(int mode, int count, int type, i64 indices, int base) { HIT(ID_glDrawElementsBaseVertex); drew(count); }
void glDrawRangeElements(int mode, int a, int b, int count, int type, i64 indices) { HIT(ID_glDrawRangeElements); drew(count); }
void glDrawArraysInstanced(int mode, int first_, int count, int n) { HIT(ID_glDrawArraysInstanced); drew((i64)count * n); }
void glDrawElementsInstanced(int mode, int count, int type, i64 indices, int n) { HIT(ID_glDrawElementsInstanced); drew((i64)count * n); }
static u32 texlog; static int lastw, lasth;
void glGetTexLevelParameteriv(int target, int level, int pname, i64 p) { HIT(ID_glGetTexLevelParameteriv); *(int *)p = pname == 0x1000 ? lastw : pname == 0x1001 ? lasth : 0; }
void glTexImage2D(int target, int level, int ifmt, int w, int h, int border, int fmt, int type, i64 px) {
    HIT(ID_glTexImage2D); texn++; texels += (u64)w * (u64)h; lastw = w <= 16384 ? w : 0; lasth = h <= 16384 ? h : 0;
    if (level == 0 && texlog < 400) { texlog++; LINE(S("texture "); H(ifmt, 4); S(" "); U(w); S(" "); U(h); S(" "); H(fmt, 4); S(" "); H(type, 4); S(px ? " filled" : " empty")); }
}
void glTexSubImage2D(int target, int level, int x, int y, int w, int h, int fmt, int type, i64 px) { HIT(ID_glTexSubImage2D); subn++; subtexels += (u64)w * (u64)h; }
static u32 fbolog;
void glFramebufferTexture2D(int target, int attach, int textarget, int tex, int level) { HIT(ID_glFramebufferTexture2D); if (fbolog < 200) { fbolog++; LINE(S("target "); H(attach, 4); S(" texture "); U(tex)); } }

#include "stubs.h"

void *wglGetProcAddress(const char *name) {
    if (!ready) init();
    for (int i = 0; i < ID_COUNT; i++) if (procs[i] && same(names[i], name)) return procs[i];
    return NULL;
}
