// Khadijah's hologram planet: a see-through, circuit-etched glass sphere that really turns, drawn in code.
//   kgStyleSphere(g, c, R, rgbArr, dim, now, lw, st) draws the planet body onto the page's 2D canvas. The page's planet
//   (her-planet.js) calls it with g = the planet canvas's 2D context, c = its centre, R = the planet's radius in canvas
//   pixels, rgbArr = the mood colour, dim = the brightness, now = the page loop's ms, lw = the line width (not used here) and
//   st = the planet's state (her-planet.js).
//   How   - one offscreen WebGL canvas (three.js r128, the global THREE), made lazily on the first call and kept for the page's
//           life, renders ONE full-canvas quad whose fragment shader ray-casts the sphere: for every pixel it finds the front AND
//           the back surface, looks both up in a circuit atlas baked once at start (procedural, seeded: PCB traces with 45-degree
//           jogs, buses, chips with pins, pads and vias, plus a neural net of great-circle arcs between bright nodes), and adds them
//           (the back half dimmer and softer, so it reads as depth through glass). The same shader adds the fresnel rim, the
//           outer glow, drifting scan lines, a latitude scan ring, two tilted orbit rings with real 3D cubes and beads riding them,
//           the thinking band and the fade over her words. Each call = at most one tiny draw call + one drawImage; when nothing
//           changed it is only the drawImage.
//   Turning - st.spin is the rotation angle about an axis tilted by KG_SPH_TILT_X toward us and KG_SPH_TILT_Z sideways; the
//           cubes ride the rings with st.spin too, so the page sets all speeds. Only the light pulses along the traces and the
//           scan drift keep their own small clocks.
//   States  - idle/listening: calm, slow pulses; thinking: a bright band sweeps the surface (st.band, st.bandLon) and the pulses
//           race; speaking: nodes flash and traces surge with st.voice; mic-off: dim, pulses nearly stopped; offline: grey and
//           still. Reduced motion: no flicker, no scan drift, no pulses running.
//   Safety  - never throws; no WebGL (or no THREE) = draws nothing. Only one WebGL context is ever created.
//   Second home - The City wears it in her pill's face circle as her second look (frontend/city/home/her-planet.js, R-SCR-85); it passes
//           st.zoneAx = 0, which leaves no dimmed zone (there are no words over it there).
// Every global here starts with kgSph / KG_SPH (the page shares one global scope with many scripts).

const KG_SPH_TILT_X = 0.38; // the axis leans toward us (radians)
const KG_SPH_TILT_Z = -0.2; // and sideways
const KG_SPH_SPAN = 1.55; // the offscreen picture covers +-1.55 radii (the whole 3.1R canvas)
const KG_SPH_MAX_SIDE = 1240; // offscreen side cap in pixels (the sphere is then at most ~800 px across)
const KG_SPH_FACE = 512; // one cube face of the circuit atlas, in texels (atlas 4x2 faces = 2048 x 1024)
const KG_SPH_CELL = 8; // circuit grid cell, in texels
const KG_SPH_SEED = 20261012;
const KG_SPH_ZONE_K = 0.35; // the art over her words keeps this share of its brightness
const KG_SPH_FLICKER_SLOT_MS = 90; // the rare flicker is decided per slot of this length...
const KG_SPH_FLICKER_P = 0.006; // ...with this chance (about once every 15 s)
// Per state: pulse speed (trace periods per second), pulse strength, flicker allowed, scan drift allowed.
const KG_SPH_STATES = {
    idle: { speed: 0.3, amt: 0.8, flicker: true, scan: true },
    listening: { speed: 0.36, amt: 0.9, flicker: true, scan: true },
    thinking: { speed: 1.25, amt: 1.35, flicker: true, scan: true },
    speaking: { speed: 0.55, amt: 1.0, flicker: true, scan: true },
    'mic-off': { speed: 0.05, amt: 0.35, flicker: false, scan: true },
    offline: { speed: 0, amt: 0, flicker: false, scan: false }
};
// The orbit rings: radius (R), incline toward us, lean sideways, brightness, line half-width (R).
const KG_SPH_RINGS = [
    { r: 1.36, incl: 0.27, lean: 0.3, alpha: 0.95, width: 0.0035 },
    { r: 1.24, incl: 0.4, lean: -1.08, alpha: 0.55, width: 0.0022 }
];
const KG_SPH_CUBES = [0, 2.15, 4.3]; // cube offsets (radians) on ring 0
const KG_SPH_BEADS = [1.2, 4.0]; // bead offsets on ring 1
const KG_SPH_CUBE_SIZE = 0.042; // a cube's half-size (R)

let kgSph = null; // { cv, renderer, scene, camera, mat, tex, side, lost }
let kgSphFailed = false; // true once WebGL proved unavailable: never tried again (one context for the page's life at most)
let kgSphKey = ''; // the last rendered uniforms' key
let kgSphLastNow = 0;
let kgSphWarned = false; // a failure is said once in the console, not on every redraw
let kgSphPulseT = 0; // the pulses' own clock (trace periods)
let kgSphPulseV = 0; // its eased speed
let kgSphScanT = 0; // the scan drift's clock (seconds)

// Says once in the console why the sphere could not be drawn (the page's loop must never see the error).
function kgSphWarn(e) {
    if (kgSphWarned) return;
    kgSphWarned = true;
    console.warn('Globe sphere look failed:', e && e.message);
}

// ===== The circuit atlas (baked once) =====

// A direction on cube face f as equiangular face coordinates [s, t] in -1..1 (beyond 1 = past the face's edge), or null if the
// direction is on the far side of that face. Must match kgSphUV in the shader.
function kgSphFaceST(f, x, y, z) {
    let a, u, v;
    if (f === 0) [a, u, v] = [x, -z, y];
    else if (f === 1) [a, u, v] = [-x, z, y];
    else if (f === 2) [a, u, v] = [y, x, -z];
    else if (f === 3) [a, u, v] = [-y, x, z];
    else if (f === 4) [a, u, v] = [z, x, y];
    else [a, u, v] = [-z, -x, y];
    if (a <= 0.08) return null;
    return [(Math.atan(u / a) * 4) / Math.PI, (Math.atan(v / a) * 4) / Math.PI];
}

