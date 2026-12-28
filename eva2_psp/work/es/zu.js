(async () => { const see = () => { const s = T.screen(); return [s.id, s.cursor, s.count, !!s.text].join(' '); }, out = [];
  if (T.screen().id === 'room4') { await T.goTo(-2.25, 6); await T.tap('Enter'); if (await T.until(T.list, 1200)) await T.tap('Enter'); await T.sleep(2500); T.key('KeyW','keydown'); await T.until(() => T.room() && T.screen().id !== 'room4', 3000); T.key('KeyW','keyup'); await T.free(); }
  out.push(see());
  for (const [x, z] of [[-0.8, 5], [-0.8, -2.2]]) out.push(await T.goTo(x, z, 5000));
  for (let i = 0; i < 6; ++i) { const p = (T.screen().people || []).filter(p => p.id !== 16)[0]; if (!p) { out.push('none ' + see()); break; } const r = await T.goTo(p.at.x, p.at.z, 4000); await T.tap('Enter'); await T.sleep(900); if (T.list()) { out.push('list'); break; } out.push(r + ' ' + p.id); }
  out.push(see()); return out; })()
