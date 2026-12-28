#pragma once

// Software implementation of the PSP graphics engine (GE).  Display lists are
// executed synchronously when enqueued; primitives are transformed, lit and
// rasterized straight into guest VRAM, so the display path only has to read
// the framebuffer the game points sceDisplay at.

#include "ge_gl.hpp"
#include "psprecomp/guest_memory.hpp"

#include "round_table.hpp"

#include <array>
#include <cstdint>
#include <functional>
#include <memory>
#include <unordered_map>
#include <vector>

namespace pspweb {

class GeGl;

class Ge {
public:
    explicit Ge(psprecomp::GuestMemory &memory);

    // Executes a display list from `start` until END or the stall address.
    // Returns true when the list reached its end.
    bool run_list(std::uint32_t start, std::uint32_t stall);
    // For a thread that has something else to do at a certain time: once `pause` says so a list stops after a draw, with
    // paused() true, and go_on() takes it from there to its end or `stall`.
    void set_pause(std::function<bool()> pause) { pause_ = std::move(pause); }
    [[nodiscard]] bool paused() const noexcept { return paused_; }
    bool go_on(std::uint32_t stall);
    void set_signal_sink(std::function<void(std::int32_t, bool, std::uint32_t)> sink) { signal_sink_ = std::move(sink); }
    void set_list_callback(std::int32_t callback) { list_callback_ = callback; }

    struct Stats {
        std::uint64_t lists{};
        std::uint64_t prims{};
        std::uint64_t triangles{};
        std::uint64_t culled{};
        std::uint64_t sprites{};
        std::uint64_t pixels{};
        std::uint64_t transfers{};
        std::uint64_t nanoseconds{};
    };
    [[nodiscard]] const Stats &stats() const noexcept { return stats_; }
    void reset_stats() { stats_ = {}; }
    // PSPWEB_GE_PROFILE: prints pixel counts per render target since the last call.
    static void report_targets();
    // Per-section GE times (decode, emit, texture, transfer, state, transfer GL
    // sync) accumulated while profiling; returns them and starts over.
    static void take_sections(double out[6]);
    // Called once per vblank; cached RAM textures are revalidated once per frame.
    void next_frame() {
        ++frame_;
        ++texture_epoch_;
        prim_in_frame_ = 0u;
        state_dirty_ = true; // cached textures revalidate once per frame
    }
    void cpu_wrote(std::uint32_t address, std::uint32_t bytes);
    // sceGeSaveContext / sceGeRestoreContext: the state as a list of GE commands
    // (games treat the context buffer as opaque, and it holds up to 512 words).
    [[nodiscard]] std::vector<std::uint32_t> save_context() const;
    void restore_context(const std::vector<std::uint32_t> &commands);
    // Routes primitives to the GL backend instead of the software rasterizer.
    void set_gl(GeGl *gl);
    // Marks guest VRAM bytes as rewritten so cached textures there revalidate.
    void touch_vram(std::uint32_t address, std::uint32_t bytes);

