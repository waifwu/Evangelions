// Unpacks every picture of the pack with the phone's code and compares it with the sum the pack holds. check_hd <apk> [es: the Spanish pack]
// Built in this folder, after tools/build_native.sh:
//   clang++ -std=c++20 -O2 -include algorithm -include cstdlib -I../../build/native/host -I.. -I../shim check_hd.cpp ../platform_files.cpp ../../build/native/host/hd_unpack.cpp -lz -o /tmp/check_hd
#include "hd_unpack.hpp"
#include <chrono>
#include <cstdio>
#include <cstring>
#include <vector>
extern "C" int pspweb_hd_read(const char *, double, double, double);
extern "C" void pspweb_hd_copy(std::uint8_t *);
#include "platform_files.hpp"
template <typename T> T le(const std::uint8_t *p) { T v; std::memcpy(&v, p, sizeof v); return v; }
int main(int argc, char **argv) {
    const bool spanish = argc > 2;
    if (!eva2::set_data(argv[1])) { std::puts("no data"); return 1; }
    const int n = pspweb_hd_read(spanish ? "hd/index.spanish.bin" : "hd/index.bin", 0, 0, 1e9);
    std::vector<std::uint8_t> index(n);
    if (n) pspweb_hd_copy(index.data());
    if (n < 8 || std::memcmp(index.data(), "EVD2", 4)) { std::puts("no index"); return 1; }
    const auto count = le<std::uint32_t>(index.data() + 4);
    int good = 0, bad = 0;
    double ms = 0, mb = 0;
    std::vector<std::uint8_t> packed, planes, pixels;
    for (std::uint32_t i = 0; i < count; ++i) {
        const auto *e = index.data() + 8 + i * 64u;
        const auto offset = le<std::uint32_t>(e + 16), size = le<std::uint32_t>(e + 20), check = le<std::uint32_t>(e + 28), flags = le<std::uint32_t>(e + 56);
        const std::uint32_t w = le<std::uint16_t>(e + 24), h = le<std::uint16_t>(e + 26);
        if (!pspweb_hd_read(spanish ? "hd/pictures.spanish.pak" : "hd/pictures.pak", offset, size, size)) { ++bad; continue; }
        packed.resize(size);
        pspweb_hd_copy(packed.data());
        const std::size_t bytes = std::size_t{w} * h * 4u;
        pixels.resize(bytes);
        planes.resize(bytes + pspweb::kHdPadding);
        const bool differences = flags & 1u;
        const auto from = std::chrono::steady_clock::now();
        const bool ok = pspweb::hd_inflate(packed.data(), size, differences ? planes.data() : pixels.data(), bytes);
        const auto sum = differences ? pspweb::hd_undo_differences(planes.data(), w, h, pixels.data()) : pspweb::hd_sum(pixels.data(), bytes);
        ms += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - from).count();
        mb += static_cast<double>(bytes) / 1e6;
        ok && sum == check ? ++good : ++bad;
    }
    std::printf("%u pictures: %d right, %d wrong; %.0f MB of pixels in %.0f ms (%.0f MB/s)\n", count, good, bad, mb, ms, mb / ms * 1e3);
    return bad != 0;
}
