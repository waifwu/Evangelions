#pragma once

// For savedata.cpp of the port, which asks for a file's time by its path as the file system has it: in wide letters here.
#include <sys/stat.h>
#include <time.h>
#include <wchar.h>

static inline int stat(const wchar_t *path, struct stat *to) {
    struct _stat64 found;
    const int answer = _wstat64(path, &found);
    if (answer == 0) to->st_mtime = static_cast<decltype(to->st_mtime)>(found.st_mtime);
    return answer;
}