    // ---- Pictures between the game's frames (see ge.cpp, "Pictures between frames") ----
    // Keeps the lists and the matrices of the frame being drawn and of the one before.
    void set_between(bool on);
    [[nodiscard]] bool between() const noexcept { return between_on_; }
    // The game showed a picture: what is drawn from here on belongs to the next one.
    void end_frame();
    // The display shows (or is about to show) the picture at `address`: a screen buffer, 272 lines and no more.
    void screen_buffer(std::uint32_t address, std::uint32_t stride);
    // Draws the frame now complete once more, each 3D draw's matrices `t` of the way from
    // those of its counterpart in the frame before to its own.  `target`: VRAM offset of
    // the buffer the picture is wanted in.  False, with nothing drawn, when there is
    // nothing to gain: no frame before, a cut, or another buffer.  kBetweenStill: nothing
    // drawn either, because nothing in 3D moved and the frame's own picture is the one between.
    enum : int { kBetweenNone = 0, kBetweenDrawn = 1, kBetweenStill = 2 };
    int draw_between(float t, std::uint32_t target);
    // How far between the two frames the picture shown since the game's last one is; 0: none was shown.
    float between_at{};
    struct BetweenStats {
        std::uint64_t pictures{}, cuts{}, still{}, elsewhere{}, changed{}; // pictures drawn, and why not
        std::uint64_t draws{}, moved{}, held{};                              // 3D draws in them: all, moved, too far to move
        std::uint64_t flat{}, flat_moved{};                                  // 2D draws in them: all, moved
    };
    [[nodiscard]] const BetweenStats &between_stats() const noexcept { return between_stats_; }
    // The buffers the frame drawn since the last picture shown went into (offset in VRAM, stride,
    // format).  draw_between draws into them again, so whoever calls it keeps them and puts them back.
    static constexpr std::size_t kBetweenTargets = 8;
    [[nodiscard]] const std::vector<std::array<std::uint32_t, 3>> &between_targets() const noexcept { return between_cur_.targets; }

private:
    // Drawing-space vertex: pixels, depth 0..65535, texels, colour 0..255.
    struct Vertex {
        float x{}, y{}, z{};
        float w{1.0f};
        float u{}, v{};
        float r{}, g{}, b{}, a{};
        float sr{}, sg{}, sb{}; // specular colour, added after the texture
    };
    // Clip-space vertex (drawing space directly in through mode).
    struct ClipVertex {
        float cx{}, cy{}, cz{}, cw{1.0f};
        float u{}, v{};
        float r{}, g{}, b{}, a{};
        float sr{}, sg{}, sb{};
    };
    struct Layout {
        std::uint32_t tc{}, col{}, nrm{}, pos{}, weight{}, idx{};
        std::uint32_t weights{1}, morphs{1};
        std::uint32_t weight_off{}, tc_off{}, col_off{}, nrm_off{}, pos_off{}, size{};
        bool through{};
    };

    void execute(std::uint32_t op);
    [[nodiscard]] std::uint32_t relative_address(std::uint32_t data) const;
    void draw_primitive(std::uint32_t type, std::uint32_t count);
    void block_transfer();
    void load_clut();

    void compute_layout();
    // `placed`: where the vertex is in the world goes there too, if the draw is lit.
    void decode_vertex(std::uint32_t address, ClipVertex &out, float *placed = nullptr) const;
    [[nodiscard]] Vertex to_screen(const ClipVertex &cv) const;
    void light_vertex(const float pos[3], const float normal[3], float color[4], float specular[3]) const;

    [[nodiscard]] static float near_distance(const ClipVertex &v);
    [[nodiscard]] static ClipVertex near_cut(const ClipVertex &p, const ClipVertex &q);
    void draw_triangle(const ClipVertex &a, const ClipVertex &b, const ClipVertex &c);
    void draw_line(ClipVertex a, ClipVertex b);
    void raster_triangle(const Vertex &a, const Vertex &b, const Vertex &c);
    void draw_sprite(const Vertex &a, const Vertex &b);
    void emit_triangle(const Vertex &a, const Vertex &b, const Vertex &c);
    void emit_sprite(const Vertex &a, const Vertex &b);
    void submit_gl_state();
    void shade_pixel(int x, int y, float z, float u, float v, float r, float g, float b, float a);

    void sample_texture(float u, float v, float rgba[4]) const;
    [[nodiscard]] std::uint32_t fetch_texel(int x, int y) const;
    [[nodiscard]] std::uint32_t clut_lookup(std::uint32_t index) const;
    [[nodiscard]] std::uint32_t read_pixel(std::uint32_t address) const;
    void write_pixel(std::uint32_t address, std::uint32_t rgba, std::uint32_t old);

    [[nodiscard]] static float cmd_float(std::uint32_t data);

