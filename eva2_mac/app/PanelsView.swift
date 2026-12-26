import SwiftUI

/// Drawn like the browser version's panels (web/look.css), which are drawn like the OPTIONS screen of the game.
/// `u` is the size of one of their pixels: the panels grow and shrink with the window.
struct PanelsView: View {
    @ObservedObject var panels = Panels.shared
    @ObservedObject var bindings = Bindings.shared

    var body: some View {
        GeometryReader { room in
            let u = min(max(min(room.size.width / 960, room.size.height / 544), 0.5), 2)
            ZStack {
                if !panels.unlocked.isEmpty {
                    words(panels.unlocked, u, edge: Color(red: 0.42, green: 0.61, blue: 1), ground: Color(red: 0, green: 0.035, blue: 0.196, opacity: 0.88))
                        .frame(maxHeight: .infinity, alignment: .top).padding(.top, room.size.height * 0.05)
                }
                if !panels.speed.isEmpty {
                    Text(panels.speed).font(.system(size: 11).monospacedDigit()).foregroundColor(.white).padding(.horizontal, 6).padding(.vertical, 2)
                        .background(Color.black.opacity(0.6)).frame(maxHeight: .infinity, alignment: .bottom)
                }
                if panels.isOpen {
                    Color.black.opacity(0.55).contentShape(Rectangle())
                    if let notice = panels.notices.first { NoticeView(notice: notice, panels: panels, u: u) }
                    else if let list = panels.list { SavesView(list: list, panels: panels, enter: bindings.spokenLabel(bindings.key(of: "confirm", "Enter")), delete: GameView.deleteKey(bindings), u: u, room: room.size) }
                }
                if !panels.hint.isEmpty {
                    let parts = panels.hint.components(separatedBy: "|") // the key stands between two of them
                    Group {
                        if parts.count == 3 { Text(parts[0]) + Text(parts[1]).bold().foregroundColor(Look.value) + Text(parts[2]) } else { Text(panels.hint) }
                    }
                    .font(.system(size: 15 * u, weight: .medium)).foregroundColor(.white).shadow(color: .black, radius: 0, x: 1, y: 1)
                    .padding(.horizontal, 20 * u).padding(.vertical, 9 * u)
                    .background(Look.ground).overlay(RoundedRectangle(cornerRadius: 3 * u).strokeBorder(Look.edge, lineWidth: 1.5 * u))
                    .frame(maxHeight: .infinity, alignment: .top).padding(.top, room.size.height * 0.08)
                    .transition(.opacity)
                }
            }
            .frame(width: room.size.width, height: room.size.height)
            .animation(.easeInOut(duration: 0.4), value: panels.hint.isEmpty)
        }
        .ignoresSafeArea()
    }

    private func words(_ text: String, _ u: CGFloat, edge: Color, ground: Color) -> some View {
        Text(text).font(.system(size: 14 * u, weight: .semibold)).multilineTextAlignment(.center).foregroundColor(.white)
            .padding(.horizontal, 14 * u).padding(.vertical, 7 * u).background(ground).border(edge, width: 1)
    }
}

enum Look {
    static let yellow = Color(red: 1, green: 1, blue: 0), orange = Color(red: 1, green: 0.635, blue: 0), value = Color(red: 0.12, green: 0.816, blue: 0.12)
    static let glow = Color(red: 0.333, green: 1, blue: 1), text = Color(white: 0.863), quiet = Color(red: 0.725, green: 0.706, blue: 0.741)
    static let ground = Color(red: 0.043, green: 0.035, blue: 0.047)
    static let edge = LinearGradient(colors: [yellow, orange], startPoint: .leading, endPoint: .trailing)
}

/// The dark red ground, the stepped line and the title over it
private struct Panel<Content: View>: View {
    let title: String, width: CGFloat, u: CGFloat
    @ViewBuilder let content: Content

