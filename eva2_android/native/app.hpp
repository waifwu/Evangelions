#pragma once

#include <string>

// What the port's own code asks of the phone's (see tools/carry_over.py).
namespace eva2 {

// A message of the game's, or a question with yes and no; `no`: the second is chosen first. False: nobody can answer.
bool ask_message(const std::string &text, bool question, bool no);
// The list of places to save or load, as savedata.cpp describes it.
bool ask_saves(const std::string &json);
// A save could not be written, because the phone is full or for another reason.
void save_failed(bool no_room);

// Where in the window the picture is, from the lower left as GL counts. On the graphics thread.
struct PicturePlace {
    int x = 0, y = 0;
};
extern PicturePlace g_picture_place;

} // namespace eva2