const KG_SPH_DX = [1, 1, 0, -1, -1, -1, 0, 1];
const KG_SPH_DY = [0, 1, 1, 1, 0, -1, -1, -1];

// One trace's path on the cell grid: follows `plan` (a list of directions) if given, else makes one up (straight runs with
// 45-degree jogs and 90-degree turns, as on a printed circuit board). Stops at the margin, at a used cell or at a crossing.
function kgSphWalk(occ, N, M, x, y, d, len, rnd, plan) {
    const free = (cx, cy) => cx >= M && cy >= M && cx < N - M && cy < N - M && !occ[cy * N + cx];
    let dirs = plan;
    if (!dirs) {
        dirs = [];
        let dd = d;
        let diag = 0;
        let to = d;
        let straight = 0;
        for (let i = 0; i < len; i++) {
            if (diag > 0) {
                diag--;
                if (diag === 0) dd = to;
            } else if (straight >= 2 && rnd() < 0.2) {
                const side = rnd() < 0.5 ? 1 : -1;
                dd = (dd + side + 8) % 8;
                diag = 1 + Math.floor(rnd() * 3);
                to = rnd() < 0.6 ? (dd + side + 8) % 8 : (dd - side + 8) % 8;
                straight = 0;
            }
            dirs.push(dd);
            straight++;
        }
    }
    const pts = [[x, y]];
    for (const dd of dirs) {
        const nx = x + KG_SPH_DX[dd];
        const ny = y + KG_SPH_DY[dd];
        if (!free(nx, ny)) break;
        if (dd % 2 === 1 && occ[y * N + nx] && occ[ny * N + x]) break; // would cross a diagonal
        x = nx;
        y = ny;
        pts.push([x, y]);
    }
    return { pts, dirs };
}

function kgSphGrey(v) {
    const n = Math.max(0, Math.min(255, Math.round(v)));
    return `rgb(${n},${n},${n})`;
}

// The phase channel along a polyline (pixel points): grey = position along the trace / period, wrapping, so the shader can run
// light pulses along it.
function kgSphPhaseLine(cP, pts, w, off, period) {
    cP.lineWidth = w;
    cP.lineCap = 'round';
    let acc = 0;
    for (let i = 0; i + 1 < pts.length; i++) {
        const [ax, ay] = pts[i];
        const [bx, by] = pts[i + 1];
        const L = Math.hypot(bx - ax, by - ay);
        const n = Math.max(1, Math.ceil(L / 3));
        for (let k = 0; k < n; k++) {
            const t0 = k / n;
            const t1 = (k + 1) / n;
            const ph = (off + (acc + (L * (t0 + t1)) / 2) / period) % 1;
            cP.strokeStyle = kgSphGrey(ph * 255);
            cP.beginPath();
            cP.moveTo(ax + (bx - ax) * t0, ay + (by - ay) * t0);
            cP.lineTo(ax + (bx - ax) * t1, ay + (by - ay) * t1);
            cP.stroke();
        }
        acc += L;
    }
}

function kgSphPad(cN, x, y, kind, v) {
    cN.fillStyle = kgSphGrey(v);
    cN.strokeStyle = kgSphGrey(v);
    if (kind < 0.45) {
        cN.lineWidth = 1.4;
        cN.beginPath();
        cN.arc(x, y, 3.2, 0, Math.PI * 2);
        cN.stroke();
        cN.beginPath();
        cN.arc(x, y, 1.1, 0, Math.PI * 2);
        cN.fill();
    } else if (kind < 0.8) {
        cN.beginPath();
        cN.arc(x, y, 2.4, 0, Math.PI * 2);
        cN.fill();
    } else cN.fillRect(x - 2.6, y - 2.6, 5.2, 5.2);
}