    var body: some View {
        VStack(spacing: 0) {
            if !title.isEmpty {
                ZStack(alignment: .trailing) {
                    Text(title.uppercased()).font(Language.now == 1 ? .custom("HiraMinProN-W6", size: 32 * u) : .custom("Times New Roman", size: 36 * u).bold()).foregroundColor(.white).shadow(color: .black, radius: 1, x: 2 * u, y: 2 * u)
                        .fixedSize().scaleEffect(x: 0.8, anchor: .trailing).padding(.trailing, 14 * u).padding(.top, 8 * u)
                        .accessibilityAddTraits(.isHeader)
                }
                .frame(maxWidth: .infinity, minHeight: 48 * u, maxHeight: 48 * u, alignment: .trailing)
                .background(Steps(letters: CGFloat(title.count) * (Language.now == 1 ? 26 : 19) * u + 30 * u, u: u))
            }
            content
        }
        .frame(width: width)
        .background(ZStack {
            LinearGradient(stops: [.init(color: .black, location: 0.14), .init(color: Color(red: 0.235, green: 0, blue: 0.051), location: 0.48), .init(color: Color(red: 0.263, green: 0, blue: 0.165), location: 1)],
                           startPoint: .init(x: 0, y: 0.2), endPoint: .init(x: 1, y: 0.8))
            RadialGradient(colors: [Color(red: 0.2, green: 0.024, blue: 0.27).opacity(0.8), .clear], center: .init(x: 0.42, y: 0.36), startRadius: 0, endRadius: width * 0.5)
            RadialGradient(colors: [Color(red: 0.34, green: 0.28, blue: 0.39).opacity(0.44), .clear], center: .init(x: 0.82, y: 0.38), startRadius: 0, endRadius: width * 0.5)
        })
        .compositingGroup().shadow(color: .black, radius: 25 * u, y: 10 * u)
    }

    /// The orange line, low on the left and high behind the title
    private struct Steps: View {
        let letters: CGFloat, u: CGFloat
        var body: some View {
            GeometryReader { room in
                let turn = max(room.size.width - letters, 28 * u)
                ZStack {
                    Path { p in
                        p.addLines([.zero, .init(x: turn, y: 0), .init(x: turn, y: 7 * u), .init(x: turn - 28 * u, y: 35 * u), .init(x: 0, y: 35 * u)])
                    }.fill(.black)
                    Path { p in
                        p.addLines([.init(x: 0, y: 35 * u), .init(x: turn - 28 * u, y: 35 * u), .init(x: turn, y: 7 * u), .init(x: room.size.width, y: 7 * u)])
                    }.stroke(Look.orange, lineWidth: 2 * u)
                }
            }
        }
    }
}

/// A plate that can be pressed. The one that a key would press is lit.
private struct Plate: View {
    let words: String, lit: Bool, u: CGFloat
    let press: () -> Void

    var body: some View {
        Button(action: press) {
            Text(words).font(.system(size: 13 * u, weight: .medium)).foregroundColor(lit ? .white : Look.text).shadow(color: .black, radius: 0, x: 1, y: 1)
                .padding(.leading, 21 * u).padding(.trailing, 15 * u).frame(minWidth: 104 * u).frame(height: 28 * u)
                .background(ZStack(alignment: .leading) {
                    Cut(cut: 10 * u).fill(Look.ground)
                    HStack(spacing: 2 * u) {
                        ForEach([4, 2, 1], id: \.self) { Rectangle().fill(lit ? .white : Look.yellow).frame(width: $0 * u) }
                    }.clipShape(Cut(cut: 10 * u))
                    Cut(cut: 10 * u).stroke(lit ? AnyShapeStyle(.white) : AnyShapeStyle(Look.edge), lineWidth: 1.5 * u)
                })
                .shadow(color: lit ? Look.glow : .clear, radius: 5 * u)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain).focusable(false)
    }
    private struct Cut: Shape {
        let cut: CGFloat
        func path(in r: CGRect) -> Path {
            Path { p in
                p.addLines([.init(x: r.minX, y: r.minY), .init(x: r.maxX, y: r.minY), .init(x: r.maxX, y: r.maxY - cut), .init(x: r.maxX - cut, y: r.maxY), .init(x: r.minX, y: r.maxY)])
                p.closeSubpath()
            }
        }
    }
}

private struct NoticeView: View {
    let notice: Panels.Notice, panels: Panels, u: CGFloat

