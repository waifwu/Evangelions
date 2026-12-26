// The Options screen with the rows of the page or app the game runs in: tools/options_rows.py, which puts this in place of
// the game's own routines at 0x4a690 (the loop) and 0x4c5cc (choosing a value).  Names of the game's routines: there too.
// No call may have more than four arguments, or numbers with a fraction: the game hands those over in other registers.

typedef unsigned u32;
#define APART __attribute__((noinline))   // so that the routines fit into two rooms
typedef struct Node { char a[0x80]; float x, y; u32 z, w; char b[0x74]; u32 flags; } Node;
typedef struct { Node *node; void *plate, *text, *more; } Place;
typedef struct { Node *node; u32 a[3]; Place place[7]; char b[0xa4 - 0x80]; u32 *rows; u32 room; int count; } List;
typedef struct { u32 a[3]; List *names, *values; int help; List *ask; u32 b[2]; int value[4]; } Screen;
typedef struct { const char *name, *help; const char *const *values; int count; } Row;

// What the page or app and this screen tell each other (eva2_android/native/options.hpp, eva2_psp/web/options.js), below the program
typedef struct {
    u32 ready, shown;      // OPTIONS_READY; a bit for each row it has
    int value[16];         // by the row's number: which of its values holds
    int drawn[16], before[16];
    u32 told;              // how many times this screen has said something
    struct { int row, value; } said[8];
    Screen *open;          // while the screen waits for the player: this screen, and which of its lists has the cursor.
    int names;             // The controls of the page or app look here (options() in web/controls.js, eva2_android/native/controls.cpp)
} Box;
#define box ((volatile Box *)0x08801000)
#define OPTIONS_READY 0x32415645

extern int half(void);                          // whether the game runs at 30 frames a second
extern u32 pressed(void), held(void);
extern void sound(int), frame(void), frames(int);
extern List *new_names(int rows, int room), *new_values(int rows, int room);
extern void drop(List *), add(List *, const char *), put(List *, int row), mark(List *, int row, int flags);
extern int at(List *);
extern void up(List *), down(List *), blink(List *), unfold(List *), folded(List *, int);
extern void see(void *, int), layer(void *, int);
extern int leaving(Screen *);
extern void help_off(int), help_on(int), help_clear(int), help_say(int, const char *);
extern int in_title(void);
extern const Row rows[];                        // ours
extern const char *const OWN[], *const OWN_HELP[4], EXIT_TITLE[], EXIT_GAME[];
extern const int WHEEL_X[7], WHEEL_Y[7];
extern const u32 CORNER[2], CHOICE_CORNER[2], ONE;
extern const float STEP_30, STEP_60, MIDDLE;

#define OWN_ROWS 4
#define CIRCLE 0x2000
#define CROSS 0x4000

APART static int extras(void) {
    int n = 0;
    if (box->ready == OPTIONS_READY)
        for (u32 left = box->shown; left; left &= left - 1) n++;
    return n;
}

// The number of the row that is `row`th on the screen, behind the game's own
APART static int extra(int row) {
    u32 left = box->shown;
    for (row -= OWN_ROWS; row > 0; row--) left &= left - 1;
    int number = 0;
    while (!(left >> number & 1)) number++;
    return number;
}

// The game's own rows: name, values, and a byte for each value with its place on the wheel
static const char *const *own(int row) { return OWN + (row ? 1 + 4 * row : 0); }
APART static int choices(int row) { return row >= OWN_ROWS ? rows[extra(row)].count : row ? 2 : 3; }
APART static int now(Screen *s, int row) { return row >= OWN_ROWS ? box->value[extra(row)] : s->value[row]; }
APART static const char *words(int row, int value) { return row >= OWN_ROWS ? rows[extra(row)].values[value] : own(row)[1 + value]; }
APART static int wheel(int row, int value) { return row >= OWN_ROWS ? value : ((const signed char *)(own(row) + 1 + choices(row)))[value]; }

APART static void say(int number, int value) {
    u32 k = box->told & 7;
    box->said[k].row = number;
    box->said[k].value = value;
    box->value[number] = value;
    box->told++;
}

List *build_names(void) {
    int n = extras();
    List *list = new_names(OWN_ROWS + 1 + n, 0x300);
    for (int row = 0; row < OWN_ROWS; row++) add(list, own(row)[0]);
    for (int row = OWN_ROWS; row < OWN_ROWS + n; row++) add(list, rows[extra(row)].name);
    add(list, OWN[17]);
    return list;
}

List *build_values(Screen *s) {
    int n = OWN_ROWS + extras();
    List *list = new_values(n, 0x300);
    for (int row = 0; row < n; row++) {
        add(list, words(row, now(s, row)));
        mark(list, row, 2);
        if (row >= OWN_ROWS) box->drawn[extra(row)] = box->value[extra(row)];
    }
    return list;
}

APART static void place(Node *node, float x, float y) {
    node->x = x;
    node->y = y;
    node->flags |= 0x440000;
    node->z = 0;
    node->w = ONE;
}

