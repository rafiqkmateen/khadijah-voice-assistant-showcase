// The City page script, Today and the System readout. Split from app.js by job; index.html loads it after the files before it.
'use strict';
// ---------------------------------------------------------------- Today (SPEC C21): the next calendar item, open tasks, new WhatsApp
function buildToday() {
  if (!$('today')) return; // the Today band was taken off Home (the owner 2026-11-13); the menu keeps the counts
  const d = new Date(), now = d.getHours() * 60 + d.getMinutes();
  const next = calToday().find(([a]) => +a.slice(0, 2) * 60 + +a.slice(2) > now);
  const open = TASKS.filter(t => !t[1]).length;
  const fresh = waTotal(), from = WA.filter(c => c.unread);
  $('today').innerHTML = `<div class="h">Today<span class="sample">Sample</span></div>
    <button type="button" data-tool="calendar"><b>${next ? 'Next: ' + tmShow(next[0]) + ' ' + esc(next[2]) : 'Nothing more today'}</b><span>Calendar</span></button>
    <button type="button" data-tool="tasks"><b>${open} ${open === 1 ? 'task' : 'tasks'} open</b><span>Tasks</span></button>
    <button type="button" data-tool="whatsapp"><b>${fresh ? fresh + ' new' + (from.length === 1 ? ' from ' + esc(from[0].name) : ' from ' + from.length + ' chats') : 'No new messages'}</b><span>WhatsApp</span></button>`;
  $('today').querySelectorAll('button').forEach(b => b.addEventListener('click', () => { lastActive = performance.now(); TOOLS[b.dataset.tool](); }));
}
setInterval(() => { if (cur && cur.view.home) buildToday(); }, 30000);

// ---------------------------------------------------------------- the System readout (SPEC C20), copied from her MACHINE readout
// Inside her app these come from /api/hud/machine every 5 s (hud-telemetry.js). Here they are sample numbers, marked so.
const SYS = { cpu: 18, ram: 54, gpu: 12, vram: 3.1, temp: 142, disk: 412 };
function drawSys() {
  if (window.CityBridge && CityBridge.machine && CityBridge.machine.isLive()) return; // her real numbers (bridge-machine.js) own the readout
  if (herOn) { if (!$('sysV').innerHTML) $('sysV').innerHTML = ['CPU', 'RAM', 'GPU', 'VIDEO MEM', 'TEMP', 'C: FREE'].map(n => `<span>${n}<b>--</b></span>`).join(''); return; } // hookup-D never the sample numbers with the bridges on
  const j = (v, a, lo, hi) => clamp(v + (Math.random() - .5) * a, lo, hi);
  SYS.cpu = Math.round(j(SYS.cpu, 8, 6, 34)); SYS.ram = Math.round(j(SYS.ram, 2, 50, 58)); SYS.gpu = Math.round(j(SYS.gpu, 6, 4, 26)); SYS.temp = Math.round(j(SYS.temp, 3, 134, 150));
  $('sysV').innerHTML = `<span>CPU<b>${SYS.cpu}%</b></span><span>RAM<b>${SYS.ram}%</b></span><span>GPU<b>${SYS.gpu}%</b></span><span>VIDEO MEM<b>${SYS.vram.toFixed(1)} GB</b></span><span>TEMP<b>${SYS.temp}°F</b></span><span>C: FREE<b>${SYS.disk} GB</b></span><i class="sample">Sample</i>`;
}
drawSys(); setInterval(drawSys, 5000);