    var body: some View {
        Panel(title: notice.title, width: 480 * u, u: u) {
            Text(notice.text).font(.system(size: 15 * u, weight: .medium)).lineSpacing(4 * u).multilineTextAlignment(.center).foregroundColor(Look.text)
                .shadow(color: .black, radius: 0, x: 1, y: 1).fixedSize(horizontal: false, vertical: true)
                .padding(.horizontal, 28 * u).padding(.top, (notice.title.isEmpty ? 24 : 12) * u).padding(.bottom, 14 * u)
            HStack(spacing: 8 * u) {
                ForEach(Array(notice.buttons.enumerated()), id: \.offset) { n, words in
                    Plate(words: words, lit: n == panels.chosen, u: u) { panels.answer(n) }
                }
            }.padding(.bottom, 20 * u)
        }
    }
}

private struct SavesView: View {
    let list: Panels.List, panels: Panels, enter: String, delete: String, u: CGFloat, room: CGSize

    var body: some View {
        Panel(title: list.title, width: 640 * u, u: u) {
            ScrollViewReader { scroll in
                ScrollView {
                    VStack(spacing: 6 * u) {
                        ForEach(Array(list.slots.enumerated()), id: \.element.number) { n, slot in
                            row(slot, n == list.index).id(n).onTapGesture { if list.index == n { panels.confirmSave() } else { panels.select(n) } }
                                .accessibilityAddTraits(n == list.index ? [.isButton, .isSelected] : .isButton)
                        }
                    }.padding(.horizontal, 16 * u).padding(.vertical, 8 * u)
                }
                .frame(maxHeight: min(CGFloat(list.slots.count) * 92 * u + 10 * u, room.height - 150 * u))
                .onAppear { scroll.scrollTo(list.index) }
                .onChange(of: list.index) { _, now in scroll.scrollTo(now) }
            }
            HStack(spacing: 8 * u) {
                Text(t("Click a slot or use the arrow keys. %1$@ confirms, Esc cancels, %2$@ deletes.", enter, delete)).font(.system(size: 11 * u)).foregroundColor(Look.quiet)
                Spacer(minLength: 0)
                if list.canDelete { Plate(words: t("Delete"), lit: false, u: u) { panels.askDelete() } }
                Plate(words: t("Cancel"), lit: false, u: u) { panels.cancelSave() }
                Plate(words: list.verb, lit: true, u: u) { panels.confirmSave() }
            }.padding(.horizontal, 16 * u).padding(.top, 8 * u).padding(.bottom, 14 * u)
        }
    }

    private func row(_ slot: Panels.Slot, _ lit: Bool) -> some View {
        HStack(spacing: 12 * u) {
            ZStack {
                Color.black
                if slot.exists, let icon = slot.icon { Image(nsImage: icon).resizable().aspectRatio(contentMode: .fit) }
            }.frame(width: 130 * u, height: 72 * u)
            VStack(alignment: .leading, spacing: 2 * u) {
                Text(slot.head).font(.system(size: 14 * u, weight: .bold)).foregroundColor(Look.text)
                Text(slot.words).font(.system(size: 12 * u)).foregroundColor(Look.quiet).lineLimit(3)
                if !slot.when.isEmpty { Text(slot.when).font(.system(size: 11 * u)).foregroundColor(Look.quiet) }
            }
            Spacer(minLength: 0)
        }
        .padding(7 * u).background(Color.black.opacity(lit ? 0.63 : 0.5))
        .overlay(RoundedRectangle(cornerRadius: 2 * u).strokeBorder(lit ? .white : Color(red: 0.42, green: 0.353, blue: 0.114), lineWidth: 1.5 * u)
            .shadow(color: lit ? Look.glow : .clear, radius: 4 * u))
        .contentShape(Rectangle())
    }
}

/// Lies over the game and lets everything through while nothing is open.
final class PanelsHost: NSHostingView<PanelsView> {
    override func hitTest(_ point: NSPoint) -> NSView? { Panels.shared.isOpen ? super.hitTest(point) : nil }
    override var acceptsFirstResponder: Bool { false }
}