// One cube face's printed circuit: a panel border, panel seams, chips with pins, traces (single and bus) with pads, small parts.
function kgSphCircuitFace(cT, cN, cP, rnd, F) {
    const C = KG_SPH_CELL;
    const N = F / C;
    const M = 2;
    const occ = new Uint8Array(N * N);
    const px = v => v * C + C / 2;
    const isFree = (x, y) => x >= M && y >= M && x < N - M && y < N - M && !occ[y * N + x];

    // the panel: a border inset from the face's edge and one or two seams
    cT.strokeStyle = kgSphGrey(50);
    cT.lineWidth = 1.2;
    cT.strokeRect(5.5, 5.5, F - 11, F - 11);
    const seams = 1 + Math.floor(rnd() * 2);
    for (let i = 0; i < seams; i++) {
        const at = Math.round((0.25 + rnd() * 0.5) * F) + 0.5;
        const notch = (0.2 + rnd() * 0.6) * F;
        cT.strokeStyle = kgSphGrey(60);
        cT.beginPath();
        if (rnd() < 0.5) {
            cT.moveTo(5.5, at);
            cT.lineTo(notch, at);
            cT.lineTo(notch + 14, at + 14);
            cT.lineTo(F - 5.5, at + 14);
        } else {
            cT.moveTo(at, 5.5);
            cT.lineTo(at, notch);
            cT.lineTo(at + 14, notch + 14);
            cT.lineTo(at + 14, F - 5.5);
        }
        cT.stroke();
    }

    const starts = []; // [x, y, dir, fromPin]
    // chips
    const chips = 2 + Math.floor(rnd() * 3);
    for (let i = 0; i < chips; i++) {
        const w = 3 + Math.floor(rnd() * 6);
        const h = 3 + Math.floor(rnd() * 4);
        const x0 = M + 2 + Math.floor(rnd() * (N - 2 * M - 4 - w));
        const y0 = M + 2 + Math.floor(rnd() * (N - 2 * M - 4 - h));
        let ok = true;
        for (let y = y0 - 1; y <= y0 + h && ok; y++) for (let x = x0 - 1; x <= x0 + w && ok; x++) if (occ[y * N + x]) ok = false;
        if (!ok) continue;
        for (let y = y0 - 1; y <= y0 + h; y++) for (let x = x0 - 1; x <= x0 + w; x++) occ[y * N + x] = 1;
        const X0 = x0 * C + 2;
        const Y0 = y0 * C + 2;
        const Wd = w * C - 4;
        const Hd = h * C - 4;
        cT.fillStyle = kgSphGrey(34);
        cT.fillRect(X0, Y0, Wd, Hd);
        cT.strokeStyle = kgSphGrey(235);
        cT.lineWidth = 1.5;
        cT.strokeRect(X0 + 0.5, Y0 + 0.5, Wd - 1, Hd - 1);
        cT.strokeStyle = kgSphGrey(110);
        cT.lineWidth = 1;
        cT.strokeRect(X0 + 4.5, Y0 + 4.5, Wd - 9, Hd - 9);
        cN.fillStyle = kgSphGrey(200);
        cN.beginPath();
        cN.arc(X0 + 6, Y0 + 6, 1.6, 0, Math.PI * 2);
        cN.fill();
        for (let k = 0; k < w; k++) {
            if (rnd() < 0.65) starts.push([x0 + k, y0 - 1, 6, true]);
            if (rnd() < 0.65) starts.push([x0 + k, y0 + h, 2, true]);
        }
        for (let k = 0; k < h; k++) {
            if (rnd() < 0.65) starts.push([x0 - 1, y0 + k, 4, true]);
            if (rnd() < 0.65) starts.push([x0 + w, y0 + k, 0, true]);
        }
    }
    // free traces
    for (let i = 0; i < 160; i++) {
        const x = M + Math.floor(rnd() * (N - 2 * M));
        const y = M + Math.floor(rnd() * (N - 2 * M));
        const d = rnd() < 0.85 ? Math.floor(rnd() * 4) * 2 : Math.floor(rnd() * 4) * 2 + 1;
        starts.push([x, y, d, false]);
    }

    for (const [x, y, d, pin] of starts) {
        if (!pin && !isFree(x, y)) continue;
        const len = pin ? 3 + Math.floor(rnd() * 16) : 4 + Math.floor(rnd() * 22);
        const bus = !pin && rnd() < 0.24 ? 2 + Math.floor(rnd() * 3) : 1;
        const first = kgSphWalk(occ, N, M, x, y, d, len, rnd, null);
        const perp = (d + 2) % 8;
        for (let b = 0; b < bus; b++) {
            const sx = x + KG_SPH_DX[perp] * b;
            const sy = y + KG_SPH_DY[perp] * b;
            if (b > 0 && !isFree(sx, sy)) break;
            const path = b === 0 ? first : kgSphWalk(occ, N, M, sx, sy, d, len, rnd, first.dirs);
            if (path.pts.length < 3) continue;
            for (const [cx, cy] of path.pts) occ[cy * N + cx] = 1;
            const pts = path.pts.map(([cx, cy]) => [px(cx), px(cy)]);
            const w = bus > 1 ? 1.4 : rnd() < 0.16 ? 2.6 : 1.6;
            cT.strokeStyle = kgSphGrey(170 + rnd() * 85);
            cT.lineWidth = w;
            cT.lineJoin = 'round';
            cT.lineCap = 'round';
            cT.beginPath();
            cT.moveTo(pts[0][0], pts[0][1]);
            for (let k = 1; k < pts.length; k++) cT.lineTo(pts[k][0], pts[k][1]);
            cT.stroke();
            kgSphPhaseLine(cP, pts, w + 2.2, rnd(), 90 + rnd() * 110);
            const e = pts[pts.length - 1];
            kgSphPad(cN, e[0], e[1], rnd(), 120 + rnd() * 60);
            if (!pin && rnd() < 0.55) kgSphPad(cN, pts[0][0], pts[0][1], rnd(), 100 + rnd() * 50);
        }
    }
    // small parts in the gaps
    for (let i = 0; i < 70; i++) {
        const x = M + Math.floor(rnd() * (N - 2 * M - 1));
        const y = M + Math.floor(rnd() * (N - 2 * M));
        if (!isFree(x, y) || !isFree(x + 1, y)) continue;
        occ[y * N + x] = occ[y * N + x + 1] = 1;
        cN.fillStyle = kgSphGrey(90 + rnd() * 70);
        if (rnd() < 0.5) cN.fillRect(x * C + 3, y * C + 2.5, C * 2 - 6, C - 5);
        else cN.fillRect(x * C + 2.5, y * C + 1.5, 3, C - 3);
    }
}

// The neural net laid over the circuits: jittered Fibonacci nodes on the sphere, each joined to its nearest few by great arcs.
function kgSphNetwork(rnd) {
    const n = 56;
    const pts = [];
    const golden = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < n; i++) {
        const y = 1 - (2 * (i + 0.5)) / n;
        const rr = Math.sqrt(1 - y * y);
        const th = golden * i;
        let p = [Math.cos(th) * rr + (rnd() - 0.5) * 0.18, y + (rnd() - 0.5) * 0.18, Math.sin(th) * rr + (rnd() - 0.5) * 0.18];
        const l = Math.hypot(p[0], p[1], p[2]);
        p = p.map(v => v / l);
        pts.push({ p, big: rnd() < 0.45 });
    }
    const seen = new Set();
    const edges = [];
    for (let i = 0; i < n; i++) {
        const near = [];
        for (let j = 0; j < n; j++) {
            if (j === i) continue;
            const a = pts[i].p;
            const b = pts[j].p;
            near.push([a[0] * b[0] + a[1] * b[1] + a[2] * b[2], j]);
        }
        near.sort((u, v) => v[0] - u[0]);
        const k = 2 + (rnd() < 0.5 ? 1 : 0);
        for (let m = 0; m < k; m++) {
            const [dot, j] = near[m];
            if (dot < Math.cos(0.72)) break;
            const key = i < j ? `${i}-${j}` : `${j}-${i}`;
            if (seen.has(key)) continue;
            seen.add(key);
            edges.push({ a: pts[i].p, b: pts[j].p, ang: Math.acos(Math.min(1, dot)), off: rnd() });
        }
    }
    return { pts, edges };
}

