// Opens the cards with columns at once, wherever the game is, for looking at them: T.card('eva').
// The task that waits for the player is sent into the card's own routine, just behind that routine's prologue, with
// the stack frame the routine would have made. It goes back to where it was when the card is closed.
// Needs ../pacing/helpers.js. Pages turn with Enter.
(() => {
  const I = gameControls.inspect, P = I.program, SLEEP = 0x6e4e8, ROOM = P + 0x32d484; // the pulse check's settings: free outside one
  const view = () => { I.attach(); return new DataView(HEAPU8.buffer); };
  const at = a => (Module._pspweb_ram() >>> 0) + (a & 0x1ffffff);
  const get = a => view().getUint32(at(a), true), set = (a, v) => view().setUint32(at(a), v >>> 0, true);
  const high = a => (P + a + 0x8000 & 0xffff0000) >>> 0; // what `lui` holds for an address
  const NAMES = ['s0', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 'fp', 'ra', '', '', 'f20'];
  // pc, size of the frame, where the frame keeps the caller's registers, registers and stack words to set
  const record = (person, number) => { for (let i = 0; i < 0x120; i += 4) set(ROOM + i, 0); view().setUint16(at(ROOM), number, true); view().setUint8(at(ROOM + 0x51), person); return ROOM; };
  const CARDS = {
    eva: o => [0x10399c, 0xb0, { ra: 0xa4, fp: 0xa0, s7: 0x9c, s6: 0x98, s5: 0x94, s4: 0x90, s3: 0x8c, s2: 0x88, s1: 0x84, s0: 0x80 }, { s7: record(o.person || 1, 0x542) }],
    actions: o => [0x1036bc, 0x90, { ra: 0x84, fp: 0x80, s7: 0x7c, s6: 0x78, s5: 0x74, s4: 0x70, s3: 0x6c, s2: 0x68, s1: 0x64, s0: 0x60 }, {}, { 0x48: o.unit || 1 }],
    nerv: o => [0x103bf8, 0x170, { ra: 0x154, fp: 0x150, s7: 0x14c, s6: 0x148, s5: 0x144, s4: 0x140, s3: 0x13c, s2: 0x138, s1: 0x134, s0: 0x130, f20: 0x160 }, { fp: record(o.person || 1, 0x543) }],
    report: () => [0xd87fc, 0x30, { ra: 0x20, s7: 0x1c, s6: 0x18, s5: 0x14, s4: 0x10, s3: 0xc, s2: 8, s1: 4, s0: 0 }, { s0: 0 }],
    friend: o => {
      const people = o.people || [2, 3, 4], list = ROOM;
      people.forEach((p, i) => set(list + i * 4, p));
      return [0xf0338, 0xb0, { ra: 0xa4, fp: 0xa0, s7: 0x9c, s6: 0x98, s5: 0x94, s4: 0x90, s3: 0x8c, s2: 0x88, s1: 0x84, s0: 0x80 }, { s1: 0, s5: people.length, fp: list }, { 0x70: o.person || 1, 0x78: 1 }];
    },
    vending: () => [0xe7c54, 0x70, { ra: 0x64, fp: 0x60, s7: 0x5c, s6: 0x58, s5: 0x54, s4: 0x50, s3: 0x4c, s2: 0x48, s1: 0x44, s0: 0x40 }, { s2: 0, s3: high(0x32cc30), s6: P + 0x244928, s7: high(0x1c8778), fp: high(0x244928) }]
  };
  T.card = (name, options = {}) => {
    const tasks = [];
    let task = get(P + 0x306814);
    for (let n = 0; task >= 0x08800000 && n < 64; n++, task = get(task + 0x6c)) {
      const sp = get(task + 32);
      if (sp < 0x08800000) continue;
      let pc = get(sp + 36) - P, slept = pc === SLEEP;
      tasks.push({ task, sp, slept, pc: slept ? get(sp + 96) - P : pc });
    }
    const screen = I.screen(), chosen = tasks.find(t => t.pc === screen.pc && !t.slept) || tasks.find(t => !t.slept);
    if (!chosen) return 'no task: ' + JSON.stringify(tasks);
    const [pc, size, keeps, registers, words = {}] = CARDS[name](options);
    const S = chosen.sp, frame = S + 96 - size, B = frame - 96, old = Array.from({ length: 24 }, (_, i) => get(S + i * 4));
    for (let i = 0; i < size; i += 4) set(frame + i, 0);
    for (let i = 0; i < 24; i++) set(B + i * 4, old[i]);
    for (const r in keeps) set(frame + keeps[r], old[NAMES.indexOf(r)]);
    for (const o in words) set(frame + +o, words[o]);
    for (const r in registers) set(B + NAMES.indexOf(r) * 4, registers[r]);
    set(B + 36, P + pc);
    set(chosen.task + 32, B);
    return `${name} from ${chosen.pc.toString(16)} (${screen.id})`;
  };
  T.get = a => get(P + a); T.set = (a, v) => set(P + a, v);
})();
