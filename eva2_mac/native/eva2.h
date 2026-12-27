#pragma once

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// The game as the app (app/*.swift) sees it. Every call comes from the main thread and returns at once, but for
// eva2_window(NULL, NULL), eva2_settle, eva2_end, eva2_picture and what concerns the saves.

typedef struct {
    int scale;    // times the PSP's 480x272; where to begin if it is automatic
    bool between; // pictures between the game's own
    bool muted;
    bool automatic; // the size goes by how many pictures come late (native/picture_size.hpp of the Android app)
    int most;       // then: the largest one that this screen can show
    int limit;      // and one that was too much a short while ago, 0 if none
} Eva2Settings;

// The app's rows in the game's Options (native/options.hpp of the Android app, which has the values)
typedef enum {
    EVA2_LANGUAGE, EVA2_SIZE, EVA2_AUTOMATIC_SIZE, EVA2_RATE, EVA2_FULLSCREEN, EVA2_SOUND, EVA2_SPEED,
    EVA2_CONTROLS, EVA2_EXPORT, EVA2_IMPORT, EVA2_FOLDER, EVA2_UPDATE, EVA2_TITLE, EVA2_ROWS
} Eva2Row;

// What the engine tells the app, from the game's own thread. Texts are UTF-8 and only good during the call.
typedef struct {
    void (*message)(const char *text, bool question, bool no); // `no`: the second answer is chosen first
    void (*saves)(const char *json);                           // the list of places, as savedata.cpp describes it
    void (*unlocked)(const char *lines);
    void (*stopped)(const char *reason);
    void (*save_failed)(bool no_room); // what was saved before is still there
    void (*pointer)(int shape);        // of the mouse over the picture: 0 none, 1 arrow, 2 hand
    void (*ready)(void);               // the title is there
    void (*scale)(int size, int limit, bool settled); // the automatic size has changed; `settled`: it is worth remembering
    void (*chosen)(int row, int value); // in the game's Options: an Eva2Row
} Eva2Host;

void eva2_start(Eva2Host host, const char *data, const char *memory_stick, bool japanese, Eva2Settings settings);
// A CAMetalLayer and the CADisplayLink of the view it belongs to (made with eva2_refresh_target as its target)
void eva2_window(void *layer, void *display_link);
void *eva2_refresh_target(void); // responds to refresh:
void eva2_resized(void);
// The game stands still for good, with everything written that it was writing. Nothing may be called after it.
void eva2_end(void);
// After eva2_run(false), for whoever starts the app a second time: waits until the game stands still and what it has saved is
// on the disk. False if that takes too long.
bool eva2_settle(void);
void eva2_run(bool on); // false while nobody sees it, and behind the settings
void eva2_set(Eva2Settings settings);
void eva2_options(uint32_t rows, const int *values); // a bit for each row that is shown; EVA2_ROWS values
void eva2_answer(int button); // to message: 1 yes, 2 no, 3 back
void eva2_choose(int place);  // to saves: -1 none
bool eva2_in_play(void);      // a scenario is running, so that something could be lost

// What the keys that are down stand for (the bits of native/desk.hpp), and those struck just now
void eva2_keys(uint32_t held, uint32_t struck);
// The mouse in units of the picture. A press comes with what its button stands for, a turn of the wheel with what
// turning it up and down does; 40 of it are one row, down if above 0.
void eva2_mouse_move(double x, double y);
void eva2_mouse_press(int button, uint32_t bits, double x, double y);
void eva2_mouse_release(int button, double x, double y);
void eva2_mouse_wheel(double amount, uint32_t up, uint32_t down, double x, double y);
void eva2_let_go(void); // nothing is held any more
void eva2_gamepad(uint32_t buttons, double x, double y);

// The keys in the game's texts, for circle, cross, square and triangle, and as pictures (RGBA) for its buttons: the sheet
// of the pulse check, and one for each word that has a button in front of it (hd_textures.hpp, PageKey)
typedef struct {
    int sheet, x, y, w, h, word, wide;
    const uint8_t *rgba; // wide * h; wide is 0 for the game's own button
} Eva2Label;
void eva2_names(const char *circle, const char *cross, const char *square, const char *triangle, const uint8_t *signs, int w, int h,
                const Eva2Label *labels, int count);

// The saves, in the folder `root` (save_files.hpp of the Android app). No save is put in place between the first two.
void eva2_hold_saves(const char *root);
void eva2_release_saves(void);
// Puts the saves in the folder `from`, each a folder of files, in place: all of them or none. 0 if that worked, 1 if the disk
// is full, 2 for anything else.
int eva2_take_saves(const char *root, const char *from);

int eva2_speed(char *line, int room);           // one line of measurements
bool eva2_picture(uint8_t *rgba, int w, int h); // what the window shows, for the tests; the lowest row first

#ifdef __cplusplus
}
#endif
