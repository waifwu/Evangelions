import GameController

/// All gamepads together: the PSP's buttons by their place (the lower one is ✕, the right one ○), and the sticks.
final class Gamepads {
    static let shared = Gamepads()
    private var held: UInt32 = 0
    var pressed: (UInt32) -> Void = { _ in } // while a panel is open: each button once, the stick as directions
#if TESTS
    var made: (buttons: UInt32, x: Double, y: Double) = (0, 0, 0) { didSet { read() } } // one that tests/Script.swift holds
#endif

    func start() {
        for name in [Notification.Name.GCControllerDidConnect, .GCControllerDidDisconnect] {
            NotificationCenter.default.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in self?.connect() }
        }
        connect()
    }
    private func connect() {
        for one in GCController.controllers() { one.extendedGamepad?.valueChangedHandler = { [weak self] _, _ in self?.read() } }
        read()
    }

    func read() {
        var buttons: UInt32 = 0, x = 0.0, y = 0.0
        for pad in GCController.controllers().compactMap(\.extendedGamepad) {
            let all: [(GCControllerButtonInput?, UInt32)] = [
                (pad.buttonA, 0x4000), (pad.buttonB, 0x2000), (pad.buttonX, 0x8000), (pad.buttonY, 0x1000), (pad.leftShoulder, 0x100), (pad.rightShoulder, 0x200),
                (pad.buttonOptions, 0x1), (pad.buttonMenu, 0x8), (pad.dpad.up, 0x10), (pad.dpad.down, 0x40), (pad.dpad.left, 0x80), (pad.dpad.right, 0x20)
            ]
            for (button, bit) in all where button?.isPressed == true { buttons |= bit }
            let sx = Double(pad.leftThumbstick.xAxis.value), sy = -Double(pad.leftThumbstick.yAxis.value)
            if abs(sx) > 0.15 { x = sx }
            if abs(sy) > 0.15 { y = sy }
        }
#if TESTS
        if made != (0, 0, 0) { (buttons, x, y) = made }
#endif
        eva2_gamepad(buttons, x, y) // the engine knows what does not count, while a panel is open and after it
        // A button that is held since before the panel opened does nothing in it.
        let now = buttons | (y < -0.5 ? 0x10 : y > 0.5 ? 0x40 : 0) | (x < -0.5 ? 0x80 : x > 0.5 ? 0x20 : 0)
        let fresh = now & ~held
        held = now
        if Panels.shared.isOpen, fresh != 0 { pressed(fresh) }
    }
}
