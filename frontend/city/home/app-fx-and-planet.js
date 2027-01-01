// The City page script, the fx canvas (night lights, light trails, motes) and her glass planet with the pill and the face. Split from app.js by job; index.html loads it after the files before it.
'use strict';
// ---------------------------------------------------------------- fx canvas: night lights, light trails, motes
const fx = $('fx'), g2 = fx.getContext('2d');
let DPR = Math.min(2, devicePixelRatio || 1);
function sizeCanvases() { DPR = Math.min(2, devicePixelRatio || 1); fx.width = W * DPR; fx.height = H * DPR; fx.style.width = W + 'px'; fx.style.height = H + 'px'; }
sizeCanvases();
const motes = Array.from({ length: 34 }, () => ({ x: Math.random(), y: Math.random(), z: .3 + Math.random() * .7, r: 1 + Math.random() * 3, ph: Math.random() * 6.28 }));
let trail = null; // {id, t0, color}
// Where the light trail leaves from: the picture of her on screen (the face circle in her pill), else her globe's spot.
function trailStart() {
  const face = document.querySelector('#pill .pf'), r = face && face.getBoundingClientRect();
  return r && r.width ? { x: r.left + r.width / 2, y: r.top + r.height / 2 } : { x: planet.x, y: planet.y };
}
// The point that bends the light trail (a quadratic curve) between its two ends. A long one flattens, so that its highest point stays
// TRAIL_TOP px under the top edge of the window: the glow of its head reaches 22. An end that stands higher is then the highest point.
const TRAIL_TOP = 24;
function trailBend(from, to) {
  const top = Math.min(TRAIL_TOP, from.y, to.y), bend = Math.min(from.y, to.y) - Math.abs(to.x - from.x) * .22 - 60;
  return { x: (from.x + to.x) / 2, y: Math.max(bend, top - Math.sqrt((from.y - top) * (to.y - top))) };
}
function drawFx(dt, now) {
  g2.setTransform(DPR, 0, 0, DPR, 0, 0);
  g2.clearRect(0, 0, W, H);
  g2.globalCompositeOperation = 'lighter';
  // city lights at dusk and night: warm blooms pinned to tracked buildings
  if (grade.lights > .02) {
    for (const L of layers) {
      if (!L.lights) continue;
      for (const [x, y, a, id] of L.lights) {
        const tw = .85 + .15 * Math.sin(now / 700 + x * .05);
        const r = 30 + 40 * grade.lights;
        const gr = g2.createRadialGradient(x, y, 0, x, y, r);
        const al = .22 * grade.lights * a * tw;
        gr.addColorStop(0, `rgba(255,214,160,${al})`); gr.addColorStop(.3, `rgba(255,170,100,${al * .4})`); gr.addColorStop(1, 'rgba(255,140,80,0)');
        g2.fillStyle = gr; g2.fillRect(x - r, y - r, 2 * r, 2 * r);
      }
      if (!L.city) continue;
      for (const [x, y, a, k] of L.city) {
        const h = (k * 0.7548776) % 1, col = h < .55 ? '255,176,96' : h < .9 ? '255,228,186' : '206,224,255';
        const fl = .8 + .2 * Math.sin(now / (300 + 400 * h) + k);
        const al = Math.min(1, grade.lights * 1.2) * a * fl;
        const sz = .9 + 1.6 * ((k * 0.381966) % 1);
        const gr = g2.createRadialGradient(x, y, 0, x, y, sz * 7);
        gr.addColorStop(0, `rgba(${col},${.9 * al})`); gr.addColorStop(.16, `rgba(${col},${.5 * al})`); gr.addColorStop(.45, `rgba(${col},${.08 * al})`); gr.addColorStop(1, `rgba(${col},0)`);
        g2.fillStyle = gr; g2.fillRect(x - sz * 7, y - sz * 7, sz * 14, sz * 14);
      }
    }
  }
  // drifting motes, out of focus, deeper ones move less with the mouse
  for (const m of motes) {
    m.y -= dt * .004 * m.z; m.x += dt * .002 * Math.sin(now / 4000 + m.ph); if (m.y < -.05) { m.y = 1.05; m.x = Math.random(); }
    const x = (m.x + mouse.sx * -.03 * m.z) * W, y = (m.y + mouse.sy * -.02 * m.z) * H, r = m.r * (1 + m.z * 2);
    const a = .05 * m.z * (0.6 + 0.4 * Math.sin(now / 1500 + m.ph));
    const gr = g2.createRadialGradient(x, y, 0, x, y, r * 3);
    gr.addColorStop(0, `rgba(255,240,220,${a})`); gr.addColorStop(1, 'rgba(255,240,220,0)');
    g2.fillStyle = gr; g2.fillRect(x - r * 3, y - r * 3, r * 6, r * 6);
  }
  // light trail from Khadijah to a building
  if (trail) {
    const to = screenPos[trail.id];
    const from = trailStart();
    if (to && to.a > .05) {
      const age = (now - trail.t0) / 1000;
      const head = clamp(ease(clamp(age / 1.3, 0, 1)), 0, 1);
      const { x: mx, y: my } = trailBend(from, to);
      const P = t => ({ x: (1 - t) * (1 - t) * from.x + 2 * (1 - t) * t * mx + t * t * to.x, y: (1 - t) * (1 - t) * from.y + 2 * (1 - t) * t * my + t * t * to.y });
      const col = trail.rgb;
      // resting thread after arrival
      const thread = clamp((age - 1.1) / .8, 0, 1) * (selected === trail.id ? 1 : clamp(1 - (age - 6) / 2, 0, 1));
      const steps = 90;
      for (let s = 0; s < steps; s++) {
        const t = s / steps; if (t > head) break;
        const q = P(t), q2 = P(Math.min(head, (s + 1) / steps));
        const tail = clamp(1 - (head - t) / .45, 0, 1);
        const a = Math.max(tail * tail * (age < 1.6 ? 1 : clamp(1 - (age - 1.6) / .8, 0, 1)), thread * .14);
        if (a < .01) continue;
        g2.strokeStyle = `rgba(${col},${a * .9})`; g2.lineWidth = 1.2 + tail * 1.6;
        g2.beginPath(); g2.moveTo(q.x, q.y); g2.lineTo(q2.x, q2.y); g2.stroke();
        g2.strokeStyle = `rgba(${col},${a * .18})`; g2.lineWidth = 8 * tail + 3;
        g2.beginPath(); g2.moveTo(q.x, q.y); g2.lineTo(q2.x, q2.y); g2.stroke();
      }
      if (age < 1.5) { const q = P(head); const gr = g2.createRadialGradient(q.x, q.y, 0, q.x, q.y, 22); gr.addColorStop(0, 'rgba(255,255,255,.9)'); gr.addColorStop(.2, `rgba(${col},.5)`); gr.addColorStop(1, `rgba(${col},0)`); g2.fillStyle = gr; g2.fillRect(q.x - 22, q.y - 22, 44, 44); }
      // sparks travelling the thread
      if (thread > 0) for (let k = 0; k < 2; k++) { const t = ((now / 2600 + k / 2) % 1); const q = P(t); const gr = g2.createRadialGradient(q.x, q.y, 0, q.x, q.y, 9); gr.addColorStop(0, `rgba(${col},${.5 * thread})`); gr.addColorStop(1, `rgba(${col},0)`); g2.fillStyle = gr; g2.fillRect(q.x - 9, q.y - 9, 18, 18); }
      // arrival ripple
      if (age > 1.15 && age < 3.2) { const r = (age - 1.15) * 60, a = clamp(1 - (age - 1.15) / 2, 0, 1); g2.strokeStyle = `rgba(${col},${a * .8})`; g2.lineWidth = 1.2; g2.beginPath(); g2.ellipse(to.x, to.y, r, r * .42, 0, 0, 7); g2.stroke(); }
    }
  }
  g2.globalCompositeOperation = 'source-over';
}
function cityHexRgb(h) { const n = parseInt(h.slice(1), 16); return `${n >> 16 & 255},${n >> 8 & 255},${n & 255}`; }