    // Per-primitive state for the pixel pipeline, derived from the registers.
    struct PixelState {
        std::uint8_t *vram{};
        std::uint32_t fb_offset{}, fb_stride{}, fb_format{}, fb_bpp{};
        std::uint32_t z_offset{}, z_stride{}, z_func{};
        bool z_test{}, z_write{};
        bool clear{};
        std::uint32_t clear_flags{};
        bool texture{}, tex_alpha{}, tex_double{};
        std::uint32_t tex_func{};
        float env[3]{};
        bool alpha_test{};
        std::uint32_t alpha_func{}, alpha_ref{}, alpha_mask{};
        bool blend{};
        std::uint32_t src_factor{}, dst_factor{}, equation{};
        float fix_a[3]{}, fix_b[3]{};
        std::uint32_t write_mask{};
        int sx1{}, sy1{}, sx2{}, sy2{};
    };
    void prepare_pixel_state();

    // Decoded level-0 textures.
    struct TextureKey {
        std::uint32_t address, format, width, height, buf_width, swizzle, clut_mode;
        std::uint64_t clut_hash;
        bool operator==(const TextureKey &) const = default;
    };
    struct TextureKeyHash {
        std::size_t operator()(const TextureKey &k) const noexcept {
            std::uint64_t h = k.address * 0x9E3779B97F4A7C15ull ^ k.format ^ (static_cast<std::uint64_t>(k.width) << 8u) ^
                              (static_cast<std::uint64_t>(k.height) << 20u) ^ (static_cast<std::uint64_t>(k.buf_width) << 32u) ^
                              (static_cast<std::uint64_t>(k.swizzle) << 44u) ^ (static_cast<std::uint64_t>(k.clut_mode) << 45u) ^
                              k.clut_hash;
            return static_cast<std::size_t>(h ^ (h >> 29u));
        }
    };
    struct CachedTexture {
        std::vector<std::uint32_t> texels; // none while `font` is drawn instead
        std::uint64_t source_hash{};
        std::uint32_t frame{};
        std::uint64_t vram_generation{};
        const HdTexture *hd{};
        bool hd_checked{};
        std::shared_ptr<FontSheet> font; // finer copy, when this is the game's sheet of letters; palettes share it
        std::uint32_t letter_colour{};   // ...and the colour this palette gives it
        int font_scale{};                // resolution `font` was decided at; 0 = cannot be such a sheet
    };
    void bind_texture();
    void refresh_texture(CachedTexture &cached, const TextureKey &key, const std::uint8_t *source, std::uint32_t bytes,
                         std::uint64_t hash, bool hd, int font_scale);
    void decode_texture(const TextureKey &key, const std::uint8_t *source, const std::uint32_t palette[256], std::uint32_t *out) const;
    void drop_font(CachedTexture &texture);
    void evict_textures(std::uint64_t need);
    [[nodiscard]] std::uint64_t palette_hash(std::uint32_t format);
    [[nodiscard]] std::uint32_t texture_bytes(std::uint32_t format, std::uint32_t buf_width, std::uint32_t height) const;