function kgSphNetFace(cW, cN, cP, net, f, F) {
    const toPx = st => [(st[0] * 0.5 + 0.5) * F, (0.5 - st[1] * 0.5) * F];
    cW.strokeStyle = kgSphGrey(255);
    cW.lineWidth = 1.7;
    cW.lineCap = 'round';
    for (const e of net.edges) {
        const steps = Math.max(2, Math.ceil(e.ang / 0.008));
        const sinA = Math.sin(e.ang);
        let run = [];
        const flush = () => {
            if (run.length > 1) {
                cW.beginPath();
                cW.moveTo(run[0][0], run[0][1]);
                for (let k = 1; k < run.length; k++) cW.lineTo(run[k][0], run[k][1]);
                cW.stroke();
                // phase: by angle along the arc, so it runs on seamlessly across faces
                cP.lineWidth = 3.4;
                for (let k = 0; k + 1 < run.length; k++) {
                    const ph = (e.off + run[k][2] / 0.3) % 1;
                    cP.strokeStyle = kgSphGrey(ph * 255);
                    cP.beginPath();
                    cP.moveTo(run[k][0], run[k][1]);
                    cP.lineTo(run[k + 1][0], run[k + 1][1]);
                    cP.stroke();
                }
            }
            run = [];
        };
        for (let k = 0; k <= steps; k++) {
            const t = k / steps;
            const wa = Math.sin((1 - t) * e.ang) / sinA;
            const wb = Math.sin(t * e.ang) / sinA;
            const st = kgSphFaceST(f, e.a[0] * wa + e.b[0] * wb, e.a[1] * wa + e.b[1] * wb, e.a[2] * wa + e.b[2] * wb);
            if (!st || Math.abs(st[0]) > 1.12 || Math.abs(st[1]) > 1.12) {
                flush();
                continue;
            }
            const q = toPx(st);
            run.push([q[0], q[1], t * e.ang]);
        }
        flush();
    }
    for (const node of net.pts) {
        const st = kgSphFaceST(f, node.p[0], node.p[1], node.p[2]);
        if (!st || Math.abs(st[0]) > 1.1 || Math.abs(st[1]) > 1.1) continue;
        const [x, y] = toPx(st);
        const r = node.big ? 7 : 4.5;
        cN.strokeStyle = kgSphGrey(255);
        cN.fillStyle = kgSphGrey(255);
        cN.lineWidth = node.big ? 1.8 : 1.4;
        cN.beginPath();
        cN.arc(x, y, r, 0, Math.PI * 2);
        cN.stroke();
        cN.beginPath();
        cN.arc(x, y, node.big ? 3.2 : 2.2, 0, Math.PI * 2);
        cN.fill();
        if (node.big) {
            cW.fillStyle = kgSphGrey(70);
            cW.beginPath();
            cW.arc(x, y, r + 5, 0, Math.PI * 2);
            cW.fill();
        }
    }
}

// The atlas: 4x2 faces of F texels (two slots unused), RGBA = traces, nodes/pads, pulse phase, neural net.
function kgSphBuildAtlas() {
    const F = KG_SPH_FACE;
    const W = F * 4;
    const H = F * 2;
    const data = new Uint8Array(W * H * 4);
    const mk = () => {
        const cv = document.createElement('canvas');
        cv.width = cv.height = F;
        return cv.getContext('2d', { willReadFrequently: true });
    };
    const cT = mk();
    const cN = mk();
    const cP = mk();
    const cW = mk();
    const rnd = seededRandom(KG_SPH_SEED);
    const net = kgSphNetwork(rnd);
    for (let f = 0; f < 6; f++) {
        for (const ctx of [cT, cN, cP, cW]) {
            ctx.fillStyle = '#000';
            ctx.fillRect(0, 0, F, F);
        }
        kgSphCircuitFace(cT, cN, cP, rnd, F);
        kgSphNetFace(cW, cN, cP, net, f, F);
        const t = cT.getImageData(0, 0, F, F).data;
        const n = cN.getImageData(0, 0, F, F).data;
        const p = cP.getImageData(0, 0, F, F).data;
        const w = cW.getImageData(0, 0, F, F).data;
        const ox = (f % 4) * F;
        const oy = Math.floor(f / 4) * F;
        for (let y = 0; y < F; y++) {
            let o = ((oy + y) * W + ox) * 4;
            let i = y * F * 4;
            for (let x = 0; x < F; x++, o += 4, i += 4) {
                data[o] = t[i];
                data[o + 1] = n[i];
                data[o + 2] = p[i];
                data[o + 3] = w[i];
            }
        }
    }
    return { data, W, H };
}

// ===== The shader =====

const KG_SPH_VERT = `
uniform float uSpan;
varying vec2 vQ;
void main() {
    vQ = position.xy * uSpan;
    gl_Position = vec4(position.xy, 0.0, 1.0);
}`;

