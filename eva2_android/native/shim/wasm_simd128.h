#pragma once

// The few WebAssembly vector calls hd_unpack.cpp makes, as ARM NEON. The file itself stays the browser port's.
// This folder has to come before the compiler's own headers, which have a wasm_simd128.h too.

#include <arm_neon.h>

using v128_t = uint8x16_t;

static inline v128_t wasm_v128_load(const void *from) { return vld1q_u8(static_cast<const std::uint8_t *>(from)); }
static inline void wasm_v128_store(void *to, v128_t v) { vst1q_u8(static_cast<std::uint8_t *>(to), v); }
static inline v128_t wasm_i32x4_splat(std::int32_t v) { return vreinterpretq_u8_s32(vdupq_n_s32(v)); }
static inline v128_t wasm_i8x16_add(v128_t a, v128_t b) { return vaddq_u8(a, b); }
static inline v128_t wasm_i32x4_add(v128_t a, v128_t b) {
    return vreinterpretq_u8_u32(vaddq_u32(vreinterpretq_u32_u8(a), vreinterpretq_u32_u8(b)));
}
// An index of 16 and up gives 0 in both.
static inline v128_t wasm_i8x16_swizzle(v128_t v, v128_t index) { return vqtbl1q_u8(v, index); }
static inline v128_t wasm_u16x8_extadd_pairwise_u8x16(v128_t v) { return vreinterpretq_u8_u16(vpaddlq_u8(v)); }
static inline v128_t wasm_u32x4_extadd_pairwise_u16x8(v128_t v) {
    return vreinterpretq_u8_u32(vpaddlq_u16(vreinterpretq_u16_u8(v)));
}

#define wasm_u32x4_extract_lane(v, lane) vgetq_lane_u32(vreinterpretq_u32_u8(v), lane)
#define wasm_i8x16_shuffle(a, b, ...) \
    (reinterpret_cast<v128_t>(__builtin_shufflevector((a), (b), __VA_ARGS__)))
#define wasm_i16x8_shuffle(a, b, ...) \
    (vreinterpretq_u8_u16(__builtin_shufflevector(vreinterpretq_u16_u8(a), vreinterpretq_u16_u8(b), __VA_ARGS__)))
#define wasm_i32x4_shuffle(a, b, ...) \
    (vreinterpretq_u8_u32(__builtin_shufflevector(vreinterpretq_u32_u8(a), vreinterpretq_u32_u8(b), __VA_ARGS__)))
