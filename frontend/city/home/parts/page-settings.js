// ===== Page settings =====
// The page's start-up settings (GET /api/features, features.public_view()), read once when this script loads; null until
// they arrive, or when they cannot be read. The In Theaters title: config.json "cinema" names the cinema
// (features.cinema_theater()); with none set up the title names his settings file's "page_words" "theater_title"
// (window.PAGE_WORDS), else no cinema; the Coming Soon title names "page_words" "coming_soon_title" (batch 6). The cinema cards' link
// prefixes, chain name and format label (config.json "cinema_site"), their clock's time zone ("timezone") and the drone
// maps' first view ("map_center"): blank or missing, no link, the word "cinema", no format word, the computer's own
// clock and the whole world (separation plan steps 12 and 15).
let pageSettings = null;
try {
    if (typeof fetch === 'function') {
        Promise.resolve(fetch('/api/features'))
            .then(r => (r && r.ok ? r.json() : null))
            .then(v => (pageSettings = v))
            .catch(() => {});
    }
} catch (e) {
    pageSettings = null; // no settings: today's title
}
function pageWord(key) {
    const v = ((typeof globalThis !== 'undefined' && globalThis.PAGE_WORDS) || {})[key];
    return typeof v === 'string' ? v.trim() : '';
}
function cinemaTheater() {
    const name = pageSettings && pageSettings.cinema && pageSettings.cinema.theater;
    return typeof name === 'string' && name.trim() ? name.trim() : pageWord('theater_title');
}
const cinemaTitle = () => 'In Theaters' + (cinemaTheater() ? ' · ' + cinemaTheater() : '');
const comingSoonTitle = () => 'Coming Soon' + (pageWord('coming_soon_title') ? ' · ' + pageWord('coming_soon_title') : '');
function cinemaSite(key) {
    const v = pageSettings && pageSettings.cinema_site && pageSettings.cinema_site[key];
    return typeof v === 'string' ? v.trim() : '';
}
const cinemaChain = () => cinemaSite('chain_name') || 'cinema';
const cinemaLabel = () => cinemaSite('format_label');
function pageTimeZone() {
    const z = pageSettings && pageSettings.location && pageSettings.location.timezone;
    return typeof z === 'string' && z.trim() ? z.trim() : undefined;
}
function pageMapCenter() {
    const c = pageSettings && pageSettings.map_center;
    return c && typeof c.lat === 'number' && typeof c.lon === 'number' ? { lat: c.lat, lon: c.lon } : null;
}
// ===== end of page settings =====

