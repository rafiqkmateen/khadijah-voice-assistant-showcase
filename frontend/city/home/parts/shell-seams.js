// The seams: the few names card-system.js still calls that the old 3D scene, rings and layout file
// used to answer. Loaded early on purpose, because card-system.js uses `debatePanel` at its top level.
// Everything else the shell does lives in the shell-*.js files after cards.js; the hooks below only hand over to them (each one is
// looked up when it runs, never at load, so this file may sit early). Owns: debatePanel.

const debatePanel = must('debate-panel');

// The camera and the right column no longer exist: the shell docks the Great Debate beside the node list like any other card.
function fitCamera() {}
function scheduleRightColumnSync() {}
