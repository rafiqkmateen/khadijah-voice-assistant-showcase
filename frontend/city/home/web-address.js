// What counts as a web address on this page: http or https, in any capitals, and nothing else (a script or a file never opens).
// The one copy of the rule: template.js (the person's own links) asks isWebAddress; app-click-and-talk.js (cityOpenNode) and
// parts/cards.js (openLink) ask linkOpens, so index.html loads this file before them, on every install.
'use strict';
function isWebAddress(u) { return /^https?:\/\//i.test(u || ''); }
// The same, and the browser can read it: window.open throws on one it cannot, as "https://a[.example" (R-STP-55). Asked at the
// click, and by bridge-chat.js, which tells her server that such a link cannot be opened by voice; the link stays on the page.
function linkOpens(u) { try { return isWebAddress(u) && !!new URL(u); } catch (e) { return false; } }
