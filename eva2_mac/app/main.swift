import AppKit

setvbuf(stdout, nil, _IOLBF, 0) // what the engine says, when started from a terminal
let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
#if TESTS
app.setActivationPolicy(AppDelegate.quiet ? .accessory : .regular)
#else
app.setActivationPolicy(.regular)
#endif
app.run()