const KG_SPH_FRAG = `
precision highp float;
#define KG_PI 3.14159265
uniform sampler2D uAtlas;
uniform mat3 uObj;
uniform mat3 uTilt;
uniform vec3 uCol;
uniform vec3 uAcc;
uniform vec3 uDeep;
uniform float uDim;
uniform float uPx;
uniform float uPulseT;
uniform float uPulseAmt;
uniform float uBand;
uniform float uBandLon;
uniform float uVoice;
uniform float uScanT;
uniform float uScanOn;
uniform float uFlicker;
uniform float uGlitch;
uniform vec2 uZone;
uniform vec4 uRingInv[2];
uniform vec4 uRingZ[2];
uniform vec3 uCubeP[3];
uniform mat3 uCubeM[3];
uniform float uCubeS;
uniform vec3 uBead[2];
varying vec2 vQ;

vec2 kgSphUV(vec3 d) {
    vec3 a = abs(d);
    float f;
    vec2 uv;
    if (a.x >= a.y && a.x >= a.z) {
        if (d.x > 0.0) { f = 0.0; uv = vec2(-d.z, d.y) / a.x; } else { f = 1.0; uv = vec2(d.z, d.y) / a.x; }
    } else if (a.y >= a.z) {
        if (d.y > 0.0) { f = 2.0; uv = vec2(d.x, -d.z) / a.y; } else { f = 3.0; uv = vec2(d.x, d.z) / a.y; }
    } else {
        if (d.z > 0.0) { f = 4.0; uv = vec2(d.x, d.y) / a.z; } else { f = 5.0; uv = vec2(-d.x, d.y) / a.z; }
    }
    uv = clamp(atan(uv) * (4.0 / KG_PI), -0.996, 0.996);
    vec2 tile = vec2(mod(f, 4.0), floor(f / 4.0));
    return (tile + vec2(uv.x * 0.5 + 0.5, 0.5 - uv.y * 0.5)) / vec2(4.0, 2.0);
}

// thinking: a bright band at longitude uBandLon of the tilted (not turning) frame
float kgSphBandAt(vec3 t) {
    if (uBand < 0.001) return 0.0;
    float lon = atan(t.x, t.z);
    float d = abs(mod(lon - uBandLon + KG_PI, 2.0 * KG_PI) - KG_PI);
    return uBand * (exp(-d * d / 0.0015) + 0.45 * exp(-d * d / 0.03));
}

// the scan ring: one latitude of the tilted frame that glides slowly from pole to pole
float kgSphScanRing(vec3 t) {
    float y = sin(uScanT * 0.33) * 0.9;
    float d = (t.y - y) / 0.01;
    return exp(-d * d) + 0.18 * exp(-d * d * 0.02);
}

// the surface at object-space direction o: traces, pads, net, glow, travelling pulses
vec3 kgSphSurface(vec3 o, float bias, float lift) {
    vec2 uv = kgSphUV(o);
    vec4 s = texture2D(uAtlas, uv, bias);
    vec4 h = texture2D(uAtlas, uv, bias + 2.2);
    vec4 w = texture2D(uAtlas, uv, bias + 4.4);
    float head = fract(s.b - uPulseT);
    float pulse = (pow(head, 12.0) + 0.25 * pow(head, 3.0)) * uPulseAmt * (1.0 + lift);
    float flash = uVoice * pow(0.5 + 0.5 * sin(dot(o, vec3(9.0, 13.0, 7.0)) * 2.0 + uPulseT * 9.0), 3.0);
    float big = smoothstep(0.8, 1.0, s.g);
    vec3 col = uCol * (s.r * 0.62 * (1.0 + lift) + s.a * 0.6 + h.r * 1.0 + h.a * 0.8 + w.r * 0.5 + w.a * 0.5)
             + uAcc * (s.g * (0.6 + 0.6 * lift) + big * (2.4 + 3.4 * flash) + h.g * (0.9 + 2.6 * flash) + w.g * (3.2 + 3.4 * flash));
    col += mix(uAcc, vec3(1.0), 0.6) * pulse * (s.r + s.a) * 1.7;
    return col;
}

vec3 kgSphRing(vec2 q, float r, vec4 inv, vec4 zr, float width) {
    vec2 ab = vec2(inv.x * q.x + inv.y * q.y, inv.z * q.x + inv.w * q.y);
    float rho = length(ab) + 1e-5;
    vec2 grad = vec2(ab.x * inv.x + ab.y * inv.z, ab.x * inv.y + ab.y * inv.w) / rho;
    float d = abs(rho - zr.z) / max(length(grad), 1e-3);
    float a = atan(ab.y, ab.x);
    float z = cos(a) * zr.x + sin(a) * zr.y;
    float behind = smoothstep(0.0, -0.08, z) * (1.0 - smoothstep(0.96, 1.04, r));
    float k = mix(1.0, 0.3, behind) * (0.7 + 0.3 * z);
    float wd = width + uPx * 0.8;
    float core = exp(-d * d / (wd * wd));
    float glow = exp(-d * d / (wd * wd * 30.0));
    return mix(uCol, vec3(1.0), 0.35) * (core * 0.95 + glow * 0.3) * zr.w * k;
}

vec3 kgSphCube(vec2 q, vec3 c, mat3 m, float s, float r) {
    vec3 o = m * (vec3(q, 4.0) - c);
    vec3 d = m * vec3(0.0, 0.0, -1.0);
    vec3 id = 1.0 / (d + vec3(1e-6));
    vec3 t1 = (-vec3(s) - o) * id;
    vec3 t2 = (vec3(s) - o) * id;
    vec3 tn = min(t1, t2);
    vec3 tx = max(t1, t2);
    float tN = max(max(tn.x, tn.y), tn.z);
    float tF = min(min(tx.x, tx.y), tx.z);
    vec2 dc = q - c.xy;
    float halo = exp(-dot(dc, dc) / (s * s * 9.0)) * 0.22;
    float behind = (c.z < 0.0 && length(c.xy) < 1.0) ? 0.4 : 1.0;
    vec3 tint = mix(uCol, vec3(1.0), 0.45);
    if (tF < tN) return tint * halo * behind;
    vec3 h = abs((o + d * tN) / s);
    vec3 hb = abs((o + d * tF) / s);
    float ew = 1.6 * uPx / s;
    float m1 = max(h.x, max(h.y, h.z));
    float e2 = h.x + h.y + h.z - m1 - min(h.x, min(h.y, h.z));
    float m1b = max(hb.x, max(hb.y, hb.z));
    float e2b = hb.x + hb.y + hb.z - m1b - min(hb.x, min(hb.y, hb.z));
    vec3 hs = (o + d * tN) / s;
    vec3 n = step(vec3(m1 - 1e-4), h) * sign(hs);
    float lit = 0.22 + 0.5 * max(0.0, dot(n, m * normalize(vec3(-0.45, 0.65, 0.6))));
    float edge = smoothstep(1.0 - ew, 1.0, e2);
    float edgeB = smoothstep(1.0 - ew, 1.0, e2b);
    return tint * (lit * 0.55 + edge * 1.5 + edgeB * 0.45 + halo) * behind;
}

void main() {
    vec2 q = vQ;
    q.x += uGlitch * sin(q.y * 40.0);
    float r = length(q);
    vec3 col = vec3(0.0);

    // fine screen scan lines (drifting) and one soft beam gliding down
    float period = max(3.0 * uPx, 0.016);
    float sl = 0.8 + 0.2 * (0.5 + 0.5 * cos(6.2831853 * (q.y / period + uScanT * 0.6)));
    float yb = 1.45 - mod(uScanT * 0.16, 3.4);
    float beam = exp(-pow((q.y - yb) / 0.06, 2.0)) * uScanOn;

    if (r < 1.0) {
        float zf = sqrt(max(0.0, 1.0 - r * r));
        vec3 pf = vec3(q, zf);
        vec3 pb = vec3(q, -zf);
        vec3 tf = uTilt * pf;
        vec3 tb = uTilt * pb;
        float bf = kgSphBandAt(tf);
        float bb = kgSphBandAt(tb);
        vec3 front = kgSphSurface(uObj * pf, 0.0, bf * 2.2 + beam * 1.2);
        vec3 back = kgSphSurface(uObj * pb, 1.4, bb * 1.6);
        float fres = 1.0 - zf;
        // the near half sharp and bright, the far half soft and dim behind the glass
        col += front * (0.75 + 0.5 * fres) * (1.0 + bf * 1.6 + beam * 0.8);
        col += back * 0.26 * (1.0 + bb);
        col += uCol * (kgSphScanRing(tf) * 0.55 + kgSphScanRing(tb) * 0.18) * uScanOn;
        col += mix(uCol, vec3(1.0), 0.3) * (bf * 0.3 + bb * 0.08);
        col *= sl;
        // the glass: a faint body that thickens toward the rim, then the fresnel rim
        col += uDeep * (0.05 + 0.25 * pow(fres, 2.0));
        col += mix(uCol, vec3(1.0), 0.25) * (pow(fres, 3.0) * 0.55 + pow(fres, 9.0) * 0.9);
        col += uCol * beam * 0.06;
        // a soft glass highlight up and to the left
        vec3 nrm = pf;
        float spec = pow(max(0.0, dot(nrm, normalize(vec3(-0.45, 0.55, 0.7)))), 26.0);
        col += mix(uCol, vec3(1.0), 0.6) * spec * 0.16;
    }
    // the rim line and the outer glow (fading out well before the canvas edge)
    float rl = (r - 0.997) / (uPx * 1.3 + 0.003);
    col += mix(uCol, vec3(1.0), 0.4) * exp(-rl * rl) * 0.85;
    if (r >= 1.0) {
        float x = r - 1.0;
        float fade = 1.0 - smoothstep(1.22, 1.5, r);
        col += (uDeep * 0.35 * exp(-x * 7.0) + uCol * 0.35 * exp(-x * 28.0)) * fade * sl;
    }
    // orbit rings, the cubes and beads riding them
    col += kgSphRing(q, r, uRingInv[0], uRingZ[0], 0.0035);
    col += kgSphRing(q, r, uRingInv[1], uRingZ[1], 0.0022);
    for (int i = 0; i < 3; i++) col += kgSphCube(q, uCubeP[i], uCubeM[i], uCubeS, r);
    for (int i = 0; i < 2; i++) {
        vec2 d = q - uBead[i].xy;
        float behind = (uBead[i].z < 0.0 && length(uBead[i].xy) < 1.0) ? 0.4 : 1.0;
        float e = dot(d, d);
        col += mix(uCol, vec3(1.0), 0.6) * (exp(-e / 0.00012) + 0.35 * exp(-e / 0.0012)) * 0.5 * behind;
    }

    // her words: the art keeps a share of its brightness over them
    float zd = length(q / uZone);
    col *= ${KG_SPH_ZONE_K.toFixed(2)} + ${(1 - KG_SPH_ZONE_K).toFixed(2)} * smoothstep(0.85, 1.15, zd);
    col *= uDim * uFlicker;
    // nothing past the box
    col *= 1.0 - smoothstep(1.47, 1.54, max(abs(q.x), abs(q.y)));
    // hot spots burn toward white, then clamp; premultiplied alpha
    float mx = max(col.r, max(col.g, col.b));
    col *= (1.0 - exp(-mx * 1.2)) / max(mx, 1e-4);
    col = clamp(col + vec3(smoothstep(0.9, 2.6, mx) * 0.4), 0.0, 1.0);
    gl_FragColor = vec4(col, max(col.r, max(col.g, col.b)));
}`;