// ---------------------------------------------------------------- Khadijah's glass planet (three.js, one full-quad ray-cast shader)
const STATES = { idle: [[150, 200, 255], .30], listening: [[110, 236, 206], .4], thinking: [[184, 150, 255], 1.3], speaking: [[255, 196, 120], .6] };
const planet = { x: W - 120, y: 160, target: [.25, .25], fx: null, fy: .25, state: 'idle', col: [150, 200, 255], speed: .3, pulse: 0, spin: 0, voice: 0 };
function bakeCircuit() {
  const c = document.createElement('canvas'); c.width = 2048; c.height = 1024; const g = c.getContext('2d');
  g.fillStyle = '#000'; g.fillRect(0, 0, 2048, 1024);
  let seed = 20261112; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const CELL = 16;
  const seg = (x0, y0, x1, y1, ph0, w, bright) => { // R = intensity, G = phase along the trace
    const len = Math.hypot(x1 - x0, y1 - y0), n = Math.max(1, Math.ceil(len / 6));
    for (let i = 0; i < n; i++) {
      const a = i / n, b = (i + 1) / n, ph = ((ph0 + len * a) / 220) % 1;
      g.strokeStyle = `rgb(${Math.round(255 * bright)},${Math.round(255 * ph)},0)`; g.lineWidth = w;
      g.beginPath(); g.moveTo(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a); g.lineTo(x0 + (x1 - x0) * b, y0 + (y1 - y0) * b); g.stroke();
    }
    return ph0 + len;
  };
  g.lineCap = 'round';
  for (let t = 0; t < 520; t++) {
    let x = Math.floor(rnd() * 128) * CELL, y = (6 + Math.floor(rnd() * 52)) * CELL;
    const bright = .35 + rnd() * .65, w = rnd() < .2 ? 2.6 : 1.5;
    let dir = Math.floor(rnd() * 4) * 2, ph = rnd() * 220;
    const steps = 3 + Math.floor(rnd() * 8);
    g.fillStyle = `rgb(${Math.round(255 * bright)},0,0)`; g.beginPath(); g.arc(x, y, w + 1.6, 0, 7); g.fill();
    for (let s = 0; s < steps; s++) {
      if (rnd() < .45) dir = (dir + (rnd() < .5 ? 1 : 7)) % 8;
      const L = (1 + Math.floor(rnd() * 5)) * CELL, dx = [1, 1, 0, -1, -1, -1, 0, 1][dir], dy = [0, 1, 1, 1, 0, -1, -1, -1][dir];
      const nx = x + dx * L, ny = clamp(y + dy * L, 80, 944);
      ph = seg(x, y, nx, ny, ph, w, bright); x = nx; y = ny;
    }
    g.strokeStyle = `rgb(${Math.round(255 * bright)},0,0)`; g.lineWidth = 1.2; g.beginPath(); g.arc(x, y, w + 2.4, 0, 7); g.stroke();
  }
  for (let k = 0; k < 46; k++) { // chips with pins
    const x = Math.floor(rnd() * 120) * CELL, y = (10 + Math.floor(rnd() * 44)) * CELL, w = (2 + Math.floor(rnd() * 3)) * CELL, h = (2 + Math.floor(rnd() * 2)) * CELL;
    g.strokeStyle = 'rgb(200,0,0)'; g.lineWidth = 1.4; g.strokeRect(x, y, w, h); g.fillStyle = 'rgb(40,0,0)'; g.fillRect(x + 2, y + 2, w - 4, h - 4);
    g.strokeStyle = 'rgb(150,0,0)'; g.lineWidth = 1;
    for (let p = 4; p < w - 2; p += 6) { g.beginPath(); g.moveTo(x + p, y); g.lineTo(x + p, y - 5); g.moveTo(x + p, y + h); g.lineTo(x + p, y + h + 5); g.stroke(); }
  }
  return c;
}
let P3 = null;
function initPlanet() {
  try {
    if (!window.THREE) return;
    const cv = $('planet');
    const renderer = new THREE.WebGLRenderer({ canvas: cv, alpha: true, antialias: false, premultipliedAlpha: true, preserveDrawingBuffer: false });
    renderer.setClearColor(0x000000, 0);
    const scene = new THREE.Scene(), cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const tex = new THREE.CanvasTexture(bakeCircuit()); tex.wrapS = THREE.RepeatWrapping; tex.minFilter = THREE.LinearMipmapLinearFilter; tex.anisotropy = 4;
    const mat = new THREE.ShaderMaterial({
      transparent: true, depthTest: false,
      uniforms: { uTex: { value: tex }, uRot: { value: new THREE.Matrix3() }, uCol: { value: new THREE.Vector3(.6, .8, 1) }, uT: { value: 0 }, uPulse: { value: 0 }, uAmt: { value: .8 }, uBreath: { value: 0 }, uVoice: { value: 0 }, uThink: { value: 0 }, uSpin: { value: 0 } },
      vertexShader: 'varying vec2 vP; void main(){ vP = position.xy * 1.55; gl_Position = vec4(position.xy, 0., 1.); }',
      fragmentShader: `
        precision highp float; varying vec2 vP; uniform sampler2D uTex; uniform mat3 uRot; uniform vec3 uCol; uniform float uT, uPulse, uAmt, uBreath, uVoice, uThink, uSpin;
        const float PI = 3.14159265;
        vec4 look(vec3 n){ vec3 d = uRot * n; float lon = atan(d.x, d.z); float lat = asin(clamp(d.y, -1., 1.)); return texture2D(uTex, vec2(lon / (2.*PI) + .5, .5 - lat / PI)); }
        float trace(vec4 s){ float base = s.r; float ph = s.g; float p = fract(ph - uPulse); float hot = smoothstep(.0, .06, p) * (1. - smoothstep(.06, .22, p)); return base * (.42 + uAmt * 1.6 * hot * step(.01, ph)); }
        float ring(vec2 p, float r, float incl, float lean, float w, out float zf){
          float c = cos(lean), s = sin(lean); vec2 q = vec2(c * p.x + s * p.y, -s * p.x + c * p.y); q.y /= max(.05, sin(incl));
          float d = abs(length(q) - r) * min(1., sin(incl) * 3. + .2); float a = atan(q.y, q.x); zf = sin(a); return smoothstep(w * 2.5, 0., d);
        }
        void main(){
          vec2 p = vP; float r2 = dot(p, p); float r = sqrt(r2); vec3 col = vec3(0.); float alpha = 0.;
          float R = 1. + uBreath * .012;
          p /= R; r2 = dot(p, p); r = sqrt(r2);
          if (r2 < 1.) {
            float z = sqrt(1. - r2);
            vec3 nf = vec3(p, z), nb = vec3(p, -z);
            float f = trace(look(nf)), b = trace(look(nb));
            float fres = pow(1. - z, 2.6);
            vec3 c1 = mix(uCol, vec3(1.), .25);
            col += c1 * f * (.55 + .45 * z) * 1.1;
            col += uCol * b * .26 * (1. - .5 * z);
            col += uCol * fres * .85 + vec3(.9, .95, 1.) * pow(1. - z, 7.) * .5;
            col += uCol * .11;
            // soft specular, glass
            vec2 sp = p - vec2(-.38, .42); col += vec3(1.) * exp(-dot(sp, sp) * 14.) * .22;
            col += vec3(1.) * smoothstep(.03, 0., abs(length(p - vec2(-.05, .06)) - .86)) * smoothstep(.2, -.6, p.x + p.y) * .10;
            // latitude scan ring
            float lat = asin(clamp((uRot * nf).y, -1., 1.)); float sc = sin(uT * .35) * 1.2;
            col += uCol * smoothstep(.02, 0., abs(lat - sc)) * .28 * z;
            // thinking band
            col += uCol * uThink * smoothstep(.25, 0., abs(fract(atan(nf.x, nf.z) / 6.2832 - uT * .35) - .5) - .25) * .25;
            alpha = max(max(col.r, col.g), col.b);
            alpha = max(alpha, .44 + .26 * fres); // smoked glass: darkens what is behind her, so she reads on any picture
          }
          // outer glow
          float glow = exp(-max(r - 1., 0.) * 6.) * (r > 1. ? 1. : 0.) * (.32 + uVoice * .3);
          col += uCol * glow; alpha = max(alpha, glow * .9);
          // orbit rings with beads
          float zf;
          float g1 = ring(p, 1.34, .26, .32, .004, zf); float vis1 = (r < 1. && zf > 0.) ? .25 : 1.;
          col += mix(uCol, vec3(1.), .4) * g1 * .75 * vis1; alpha = max(alpha, g1 * .75 * vis1);
          float g2 = ring(p, 1.22, .42, -1.08, .0025, zf); float vis2 = (r < 1. && zf > 0.) ? .25 : 1.;
          col += uCol * g2 * .45 * vis2; alpha = max(alpha, g2 * .45 * vis2);
          for (int k = 0; k < 3; k++) {
            float a = uSpin * 1.3 + float(k) * 2.094; vec2 q = vec2(cos(a) * 1.34, sin(a) * 1.34 * sin(.26)); float c = cos(-.32), s = sin(-.32);
            q = vec2(c * q.x + s * q.y, -s * q.x + c * q.y); float d = length(p - q); float bead = exp(-d * d * 2600.) + exp(-d * d * 260.) * .25;
            float hid = (length(q) < 1. && sin(a) > 0.) ? .2 : 1.; col += vec3(1.) * bead * hid; alpha = max(alpha, bead * hid);
          }
          gl_FragColor = vec4(col, clamp(alpha, 0., 1.));
        }`
    });
    scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat));
    P3 = { renderer, scene, cam, mat, cv };
    $('planet').addEventListener('click', () => { reply('I’m here. Ask me anything, or pick a neighborhood.'); setState('listening'); setTimeout(() => setState('idle'), 1600); });
  } catch (e) { console.warn('planet off:', e); P3 = null; }
}
function setState(s) { planet.state = s; pillSet(s); }
// Khadijah's pill (SPEC C19): her app's words (core-status.js CORE_LABELS) and colours (style.css: --accent while she listens,
// --warn pulsing while she thinks, her talking mood colour = the City tone (mood.js), dim with the microphone off).
const PILL_WORD = { idle: 'LISTENING', listening: 'LISTENING', thinking: 'THINKING', speaking: 'TALKING', 'mic-off': 'STANDBY' };
const PILL_COL = { LISTENING: 'rgb(139, 147, 255)', THINKING: 'rgb(232, 176, 90)', TALKING: null, STANDBY: 'rgba(255, 255, 255, 0.45)' };
const pill = { word: 'LISTENING', amp: .15, phase: 0 };
function pillSet(s) {
  const w = (window.CityBridge && CityBridge.mic && CityBridge.mic.word && CityBridge.mic.word(s)) || PILL_WORD[s] || 'LISTENING'; pill.word = w; // hookup-A: her real state word once her mic is hooked up (R-SCR-52)
  const el = $('pill'); if (!el) return;
  $('pillState').textContent = w;
  el.style.setProperty('--sc', PILL_COL[w] || TONE[(GROUP_SECTIONS.find(s => s.id === 'cartagena') || {}).group]); // the city section's tone
  el.classList.toggle('thinking', w === 'THINKING');
  faceStep(); // hookup-D earlier
} // hookup-D earlier
// Her face in the pill (SPEC C69, R-SCR-82, CL-185), as her old screen did (frontend/assistant-face.js kfStep, kfHold): the clip holds // hookup-A path mended (row 13)
// its rest second (9.0, mouth closed) and plays only while she talks, from the start of the clip and looping; never while her live face // hookup-D earlier
// pictures are expected (face-live.js flBusy), never with reduced motion. Called from pillSet and every frame. // hookup-D earlier
const FACE_REST = 9.0, FACE_RM = matchMedia('(prefers-reduced-motion: reduce)'); // hookup-D earlier
const face = { playing: false, retryAt: 0 }; // hookup-D earlier
function faceHold(v) { // hookup-D earlier
  face.playing = false; // hookup-D earlier
  if (!v.paused) v.pause(); // hookup-D earlier
  if (v.readyState >= 1 && !v.seeking && Math.abs(v.currentTime - FACE_REST) > .05) v.currentTime = FACE_REST; // hookup-D earlier
} // hookup-D earlier
function faceStep() { // hookup-D earlier
  const v = $('pillFace'); if (!v) return; // hookup-D earlier
  const busy = typeof window.flBusy === 'function' && window.flBusy(); // hookup-D earlier
  const planetLook = typeof herLook !== 'undefined' && herLook.wearing() !== 'face'; // hookup-A her planet look keeps the face video paused, as the old screen stepped the face only in the face look (R-SCR-85, her-planet.js)
  const talking = ((planet.state === 'speaking' && pill.word !== 'THINKING') || pill.word === 'TALKING') && !FACE_RM.matches && !busy && !planetLook; // hookup-A R-SCR-85; her face rests in the pause between two pieces (R-SCR-82)
  if (talking) { // hookup-D earlier
    if (face.playing || performance.now() < face.retryAt) return; // hookup-D earlier
    face.playing = true; // hookup-D earlier
    try { v.currentTime = 0; } catch (e) { /* not loaded yet: it plays from where it is */ } // hookup-D earlier
    const p = v.play(); // hookup-D earlier
    if (p && p.catch) p.catch(() => { face.playing = false; face.retryAt = performance.now() + 1000; }); // not on every frame // hookup-D earlier
  } else faceHold(v); // hookup-D earlier
}
function drawPillWave(dt) {
  const cv = $('pillWave'); if (!cv) return; const g = cv.getContext('2d');
  const target = { LISTENING: .16, THINKING: .32, TALKING: .9, STANDBY: 0 }[pill.word];
  const speed = { LISTENING: 2.2, THINKING: 1.2, TALKING: 9, STANDBY: 0 }[pill.word];
  pill.amp = lerp(pill.amp, target * (pill.word === 'TALKING' ? .55 + .45 * Math.abs(Math.sin(performance.now() / 170)) : 1), .12);
  pill.phase += dt * speed;
  g.clearRect(0, 0, cv.width, cv.height); g.lineWidth = 3; g.strokeStyle = getComputedStyle($('pill')).getPropertyValue('--sc'); g.globalAlpha = pill.word === 'STANDBY' ? .5 : 1;
  g.beginPath();
  for (let x = 0; x <= cv.width; x += 2) {
    const k = x / cv.width, env = Math.sin(Math.PI * k);
    const y = cv.height / 2 + env * pill.amp * (cv.height * .42) * (Math.sin(k * 14 + pill.phase) * .7 + Math.sin(k * 31 - pill.phase * 1.7) * .3);
    x ? g.lineTo(x, y) : g.moveTo(x, y);
  }
  g.stroke();
}
function drawPlanet(dt, now) {
  // She stays small and in one place at the left edge (SPEC C14): the middle of the screen belongs to the city.
  const size = Math.round(clamp(H * .19, 130, 200));
  const [tc, sp] = STATES[planet.state];
  planet.col = planet.col.map((v, i) => lerp(v, tc[i], .05)); planet.speed = lerp(planet.speed, sp, .05);
  const bob = Math.sin(now / 2400) * 3;
  // her place: top right, under her name; when a card opens she steps to its left so she is never covered
  const homeX = W - 34 - size / 2, asideX = W - 440 - size / 2;
  planet.fx = lerp(planet.fx == null ? homeX : planet.fx, panel.classList.contains('open') && W > 1100 ? asideX : homeX, .08);
  planet.x = planet.fx; planet.y = 66 + size / 2 + bob;
  const cv = $('planet');
  cv.style.transform = `translate3d(${planet.x - size / 2}px,${planet.y - size / 2}px,0)`;
  if (!P3) return;
  const px = Math.round(size * DPR);
  if (cv.width !== px) { P3.renderer.setPixelRatio(DPR); P3.renderer.setSize(size, size, true); }
  planet.spin += dt * .12; planet.pulse += dt * planet.speed;
  planet.voice = planet.state === 'speaking' ? .5 + .5 * Math.abs(Math.sin(now / 130) * Math.sin(now / 370)) : lerp(planet.voice, 0, .1);
  const tx = .38, tz = -.2, a = planet.spin + mouse.sx * .3;
  const ry = new THREE.Matrix4().makeRotationY(a), rx = new THREE.Matrix4().makeRotationX(tx + mouse.sy * .2), rz = new THREE.Matrix4().makeRotationZ(tz);
  const m4 = new THREE.Matrix4().multiplyMatrices(ry, new THREE.Matrix4().multiplyMatrices(rx, rz).invert());
  const u = P3.mat.uniforms;
  u.uRot.value.setFromMatrix4(m4); u.uCol.value.set(planet.col[0] / 255, planet.col[1] / 255, planet.col[2] / 255);
  u.uT.value = now / 1000; u.uPulse.value = planet.pulse; u.uAmt.value = planet.state === 'thinking' ? 1.3 : planet.state === 'speaking' ? .9 + planet.voice : .8;
  u.uBreath.value = Math.sin(now / 1800) + planet.voice * 1.5; u.uVoice.value = planet.voice; u.uThink.value = lerp(u.uThink.value, planet.state === 'thinking' ? 1 : 0, .08); u.uSpin.value = planet.spin;
  P3.renderer.render(P3.scene, P3.cam);
}

