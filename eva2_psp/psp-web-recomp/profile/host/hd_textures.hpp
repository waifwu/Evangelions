#pragma once

// Finer replacement pictures.  A pack (hd/index.bin + hd/pictures.pak beside
// the page) lists pictures by a hash of the texture data the game hands to the
// GE.  When the game binds such a texture, the GL renderer draws from the
// replacement instead; texture coordinates stay in the game's own texels, so
// nothing in the game changes.  Without a pack every lookup simply misses.
// The pictures with Spanish words have a pack of their own (hd/*.spanish.*), read only for the game in Spanish.

#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <deque>
#include <mutex>
#include <unordered_map>
#include <vector>

namespace pspweb {

struct HdTexture {
    std::uint32_t id{};
    bool spanish{};                   // in the Spanish pack
    std::uint32_t offset{}, size{};   // in pictures.pak (raw DEFLATE of RGBA8 rows or of their differences)
    std::uint16_t width{}, height{};  // of the replacement
    // A texel (u, v) of the game's texture lies at (u * kx + ox, v * ky + oy) in the replacement.
    float kx{1.0f}, ky{1.0f}, ox{}, oy{};
    std::uint32_t check{};            // sum of the RGBA bytes
    // Hashes of the palette's colours and of its transparency as on the disc; 0: any palette will do.
    std::uint32_t palette{}, palette_alpha{};
    bool differences{};               // packed as differences between neighbours (tools/hd_pack.py, pack)
    bool by_page{};                   // the page may draw this one itself (PagePicture)
    std::uint32_t sheet{};            // 0, or the number the page knows this one by, to lay keys over it (PageKey)
    std::int32_t next{-1};            // another picture with the same data and another palette
};

// What the page has drawn in place of the pictures marked for it in the pack, of the same shape but any size: the
// player's keys on the buttons of the pulse check (tools/pulse_buttons.py). Empty while the pack's own is wanted.
struct PagePicture {
    std::uint32_t width{}, height{};
    std::vector<std::uint8_t> pixels; // RGBA8
};

// A key the page has drawn in place of a button of the PSP that stands in front of a word, as in "(circle) ITEMS" on
// the Status page (tools/label_keys.py). Everything is in pixels of the finer picture. The piece of `sheet` at x, y is
// `width` by `height`; its word begins `word` pixels in and is moved to where the key ends. The key is as high as the piece.
struct PageKey {
    std::uint32_t sheet{}, x{}, y{}, width{}, height{}, word{}, wide{};
    std::vector<std::uint8_t> pixels; // RGBA8, wide * height
};

class HdTextures {
public:
    void spanish(bool on) { spanish_ = on; } // before start()
    // Start once at boot. The index and font are immutable after publication.
    void start();
    bool ready() const { return ready_.load(std::memory_order_acquire); }
    // The replacement for the texture data at `source` drawn with these colours, if the pack has one.
    const HdTexture *find(std::uint32_t format, std::uint32_t buf_width, const std::uint8_t *source, std::uint32_t bytes,
                          const std::uint32_t *palette, std::uint32_t colours);
    // Queue a miss or, with `take`, hand over the decoded pixels. Never wait for I/O on the GE.
    std::vector<std::uint8_t> request(const HdTexture &texture, bool take);
    void drop_unclaimed(); // the pictures that wait decoded; the GE asks again for those it still needs
    void set_page_picture(PagePicture picture); // on the page's thread
    // Copies the page's picture if it is another than the one numbered `seen`. Never waits.
    bool take_page_picture(std::uint32_t &seen, PagePicture &picture);
    // The one for the same place before it goes. Without pixels the game's own button is back there. On the page's thread.
    void set_page_key(PageKey key);
    // Copies the keys if they are others than those numbered `seen`, which is 0 before the first. Never waits.
    bool take_page_keys(std::uint32_t &seen, std::vector<PageKey> &keys);

    // How often a finer picture was found with the disc's palette, with another transparency, with other colours.
    // Counted on the GE thread, read by the page (pspweb_hd_count).
    std::atomic<std::uint32_t> palettes_same_{}, palettes_faded_{}, palettes_other_{};

private:
    void load_index(bool spanish);
    void run();
    bool spanish_{};
    std::atomic<bool> ready_{false};
    std::vector<HdTexture> textures_;
    std::unordered_map<std::uint64_t, std::uint32_t> by_hash_;                 // data hash -> textures_ index
    std::unordered_map<std::uint32_t, std::vector<std::uint32_t>> lengths_;   // format << 16 | buf_width -> data lengths
    std::mutex mutex_;
    std::condition_variable wake_;
    std::deque<std::uint32_t> jobs_, completed_;
    // Empty while queued or decoding. Move completed buffers into the renderer.
    std::unordered_map<std::uint32_t, std::vector<std::uint8_t>> pending_;
    std::size_t completed_bytes_{};
    struct Retry { double at{}, pause{2000.0}; };
    std::unordered_map<std::uint32_t, Retry> retry_; // pictures that could not be loaded
    std::mutex page_mutex_;
    PagePicture page_picture_;
    std::atomic<std::uint32_t> page_number_{};
    std::vector<PageKey> page_keys_;
    std::atomic<std::uint32_t> page_keys_number_{};
};

HdTextures &hd_textures();

// Shared with the pack of finer letters (hd_font.cpp).
std::vector<std::uint8_t> hd_read_file(const char *url, std::uint32_t limit); // loader thread only
std::uint64_t hd_hash(const std::uint8_t *data, std::size_t length);

} // namespace pspweb
