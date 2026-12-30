// The wheel and the scrolling keys reach the step (#steps, laid out by fit-setup.css) wherever the mouse or the focus is: over the
// empty sides, the button row and the foot, and right after the page opens. What scrolls by itself (the step, a menu or a foot
// too tall for its room) keeps its own wheel and keys, and a typing box outside the step keeps its keys. The focus never moves.
'use strict';
(() => {
  const steps = document.getElementById('steps'), still = matchMedia('(prefers-reduced-motion:reduce)');
  let aim = 0, last = -1000;
  // is there something round this element that scrolls up and down by itself?
  const own = e => {
    for (; e && e !== document.body && e.nodeType === 1; e = e.parentElement) {
      if (e === steps) return true;
      if (e.scrollHeight > e.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(e).overflowY)) return true;
    }
    return false;
  };
  // turns that follow one another quickly add up, though the step is still gliding to where the one before sent it
  const by = (px, glide) => {
    const now = performance.now(), from = now - last < 150 ? aim : steps.scrollTop;
    aim = Math.max(0, Math.min(steps.scrollHeight - steps.clientHeight, from + px)); last = now;
    steps.scrollTo({ top: aim, behavior: glide && !still.matches ? 'smooth' : 'instant' });
  };
  document.addEventListener('wheel', e => {
    if (e.defaultPrevented || e.ctrlKey || e.shiftKey || !e.deltaY || own(e.target)) return; // Ctrl zooms, Shift goes sideways
    const px = e.deltaY * (e.deltaMode === 1 ? 20 : e.deltaMode === 2 ? steps.clientHeight : 1);
    by(px, Math.abs(px) >= 50); // a wheel's notch glides; a touchpad's many small moves do so by themselves
  }, { passive: true });
  document.addEventListener('keydown', e => {
    if (e.defaultPrevented || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
    const t = e.target, page = steps.clientHeight * .875;
    if (own(t) || t.isContentEditable || /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName)) return;
    const px = { PageDown: page, PageUp: -page, ArrowDown: 40, ArrowUp: -40, Home: -steps.scrollHeight, End: steps.scrollHeight }[e.key];
    if (px) { e.preventDefault(); by(px, true); }
  });
})();
