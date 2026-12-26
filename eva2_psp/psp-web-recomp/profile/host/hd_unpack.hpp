#pragma once

// Unpacks what the packs of finer pictures and letters hold (hd_textures.cpp, hd_font.cpp).

#include <cstddef>
#include <cstdint>

namespace pspweb {

// Raw DEFLATE (RFC 1951).  False unless it comes to exactly `out_size` bytes.
bool hd_inflate(const std::uint8_t *in, std::size_t in_size, std::uint8_t *out, std::size_t out_size);

// Makes RGBA8 rows of a picture packed as differences (tools/hd_pack.py, pack): all of one colour after another, every
// value less its left and upper neighbours, red and blue less green.  kHdPadding bytes after `planes` must be readable.
// Returns what hd_sum() gives for the rows.
constexpr std::size_t kHdPadding = 16u;
std::uint32_t hd_undo_differences(const std::uint8_t *planes, std::uint32_t width, std::uint32_t height, std::uint8_t *out);

std::uint32_t hd_sum(const std::uint8_t *data, std::size_t length);

} // namespace pspweb
