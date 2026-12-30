"""A settings file's names, by the separation plan's rule D4: the lowest-level dotted name.

Objects are walked down to their leaves; a block in WHOLE counts as ONE setting. The parity test
(tests/test_settings_parity.py) compares the template's names with the owner's by these.
"""

# Blocks counted as ONE setting each: maps keyed by the owner's own things (team names, place and
# page names, node ids, clip names, newspaper names), so his words never have to appear as names in
# the public template; plus activities_source, which Setup fills whole (an empty block means "not
# set", first_run.py and features.py).
WHOLE = (
    "group_labels", "voice_speak_as", "activities_source", "backdrops", "node_words", "clip_slots",
    "sports_card_divisions", "local_digest_papers",
    "page_words.clip_captions", "page_words.node_replies", "page_words.node_excerpts",
    "page_words.menu_places", "page_words.local_source_labels", "page_words.node_labels",
)


def names(block, prefix=""):
    """{dotted name: value} at the lowest level (D4).

    An object recurses unless it is WHOLE or empty.
    """
    out = {}
    for key, value in block.items():
        name = prefix + key
        if isinstance(value, dict) and value and name not in WHOLE:
            out.update(names(value, name + "."))
        else:
            out[name] = value
    return out