// ===== Setup (lazy, once) =====

function kgSphEnsure() {
    if (kgSph) return kgSph.lost ? null : kgSph;
    if (kgSphFailed) return null;
    if (typeof THREE === 'undefined') return null; // not loaded yet: try again next call
    kgSphFailed = true; // until it has fully worked
    const cv = document.createElement('canvas');
    cv.width = cv.height = 64;
    const attrs = {
        alpha: true,
        premultipliedAlpha: true,
        antialias: false,
        depth: false,
        stencil: false,
        preserveDrawingBuffer: true,
        powerPreference: 'low-power'
    };
    let gl = null;
    try {
        gl = cv.getContext('webgl2', attrs) || cv.getContext('webgl', attrs);
    } catch (e) {
        gl = null;
    }
    if (!gl) return null;
    try {
        const atlas = kgSphBuildAtlas();
        const renderer = new THREE.WebGLRenderer({ canvas: cv, context: gl, ...attrs });
        renderer.setPixelRatio(1);
        renderer.setClearColor(0x000000, 0);
        renderer.autoClear = true;
        const tex = new THREE.DataTexture(atlas.data, atlas.W, atlas.H, THREE.RGBAFormat, THREE.UnsignedByteType);
        tex.generateMipmaps = true;
        tex.minFilter = THREE.LinearMipmapLinearFilter;
        tex.magFilter = THREE.LinearFilter;
        tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping;
        tex.flipY = false;
        tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
        tex.needsUpdate = true;
        const v3 = () => new THREE.Vector3();
        const uniforms = {
            uAtlas: { value: tex },
            uObj: { value: new THREE.Matrix3() },
            uTilt: { value: new THREE.Matrix3() },
            uCol: { value: v3() },
            uAcc: { value: v3() },
            uDeep: { value: v3() },
            uDim: { value: 1 },
            uPx: { value: 0.003 },
            uSpan: { value: KG_SPH_SPAN },
            uPulseT: { value: 0 },
            uPulseAmt: { value: 1 },
            uBand: { value: 0 },
            uBandLon: { value: 0 },
            uVoice: { value: 0 },
            uScanT: { value: 0 },
            uScanOn: { value: 1 },
            uFlicker: { value: 1 },
            uGlitch: { value: 0 },
            uZone: { value: new THREE.Vector2(0.62, 0.36) },
            uRingInv: { value: [new THREE.Vector4(), new THREE.Vector4()] },
            uRingZ: { value: [new THREE.Vector4(), new THREE.Vector4()] },
            uCubeP: { value: [v3(), v3(), v3()] },
            uCubeM: { value: [new THREE.Matrix3(), new THREE.Matrix3(), new THREE.Matrix3()] },
            uCubeS: { value: KG_SPH_CUBE_SIZE },
            uBead: { value: [v3(), v3()] }
        };
        const mat = new THREE.ShaderMaterial({
            uniforms,
            vertexShader: KG_SPH_VERT,
            fragmentShader: KG_SPH_FRAG,
            depthTest: false,
            depthWrite: false,
            transparent: false,
            blending: THREE.NoBlending
        });
        const mesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat);
        mesh.frustumCulled = false;
        const scene = new THREE.Scene();
        scene.add(mesh);
        const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
        kgSph = { cv, renderer, scene, camera, mat, tex, side: 0, lost: false };
        cv.addEventListener('webglcontextlost', e => {
            e.preventDefault();
            if (kgSph) kgSph.lost = true;
        });
        cv.addEventListener('webglcontextrestored', () => {
            if (!kgSph) return;
            kgSph.lost = false;
            kgSph.tex.needsUpdate = true;
            kgSphKey = '';
        });
        kgSphFailed = false;
        return kgSph;
    } catch (e) {
        kgSphWarn(e);
        kgSph = null;
        return null;
    }
}

