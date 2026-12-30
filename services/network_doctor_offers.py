"""Network Doctor fix offers and undos: keep only whole entries for the fixes the tool can make or put back
(R-NDR-21, R-NDR-22, R-NDR-27)."""

# The only fixes the tool can make (R-NDR-22).
FIX_NAMES = ("name-cache", "proxy", "power-saving", "public-dns", "renew-address", "reset-adapter")
# The fixes the tool can put back; clearing the name cache saves nothing, power saving's undo is never
# shown (his word, 2026-11-17), and a new address or a switched adapter has nothing to put back (R-NDR-34).
UNDO_NAMES = ("proxy", "public-dns")


def _whole(raw, names):
    """Give the whole entries (name, title, now, after, needs_admin) for these names, in the tool's order."""
    if not isinstance(raw, list):
        return []
    entries = []
    for item in raw:
        if not isinstance(item, dict) or item.get("name") not in names:
            continue
        words = [item.get(key) for key in ("title", "now", "after")]
        if not all(isinstance(w, str) and w.strip() for w in words):
            continue
        title, now, after = (w.strip() for w in words)
        entries.append(
            {
                "name": item["name"],
                "title": title,
                "now": now,
                "after": after,
                "needs_admin": item.get("needs_admin") is True,
            }
        )
    return entries


def clean_offers(raw):
    """Give the whole offers for the six known fixes, in the tool's order; drop every other thing."""
    return _whole(raw, FIX_NAMES)


def clean_undos(raw, offered=()):
    """Give the whole undo entries for the fixes the tool can put back; drop every other thing, and any fix
    offered in the same check, so one fix is never shown both to do and to undo (R-NDR-29)."""
    return [u for u in _whole(raw, UNDO_NAMES) if u["name"] not in offered]
