// walks to Misato in the living room and talks: returns the lists on the way
(async () => { const out = []; const see = () => { const s = T.screen(); return [s.id, s.cursor, s.count, !!s.text].join(' '); };
  await T.leaveRoom(); await T.free(); out.push(see()); const p = (T.screen().people || []); out.push(JSON.stringify(p).slice(0, 600)); return out; })()