// ===== Small maths =====

// 3x3 row-major products and rotations
function kgSphMul(a, b) {
    const o = new Array(9);
    for (let i = 0; i < 3; i++)
        for (let j = 0; j < 3; j++) o[i * 3 + j] = a[i * 3] * b[j] + a[i * 3 + 1] * b[3 + j] + a[i * 3 + 2] * b[6 + j];
    return o;
}
function kgSphT(a) {
    return [a[0], a[3], a[6], a[1], a[4], a[7], a[2], a[5], a[8]];
}
function kgSphRx(t) {
    const c = Math.cos(t);
    const s = Math.sin(t);
    return [1, 0, 0, 0, c, -s, 0, s, c];
}
function kgSphRy(t) {
    const c = Math.cos(t);
    const s = Math.sin(t);
    return [c, 0, s, 0, 1, 0, -s, 0, c];
}
function kgSphRz(t) {
    const c = Math.cos(t);
    const s = Math.sin(t);
    return [c, -s, 0, s, c, 0, 0, 0, 1];
}
function kgSphApply(m, v) {
    return [m[0] * v[0] + m[1] * v[1] + m[2] * v[2], m[3] * v[0] + m[4] * v[1] + m[5] * v[2], m[6] * v[0] + m[7] * v[1] + m[8] * v[2]];
}

// a hue turn (Rodrigues about the grey axis) for the accent colour
function kgSphHue(rgb, ang) {
    const c = Math.cos(ang);
    const s = Math.sin(ang);
    const k = (1 - c) / 3;
    const r3 = Math.sqrt(1 / 3) * s;
    const m = [c + k, k - r3, k + r3, k + r3, c + k, k - r3, k - r3, k + r3, c + k];
    return kgSphApply(m, rgb).map(v => Math.max(0, Math.min(1, v)));
}

function kgSphHash(n) {
    const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
    return x - Math.floor(x);
}

// ===== The entry point =====

