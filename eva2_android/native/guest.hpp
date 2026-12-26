#pragma once

#include <cstdint>
#include <cstring>

// The game's own memory, for the parts that look into it. Addresses are the PSP's; the program (EBOOT.BIN) lies at
// kProgram, and offsets in it are those of the Ghidra dump.
namespace eva2 {

constexpr std::uint32_t kProgram = 0x08804000u;

class Guest {
public:
    void attach(std::uint8_t *ram) { ram_ = ram; }
    [[nodiscard]] bool attached() const { return ram_ != nullptr; }

    [[nodiscard]] std::uint32_t word(std::uint32_t address) const { return read<std::uint32_t>(address); }
    [[nodiscard]] std::int32_t integer(std::uint32_t address) const { return read<std::int32_t>(address); }
    [[nodiscard]] std::int16_t half(std::uint32_t address) const { return read<std::int16_t>(address); }
    [[nodiscard]] std::uint8_t byte(std::uint32_t address) const { return read<std::uint8_t>(address); }
    [[nodiscard]] float real(std::uint32_t address) const { return read<float>(address); }
    // The pointer kept there, 0 if it leads nowhere
    [[nodiscard]] std::uint32_t follow(std::uint32_t address) const {
        const std::uint32_t value = word(address);
        return is_pointer(value) ? value : 0u;
    }
    template <typename T>
    void set(std::uint32_t address, T value) const { std::memcpy(place(address, sizeof value), &value, sizeof value); }

    [[nodiscard]] static bool is_pointer(std::uint32_t value) { return value >= 0x08800000u && value < 0x0A000000u; }

private:
    static constexpr std::uint32_t kSize = 0x02000000u;
    [[nodiscard]] std::uint8_t *place(std::uint32_t address, std::uint32_t size) const {
        const std::uint32_t at = address & (kSize - 1u);
        return ram_ + (at > kSize - size ? kSize - size : at);
    }
    template <typename T>
    [[nodiscard]] T read(std::uint32_t address) const {
        T value;
        std::memcpy(&value, place(address, sizeof value), sizeof value);
        return value;
    }
    std::uint8_t *ram_ = nullptr;
};

} // namespace eva2