    PixelState ps_{};
    GeGl *gl_{};
    // Reused per-primitive buffers (avoids two heap allocations per primitive).
    std::vector<ClipVertex> scratch_vertices_;
    std::vector<std::uint32_t> scratch_indices_;
    // Host view of the current primitive's vertex data (null: use GuestMemory).
    const std::uint8_t *vertex_raw_{};
    std::uint32_t vertex_raw_base_{};
    std::unordered_map<TextureKey, CachedTexture, TextureKeyHash> textures_;
    const CachedTexture *texture_{};
    int texture_width_{1}, texture_height_{1};
    std::uint64_t texture_cache_texels_{};
    // The palette entries a texture can reach, named by their hash; kept until these change.
    std::uint64_t clut_hash_{};
    std::uint32_t clut_hash_format_{}, clut_hash_mode_{};
    bool clut_dirty_{true};
    std::uint32_t frame_{1};
    std::uint32_t texture_epoch_{1};
    std::uint32_t prim_in_frame_{}; // for PSPWEB_DUMP_FRAME / PSPWEB_SKIP_PRIMS
    void log_primitive(std::uint32_t index, std::uint32_t type, std::uint32_t count);
    void dump_texture(const CachedTexture &texture, std::uint32_t address, std::uint32_t format, std::uint32_t width,
                      std::uint32_t height);
    std::uint64_t vram_generation_{1};
    // Per-4 KiB VRAM page write stamps; a VRAM texture is trusted while the
    // newest stamp of its pages is unchanged.
    std::array<std::uint64_t, 512> vram_pages_{};
    std::uint64_t vram_write_counter_{1};
    [[nodiscard]] std::uint64_t vram_stamp(std::uint32_t address, std::uint32_t bytes) const;
    // World * view * projection for unlit, unskinned primitives.
    std::array<float, 16> wvp_{};
    bool use_wvp_{};
    // Render state and the combined matrix are rebuilt only after the
    // registers they depend on change (most consecutive primitives share them).
    bool state_dirty_{true};
    bool matrix_dirty_{true};
    // proj * view, rebuilt only when either changes (the world matrix changes far more often).
    std::array<float, 16> pv_{};
    bool pv_dirty_{true};
    bool submitted_through_{};
    float viewport_[6]{}; // x/y/z scale, x/y/z centre (minus the drawing offset for x/y)
    std::vector<GlVertex> scratch_screen_;
    std::vector<std::uint8_t> scratch_inside_;
    std::vector<std::uint32_t> scratch_batch_index_;
    // Lighting and texture-mapping parameters decoded from the registers once
    // per change instead of once per vertex.
    struct LightSetup {
        float mat_ambient[3]{}, mat_diffuse[3]{}, mat_specular[3]{}, emissive[3]{}, global[3]{};
        float power{};     // the exponent of specular light and of powered diffuse light
        bool separate{};   // specular light is added after the texture, not into the colour
        bool specular{};   // some light has specular light
        float alpha{};
        float global_alpha{1}; // the global ambient's alpha scales the lit alpha
        std::uint32_t update{};
        int count{};
        struct Light {
            std::uint32_t type{};
            bool specular_on{}, powered{};
            float pos[3]{}, att[3]{}, ambient[3]{}, diffuse[3]{}, specular[3]{};
            bool operator==(const Light &) const = default;
        } lights[4];
        bool operator==(const LightSetup &) const = default;
    } light_{};
    struct TexSetup {
        float su{1}, sv{1}, ou{}, ov{}, tw{1}, th{1};
    } tex_{};
    bool light_dirty_{true}, tex_dirty_{true};
    void build_light_setup();
    void build_tex_setup();

    psprecomp::GuestMemory &memory_;
    std::array<std::uint32_t, 256> regs_{};
    std::uint32_t pc_{};
    std::uint32_t offset_{};
    std::uint32_t vertex_address_{};
    std::uint32_t index_address_{};
    bool follow_list(std::uint32_t stall); // go_on without its safety net
    std::vector<std::uint32_t> call_stack_;
    std::function<bool()> pause_;
    bool paused_{};
    Layout layout_{};
    std::uint32_t layout_type_{~0u}; // a GE register holds only 24 bits

    std::array<float, 12> world_{};
    std::array<float, 12> view_{};
    std::array<float, 16> proj_{};
    std::array<float, 12> tgen_{};
    std::array<std::array<float, 12>, 8> bones_{};
    std::uint32_t world_index_{}, view_index_{}, proj_index_{}, tgen_index_{}, bone_index_{};
    std::array<float, 8> morph_weights_{};
    std::array<std::uint8_t, 2048> clut_{};