function kgStyleSphere(g, c, R, rgbArr, dim, now, lw, st) {
    try {
        if (!(R > 0) || !g) return;
        const k = kgSphEnsure();
        if (!k || k.lost || k.renderer.getContext().isContextLost()) return;
        const s = st || {};
        const P = KG_SPH_STATES[s.state] || KG_SPH_STATES.idle;
        const rm = !!s.reduceMotion;
        const voice = rm ? 0 : Math.max(0, Math.min(1, +s.voice || 0));
        const spin = +s.spin || 0;

        // own small clocks: the pulses (eased speed) and the scan drift
        const dt = kgSphLastNow ? Math.max(0, Math.min(0.25, (now - kgSphLastNow) / 1000)) : 0;
        kgSphLastNow = now;
        const vWant = rm ? 0 : P.speed * (s.state === 'speaking' ? 1 + 1.2 * voice : 1);
        kgSphPulseV += (vWant - kgSphPulseV) * Math.min(1, dt * 2.5);
        if (vWant === 0 && kgSphPulseV < 0.002) kgSphPulseV = 0;
        kgSphPulseT = (kgSphPulseT + kgSphPulseV * dt) % 64;
        const scanOn = !rm && P.scan;
        if (scanOn) kgSphScanT = (kgSphScanT + dt * (s.state === 'mic-off' ? 0.35 : 1)) % 6000;

        // the rare flicker (with a hair of sideways glitch)
        let flicker = 1;
        let glitch = 0;
        if (!rm && P.flicker) {
            const slot = Math.floor(now / KG_SPH_FLICKER_SLOT_MS);
            if (kgSphHash(slot) < KG_SPH_FLICKER_P) {
                flicker = 0.7 + 0.15 * kgSphHash(slot + 7);
                glitch = 0.004;
            }
        }

        // size the offscreen picture to the globe
        const side = Math.max(64, Math.min(KG_SPH_MAX_SIDE, Math.round(2 * KG_SPH_SPAN * R)));
        if (side !== k.side) {
            k.renderer.setSize(side, side, false);
            k.side = side;
            kgSphKey = '';
        }

        const col = [0, 1, 2].map(i => Math.max(0, Math.min(255, +rgbArr[i] || 0)) / 255);
        const amt = P.amt * (s.state === 'speaking' ? 1 + 0.8 * voice : 1) * (rm ? 0.6 : 1);
        const noZone = s.zoneAx === 0; // The City's pill has no words over the planet (frontend/city/home/her-planet.js): nothing is dimmed
        const zax = noZone ? 0.001 : Math.max(0.2, +s.zoneAx || 0.62);
        const zay = noZone ? 0.001 : Math.max(0.15, +s.zoneAy || 0.36);
        const band = rm ? 0 : Math.max(0, Math.min(1, +s.band || 0));
        const bandLon = +s.bandLon || 0;
        const key = [
            side,
            col.map(v => v.toFixed(3)).join(','),
            (+dim || 1).toFixed(3),
            spin.toFixed(5),
            kgSphPulseT.toFixed(4),
            kgSphScanT.toFixed(3),
            amt.toFixed(3),
            band.toFixed(3),
            bandLon.toFixed(4),
            voice.toFixed(3),
            flicker,
            zax.toFixed(3),
            zay.toFixed(3)
        ].join('|');

        if (key !== kgSphKey) {
            kgSphKey = key;
            const u = k.mat.uniforms;
            // view -> object: undo the tilt, then the turn
            const T = kgSphMul(kgSphRz(KG_SPH_TILT_Z), kgSphRx(KG_SPH_TILT_X));
            const Tt = kgSphT(T);
            const O = kgSphMul(kgSphT(kgSphRy(spin)), Tt);
            u.uObj.value.set(...O);
            u.uTilt.value.set(...Tt);
            u.uCol.value.set(col[0], col[1], col[2]);
            const acc = kgSphHue(col, 0.32).map(v => v * 0.55 + 0.45);
            u.uAcc.value.set(acc[0], acc[1], acc[2]);
            u.uDeep.value.set(Math.pow(col[0], 1.8), Math.pow(col[1], 1.8), Math.pow(col[2], 1.8));
            u.uDim.value = Math.max(0.2, Math.min(2, +dim || 1));
            u.uPx.value = (2 * KG_SPH_SPAN) / side;
            u.uPulseT.value = kgSphPulseT;
            u.uPulseAmt.value = amt;
            u.uBand.value = band;
            u.uBandLon.value = bandLon;
            u.uVoice.value = voice;
            u.uScanT.value = kgSphScanT;
            u.uScanOn.value = scanOn ? 1 : 0.4;
            u.uFlicker.value = flicker;
            u.uGlitch.value = glitch;
            u.uZone.value.set(zax, zay);

            // the rings (a slow wobble with the turn) and what rides them
            const ringBasis = KG_SPH_RINGS.map((ring, i) => {
                const lean = ring.lean + (i === 0 ? 0.05 : -0.04) * Math.sin(spin);
                const M = kgSphMul(kgSphRz(lean), kgSphRx(ring.incl));
                const U = kgSphApply(M, [1, 0, 0]);
                const V = kgSphApply(M, [0, 0, 1]);
                const det = U[0] * V[1] - V[0] * U[1];
                u.uRingInv.value[i].set(V[1] / det, -V[0] / det, -U[1] / det, U[0] / det);
                u.uRingZ.value[i].set(U[2], V[2], ring.r, ring.alpha);
                return { U, V, r: ring.r };
            });
            const onRing = (b, a) => [0, 1, 2].map(j => b.r * (Math.cos(a) * b.U[j] + Math.sin(a) * b.V[j]));
            KG_SPH_CUBES.forEach((off, i) => {
                const p = onRing(ringBasis[0], spin + off);
                u.uCubeP.value[i].set(p[0], p[1], p[2]);
                const Rm = kgSphMul(kgSphRy(spin * 3 + i * 1.3), kgSphRx(spin * 2 + 0.6 + i));
                u.uCubeM.value[i].set(...kgSphT(Rm));
            });
            KG_SPH_BEADS.forEach((off, i) => {
                const p = onRing(ringBasis[1], -spin + off);
                u.uBead.value[i].set(p[0], p[1], p[2]);
            });
            k.renderer.render(k.scene, k.camera);
        }
        const S = 2 * KG_SPH_SPAN * R;
        g.drawImage(k.cv, c - S / 2, c - S / 2, S, S);
    } catch (e) {
        kgSphWarn(e); // never throw into the page's loop
    }
}
