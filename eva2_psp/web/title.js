'use strict';
// The title screen of the PS2 Evangelion 2. Places are in the game's picture of 512 x 448, which a television
// shows at 4:3, and times are in its frames, 60 a second. Both were read from the game's own drawing.
const titleScreen = (() => {
  const FRAME = 1000 / 60;
  const FADE = 48;         // frames from black to the picture, and back
  const PROMPT = 49;       // the first frame of PUSH ANY BUTTON
  const SHOWN = 72, BLINK = 96; // it shows for 72 of every 96: a third of the PS2's speed, which is 24 of 32
  const HOP = 10;          // a pressed word stands 8 to the right and 8 lower for this long
  const SHRINK = 24;       // the logo moves to its corner and the first screen's words go
  const COMMANDS = 54;     // the commands begin to slide in
  const OPENED = 94;       // the last one has arrived
  const DRIFT = 128 / 1200; // texels the smoke moves in a frame

  // Where things stand: the PS2's places, and places of our own for a window taller than it is wide. The commands are
  // ours in both: the PS2 has three of them, 60 apart from 200 on.
  const WIDE = {
    width:512, height:448, size:1, logo:[[16,100,1], [10,62,.625]],
    any:[160,300], x:312, rows:[158,213,268,323,378]
  };
  const TALL = {
    width:320, height:560, size:1.4, logo:[[6,150,.64], [8,90,.5]],
    any:[47,310], x:102, rows:[206,276,346,416,486]
  };
  const upright = matchMedia('(max-aspect-ratio:4/5)');
  const still = matchMedia('(prefers-reduced-motion:reduce)');

  const find = id => document.getElementById(id);
  const gate = find('gate'), stage = find('stage'), curtain = find('curtain');
  const any = find('any'), logo = find('logo');
  const commands = Array.from(gate.querySelectorAll('.option'));
  // Four fainter copies follow the logo as it shrinks, 4 frames apart.
  const trail = [1,2,3,4].map(() => {
    const copy = logo.cloneNode();
    copy.removeAttribute('id');
    copy.alt = '';
    copy.hidden = true;
    logo.before(copy);
    return copy;
  });

  let scene = 'title';     // title, opening, menu, confirm
  let since = performance.now();
  let layout = WIDE;
  let chosen = 0;
  let leaving = false;     // the confirmed command ends in black
  let timer;
  let paused = false;
  let drift = 0;
  let last = since;
  let rings = [];
  let request = 0;

  const clamp = (value, low, high) => Math.min(Math.max(value, low), high);
  // A press can carry a later time than the frame that is being drawn.
  const frames = (now, start) => Math.max(0, Math.floor((now - start) / FRAME));
  const mix = (from, to, part) => from + (to - from) * part;
  function place(element, x, y, scale = 1) {
    element.style.transform = `translate(calc(var(--u)*${x}),calc(var(--v)*${y})) scale(${scale})`;
  }
  function placeLogo(element, step) {
    const [a, b] = layout.logo, part = clamp(step, 0, SHRINK) / SHRINK;
    place(element, mix(a[0], b[0], part), mix(a[1], b[1], part), mix(a[2], b[2], part));
  }

  // Everything but the smoke and the rings, as it stands n frames into a scene.
  function pose(n) {
    const first = scene === 'title', opening = scene === 'opening';
    const step = first ? 0 : opening ? n - HOP + 1 : SHRINK;
    placeLogo(logo, step);
    trail.forEach((copy, i) => {
      const behind = step - 4 * (i + 1);
      copy.hidden = !opening || step < 1 || behind >= SHRINK;
      if (!copy.hidden) placeLogo(copy, behind);
    });

    const words = first ? 1 : opening ? clamp(1 - step / SHRINK, 0, 1) : 0;
    any.style.opacity = words;
    any.hidden = !words;
    if (first && !still.matches && !paused && (n < PROMPT || (n - PROMPT) % BLINK >= SHOWN)) any.style.opacity = 0;
    const pressed = n < HOP ? 8 : 0;
    place(any, layout.any[0] + (opening ? pressed : 0), layout.any[1] + (opening ? pressed : 0));

    commands.forEach((command, i) => {
      const slide = scene === 'menu' || scene === 'confirm' ? 1 :
        opening ? clamp((n - COMMANDS) / (20 + 5 * i), 0, 1) : 0;
      const hop = scene === 'confirm' && i === chosen ? pressed : 0;
      command.style.visibility = slide || (opening && n >= COMMANDS) ? 'visible' : 'hidden';
      place(command, mix(layout.width + 100 * i, layout.x, slide) + hop, layout.rows[i] + hop);
      command.classList.toggle('selected', i === chosen && (scene === 'menu' || scene === 'confirm'));
    });

    let black = 0;
    if (first) black = 1 - n / FADE;
    if (scene === 'confirm' && leaving) black = (n - HOP + 1) / FADE;
    curtain.style.opacity = clamp(black, 0, 1);
  }

  // --- The rings ---------------------------------------------------------------------------------------
  // One ring for one press: it starts 16 wide and grows by 8 a frame until it has left the window. Its band
  // of 8 is clear inside and solid outside, where the last pixel is brighter than the colour itself.
  const sheet = find('ring');
  const pen = sheet.getContext('2d');
  let view = {x:0, y:0, u:1, v:1, ratio:1, wide:0, high:0};
  function ring(x, y) {
    if (!still.matches) rings.push({x, y, since:performance.now()});
  }
  function drawRings(now) {
    pen.setTransform(1, 0, 0, 1, 0, 0);
    pen.clearRect(0, 0, sheet.width, sheet.height);
    pen.setTransform(view.u * view.ratio, 0, 0, view.v * view.ratio, view.x * view.ratio, view.y * view.ratio);
    rings = rings.filter(({x, y, since:start}) => {
      const r = 16 + 8 * frames(now, start);
      const across = Math.max(x + view.x / view.u, (view.wide - view.x) / view.u - x);
      const down = Math.max(y + view.y / view.v, (view.high - view.y) / view.v - y);
      if (r - 8 > Math.hypot(across, down)) return false;
      const band = pen.createRadialGradient(x, y, r - 7.5, x, y, r + 1);
      band.addColorStop(0, '#40a0f000');
      band.addColorStop(.77, '#40a0f0');
      band.addColorStop(.88, '#40a0f0');
      band.addColorStop(1, '#60f0ff');
      pen.fillStyle = band;
      pen.beginPath();
      pen.arc(x, y, r + 1, 0, 7);
      pen.moveTo(x + r - 7.5, y);
      pen.arc(x, y, r - 7.5, 0, 7, true);
      pen.fill('evenodd');
      return true;
    });
  }

  // --- The smoke ---------------------------------------------------------------------------------------
  // title/smoke.bin is the game's mesh as it lies on the screen: for each of the 2888 points of one strip the
  // place (sixteenths of a pixel), the texel (1/64) and the depth. Only the texture moves, and it repeats.
  // The mesh is as wide as the picture at the top, so a wider window shows it folded over at each side. The
  // folds go a quarter of a pixel too far and are drawn first: its rounded places would leave cracks.
  const canvas = find('smoke');
  const POINTS = 2888;
  const FOLDS = [[-1,512.15,-625.11], [-1,511.86,665.62], [1,0,0]];
  let smoke;               // what drawing needs, once it is there
  const VERTEX = `
    attribute vec2 point, texel; attribute float depth;
    uniform vec3 fold; uniform vec4 window; uniform vec2 drift; varying vec2 uv;
    void main() {
      float near = depth / 24576.;
      vec2 at = point / 16.;
      at.x = fold.x * at.x + fold.y + fold.z * near;
      uv = (texel / 64. + drift) / 256.;
      gl_Position = vec4((at * window.xy + window.zw) / near, 0, 1. / near);
    }`;
  // Over the smoke lies black: solid at the top left, 3/4 at the top right, half at the bottom left, none at
  // the bottom right, spread over the two triangles the game draws it with.
  const FRAGMENT = `
    precision highp float;
    uniform sampler2D cells; uniform vec4 picture; varying vec2 uv;
    void main() {
      vec2 at = clamp((gl_FragCoord.xy - picture.xy) / picture.zw, 0., 1.);
      at.y = 1. - at.y;
      float black = at.x + at.y < 1. ? 1. - .25 * at.x - .5 * at.y : .75 * (1. - at.y) + .5 * (1. - at.x);
      vec3 light = min(texture2D(cells, uv).rgb * vec3(25, 57, 140) / 128., 1.);
      gl_FragColor = vec4(light * (1. - black), 1);
    }`;
  let cells, points;
  function prepare() {
    const gl = canvas.getContext('webgl', {alpha:false, antialias:false, depth:false, powerPreference:'low-power'});
    if (!gl || !cells || !points) return;
    const program = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return;
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, points, gl.STATIC_DRAW);
    for (const [name, size, offset] of [['point',2,0], ['texel',2,4], ['depth',1,8]]) {
      const slot = gl.getAttribLocation(program, name);
      gl.enableVertexAttribArray(slot);
      gl.vertexAttribPointer(slot, size, gl.SHORT, false, 10, offset);
    }
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, cells);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    const uniforms = {};
    for (const name of ['fold','window','drift','picture']) uniforms[name] = gl.getUniformLocation(program, name);
    smoke = {gl, uniforms};
    canvas.classList.add('ready');
    wake();
  }
  function drawSmoke() {
    if (!smoke) return;
    const {gl, uniforms} = smoke;
    const {width, height} = canvas;
    const ratio = width / view.wide;
    // The picture fills the height. A window narrower than 4:3 shows its middle.
    const v = Math.max(view.v, view.high / 448) * ratio, u = v * 7 / 6;
    const shown = Math.min(width, u * 512);
    gl.viewport(0, 0, width, height);
    gl.uniform4f(uniforms.window, 2 * u / width, -2 * v / height, -512 * u / width, 448 * v / height);
    gl.uniform4f(uniforms.picture, (width - shown) / 2, 0, shown, height);
    gl.uniform2f(uniforms.drift, drift % 256, -drift % 256);
    for (const fold of FOLDS) {
      gl.uniform3fv(uniforms.fold, fold);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, POINTS);
    }
  }
  canvas.addEventListener('webglcontextlost', event => {
    event.preventDefault();
    smoke = undefined;
    canvas.classList.remove('ready');
  });
  canvas.addEventListener('webglcontextrestored', prepare);
  const picture = new Image();
  picture.src = 'title/smoke.png';
  picture.onload = () => {
    cells = picture;
    prepare();
  };
  fetch('title/smoke.bin').then(answer => answer.ok ? answer.arrayBuffer() : Promise.reject()).then(data => {
    points = data;
    prepare();
  }).catch(() => {});      // the plain gradient under the canvas stays

  // --- The clock ---------------------------------------------------------------------------------------
  function busy() {
    return rings.length || scene !== 'menu' && performance.now() - since < 100 * FRAME;
  }
  let seen = true;         // not when the page is scrolled down to what lies under the title
  function moving() {
    return !gate.hidden && !document.hidden && seen &&
      (busy() || !still.matches && !paused && !document.querySelector('dialog[open]'));
  }
  function tick(now) {
    cancelAnimationFrame(request); // resize() comes here between two frames
    request = 0;
    const n = frames(now, since);
    if (!still.matches && !paused) drift += clamp((now - last) / FRAME, 0, 6) * DRIFT;
    last = now;
    pose(n);
    drawSmoke();
    drawRings(now);
    if (moving()) request = requestAnimationFrame(tick);
  }
  function wake() {
    if (!request) request = requestAnimationFrame(tick);
  }
  function measure(canvas, width, height) {
    if (canvas.width !== width) canvas.width = width; // setting it empties the canvas, even to what it is
    if (canvas.height !== height) canvas.height = height;
  }
  function resize() {
    if (gate.hidden) return;     // a hidden page has no size; menu() measures it
    layout = upright.matches ? TALL : WIDE;
    const box = stage.getBoundingClientRect(), all = gate.getBoundingClientRect();
    const ratio = Math.min(devicePixelRatio || 1, 2);
    // The page's own size: Safari changes innerHeight by itself while its bars move, and the smoke did not reach the top.
    const wide = gate.clientWidth, high = gate.clientHeight;
    view = {x:box.left - all.left, y:box.top - all.top, u:box.width / layout.width, v:box.height / layout.height, ratio, wide, high};
    measure(sheet, Math.round(wide * ratio), Math.round(high * ratio));
    sheet.style.width = wide + 'px';
    sheet.style.height = high + 'px';
    // The smoke is soft, so a big window does not need all its pixels.
    const soft = Math.min(ratio, 1600 / wide);
    measure(canvas, Math.round(wide * soft), Math.round(high * soft));
    tick(performance.now());
  }
  function enter(next, after, then) {
    scene = next;
    since = performance.now();
    clearTimeout(timer);
    if (then) timer = setTimeout(then, still.matches ? 0 : after * FRAME);
    pose(0);
    wake();
  }
  addEventListener('resize', resize);
  // Safari tells of a turned phone before the page has its new shape, and again of nothing after.
  const shapes = new ResizeObserver(resize);
  shapes.observe(gate);
  shapes.observe(stage);
  still.addEventListener('change', wake);
  new IntersectionObserver(entries => {
    seen = entries.at(-1).isIntersecting;
    if (moving()) wake();
  }).observe(gate);
  // A panel or the game has gone. pose() sets hidden as well, so without the question this would never rest.
  new MutationObserver(() => {
    if (moving()) wake();
  }).observe(document.body, {subtree:true, attributeFilter:['open','hidden']});

  // --- The sound ---------------------------------------------------------------------------------------
  // The music has its first 7.4 seconds once and then repeats 72. A browser lets it start with the first press.
  const LOOP = [7.385417, 79.386083];
  let context, output, musicLevel, muted = false, playing;
  const files = {};
  for (const name of ['cursor','confirm','music']) {
    files[name] = fetch('title/' + name + '.m4a', name === 'music' ? {priority:'low'} : {})
      .then(answer => answer.ok ? answer.arrayBuffer() : Promise.reject()).catch(() => null);
  }
  const buffers = {}, sources = new Set(); // what can still be heard
  function play(source, into) {
    sources.add(source);
    source.onended = () => sources.delete(source);
    source.connect(into);
    source.start();
  }
  // What the game or the opening cuts short must not go on beside the music that starts when the title is back.
  function rest() {
    for (const source of sources) source.disconnect();
    sources.clear();
    context?.suspend();
  }
  function load(name) {
    return buffers[name] ??= files[name].then(data => data && context.decodeAudioData(data)).catch(() => null);
  }
  function unlock() {
    if (!context) {
      if (!globalThis.AudioContext) return;
      context = new AudioContext();
      output = context.createGain();
      output.gain.value = muted ? 0 : 1;
      output.connect(context.destination);
      musicLevel = context.createGain();
      musicLevel.connect(output);
    }
    if (context.state !== 'running') context.resume().catch(() => {});
    if (playing) return;
    const source = playing = context.createBufferSource();
    musicLevel.gain.cancelScheduledValues(0);
    musicLevel.gain.value = 1;
    load('music').then(buffer => {
      if (!buffer || playing !== source) return;
      source.buffer = buffer;
      source.loop = true;
      [source.loopStart, source.loopEnd] = LOOP;
      play(source, musicLevel);
    });
  }
  function sound(name) {
    if (!context || muted) return;
    load(name).then(buffer => {
      if (!buffer) return;
      const source = context.createBufferSource();
      source.buffer = buffer;
      play(source, output);
    });
  }
  function endMusic() {
    if (!playing) return;
    const source = playing, now = context.currentTime, end = now + (HOP + FADE) * FRAME / 1000;
    playing = undefined;
    musicLevel.gain.setValueAtTime(1, now + HOP * FRAME / 1000);
    musicLevel.gain.linearRampToValueAtTime(0, end);
    if (source.buffer) source.stop(end);
  }
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) wake();
    if (context && !gate.hidden) (document.hidden ? context.suspend() : context.resume()).catch(() => {});
  });
  // After a call Safari may give the sound back only in a press.
  gate.addEventListener('click', () => {
    if (playing && context.state !== 'running') context.resume().catch(() => {});
  });

  resize();
  return {
    get scene() { return scene; },
    // Any button: the menu comes up. A second press while it is coming up brings it at once.
    open() {
      if (scene === 'opening') return enter('menu');
      if (scene !== 'title') return;
      unlock();
      sound('confirm');
      ring(layout.width / 2, layout === WIDE ? 200 : 240);
      enter('opening', OPENED, () => enter('menu'));
    },
    choose(i) {
      if (i === chosen) return;
      chosen = i;
      if (scene === 'menu') sound('cursor');
      wake();
    },
    // The chosen command hops and rings. With leave the picture and the music go too, and then comes next.
    confirm(leave, next) {
      if (scene !== 'menu') return;
      unlock();
      sound('confirm');
      ring(layout.x + 70 * layout.size, layout.rows[chosen]);
      leaving = leave;
      if (leave) endMusic();
      enter('confirm', leave ? HOP + FADE : HOP, () => {
        if (leave) rest();
        else enter('menu');
        next();
      });
    },
    // Back on the page: the menu stands as it was. The window may have changed its size under the game.
    menu() {
      leaving = false;
      rings = [];
      if (context) unlock();
      enter('menu');
      resize();
    },
    mute(quiet) {
      muted = quiet;
      if (output) output.gain.value = quiet ? 0 : 1;
    },
    pause(stop) {
      paused = stop;
      last = performance.now();
      wake();
    }
  };
})();