    // Pictures between frames.
    struct BetweenDraw {
        std::uint32_t vaddr, vtype, prim, count, target;
        std::uint32_t world, view, tgen, proj; // places in the frame's lists of matrices
        std::int32_t bones;                    // -1: the draw has no weights
        bool through;
        // 2D draws: the texture drawn from (0: none), and where the frame keeps the draw's
        // vertices as the screen got them (-1: too many to keep).
        std::uint32_t texture;
        std::int32_t flat;
        std::uint32_t flat_count;
        // ...and what names the picture it draws (kind and texture coordinates), and that picture in its place.
        std::uint64_t flat_picture, flat_placed;
        // 3D draws: where the frame keeps the draw's vertices, placed and lit (-1: not kept).
        std::int32_t solid;
        std::uint32_t solid_count;
    };
    // Everything a display list goes by that is not in guest memory.
    struct BetweenState {
        std::array<std::uint32_t, 256> regs;
        std::uint32_t offset, vertex_address, index_address;
        std::array<float, 12> world, view, tgen;
        std::array<float, 16> proj;
        std::array<std::array<float, 12>, 8> bones;
        std::uint32_t world_index, view_index, proj_index, tgen_index, bone_index;
        std::array<float, 8> morph_weights;
        std::array<std::uint8_t, 2048> clut;
        bool sync_barrier;
    };
    struct BetweenFrame {
        std::vector<BetweenDraw> draws;
        std::vector<std::array<float, 12>> m43; // world, view and texture matrices
        std::vector<std::array<float, 16>> m44; // projections
        std::vector<std::array<std::array<float, 12>, 8>> bones;
        std::vector<std::pair<std::uint32_t, std::uint32_t>> runs; // run_list calls: start, stall
        BetweenState start;                                         // the state before the first of them
        std::uint32_t epoch{};                                      // ...and texture_epoch_ then
        struct Flat { float x, y, u, v, r, g, b, a; };              // a vertex of a 2D draw
        std::vector<Flat> flat;
        bool copied{}; // a block transfer was part of the frame: lists alone do not draw it again
        std::vector<std::array<std::uint32_t, 3>> targets; // the buffers drawn into: offset in VRAM, stride, format
        void clear() { draws.clear(); m43.clear(); m44.clear(); bones.clear(); runs.clear(); flat.clear(); targets.clear(); copied = false; }
    };
    [[nodiscard]] BetweenState between_state() const;
    void between_apply(const BetweenState &state);
    void between_record(std::uint32_t type, std::uint32_t count);
    int between_plan(std::uint32_t target);
    // Puts the matrices for draw `index` of the frame in place; false: leave them.
    bool between_place(std::uint32_t type, std::uint32_t count);
    // The frame's main camera, and that camera on its way from the frame before; false: it stayed where it was.
    std::array<float, 12> between_view_now_{}, between_view_{};
    bool between_view_moved_{};
    // 2D draws: keeps the vertices just decoded (recording), or moves them (drawing again).
    void between_record_flat(const ClipVertex *vertices, std::uint32_t count);
    void between_move_flat(ClipVertex *vertices, std::uint32_t count);
    // World-space vertices, shared by the frame and its interpolated picture. The same storage is
    // filled in order next frame, so an unchanged run can keep its lighting in place.
    struct Solid { float x, y, z, u, v, r, g, b, a, sr, sg, sb; };
    std::vector<Solid> solid_;
    std::size_t solid_used_{};
    [[nodiscard]] Solid *record_solid(std::uint32_t count);
    [[nodiscard]] const Solid *between_known_solid(std::uint32_t count) const;
    // The game's scenery uses 16-byte vertices. Bound the source copy to 1 MiB,
    // with a separate cap on the number of different runs in one frame.
    static constexpr std::size_t kLitStride = 16u;
    struct LitRun {
        std::size_t first{}, end{};
        std::uint32_t type{};
        std::array<float, 12> world{};
        LightSetup light{};
        TexSetup tex{};
    };
    std::vector<LitRun> lit_runs_;
    std::vector<std::uint8_t> lit_source_;
    std::size_t lit_used_{}, lit_match_end_{};
    bool lit_dirty_{true}; // world, lights or texture coordinates changed since the last run
    [[nodiscard]] bool reuse_lighting(std::uint32_t count);
    // How a 2D draw differs from its counterpart: not the same picture, the same in the same
    // place and colours, other colours only, moved as a whole by (dx, dy), or changed in shape
    // (`most`: the furthest a vertex went).
    enum : int { kFlatOther, kFlatSame, kFlatColour, kFlatSlid, kFlatShape };
    [[nodiscard]] int between_flat_change(const BetweenDraw &now, const BetweenDraw &before, float &dx, float &dy, float &most,
                                          bool *recoloured = nullptr) const;
    // How far apart the colours of two such draws are, all vertices together; 0: the same.
    [[nodiscard]] float between_flat_colours(const BetweenDraw &now, const BetweenDraw &before) const;
    std::vector<std::uint8_t> between_flat_moves_; // for each draw of the frame: a 2D draw to draw between
    std::int32_t between_current_{-1}; // the draw being drawn again, as recorded; -1: not known
    bool between_on_{}, between_replay_{}, between_lost_{};
    // The buffers the display has shown last (offset in VRAM, stride); stride 0: none yet.
    std::array<std::array<std::uint32_t, 2>, 4> screens_{};
    std::size_t next_screen_{};
    float between_t_{0.5f};
    std::uint32_t between_index_{};
    BetweenFrame between_cur_, between_prev_;
    std::vector<std::uint32_t> between_flats_; // the 2D draws of the frame, in their order
    std::vector<std::int32_t> between_pair_; // for each draw of the frame: its counterpart before, or -1
    RoundTable<std::int32_t> between_first_; // key of a draw -> first one before that may be unused
    std::vector<std::int32_t> between_next_;                        // ...and the next with the same key
    RoundTable<std::int32_t> between_loose_; // the same for 2D draws, by their picture
    std::vector<std::int32_t> between_loose_next_;
    std::vector<std::int32_t> between_used_;                        // draws of the frame before: 1 + the draw they are the counterpart of, or 0
    std::vector<std::pair<std::uint64_t, std::uint32_t>> between_alike_; // 3D draws that moved: key, draw
    std::vector<std::int32_t> between_left_;                           // the draws before that are left for those of one key
    struct BetweenNear { float apart; std::uint32_t now; std::int32_t before; };
    std::vector<BetweenNear> between_nears_;
    RoundTable<std::uint32_t> between_crowds_;   // texture -> 2D draws from it in the frame
    RoundTable<std::uint32_t> between_pictures_; // picture -> 2D draws of it in the two frames
    RoundTable<std::uint32_t> between_votes_;    // texture and whole-pixel move -> pairs that make it
    struct BetweenTry {                                              // a 2D draw and one before that it may be
        std::uint32_t now;
        std::int32_t before;
        float dx, dy, most;
        std::uint32_t votes;
        bool recoloured;
    };
    std::vector<BetweenTry> between_tries_;
    struct BetweenChange { // what a 2D draw did since its counterpart, and the group it slid in
        std::int32_t change{}, group{-1};
        float dx{}, dy{}, most{};
    };
    std::vector<BetweenChange> between_changes_;
    struct BetweenGroup { // 2D draws from one texture that slid the same way, and where they are
        std::uint32_t texture, draws, beside;
        float dx, dy, x0, y0, x1, y1;
    };
    std::vector<BetweenGroup> between_groups_;
    RoundTable<std::uint32_t> between_group_at_;
    std::vector<std::uint32_t> between_view_uses_; // for each matrix of the frame: 3D draws it is the camera of
    BetweenStats between_stats_{};

    Stats stats_{};
    std::function<void(std::int32_t, bool, std::uint32_t)> signal_sink_;
    std::int32_t list_callback_{-1};
    bool sync_barrier_{};
};

} // namespace pspweb
