#include "hd_textures.hpp"

#include "hd_font.hpp"
#include "hd_unpack.hpp"

#include <emscripten.h>
#include <emscripten/threading.h>
#include <pthread.h>

#include <algorithm>
#include <cstring>
#include <functional>
#include <iostream>

namespace pspweb {
namespace {

// Only the loader pthread makes these requests. The browser can return a
// binary buffer directly on a worker, including for a synchronous request.
// Keep it just until the vector is sized, then copy into the current Wasm heap.
EM_JS(int, pspweb_hd_read, (const char *url, double start, double length, double limit), {
    try {
        const xhr = new XMLHttpRequest();
        xhr.open('GET', UTF8ToString(url), false);
        xhr.responseType = 'arraybuffer';
        xhr.timeout = 10000;
        if (length) xhr.setRequestHeader('Range', 'bytes=' + start + '-' + (start + length - 1));
        xhr.send();
        if (xhr.status !== 200 && xhr.status !== 206) return 0;
        const data = new Uint8Array(xhr.response);
        const bytes = length && xhr.status === 200 ? data.subarray(start, start + length) : data;
        if (bytes.length > limit || !bytes.length || (length && bytes.length !== length)) return 0;
        Module.hdBytes = bytes;
        return bytes.length;
    } catch (e) {
        return 0;
    }
});

EM_JS(void, pspweb_hd_copy, (std::uint8_t *dst), {
    HEAPU8.set(Module.hdBytes, dst);
    Module.hdBytes = null;
});

// What the packs are listed by (tools/build_hd_faces.py, tools/build_hd_font.py).
std::uint64_t hash_data(const std::uint8_t *data, std::size_t length) {
    std::uint64_t h = 0x9E3779B97F4A7C15ull ^ length;
    std::size_t i = 0;
    for (; i + 8u <= length; i += 8u) {
        std::uint64_t word;
        std::memcpy(&word, data + i, 8u);
        h = (h ^ word) * 0xFF51AFD7ED558CCDull;
        h ^= h >> 32u;
    }
    for (; i < length; ++i) h = (h ^ data[i]) * 0x100000001B3ull;
    return h;
}

template <typename T> T read_le(const std::uint8_t *p) {
    T value;
    std::memcpy(&value, p, sizeof(T));
    return value;
}

constexpr const char *kIndexUrl = "hd/index.bin", *kSpanishIndexUrl = "hd/index.spanish.bin";
constexpr const char *kPackUrl = "hd/pictures.pak", *kSpanishPackUrl = "hd/pictures.spanish.pak";
constexpr std::uint32_t kOldEntryBytes = 48u, kEntryBytes = 64u;

} // namespace

std::vector<std::uint8_t> hd_read_file(const char *url, std::uint32_t limit) {
    const int length = pspweb_hd_read(url, 0, 0, limit);
    std::vector<std::uint8_t> file(length);
    if (length) pspweb_hd_copy(file.data());
    return file;
}

std::uint64_t hd_hash(const std::uint8_t *data, std::size_t length) { return hash_data(data, length); }

HdTextures &hd_textures() {
    static HdTextures instance;
    return instance;
}

void HdTextures::load_index(bool spanish) {
    const auto raw = hd_read_file(spanish ? kSpanishIndexUrl : kIndexUrl, 8u + 100000u * kEntryBytes);
    const bool old = raw.size() >= 8u && std::memcmp(raw.data(), "EVHD", 4u) == 0;
    if (raw.size() < 8u || (!old && std::memcmp(raw.data(), "EVD2", 4u) != 0)) {
        std::cout << "[hd] no pack of finer pictures\n";
        return;
    }
    const std::uint32_t count = read_le<std::uint32_t>(raw.data() + 4);
    const std::uint32_t entry_bytes = old ? kOldEntryBytes : kEntryBytes;
    if (count == 0u || count > 100000u || raw.size() != 8u + count * entry_bytes) {
        std::cout << "[hd] the pack's list could not be read\n";
        return;
    }
    const auto first = static_cast<std::uint32_t>(textures_.size());
    textures_.resize(first + count);
    for (std::uint32_t i = first; i < first + count; ++i) {
        const std::uint8_t *e = raw.data() + 8u + static_cast<std::size_t>(i - first) * entry_bytes;
        HdTexture &t = textures_[i];
        t.id = i;
        t.spanish = spanish;
        const auto hash = read_le<std::uint64_t>(e);
        const auto length = read_le<std::uint32_t>(e + 8);
        const std::uint32_t format = read_le<std::uint16_t>(e + 12), buf_width = read_le<std::uint16_t>(e + 14);
        t.offset = read_le<std::uint32_t>(e + 16);
        t.size = read_le<std::uint32_t>(e + 20);
        t.width = read_le<std::uint16_t>(e + 24);
        t.height = read_le<std::uint16_t>(e + 26);
        t.check = read_le<std::uint32_t>(e + 28);
        t.kx = read_le<float>(e + 32);
        t.ky = read_le<float>(e + 36);
        t.ox = read_le<float>(e + 40);
        t.oy = read_le<float>(e + 44);
        if (!old) {
            t.palette = read_le<std::uint32_t>(e + 48);
            t.palette_alpha = read_le<std::uint32_t>(e + 52);
            const auto flags = read_le<std::uint32_t>(e + 56);
            t.differences = (flags & 1u) != 0u;
            t.by_page = (flags & 2u) != 0u;
            t.sheet = (flags >> 8u) & 0xFFu;
        }
        if (const auto [it, fresh] = by_hash_.emplace(hash, i); !fresh) {
            t.next = static_cast<std::int32_t>(it->second);
            it->second = i;
        }
        auto &lengths = lengths_[(format << 16u) | buf_width];
        if (std::find(lengths.begin(), lengths.end(), length) == lengths.end()) lengths.push_back(length);
    }
    // A picture can begin with the same data as a smaller one: look for the longest first.
    for (auto &[kind, lengths] : lengths_) std::sort(lengths.begin(), lengths.end(), std::greater<>());
    std::cout << "[hd] " << count << (spanish ? " finer pictures in Spanish listed\n" : " finer pictures listed\n");
}

const HdTexture *HdTextures::find(std::uint32_t format, std::uint32_t buf_width, const std::uint8_t *source, std::uint32_t bytes,
                                 const std::uint32_t *palette, std::uint32_t colours) {
    if (textures_.empty()) return nullptr;
    const auto lengths = lengths_.find((format << 16u) | buf_width);
    if (lengths == lengths_.end()) return nullptr;
    for (const std::uint32_t length : lengths->second) {
        if (length > bytes) continue;
        const auto found = by_hash_.find(hash_data(source, length));
        if (found == by_hash_.end()) continue;
        // The game can draw the same data in other colours; only the colours the picture was made from will do.
        std::uint32_t rgb = 0x811C9DC5u, alpha = 0x811C9DC5u;
        for (std::uint32_t i = 0; i < colours; ++i) {
            rgb = (rgb ^ (palette[i] & 0xFFFFFFu)) * 0x01000193u;
            alpha = (alpha ^ (palette[i] >> 24u)) * 0x01000193u;
        }
        for (std::int32_t i = static_cast<std::int32_t>(found->second); i >= 0; i = textures_[i].next) {
            const HdTexture &t = textures_[i];
            if (t.palette == 0u || t.palette == std::max(rgb, 1u)) {
                if (t.palette != 0u) {
                    const bool same = t.palette_alpha == std::max(alpha, 1u);
                    ++(same ? palettes_same_ : palettes_faded_);
                    if (!same && palettes_faded_ <= 8u) std::cout << "[hd] picture " << t.id << " drawn with another transparency\n";
                }
                return &t;
            }
        }
        if (++palettes_other_ <= 8u) std::cout << "[hd] picture " << found->second << " drawn in other colours, using original\n";
        return nullptr;
    }
    return nullptr;
}

void HdTextures::start() {
    // The web build reserves three pthreads: one for GL, one for this loader and
    // one for warm_units.cpp.  The first two live for the lifetime of the page.
    pthread_t worker;
    if (pthread_create(&worker, nullptr, [](void *self) -> void * {
            static_cast<HdTextures *>(self)->run();
            return nullptr;
        }, this) == 0) {
        pthread_detach(worker);
    } else {
        std::cerr << "[hd] loader unavailable, using original textures\n";
    }
}

// `packed` and `planes` are only there to be used again for the next picture.
static std::vector<std::uint8_t> decode_picture(const HdTexture &t, std::vector<std::uint8_t> &packed, std::vector<std::uint8_t> &planes) {
    const std::size_t size = static_cast<std::size_t>(t.width) * t.height * 4u;
    if (!size || size > (32u << 20u) || !t.size || t.size > (32u << 20u)) return {};
    if (!pspweb_hd_read(t.spanish ? kSpanishPackUrl : kPackUrl, t.offset, t.size, t.size)) return {};
    packed.resize(t.size);
    pspweb_hd_copy(packed.data());
    std::vector<std::uint8_t> pixels(size);
    if (t.differences) planes.resize(size + kHdPadding);
    if (!hd_inflate(packed.data(), t.size, t.differences ? planes.data() : pixels.data(), size)) return {};
    const std::uint32_t sum = t.differences ? hd_undo_differences(planes.data(), t.width, t.height, pixels.data()) : hd_sum(pixels.data(), size);
    if (sum != t.check) return {};
    return pixels;
}

void HdTextures::run() {
    // The lists are asked for once per page. One failed request must not cost the finer pictures until the next start.
    for (const std::uint32_t pause : {500u, 2000u, 5000u, 0u}) {
        if (textures_.empty()) load_index(false);
        if (spanish_ && !textures_.empty() && !textures_.back().spanish) load_index(true);
        if (hd_font().empty()) hd_font().load();
        if ((!textures_.empty() && textures_.back().spanish == spanish_ && !hd_font().empty()) || pause == 0u) break;
        emscripten_thread_sleep(pause);
    }
    ready_.store(true, std::memory_order_release);
    if (textures_.empty()) return;
    std::vector<std::uint8_t> packed, planes;
    for (;;) {
        std::unique_lock lock(mutex_);
        wake_.wait(lock, [this] { return !jobs_.empty(); });
        const auto id = jobs_.front();
        jobs_.pop_front();
        lock.unlock();

        auto pixels = decode_picture(textures_[id], packed, planes);
        if (pixels.empty()) {
            std::cerr << "[hd] could not load picture " << id << ", using original\n";
            lock.lock();
            pending_.erase(id);
            Retry &retry = retry_[id]; // after 2, 6 and 18 seconds, then every 30
            retry.at = emscripten_get_now() + retry.pause;
            retry.pause = std::min(retry.pause * 3.0, 30000.0);
            continue;
        }

        lock.lock();
        retry_.erase(id);
        // A scene may have gone away while its images were being read.
        // Bound unclaimed RGBA buffers separately from the GPU cache.
        while (completed_bytes_ + pixels.size() > (48u << 20u)) {
            const auto oldest = completed_.front();
            completed_.pop_front();
            completed_bytes_ -= pending_.at(oldest).size();
            pending_.erase(oldest);
        }
        completed_bytes_ += pixels.size();
        completed_.push_back(id);
        pending_.at(id) = std::move(pixels);
    }
}

std::vector<std::uint8_t> HdTextures::request(const HdTexture &texture, bool take) {
    std::unique_lock lock(mutex_, std::try_to_lock);
    if (!lock) return {};
    const auto id = texture.id;
    if (auto it = pending_.find(id); it != pending_.end()) {
        if (it->second.empty() || !take) return {};
        auto pixels = std::move(it->second);
        pending_.erase(it);
        completed_bytes_ -= pixels.size();
        completed_.erase(std::find(completed_.begin(), completed_.end(), id));
        return pixels;
    }
    if (jobs_.size() >= 32u) return {};
    if (auto it = retry_.find(id); it != retry_.end() && emscripten_get_now() < it->second.at) return {};
    pending_.try_emplace(id);
    jobs_.push_back(id);
    lock.unlock();
    wake_.notify_one();
    return {};
}

void HdTextures::drop_unclaimed() {
    std::lock_guard lock(mutex_);
    for (const std::uint32_t id : completed_) pending_.erase(id);
    completed_.clear();
    completed_bytes_ = 0u;
}

void HdTextures::set_page_picture(PagePicture picture) {
    std::lock_guard lock(page_mutex_);
    page_picture_ = std::move(picture);
    page_number_.fetch_add(1u, std::memory_order_release);
}

bool HdTextures::take_page_picture(std::uint32_t &seen, PagePicture &picture) {
    if (page_number_.load(std::memory_order_acquire) == seen) return false;
    std::unique_lock lock(page_mutex_, std::try_to_lock);
    if (!lock) return false;
    seen = page_number_.load(std::memory_order_relaxed);
    picture = page_picture_;
    return true;
}

void HdTextures::set_page_key(PageKey key) {
    std::lock_guard lock(page_mutex_);
    std::erase_if(page_keys_, [&](const PageKey &k) { return k.sheet == key.sheet && k.x == key.x && k.y == key.y; });
    if (!key.pixels.empty()) page_keys_.push_back(std::move(key));
    page_keys_number_.fetch_add(1u, std::memory_order_release);
}

bool HdTextures::take_page_keys(std::uint32_t &seen, std::vector<PageKey> &keys) {
    if (page_keys_number_.load(std::memory_order_acquire) == seen) return false;
    std::unique_lock lock(page_mutex_, std::try_to_lock);
    if (!lock) return false;
    seen = page_keys_number_.load(std::memory_order_relaxed);
    keys = page_keys_;
    return true;
}

} // namespace pspweb