APART static void corner(List *list, const u32 *from) {
    Node *node = list->node;
    ((u32 *)&node->x)[0] = from[0];
    ((u32 *)&node->x)[1] = from[1];
    node->flags |= 0x440000;
    node->z = 0;
    node->w = ONE;
    layer(list->place[3].plate, 1);
}

// The plates above and below slide behind the one in the middle.
APART static void fold(List *list) {
    for (int k = 0; k < 3; k++) {
        for (int t = half() ? 1 : 0; t < 2; t++) {
            for (int side = 0; side < 2; side++) {
                int from = side ? 6 - k : k, to = side ? from - 1 : from + 1;
                float part = t ? 0 : MIDDLE;
                place(list->place[from].node, WHEEL_X[to] + (WHEEL_X[from] - WHEEL_X[to]) * part, WHEEL_Y[to] + (WHEEL_Y[from] - WHEEL_Y[to]) * part);
            }
            frame();
        }
        for (int side = 0; side < 2; side++) {
            Place *p = &list->place[side ? 6 - k : k];
            see(p->plate, 0);
            see(p->text, 0);
        }
    }
    folded(list, 4);
}

APART static void again(Screen *s, int row) {
    drop(s->values);
    s->values = build_values(s);
    put(s->values, row);
    corner(s->values, CORNER);
    unfold(s->values);
}

APART static int choose(Screen *s, int row) {
    int n = choices(row), here = wheel(row, now(s, row));
    blink(s->names);
    fold(s->values);
    frames(half() ? 2 : 4);
    drop(s->values);
    List *list = s->values = new_values(n, 0x200);
    for (int k = 0; k < n; k++) {
        int value = 0;
        while (wheel(row, value) != k) value++;
        add(list, words(row, value));
    }
    mark(list, here, 2);
    put(list, here);
    corner(list, CHOICE_CORNER);
    unfold(list);
    put(list, here);
    return here;
}

int options(Screen *s) {
    const int n = OWN_ROWS + extras();
    int names = 1, row = 0, pick = 0, wait = half() ? 6 : 12, slide = half() ? 2 : 4;
    for (int k = 0; k < 16; k++) box->before[k] = box->value[k];
    for (;;) {
        u32 b = pressed();
        int leave = 0;
        if (b & CROSS) {
            sound(0x4f);
            if (names) leave = 1;
            else {
                fold(s->values);
                frame();
                unfold(s->names);
                names = 1;
                again(s, row);
            }
        } else if (b & CIRCLE) {
            sound(0x3d);
            if (!names) {
                int value = 0;
                while (wheel(row, value) != pick) value++;
                if (row < OWN_ROWS) s->value[row] = value;
                else if (value != box->value[extra(row)]) say(extra(row), value);
                blink(s->values);
                unfold(s->names);
                names = 1;
                again(s, row);
            } else if (row >= n) leave = 1;
            else if (choices(row) == 1) say(extra(row), 0);
            else {
                names = 0;
                pick = choose(s, row);
            }
        }
        if (leave) {
            help_off(s->help);
            int answer = leaving(s);
            if (answer == 0 || answer == 1) {
                if (answer) // as it was before
                    for (int k = 0; k < 16; k++)
                        if (box->shown >> k & 1 && box->value[k] != box->before[k]) say(k, box->before[k]);
                return !answer;
            }
            help_on(s->help);
        }

        u32 h = held();
        if (wait > 0) wait--;
        if (!h) wait = half() ? 6 : 12;
        if (wait > 0 && wait < (half() ? 5 : 11)) h = 0;
        if (h & 0x50) {
            List *list = names ? s->names : s->values;
            if (h & 0x10) {
                if ((names ? row : pick) > 0) slide = 0;
                up(list);
            } else {
                if ((names ? row : pick) < list->count - 1) slide = 0;
                down(list);
            }
            if (!names) {
                pick = at(list);
                continue;
            }
            row = at(list);
            put(s->values, row);
            help_clear(s->help);
            help_say(s->help, row < OWN_ROWS ? OWN_HELP[row] : row < n ? rows[extra(row)].help : in_title() == 1 ? EXIT_TITLE : EXIT_GAME);
            continue;
        }
        Node *node = (names ? s->names : s->values)->place[3].node;
        node->x = (float)(slide * -10) * (half() ? STEP_30 : STEP_60);
        node->flags |= 0x440000;
        node->y = 0;
        node->z = node->w = 0;
        if (slide < (half() ? 2 : 4) && wait >= (half() ? 6 : 12)) slide++;
        box->names = names;
        box->open = s;
        frame();
        box->open = 0;
        // Something else may have changed a value meanwhile, a key of the page for instance.
        if (names)
            for (int k = OWN_ROWS; k < n; k++)
                if (box->value[extra(k)] != box->drawn[extra(k)]) {
                    again(s, row);
                    break;
                }
    }
}
