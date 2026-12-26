// The sound without a phone: audio.cpp with a stand-in for AAudio, whose devices go away, refuse to open, or have the rate of
// a headset in a call. The headers are the NDK's. Half a minute:
//
//   clang++ -std=c++20 -O1 -g -I.. -idirafter "$NDK/toolchains/llvm/prebuilt/darwin-x86_64/sysroot/usr/include" '-D__INTRODUCED_IN(x)=' sound.cpp ../audio.cpp -o /tmp/sound && /tmp/sound
#include "audio.hpp"

#include <aaudio/AAudio.h>
#include <android/log.h>

#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

using namespace std::chrono_literals;

// ---- AAudio ----

struct AAudioStreamBuilderStruct {
    aaudio_sharing_mode_t sharing = AAUDIO_SHARING_MODE_SHARED;
    AAudioStream_dataCallback data = nullptr;
    AAudioStream_errorCallback error = nullptr;
    void *error_user = nullptr;
};
struct AAudioStreamStruct {
    AAudioStreamBuilderStruct how;
    int rate = 0, burst = 0;
    std::atomic<bool> going{false};
    std::thread player;
};

namespace {
struct World {
    int rate = 48000, burst = 240;
    int refuse = 0;                // so many openings from now on fail
    int refuse_start = 0;
    bool no_exclusive = false;
    int opened = 0, tried = 0, open = 0, most_open = 0, from_callback = 0;
    AAudioStream *now = nullptr;
    aaudio_sharing_mode_t sharing = 0;
    AAudioStreamBuilderStruct last; // of the newest stream, also when it is closed
    std::vector<float> heard;       // the left side
} w;
std::mutex g_world;
thread_local bool g_in_callback = false;

template <typename T> T look(T World::*what) { std::lock_guard lock(g_world); return w.*what; }
template <typename T, typename V> void change(T World::*what, V value) { std::lock_guard lock(g_world); w.*what = value; }
} // namespace

aaudio_result_t AAudio_createStreamBuilder(AAudioStreamBuilder **builder) { *builder = new AAudioStreamBuilderStruct; return AAUDIO_OK; }
aaudio_result_t AAudioStreamBuilder_delete(AAudioStreamBuilder *builder) { delete builder; return AAUDIO_OK; }
void AAudioStreamBuilder_setFormat(AAudioStreamBuilder *, aaudio_format_t) {}
void AAudioStreamBuilder_setChannelCount(AAudioStreamBuilder *, int32_t) {}
void AAudioStreamBuilder_setPerformanceMode(AAudioStreamBuilder *, aaudio_performance_mode_t) {}
void AAudioStreamBuilder_setSharingMode(AAudioStreamBuilder *builder, aaudio_sharing_mode_t sharing) { builder->sharing = sharing; }
void AAudioStreamBuilder_setUsage(AAudioStreamBuilder *, aaudio_usage_t) {}
void AAudioStreamBuilder_setDataCallback(AAudioStreamBuilder *builder, AAudioStream_dataCallback call, void *) { builder->data = call; }
void AAudioStreamBuilder_setErrorCallback(AAudioStreamBuilder *builder, AAudioStream_errorCallback call, void *user) { builder->error = call; builder->error_user = user; }
const char *AAudio_convertResultToText(aaudio_result_t) { return "refused"; }
aaudio_result_t AAudioStreamBuilder_openStream(AAudioStreamBuilder *builder, AAudioStream **stream) {
    std::this_thread::sleep_for(15ms); // as long as a phone may take
    std::lock_guard lock(g_world);
    ++w.tried;
    w.from_callback += g_in_callback;
    if (w.no_exclusive && builder->sharing == AAUDIO_SHARING_MODE_EXCLUSIVE) return AAUDIO_ERROR_UNAVAILABLE;
    if (w.refuse > 0) return --w.refuse, AAUDIO_ERROR_UNAVAILABLE;
    auto *made = new AAudioStreamStruct;
    made->how = *builder;
    made->rate = w.rate;
    made->burst = w.burst;
    w.now = *stream = made;
    w.last = *builder;
    w.sharing = builder->sharing;
    ++w.opened;
    w.most_open = std::max(w.most_open, ++w.open);
    return AAUDIO_OK;
}
aaudio_result_t AAudioStream_requestStart(AAudioStream *stream) {
    {
        std::lock_guard lock(g_world);
        if (w.refuse_start > 0) return --w.refuse_start, AAUDIO_ERROR_INVALID_STATE;
    }
    stream->going = true;
    stream->player = std::thread([stream] {
        g_in_callback = true;
        std::vector<float> out(static_cast<std::size_t>(stream->burst) * 2u);
        for (auto next = std::chrono::steady_clock::now(); stream->going; std::this_thread::sleep_until(next)) {
            stream->how.data(stream, nullptr, out.data(), stream->burst);
            next += std::chrono::microseconds(1'000'000LL * stream->burst / stream->rate);
            std::lock_guard lock(g_world);
            for (int i = 0; i < stream->burst; ++i) w.heard.push_back(out[static_cast<std::size_t>(i) * 2u]);
        }
    });
    return AAUDIO_OK;
}
aaudio_result_t AAudioStream_requestStop(AAudioStream *stream) { w.from_callback += g_in_callback; stream->going = false; return AAUDIO_OK; }
aaudio_result_t AAudioStream_close(AAudioStream *stream) {
    stream->going = false;
    if (stream->player.joinable()) stream->player.join();
    std::lock_guard lock(g_world);
    if (w.now == stream) w.now = nullptr;
    --w.open;
    delete stream;
    return AAUDIO_OK;
}
int32_t AAudioStream_getSampleRate(AAudioStream *stream) { return stream->rate; }
int32_t AAudioStream_getFramesPerBurst(AAudioStream *stream) { return stream->burst; }
aaudio_result_t AAudioStream_setBufferSizeInFrames(AAudioStream *, int32_t frames) { return frames; }
extern "C" int __android_log_print(int, const char *, const char *, ...) { return 0; }

