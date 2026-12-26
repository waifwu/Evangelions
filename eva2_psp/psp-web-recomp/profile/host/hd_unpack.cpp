#include "hd_unpack.hpp"

#include <wasm_simd128.h>

#include <algorithm>
#include <cstring>
#include <vector>

namespace pspweb {
namespace {

// What a Huffman code stands for, with the code's length in the low byte: a literal, in the second byte; the end of a
// block; or a length or distance, whose base is in the top half and number of extra bits in the second byte.  0: nothing.
// An entry can also stand for the codes of two literals in a row; the other one is in the third byte.
using Entry = std::uint32_t;
constexpr Entry kLiteral = 1u << 31u, kTwo = 1u << 30u, kEnd = 1u << 30u;

struct BitReader {
    const std::uint8_t *p, *end;
    std::uint64_t buffer{}; // the next bits, lowest first; more than `count` of them may be there already
    int count{};
    bool bad{};

    // Leaves at least 56 bits, or all there are.
    void fill() {
        if (end - p >= 8) {
            std::uint64_t next;
            std::memcpy(&next, p, 8u);
            buffer |= next << count;
            p += (63 - count) >> 3;
            count |= 56;
            return;
        }
        for (; count <= 56 && p < end; count += 8) buffer |= static_cast<std::uint64_t>(*p++) << count;
    }
    void drop(std::uint32_t n) {
        buffer >>= n;
        count -= static_cast<int>(n);
    }
    std::uint32_t get(std::uint32_t n) {
        if (count < static_cast<int>(n)) fill();
        if (count < static_cast<int>(n)) {
            bad = true;
            return 0u;
        }
        const auto value = static_cast<std::uint32_t>(buffer & ((1u << n) - 1u));
        drop(n);
        return value;
    }
};

// Codes of up to kBits bits are found with one look at `table`; the few longer ones bit by bit.
template <int kBits> struct Huffman {
    Entry table[1u << kBits];
    std::uint16_t count[16];
    Entry sorted[288]; // by code

    // `meaning` gives the entry of a symbol.  False if the lengths ask for more codes than there are.
    template <typename Meaning> bool build(const std::uint8_t *lengths, int symbols, Meaning meaning) {
        std::fill(std::begin(count), std::end(count), std::uint16_t{0});
        for (int i = 0; i < symbols; ++i) ++count[lengths[i]];
        count[0] = 0;
        std::uint32_t code[16]{}, first[16]{};
        int left = 1;
        for (int length = 1; length < 16; ++length) {
            left = (left << 1) - count[length];
            if (left < 0) return false;
            code[length] = (code[length - 1] + count[length - 1]) << 1u;
            first[length] = first[length - 1] + count[length - 1];
        }
        std::fill(std::begin(table), std::end(table), 0u);
        std::uint32_t next[16];
        std::copy(std::begin(code), std::end(code), next);
        for (int i = 0; i < symbols; ++i) {
            const std::uint32_t length = lengths[i];
            if (length == 0u) continue;
            Entry entry = meaning(i);
            if (entry != 0u) entry |= length;
            const std::uint32_t own = next[length]++;
            sorted[first[length] + own - code[length]] = entry;
            if (length > static_cast<std::uint32_t>(kBits)) continue;
            std::uint32_t reversed = 0u; // the stream has a code's first bit lowest
            for (std::uint32_t b = 0; b < length; ++b) reversed |= ((own >> b) & 1u) << (length - 1u - b);
            for (std::uint32_t at = reversed; at < (1u << kBits); at += 1u << length) table[at] = entry;
        }
        return true;
    }
    // Makes one look find two literals wherever both codes fit.
    void pair_literals() {
        for (std::uint32_t i = (1u << kBits) - 1u; i != 0u; --i) { // what an entry looks at is below it, still single
            const Entry one = table[i];
            if ((one & kLiteral) == 0u) continue;
            const Entry two = table[i >> (one & 0xFFu)];
            if ((two & kLiteral) != 0u && (one & 0xFFu) + (two & 0xFFu) <= static_cast<std::uint32_t>(kBits))
                table[i] = (one | kTwo | (two & 0xFF00u) << 8u) + (two & 0xFFu);
        }
    }
    Entry find(std::uint64_t bits) const {
        const Entry entry = table[bits & ((1u << kBits) - 1u)];
        return entry != 0u ? entry : find_long(bits);
    }
    Entry find_long(std::uint64_t bits) const {
        std::uint32_t code = 0u, first = 0u, index = 0u;
        for (int length = 1; length < 16; ++length, bits >>= 1u) {
            code |= static_cast<std::uint32_t>(bits & 1u);
            if (code < first + count[length]) return sorted[index + code - first];
            index += count[length];
            first = (first + count[length]) << 1u;
            code <<= 1u;
        }
        return 0u;
    }
};

Entry literal_or_length(int symbol) {
    static constexpr std::uint16_t base[29] = {3,  4,  5,  6,  7,  8,  9,  10, 11,  13,  15,  17,  19,  23, 27,
                                               31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258};
    static constexpr std::uint8_t extra[29] = {0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0};
    if (symbol < 256) return kLiteral | static_cast<Entry>(symbol) << 8u;
    if (symbol == 256) return kEnd;
    return symbol > 285 ? 0u : static_cast<Entry>(base[symbol - 257]) << 16u | static_cast<Entry>(extra[symbol - 257]) << 8u;
}

Entry distance_of(int symbol) {
    static constexpr std::uint16_t base[30] = {1,   2,   3,   4,   5,   7,    9,    13,   17,   25,   33,   49,   65,    97,    129,
                                               193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577};
    return symbol > 29 ? 0u : static_cast<Entry>(base[symbol]) << 16u | static_cast<Entry>(std::max(symbol / 2 - 1, 0)) << 8u;
}

// Repeats the `distance` bytes before `out` until `length` are written.  Up to 16 more may be, if `end` allows.
void copy_back(std::uint8_t *out, const std::uint8_t *end, std::size_t distance, std::size_t length) {
    const std::uint8_t *from = out - distance;
    std::uint8_t *const stop = out + length;
    if (end - stop < 16) {
        while (out != stop) *out++ = *from++;
    } else if (distance >= 16u) {
        for (; out < stop; out += 16, from += 16) wasm_v128_store(out, wasm_v128_load(from));
    } else {
        // As many whole repeats as 16 bytes hold.
        static constexpr auto repeats = [] {
            struct {
                std::uint8_t index[16][16]{}, step[16]{};
            } r;
            for (int d = 1; d < 16; ++d) {
                for (int i = 0; i < 16; ++i) r.index[d][i] = static_cast<std::uint8_t>(i % d);
                r.step[d] = static_cast<std::uint8_t>(16 - 16 % d);
            }
            return r;
        }();
        const v128_t pattern = wasm_i8x16_swizzle(wasm_v128_load(from), wasm_v128_load(repeats.index[distance]));
        for (; out < stop; out += repeats.step[distance]) wasm_v128_store(out, pattern);
    }
}

} // namespace

bool hd_inflate(const std::uint8_t *in, std::size_t in_size, std::uint8_t *out, std::size_t out_size) {
    const std::uint8_t *const begin = out, *const end = out + out_size;
    BitReader bits{in, in + in_size};
    Huffman<10> symbols;
    Huffman<8> distances;
    for (bool last = false; !last;) {
        last = bits.get(1) != 0u;
        const std::uint32_t type = bits.get(2);
        if (bits.bad || type == 3u) return false;
        if (type == 0u) { // stored, from the next whole byte on
            bits.p -= bits.count >> 3;
            bits.buffer = 0u;
            bits.count = 0;
            if (bits.end - bits.p < 4) return false;
            const std::size_t length = bits.p[0] | static_cast<std::size_t>(bits.p[1]) << 8u;
            bits.p += 4;
            if (static_cast<std::size_t>(bits.end - bits.p) < length || static_cast<std::size_t>(end - out) < length) return false;
            std::memcpy(out, bits.p, length);
            out += length;
            bits.p += length;
            continue;
        }
        std::uint8_t lengths[320]{};
        int literals = 288, dists = 30;
        if (type == 1u) {
            for (int i = 0; i < 288; ++i) lengths[i] = static_cast<std::uint8_t>(i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8);
            std::fill_n(lengths + 288, 30, std::uint8_t{5});
        } else {
            static constexpr std::uint8_t order[19] = {16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15};
            literals = static_cast<int>(bits.get(5)) + 257;
            dists = static_cast<int>(bits.get(5)) + 1;
            const int given = static_cast<int>(bits.get(4)) + 4;
            if (bits.bad || literals > 286 || dists > 30) return false;
            std::uint8_t code_lengths[19]{};
            for (int i = 0; i < given; ++i) code_lengths[order[i]] = static_cast<std::uint8_t>(bits.get(3));
            Huffman<7> codes;
            if (bits.bad || !codes.build(code_lengths, 19, [](int symbol) { return kLiteral | static_cast<Entry>(symbol) << 8u; })) return false;
            for (int index = 0; index < literals + dists;) {
                bits.fill();
                const Entry entry = codes.find(bits.buffer);
                bits.drop(entry & 0xFFu);
                if (entry == 0u || bits.count < 0) return false;
                const std::uint32_t symbol = (entry >> 8u) & 0xFFu;
                if (symbol < 16u) {
                    lengths[index++] = static_cast<std::uint8_t>(symbol);
                    continue;
                }
                if (symbol == 16u && index == 0) return false;
                const std::uint8_t value = symbol == 16u ? lengths[index - 1] : std::uint8_t{0};
                const int repeat = static_cast<int>(symbol == 16u ? 3u + bits.get(2) : symbol == 17u ? 3u + bits.get(3) : 11u + bits.get(7));
                if (bits.bad || index + repeat > literals + dists) return false;
                std::fill_n(lengths + index, repeat, value);
                index += repeat;
            }
        }
        if (!symbols.build(lengths, literals, literal_or_length) || !distances.build(lengths + literals, dists, distance_of)) return false;

        if (out_size >= 16384u) symbols.pair_literals(); // not worth the time for a letter

        for (;;) {
            bits.fill(); // enough for a length and distance, 48 bits at most
            Entry entry = symbols.find(bits.buffer);
            if ((entry & kLiteral) != 0u) {
                do {
                    const bool two = (entry & kTwo) != 0u;
                    if (end - out >= 2) {
                        const auto both = static_cast<std::uint16_t>(entry >> 8u);
                        std::memcpy(out, &both, 2u);
                    } else if (two || out == end) {
                        return false;
                    } else {
                        *out = static_cast<std::uint8_t>(entry >> 8u);
                    }
                    out += two ? 2 : 1;
                    bits.drop(entry & 0xFFu);
                    if (bits.count < 15) { // the longest code
                        if (bits.count < 0) return false;
                        bits.fill();
                    }
                    entry = symbols.find(bits.buffer);
                } while ((entry & kLiteral) != 0u);
                bits.fill(); // `entry` is still the next: these bits go above it
            }
            if (entry == 0u) return false;
            bits.drop(entry & 0xFFu);
            if ((entry & kEnd) != 0u) {
                if (bits.count < 0) return false;
                break;
            }
            auto value = [&](Entry of) { // base and extra bits
                const std::uint32_t extra = (of >> 8u) & 0xFFu;
                const std::size_t v = (of >> 16u) + static_cast<std::uint32_t>(bits.buffer & ((1u << extra) - 1u));
                bits.drop(extra);
                return v;
            };
            const std::size_t length = value(entry);
            entry = distances.find(bits.buffer);
            if (entry == 0u) return false;
            bits.drop(entry & 0xFFu);
            const std::size_t distance = value(entry);
            if (bits.count < 0 || distance > static_cast<std::size_t>(out - begin) || length > static_cast<std::size_t>(end - out)) return false;
            copy_back(out, end, distance, length);
            out += length;
        }
    }
    return out == end;
}

std::uint32_t hd_undo_differences(const std::uint8_t *planes, std::uint32_t width, std::uint32_t height, std::uint8_t *out) {
    const std::size_t area = static_cast<std::size_t>(width) * height, padded = (static_cast<std::size_t>(width) + 15u) / 16u * 16u;
    std::vector<std::uint8_t> sums(padded * 4u); // of each column down to this row, in each colour
    const v128_t zero = wasm_i32x4_splat(0);
    std::uint32_t total = 0u;
    for (std::uint32_t y = 0; y < height; ++y, planes += width, out += static_cast<std::size_t>(width) * 4u) {
        v128_t left = zero; // the last pixel done, four times
        for (std::uint32_t x = 0; x < width; x += 16u) {
            auto column = [&](std::uint32_t colour) {
                std::uint8_t *sum = sums.data() + colour * padded + x;
                const v128_t v = wasm_i8x16_add(wasm_v128_load(sum), wasm_v128_load(planes + colour * area + x));
                wasm_v128_store(sum, v);
                return v;
            };
            const v128_t green = column(1), red = wasm_i8x16_add(column(0), green), blue = wasm_i8x16_add(column(2), green), alpha = column(3);
            const v128_t rg0 = wasm_i8x16_shuffle(red, green, 0, 16, 1, 17, 2, 18, 3, 19, 4, 20, 5, 21, 6, 22, 7, 23);
            const v128_t rg1 = wasm_i8x16_shuffle(red, green, 8, 24, 9, 25, 10, 26, 11, 27, 12, 28, 13, 29, 14, 30, 15, 31);
            const v128_t ba0 = wasm_i8x16_shuffle(blue, alpha, 0, 16, 1, 17, 2, 18, 3, 19, 4, 20, 5, 21, 6, 22, 7, 23);
            const v128_t ba1 = wasm_i8x16_shuffle(blue, alpha, 8, 24, 9, 25, 10, 26, 11, 27, 12, 28, 13, 29, 14, 30, 15, 31);
            const v128_t pixels[4] = {wasm_i16x8_shuffle(rg0, ba0, 0, 8, 1, 9, 2, 10, 3, 11), wasm_i16x8_shuffle(rg0, ba0, 4, 12, 5, 13, 6, 14, 7, 15),
                                      wasm_i16x8_shuffle(rg1, ba1, 0, 8, 1, 9, 2, 10, 3, 11), wasm_i16x8_shuffle(rg1, ba1, 4, 12, 5, 13, 6, 14, 7, 15)};
            std::uint8_t cut[64];
            std::uint8_t *to = width - x >= 16u ? out + x * 4u : cut;
            for (std::uint32_t i = 0; i < 4u; ++i) { // add up along the row
                v128_t v = pixels[i];
                v = wasm_i8x16_add(v, wasm_i32x4_shuffle(zero, v, 0, 4, 5, 6));
                v = wasm_i8x16_add(v, wasm_i32x4_shuffle(zero, v, 0, 1, 4, 5));
                v = wasm_i8x16_add(v, left);
                wasm_v128_store(to + i * 16u, v);
                left = wasm_i32x4_shuffle(v, v, 3, 3, 3, 3);
            }
            if (to == cut) std::memcpy(out + x * 4u, cut, (width - x) * 4u);
        }
        total += hd_sum(out, static_cast<std::size_t>(width) * 4u);
    }
    return total;
}

std::uint32_t hd_sum(const std::uint8_t *data, std::size_t length) {
    v128_t sums = wasm_i32x4_splat(0);
    std::size_t i = 0;
    for (; i + 16u <= length; i += 16u)
        sums = wasm_i32x4_add(sums, wasm_u32x4_extadd_pairwise_u16x8(wasm_u16x8_extadd_pairwise_u8x16(wasm_v128_load(data + i))));
    std::uint32_t total = wasm_u32x4_extract_lane(sums, 0) + wasm_u32x4_extract_lane(sums, 1) + wasm_u32x4_extract_lane(sums, 2) +
                          wasm_u32x4_extract_lane(sums, 3);
    for (; i < length; ++i) total += data[i];
    return total;
}

} // namespace pspweb
