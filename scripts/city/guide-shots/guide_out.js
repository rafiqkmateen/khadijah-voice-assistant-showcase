// Where shoot_guide.mjs saves the guide pictures: <personal folder>\guide\images\city (his full guide lives in his folder;
// docs\guide is the public one). An outdir on the command line still wins. No personal folder and no outdir: stop, never docs.
// The personal folder is found the way util\personal.py root() finds it (keep the two the same): for the running program,
// KHADIJAH_PERSONAL_DIR when set ("" = none), else none in test mode (KHADIJAH_TEST_MODE=1); else config\personal.json
// "personal_dir", an absolute path (no %var% is expanded). A switch that cannot be followed or a missing folder stops.
// Nothing here makes a folder. Purpose: one tested place for the folder choice. Owner: maintainer. Version 1.0.0, 2026-12-15.
// Run alone: node scripts\city\guide-shots\guide_out.js [outdir] [name ...]   prints the folder, or the reason and exit 2.
// A plain .js (an ES module by its import lines) so tests can run it: it starts no browser, server or network.
import { existsSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const INSTALL = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
export const NAME = /^[a-z-]+$/; // a picture name; anything else first on the command line is an outdir

const isAbs = v => (process.platform === 'win32' ? /^[a-zA-Z]:[\\/]|^[\\/]{2}[^\\/]/.test(v) : path.isAbsolute(v));
const isDir = p => { try { return statSync(p).isDirectory(); } catch { return false; } };
const same = (a, b) => path.resolve(a).toLowerCase() === path.resolve(b).toLowerCase();
const norm = p => { const n = path.normalize(p); return n.length > path.parse(n).root.length ? n.replace(/[\\/]+$/, '') : n; };

// The personal folder of the program in `folder`, or '' when it has none (util\personal.py root()).
export function personalRoot(folder, env = process.env, install = INSTALL) {
  folder = path.resolve(folder);
  if (same(folder, install)) {
    if (env.KHADIJAH_PERSONAL_DIR !== undefined) {
      const raw = env.KHADIJAH_PERSONAL_DIR.trim();
      if (raw && !isAbs(raw)) throw new Error(`KHADIJAH_PERSONAL_DIR must be an absolute folder, got "${raw}"`);
      if (raw && !isDir(raw)) throw new Error(`the personal folder is missing: ${raw} (it is never made here)`);
      return raw ? norm(raw) : '';
    }
    if ((env.KHADIJAH_TEST_MODE || '') === '1') return '';
  }
  const sw = path.join(folder, 'config', 'personal.json');
  if (!existsSync(sw)) return '';
  let data;
  try { data = JSON.parse(readFileSync(sw, 'utf8').replace(/^﻿/, '')); }
  catch (e) { throw new Error(`${sw} cannot be read: ${e.name}`); }
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error(`${sw} does not hold a settings object`);
  const value = typeof data.personal_dir === 'string' ? data.personal_dir.trim() : '';
  if (!value || !isAbs(value)) throw new Error(`${sw} has no absolute "personal_dir"`);
  if (!isDir(value)) throw new Error(`the personal folder is missing: ${norm(value)} (it is never made here)`);
  return norm(value);
}

// The folder the pictures go to, for the command-line arguments `args` (process.argv.slice(2)).
export function chooseOut(args, folder = INSTALL, env = process.env, install = INSTALL) {
  if (args[0] && !NAME.test(args[0])) return args[0];
  const mine = personalRoot(folder, env, install);
  if (!mine) throw new Error('No personal folder, so nowhere to save his guide pictures (never docs\\guide, the public one). '
    + 'Name it in config\\personal.json ("personal_dir"), or give an outdir first on the command line.');
  return path.join(mine, 'guide', 'images', 'city');
}

if (import.meta.main) { // run alone, not imported
  try { console.log(chooseOut(process.argv.slice(2))); }
  catch (e) { console.error('Stopped: ' + e.message); process.exit(2); }
}
