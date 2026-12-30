// The City page script, the main loop, the start and the opening title. Split from app.js by job; index.html loads it after the files before it.
'use strict';
// ---------------------------------------------------------------- main loop
let last = performance.now();
function frame(now) {
  const dt = Math.min(.1, (now - last) / 1000); last = now;
  mouse.sx = lerp(mouse.sx, mouse.x, .04); mouse.sy = lerp(mouse.sy, mouse.y, .04);
  for (const k in screenPos) delete screenPos[k];
  // fade layers
  for (const L of layers) {
    const ok = (L.ready && L.video.readyState >= 2) || L.noMedia; // no footage (the template's plain dark): the layer still fades in, so its tags show
    if (ok || L.target === 0) L.op = clamp(L.op + (L.target ? 1 : -1) * dt / ((L.target ? 2.2 : 2.0) * (L.slow ? 3 : 1)), 0, 1);
    if (L.target && L.op >= 1 && L.onShown) { const f = L.onShown; L.onShown = null; f(); }
  }
  const dead = layers.filter(L => L.target === 0 && L.op <= 0 && layers.indexOf(L) < layers.length - 1);
  dead.forEach(dropLayer); layers = layers.filter(L => !dead.includes(L));
  let hy = .3, sunX = .5, wsum = 0, hsum = 0;
  for (const L of layers) {
    const M = layout(L);
    L.video.style.transform = `matrix(${M.s},0,0,${M.s},${M.tx},${M.ty})`;
    k2Fit(L, M); // a clip of another shape covers the screen itself (R-SCR-86)
    const a = ease(L.op);
    L.el.style.opacity = a;
    const f = srcFrame(L); L.M = M; L.f = f;
    updateLabels(L, M, f, L === cur ? clamp((L.op - .5) * 2, 0, 1) : L.op * L.op * .7);
    if (L.hy != null) { hsum += L.hy * a; wsum += a; }
  }
  if (wsum > 0) hy = hsum / wsum;
  if (cur) sunX = cur.c.sun;
  applyGrade(hy, sunX);
  $('grain').style.backgroundPosition = `${(Math.random() * 256) | 0}px ${(Math.random() * 256) | 0}px`;
  drawFx(dt, now);
  updateHome();
  drawPillWave(dt);
  faceStep(); // hookup-D earlier
  requestAnimationFrame(frame);
}

// ---------------------------------------------------------------- start
if (Q.get('hour')) { grade.live = false; grade.hour = +Q.get('hour'); } // hidden test setting only; nothing on screen changes the hour
// the light right now, before the first clip is chosen (so City opens on its night clip at night)
function uNow() { const now = new Date(); return uFromElev(sunElev(grade.live ? now : dateAtHour(grade.hour))); }
grade.u = uNow(); grade.snap = true; grade.snapNat = true;
$('place').addEventListener('click', () => cur && openSection(cur.view.id));
$('place').addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && cur) { e.preventDefault(); openSection(cur.view.id); } });

// ---------------------------------------------------------------- the opening title (The Film's type, low on the screen)
const intro = { seen: false, ended: false, timer: 0 };
function endIntro() {
  if (!document.body.classList.contains('intro')) return;
  clearTimeout(intro.timer); intro.ended = true;
  const t = $('title'); t.style.transition = 'opacity 1.1s ease'; t.style.opacity = 0;
  // On a short window the opening title sits where the side menu and the place name are: they then wait until it has faded (SPEC C22, T68).
  const tr = t.getBoundingClientRect(), touch = [...$('menu').querySelectorAll('button'), $('homeHead'), $('place')].some(b => { const r = b.getBoundingClientRect(); return tr.left < r.right + 6 && r.left < tr.right + 6 && tr.top < r.bottom + 6 && r.top < tr.bottom + 6; });
  clearTimeout(intro.outTimer); document.body.classList.toggle('introOut', touch); if (touch) intro.outTimer = setTimeout(() => document.body.classList.remove('introOut'), 1150);
  document.body.classList.remove('intro');
}
function startIntro() {
  intro.seen = true; intro.ended = false; document.body.classList.add('intro'); clearTimeout(intro.outTimer); document.body.classList.remove('introOut');
  const t = $('title'); t.style.transition = 'none'; t.style.opacity = 0; void t.offsetWidth;
  t.style.transition = 'opacity 1.8s ease'; setTimeout(() => { if (document.body.classList.contains('intro')) t.style.opacity = 1; }, 500);
  intro.timer = setTimeout(() => (window.CityBridge && CityBridge.frame && CityBridge.frame.whenReady ? CityBridge.frame.whenReady(endIntro) : endIntro()), 5600); // hookup-B
}
addEventListener('pointerdown', endIntro, true);
addEventListener('keydown', endIntro, true);
if (Q.get('notitle') !== '1' && !STILL && !matchMedia('(prefers-reduced-motion: reduce)').matches) startIntro(); // hookup-B

const startView = VIEW_OF(Q.get('view')) ? Q.get('view') : 'home';
goView(startView, { t: Q.get('t') != null ? +Q.get('t') : null });
if (document.fonts) document.fonts.ready.then(fitCaptions);
requestAnimationFrame(frame);
// for my own checks: is the picture up?
window.__state = () => ({ view: cur && cur.view.id, clip: cur && cur.c.clip, op: cur && cur.op, rs: cur && cur.video.readyState, t: cur && cur.video.currentTime, u: grade.u, layers: layers.length, panel: panel.classList.contains('open') });
setTimeout(() => {
  const p = Q.get('panel');
  if (p && TOOLS[p]) TOOLS[p](); else if (p && NODES[p]) cityOpenNode(p); else if (p && VIEW_OF(p)) openSection(p);
  if (Q.get('cmd')) route(Q.get('cmd'));
  if (Q.get('test') === '1') runTests();
}, 900);

