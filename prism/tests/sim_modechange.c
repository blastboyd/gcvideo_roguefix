#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <stdbool.h>
#include "portdefs.h"
#include "settings.h"
VideoInterface_TypeDef TESTIF; uint32_t sim_osd_bg = 0x501bf8, sim_settings;
uint32_t video_settings[VIDMODE_COUNT], video_settings_global, osdbg_settings = 0x501bf8;
video_mode_t current_videomode; int8_t screen_x_shift, screen_y_shift;
uint8_t modeswitch_blank_frames = 0, modechange_stable_frames = 2;
static video_mode_t sim_in, sim_out;
video_mode_t detect_videomode(bool in) { return in ? sim_in : sim_out; }
static int irqs, infoframes;
void pad_set_irq(uint32_t w) { (void)w; irqs++; }
void update_infoframe(video_mode_t m) { (void)m; infoframes++; }
void update_reblanker(void);
static const char *N[] = {"240p","288p","480i","576i","480p","576p","NonStd"};
static int fails;
static void expect(const char *what, int got, int want) {
  if (got != want) { printf("FAIL %s: got %d, want %d\n", what, got, want); fails++; }
}
static int last_dark, last_irqs;
static void run(const char *title, const video_mode_t (*seq)[2], int n) {
  int dark = 0, darkrun = 0, maxrun = 0, writes = 0; uint32_t lastset = sim_settings;
  irqs = infoframes = 0;
  for (int f = 0; f < n; f++) {
    sim_in = seq[f][0]; sim_out = seq[f][1];
    *(uint32_t*)&TESTIF.xres = 640; *(uint32_t*)&TESTIF.yres = 240; *(uint32_t*)&TESTIF.htotal = 858; *(uint32_t*)&TESTIF.vtotal = 1000;
    update_reblanker();
    bool off = sim_osd_bg == (uint32_t)VIDEOIF_OSDBG_DISABLE_OUTPUT;
    if (off) { dark++; darkrun++; if (darkrun > maxrun) maxrun = darkrun; } else darkrun = 0;
    if (sim_settings != lastset) { writes++; lastset = sim_settings; }
  }
  printf("  %-46s output cut %d frames, mode-change events %d\n", title, dark, irqs);
  last_dark = dark; last_irqs = irqs; (void)maxrun; (void)writes;
}
#define REP(a,b,k) for(int _i=0;_i<k;_i++){s[n][0]=a;s[n][1]=b;n++;}
int main(void) {
  video_mode_t s[400][2]; int n;
  modeswitch_blank_frames = 0; modechange_stable_frames = 2;
  n=0; REP(VIDMODE_480i,VIDMODE_480p,20); run("boot 480i", s, n);
  n=0; REP(VIDMODE_480i,VIDMODE_480p,30); REP(VIDMODE_NONSTANDARD,VIDMODE_NONSTANDARD,1); REP(VIDMODE_480i,VIDMODE_480p,30);
  run("1-frame glitch", s, n); expect("glitch: no cut", last_dark, 0); expect("glitch: no event", last_irqs, 0);
  n=0; REP(VIDMODE_240p,VIDMODE_480p,60); run("480i->240p, TV mode same", s, n);
  expect("input-only: no cut", last_dark, 0); expect("input-only: one event", last_irqs, 1);
  n=0; REP(VIDMODE_576p,VIDMODE_576p,60); run("->576p (TV mode changes), blank off", s, n);
  expect("blank off: no cut", last_dark, 0);
  modeswitch_blank_frames = 3;
  n=0; REP(VIDMODE_480p,VIDMODE_480p,60); run("->480p (TV mode changes), blank 3", s, n);
  expect("blank 3: cut 3 frames", last_dark, 3);
  n=0; REP(VIDMODE_480p,VIDMODE_480p,10); REP(VIDMODE_NONSTANDARD,VIDMODE_NONSTANDARD,1); REP(VIDMODE_480p,VIDMODE_480p,10);
  run("glitch with blank 3", s, n); expect("glitch blank 3: no cut", last_dark, 0);
  modechange_stable_frames = 1; modeswitch_blank_frames = 0;
  n=0; REP(VIDMODE_480p,VIDMODE_480p,10); REP(VIDMODE_NONSTANDARD,VIDMODE_NONSTANDARD,1); REP(VIDMODE_480p,VIDMODE_480p,10);
  run("glitch with filter 1 (stock-like)", s, n); expect("filter 1 reacts to glitch", last_irqs, 2);
  printf(fails ? "%d FAILED\n" : "all passed\n", fails);
  return fails != 0;
}
