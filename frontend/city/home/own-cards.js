// Cards from your own tools folder: adds window.OWN_CARDS (template-config.js, cleaned by the server in util/tool_cards.py)
// to the page's nodes. Loaded before template.js, so the page's setup shapes these nodes like its own, and before app.js.
// A card whose id is already on the page is skipped; one whose section the page does not have is skipped with a console
// warning. Without cards this file changes nothing.
'use strict';
(function () {
  const cards = Array.isArray(window.OWN_CARDS) ? window.OWN_CARDS : [];
  if (!cards.length || typeof GRAPH === 'undefined' || typeof GROUP_SECTIONS === 'undefined') return;
  const LEAVE_OUT = new Set(['section', 'after', 'links', 'account', 'group']);
  const has = id => GRAPH.nodes.some(n => n.id === id);

  cards.forEach(card => {
    if (!card || typeof card.id !== 'string' || !card.id || has(card.id)) return;
    const section = GROUP_SECTIONS.find(s => s.id === card.section);
    if (!section) { console.warn('Own card ' + card.id + ' skipped: this page has no section ' + String(card.section)); return; }
    const node = {};
    Object.keys(card).forEach(k => { if (!LEAVE_OUT.has(k)) node[k] = card[k]; });
    if (node.logo == null) delete node.logo;
    node.group = section.group;
    // after the node it names, else after the last node of its section, else at the end
    let at = card.after ? GRAPH.nodes.findIndex(n => n.id === card.after) : -1;
    if (at < 0) GRAPH.nodes.forEach((n, i) => { if (n.group === section.group) at = i; });
    GRAPH.nodes.splice(at < 0 ? GRAPH.nodes.length : at + 1, 0, node);
    if (!Array.isArray(GRAPH.links)) return;
    (Array.isArray(card.links) ? card.links : []).forEach(other => {
      if (typeof other === 'string' && other !== card.id && has(other)) GRAPH.links.push({ source: other, target: card.id });
    });
  });
})();

// What was said (or typed) names a card from your own tools folder that is on the page: the id of that card, else ''.
// A card answers to the parts of its own label (split at +, &, / and the word "and"; lower case; apostrophes left out;
// parts of four letters or more), each matched as whole words, so "Garden + Pond's Notes" answers to "garden", "pond's notes"
// and "ponds notes". The usage cards of the other AIs (type aiusage) come from the program, not a tools folder: they are left
// to the page's own routes. Read at call time, so a card the setup took off the page answers to nothing.
function ownCardSpoken(said) {
  const cards = Array.isArray(window.OWN_CARDS) ? window.OWN_CARDS : [];
  if (typeof GRAPH === 'undefined' || !GRAPH || !Array.isArray(GRAPH.nodes)) return '';
  const plain = s => String(s == null ? '' : s).toLowerCase().replace(/['\u2019]/g, '');
  const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const text = plain(said);
  for (const card of cards) {
    if (!card || card.type === 'aiusage' || typeof card.id !== 'string' || typeof card.label !== 'string') continue;
    if (!GRAPH.nodes.some(n => n.id === card.id)) continue;
    const parts = plain(card.label).split(/[+&/]|\band\b/).map(p => p.trim().replace(/\s+/g, ' '))
      .filter(p => (p.match(/[a-z]/g) || []).length >= 4);
    if (parts.some(p => new RegExp('(^|[^a-z0-9])' + esc(p) + '($|[^a-z0-9])').test(text))) return card.id;
  }
  return '';
}
