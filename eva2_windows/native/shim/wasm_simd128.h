#pragma once

// The few WebAssembly vector calls hd_unpack.cpp makes, as SSE (up to SSSE3). The file itself stays the browser port's.

#include <smmintrin.h>

#include <cstdint>

using v128_t = std::uint8_t __attribute__((vector_size(16)));

static inline __m128i eva2_m(v128_t v) { return reinterpret_cast<__m128i>(v); }
static inline v128_t eva2_v(__m128i v) { return reinterpret_cast<v128_t>(v); }

static inline v128_t wasm_v128_load(const void *from) { return eva2_v(_mm_loadu_si128(static_cast<const __m128i *>(from))); }
static inline void wasm_v128_store(void *to, v128_t v) { _mm_storeu_si128(static_cast<__m128i *>(to), eva2_m(v)); }
static inline v128_t wasm_i32x4_splat(std::int32_t v) { return eva2_v(_mm_set1_epi32(v)); }
static inline v128_t wasm_i8x16_add(v128_t a, v128_t b) { return eva2_v(_mm_add_epi8(eva2_m(a), eva2_m(b))); }
static inline v128_t wasm_i32x4_add(v128_t a, v128_t b) { return eva2_v(_mm_add_epi32(eva2_m(a), eva2_m(b))); }
// An index of 16 and up gives 0. For pshufb that takes the topmost bit, which adding 0x70 with saturation sets for them.
static inline v128_t wasm_i8x16_swizzle(v128_t v, v128_t index) { return eva2_v(_mm_shuffle_epi8(eva2_m(v), _mm_adds_epu8(eva2_m(index), _mm_set1_epi8(0x70)))); }
static inline v128_t wasm_u16x8_extadd_pairwise_u8x16(v128_t v) { return eva2_v(_mm_maddubs_epi16(eva2_m(v), _mm_set1_epi8(1))); }
static inline v128_t wasm_u32x4_extadd_pairwise_u16x8(v128_t v) {
    return eva2_v(_mm_add_epi32(_mm_and_si128(eva2_m(v), _mm_set1_epi32(0xFFFF)), _mm_srli_epi32(eva2_m(v), 16)));
}

using eva2_halves = std::uint16_t __attribute__((vector_size(16)));
using eva2_words = std::uint32_t __attribute__((vector_size(16)));
#define wasm_u32x4_extract_lane(v, lane) (reinterpret_cast<eva2_words>(v)[lane])
#define wasm_i8x16_shuffle(a, b, ...) (reinterpret_cast<v128_t>(__builtin_shufflevector((a), (b), __VA_ARGS__)))
#define wasm_i16x8_shuffle(a, b, ...) (reinterpret_cast<v128_t>(__builtin_shufflevector(reinterpret_cast<eva2_halves>(a), reinterpret_cast<eva2_halves>(b), __VA_ARGS__)))
#define wasm_i32x4_shuffle(a, b, ...) (reinterpret_cast<v128_t>(__builtin_shufflevector(reinterpret_cast<eva2_words>(a), reinterpret_cast<eva2_words>(b), __VA_ARGS__)))
