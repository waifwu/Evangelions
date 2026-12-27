#pragma once

#include <cstddef>
#include <cstdint>
#include <vector>

namespace pspweb {

// A table of numbers by 64-bit key that is filled anew for every picture.  Clearing it only starts a new round, whatever
// was put in, and nothing is allocated any more once it has grown to what a picture needs (an std::unordered_map
// allocates and frees every entry).  Places in it hold until the next entry is added.
template <typename V>
class RoundTable {
public:
    void clear() {
        used_ = 0;
        if (++round_ != 0u) return;
        for (Slot &slot : slots_) slot.round = 0u; // the count came round: what is left from its last time must not count
        round_ = 1u;
    }

    [[nodiscard]] V *find(std::uint64_t key) {
        if (used_ == 0u) return nullptr;
        for (std::size_t at = place(key);; at = (at + 1u) & (slots_.size() - 1u)) {
            Slot &slot = slots_[at];
            if (slot.round != round_) return nullptr;
            if (slot.key == key) return &slot.value;
        }
    }

    // The entry of `key`, made with `first` in it if there is none.
    V &get(std::uint64_t key, V first = V{}, bool *added = nullptr) {
        if ((used_ + 1u) * 2u > slots_.size()) grow();
        for (std::size_t at = place(key);; at = (at + 1u) & (slots_.size() - 1u)) {
            Slot &slot = slots_[at];
            const bool is_new = slot.round != round_;
            if (!is_new && slot.key != key) continue;
            if (added != nullptr) *added = is_new;
            if (is_new) {
                slot = Slot{key, round_, first};
                ++used_;
            }
            return slot.value;
        }
    }

private:
    struct Slot {
        std::uint64_t key{};
        std::uint32_t round{};
        V value{};
    };

    [[nodiscard]] std::size_t place(std::uint64_t key) const {
        // The upper half has every bit of the key in it.
        key ^= key >> 32u;
        return static_cast<std::size_t>((key * 0x9E3779B97F4A7C15ull) >> 32u) & (slots_.size() - 1u);
    }

    void grow() {
        std::vector<Slot> old(slots_.empty() ? 256u : slots_.size() * 2u);
        old.swap(slots_);
        const std::uint32_t round = round_;
        used_ = 0;
        round_ = 1u;
        for (const Slot &slot : old)
            if (slot.round == round) get(slot.key) = slot.value;
    }

    std::vector<Slot> slots_; // a power of two of them, at most half in use
    std::size_t used_{};
    std::uint32_t round_{1u};
};

} // namespace pspweb
