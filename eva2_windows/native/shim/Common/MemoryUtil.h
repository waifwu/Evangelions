#pragma once

// In place of the port's file of this name (profile/third_party/at3_shim), which asks for memory the Unix way.
#include <cstddef>
#include <malloc.h>

inline void *AllocateAlignedMemory(std::size_t size, std::size_t alignment) { return _aligned_malloc(size == 0 ? 1 : size, alignment); }
inline void FreeAlignedMemory(void *ptr) { _aligned_free(ptr); }