// ---- The test ----

namespace {
using namespace eva2;
constexpr int kFrame = 735;
int g_wrong = 0;
void check(bool ok, const std::string &what) { g_wrong += !ok; std::printf("%s %s\n", ok ? "ok  " : "FAIL", what.c_str()); std::fflush(stdout); }
bool within(std::chrono::milliseconds most, const std::function<bool()> &is) {
    for (const auto end = std::chrono::steady_clock::now() + most; std::chrono::steady_clock::now() < end; std::this_thread::sleep_for(5ms))
        if (is()) return true;
    return is();
}
bool playing() { return look(&World::open) == 1 && look(&World::now) != nullptr; }

// The device goes away: AAudio says so on a thread of its own, once or more often.
void lose(int times = 1) {
    AAudioStream *stream = look(&World::now);
    const AAudioStreamBuilderStruct how = look(&World::last);
    std::thread([=] { for (int i = 0; i < times; ++i) how.error(stream, how.error_user, AAUDIO_ERROR_DISCONNECTED); }).join();
}

// The game's thread: 60 times a second a piece of a tone, or of a level
class Game {
public:
    explicit Game(std::function<double(std::uint64_t)> sound) : thread_([this, sound] {
        std::vector<std::int16_t> piece(kFrame * 2);
        std::uint64_t made = 0;
        for (auto next = std::chrono::steady_clock::now(); going_; std::this_thread::sleep_until(next)) {
            for (int i = 0; i < kFrame; ++i, ++made) piece[static_cast<std::size_t>(i) * 2u] = piece[static_cast<std::size_t>(i) * 2u + 1u] = static_cast<std::int16_t>(std::lround(sound(made) * 32767));
            audio::push(piece.data(), kFrame);
            most_ = std::max(most_.load(), audio::stats().queued);
            next += std::chrono::microseconds(16667);
        }
    }) {}
    ~Game() { going_ = false; thread_.join(); }
    [[nodiscard]] std::uint32_t most() const { return most_; }

private:
    std::atomic<bool> going_{true};
    std::atomic<std::uint32_t> most_{0};
    std::thread thread_;
};
double tone(std::uint64_t at) { return 0.35 * std::sin(static_cast<double>(at) * 2 * M_PI * 440 / 44100); }

void tones() {
    for (const auto &[rate, burst] : {std::pair{8000, 160}, {44100, 220}, {48000, 192}, {192000, 768}}) {
        change(&World::rate, rate);
        change(&World::burst, burst);
        change(&World::heard, std::vector<float>{});
        const std::uint32_t gaps = audio::stats().underruns;
        std::uint32_t most = 0;
        {
            Game game(tone);
            audio::start();
            std::this_thread::sleep_for(2500ms);
            most = game.most();
            audio::stop();
        }
        // Between one and two seconds after it began it has to be a tone of that height: it passes zero 880 times a second.
        const std::vector<float> heard = look(&World::heard);
        int crossings = 0;
        float peak = 0;
        const auto from = static_cast<std::size_t>(rate), to = std::min(heard.size(), from * 2u);
        for (std::size_t i = from; i + 1 < to; ++i) {
            crossings += (heard[i] < 0) != (heard[i + 1] < 0);
            peak = std::max(peak, std::abs(heard[i]));
        }
        const auto hz = crossings / 2.0 * rate / static_cast<double>(to - from);
        char line[160];
        std::snprintf(line, sizeof line, "%d Hz: a tone of 440 Hz comes out with %.0f Hz, loudest %.3f of 0.350, %u gaps, %u samples waiting at most", rate, hz, peak, audio::stats().underruns - gaps, most);
        check(to == from * 2u && std::abs(hz - 440) < 8 && peak > 0.3 && peak < 0.36 && most <= 16384u, line);
    }
}

// The game stands still every now and then, so the queue runs dry at every place a step can end at.
void dry(int rate, int burst) {
    change(&World::rate, rate);
    change(&World::burst, burst);
    audio::start();
    check(within(1s, playing), std::to_string(rate) + " Hz: opens");
    std::vector<std::int16_t> piece(4096, 1000);
    std::uint32_t most = 0;
    const std::uint32_t before = audio::stats().underruns;
    for (int i = 0; i < 400; ++i) {
        audio::push(piece.data(), 700u + static_cast<std::uint32_t>(i * 37 % 1000));
        std::this_thread::sleep_for(std::chrono::microseconds(i % 20 == 0 ? 160000 : 9000));
        most = std::max(most, audio::stats().queued);
    }
    const std::uint32_t ran_out = audio::stats().underruns - before;
    audio::stop();
    check(ran_out > 5u && most <= 16384u, std::to_string(rate) + " Hz: ran out " + std::to_string(ran_out) + " times, and never more than the queue can hold was waiting: " + std::to_string(most));
}

void coming_and_going() {
    change(&World::rate, 48000);
    change(&World::burst, 240);
    Game game(tone);
    audio::start();
    check(within(1s, playing), "it opens");
    check(look(&World::sharing) == AAUDIO_SHARING_MODE_EXCLUSIVE, "exclusive where that can be had");

    int opened = look(&World::opened);
    lose();
    check(within(1s, [&] { return look(&World::opened) == opened + 1 && playing(); }), "the device goes while it plays: another stream");
    opened = look(&World::opened);
    lose(3);
    lose();
    std::this_thread::sleep_for(600ms);
    lose();
    check(within(1500ms, [&] { return look(&World::opened) >= opened + 2 && playing(); }), "twice in a row, and said more than once: it plays again");
    std::this_thread::sleep_for(600ms);
    check(playing(), "and stays with one stream");

    opened = look(&World::opened);
    audio::stop();
    check(look(&World::open) == 0, "a pause: closed as soon as stop() comes back");
    lose();
    std::this_thread::sleep_for(1500ms);
    check(look(&World::open) == 0 && look(&World::opened) == opened, "the device goes during the pause: nothing opens in the background");
    lose();
    std::this_thread::sleep_for(400ms);
    check(look(&World::open) == 0 && look(&World::opened) == opened, "and again");
    audio::start();
    check(within(1s, playing), "it plays again after the pause");
    {
        const AAudioStreamBuilderStruct old = look(&World::last);
        audio::stop();
        audio::start();
        within(1s, playing);
        std::this_thread::sleep_for(300ms);
        opened = look(&World::opened);
        AAudioStreamStruct gone;
        std::thread([&] { old.error(&gone, old.error_user, AAUDIO_ERROR_DISCONNECTED); }).join();
        std::this_thread::sleep_for(400ms);
        check(look(&World::opened) == opened && playing(), "word of a stream that is closed already does not disturb the one that plays");
    }

    change(&World::no_exclusive, true);
    audio::stop();
    audio::start();
    check(within(200ms, playing) && look(&World::sharing) == AAUDIO_SHARING_MODE_SHARED, "exclusive refused: shared at once");
    change(&World::no_exclusive, false);

    std::this_thread::sleep_for(300ms);
    change(&World::refuse, 6); // three times, exclusive and shared
    lose();
    std::this_thread::sleep_for(500ms);
    check(!playing(), "opening fails");
    check(within(4s, playing), "after three times in vain it plays again");

    change(&World::refuse, 1000);
    audio::stop();
    audio::start();
    std::this_thread::sleep_for(300ms);
    const int tried = look(&World::tried);
    audio::stop();
    change(&World::refuse, 0);
    std::this_thread::sleep_for(1500ms);
    check(look(&World::tried) == tried, "no more tries during a pause");

    change(&World::rate, 0);
    audio::start();
    std::this_thread::sleep_for(500ms);
    check(look(&World::open) == 0, "a rate of 0: not taken");
    change(&World::rate, 44100);
    check(within(2s, playing), "but tried again until there is one");

    audio::stop();
    change(&World::refuse_start, 2);
    audio::start();
    check(within(2s, playing), "a stream that does not start: tried again");

    for (int i = 0; i < 40; ++i) { // all at once
        std::thread away([i] { std::this_thread::sleep_for(std::chrono::milliseconds(i % 23)); lose(2); });
        if (i % 3 != 0) std::this_thread::sleep_for(std::chrono::milliseconds(i % 7 * 5));
        i % 2 == 0 ? audio::stop() : audio::start();
        away.join();
    }
    audio::stop();
    std::this_thread::sleep_for(1300ms);
    check(look(&World::open) == 0, "losing, pausing and going on at the same moment: a pause at the end is silent");
    audio::start();
    check(within(1500ms, playing), "and it plays afterwards");
    audio::stop();
    check(look(&World::most_open) == 1, "never two streams at a time");
    check(look(&World::from_callback) == 0, "none opened or stopped from a callback");
}

void after_a_pause() {
    change(&World::rate, 44100);
    change(&World::burst, 220);
    std::vector<std::int16_t> old(kFrame * 2, 8000), fresh(kFrame * 2, -8000);
    audio::start();
    within(1s, playing);
    for (int i = 0; i < 40; ++i, std::this_thread::sleep_for(16ms)) audio::push(old.data(), kFrame);
    audio::stop();
    audio::push(old.data(), kFrame);
    const std::uint32_t waiting = audio::stats().queued;
    change(&World::heard, std::vector<float>{});
    audio::start();
    within(1s, playing);
    for (int i = 0; i < 40; ++i, std::this_thread::sleep_for(16ms)) audio::push(fresh.data(), kFrame);
    audio::stop();
    float loudest = 0, least = 0;
    for (const float one : look(&World::heard)) loudest = std::max(loudest, one), least = std::min(least, one);
    check(waiting > 0 && loudest < 0.001f && least < -0.2f, "after a pause nothing of the sound from before it (" + std::to_string(waiting / 44) + " ms were waiting)");
}
} // namespace

int main() {
    std::thread([] { std::this_thread::sleep_for(120s); std::puts("FAIL it stands still"); std::_Exit(3); }).detach();
    tones();
    dry(8000, 160);
    dry(48000, 240);
    after_a_pause();
    coming_and_going();
    std::printf("%d wrong\n", g_wrong);
    std::fflush(stdout);
    std::_Exit(g_wrong != 0);
}
