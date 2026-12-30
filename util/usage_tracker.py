"""Token/cost accumulator for every model in llm.PRICES, persisted to claude_usage.json so totals survive restarts.

record() is called after every model call by the llm/client.py wrapper. Prices (USD per million tokens) live in
llm/client.py; a request pays the price of its day, and what is counted is never priced again.
A model with no price row is skipped with one console line, never silently billed at a wrong rate.
Claude's prompt-cache reads/writes pay their own prices (llm.client.CACHE_PRICES) and count towards
the length of a prompt, which sets the rate of a model in llm.LONG_PROMPT_PRICES; they are not in
the tokens saved or shown.

"total" keeps adding every model, as it always has. Since the AI section job
(docs/project/ai-section-spec.md, G10 and K1) the file also keeps a "split": from its "since"
day, Claude's and Gemini's turns apart, and "before", the total saved until that day, when both
were counted together. The split is made at the first save after the update. Before that save
rewrites a file that has no split, the old file is copied beside it (USAGE_FILE +
".bak-before-split"); if that copy cannot be made, the file is left exactly as it was. Loading
never writes anything.

"more_ais" keeps ChatGPT, Grok, DeepSeek and Muse apart in the same way ({"since": the day of
the first turn of any of them, ai id: totals}). Before the first save that adds it rewrites a
file without it, the old file is copied beside it (USAGE_FILE + ".bak-before-more-ais").

The file is never written over, or counted as empty, while it is there but cannot be read. Until it
was read whole, or a record was written, what is counted is kept apart in memory, and each record(),
stats() and, while something waits, save_waiting() reads the file once more, with no second try:

- Whole: what was counted is added to it once, and saved with the next reply or health round.
- Held by another program: nothing is written, and stats() gives no totals. (Held later, after a
  good read, stats() gives the right ones from memory.)
- Damaged: what can be read is kept. A broken figure of "total" becomes the sum of the parts that
  can be read, which is the least it can be. A broken "split" or "more_ais" starts again today; with
  both broken the split has no "before", for the four others' part of it cannot be told. stats()
  shows these figures with what was counted. The next reply copies the damaged file beside it
  (USAGE_FILE + ".damaged-copy") and saves them; if either fails, the next reply or health round
  tries again.

Once it was read or saved, another program may still put it back or change it while she runs. So
each record(), stats() and save_waiting() that has something to save looks at its figures again (not
its bytes: the layout and "updated" do not count). When they are not the ones she last read or
saved, the file's figures are taken, and only what was counted since is added to them, once; the
console says so. Before the next save writes over such a file it is copied beside it (USAGE_FILE +
".changed-copy", with the date and time when that name holds something else); without that copy
nothing is written. A file that is then held, gone or damaged gives no figures: hers stand. Not
covered: a change between the last look and the move of the new file into place, thousandths of a
second as a rule, and a few seconds when the first save of a spell is refused at first.

Only the first reply of a spell of refused saves waits for the file (ten tries, util/jsonfile.py).
While replies wait in memory each new one makes one try, and so does the health round about every
15 seconds (save_waiting()); a refusal is told on the console once, until a save works again. STOP,
RESTART and Ctrl+C make one more. If that is refused too, or cannot be made because a reply is
being counted at that moment, or the assistant ends in another way before a try worked, those
replies are not in the saved total yet. They stand beside it (USAGE_FILE + ".waiting", written after
each refused try) and are added at her next start. Each such part has an id, which the save that
holds it names in "added", so that a part whose file could not be removed is not added twice.

A damaged record that another program has open is one it is still writing: it counts as held.

An odd usage figure in a reply counts as 0; the rest of that reply is counted (_counted). The clients
in llm hand on the figures as the company sent them: this file is the one place that checks them.

The file is in the project's logs folder. A test run with its own data folder
(KHADIJAH_DATA_DIR) keeps it in that folder; nothing is copied or moved between the two.
"""

import contextlib
import json
import logging
import math
import os
import re
import threading
import time
import uuid
from datetime import datetime

import llm
from llm.openai_style import MODELS as MORE_MODELS
from util import run_mode
from util.jsonfile import write_atomic, write_json

log = logging.getLogger("assistant.usage")

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # this file lives in util\, the logs folder is at the project root


def usage_file(project_root, own_data):
    """Return where the totals are kept: the project's logs, or a test run's own data folder."""
    if own_data:
        return os.path.join(own_data, "claude_usage.json")
    return os.path.join(project_root, "logs", "claude_usage.json")


USAGE_FILE = usage_file(PROJECT_ROOT, run_mode.data_dir(PROJECT_ROOT, ""))
BACKUP_SUFFIX = ".bak-before-split"
MORE_BACKUP_SUFFIX = ".bak-before-more-ais"
DAMAGED_SUFFIX = ".damaged-copy"
CHANGED_SUFFIX = ".changed-copy"
WAITING_SUFFIX = ".waiting"
# What a card says in the place of its figures while stats() has none.
UNREAD_NOTE = "The saved count cannot be read just now. Open this card again in a moment."
MOST_TOKENS = 10**12  # far above any reply; a larger figure is odd
FAMILIES = ("claude", "gemini")  # a model's family is the start of its id ("claude-haiku-...")
MORE_AIS = tuple(MORE_MODELS)  # chatgpt, grok, deepseek, muse (llm/openai_style.py)
_NUMBER_TEXT = re.compile(r"[0-9]+(\.[0-9]+)?(e[+-]?[0-9]+)?", re.IGNORECASE)
_AI_OF_MODEL = {model: ai for ai, model in MORE_MODELS.items()}
_unpriced_seen = set()
_odd_seen = set()  # (model, what was odd) already named

_lock = threading.Lock()
_zero = {"input_tokens": 0, "output_tokens": 0, "turns": 0, "usd": 0.0}
_total = dict(_zero)
_session = dict(_zero)
# {"since": "YYYY-MM-DD", "before": totals or None, "claude": totals, "gemini": totals}
_split = None
_more = None  # {"since": "YYYY-MM-DD", ai id: totals} from the first turn of one of the four
# False until the saved file was read whole, or a record was written: the figures above are then
# only what was counted meanwhile, still to be added to the file's.
_settled = False
_told = None  # what the console was told last: the file is "held", or "damaged"
_refusal_told = False  # whether the console was told of a refused save, until one works again
_last_copy = ("", b"")  # the last backup made: its path, and the bytes in it
# The day of the first reply that no save holds yet, or "": the next save then tries only once.
_waiting = ""
_known = None  # the file's (total, split, more_ais) as she last read or saved them, once settled
_writing = None  # the same of a save not known to have worked: cut off after the move it is hers
_changed = False  # the file holds another program's figures: it is copied before it is written
# What was counted and is in no saved total yet, kept beside the record (USAGE_FILE + ".waiting"):
_left = None  # the parts an earlier run left there, until they are added; None: not read yet
_part_ids = []  # the ids of the parts in that file now
_aside = None  # the part this run put there last, without its id
_started = time.time()


def _open_record():
    """Open the saved file once: its bytes, None when there is none. OSError when it is held."""
    try:
        with open(USAGE_FILE, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def _in_use():
    """Whether another program has the saved file open: Windows then refuses to move it."""
    try:
        os.replace(USAGE_FILE, USAGE_FILE)
    except PermissionError:
        return True
    except OSError:
        return False
    return False


def _number(figure):
    """Return a saved figure as a number, or None when it is no finite number of 0 or more.

    Text that is plainly such a number ("98", "11.0") counts as one; true and false do not.
    """
    try:
        if isinstance(figure, str) and _NUMBER_TEXT.fullmatch(figure):
            figure = int(figure) if figure.isdigit() else float(figure)
        if isinstance(figure, bool) or not isinstance(figure, (int, float)):
            return None
        return figure if math.isfinite(figure) and figure >= 0 else None
    except (OverflowError, ValueError):  # a whole number too large to count dollars with
        return None


def _is_day(since):
    """Whether a saved "since" is a day, as the cards read it."""
    try:
        return isinstance(since, str) and bool(datetime.strptime(since, "%Y-%m-%d"))
    except ValueError:
        return False


def _block(saved):
    """Return a saved block's four figures, or None when one is missing or broken."""
    figures = {k: _number(saved.get(k)) if isinstance(saved, dict) else None for k in _zero}
    if None in figures.values():
        return None
    return {k: type(zero)(figures[k]) for k, zero in _zero.items()}


def _sum(blocks):
    """Add up every figure that can be read in the saved blocks."""
    blocks = [b for b in blocks if isinstance(b, dict)]
    return {k: sum((type(zero)(_number(b.get(k)) or 0) for b in blocks), zero)
            for k, zero in _zero.items()}


def _read_split(saved):
    """Return the saved split, or None when a part of it is broken."""
    if not isinstance(saved, dict) or not _is_day(saved.get("since")):
        return None
    split = {"since": saved["since"], "before": None}
    parts = FAMILIES if saved.get("before") is None else ("before", *FAMILIES)
    split.update({part: _block(saved.get(part)) for part in parts})
    return None if any(split[part] is None for part in parts) else split


def _read_more(saved):
    """Return the saved "more_ais", an AI not known here included, or None when it is broken."""
    if not isinstance(saved, dict) or not _is_day(saved.get("since")):
        return None
    more = {"since": saved["since"], **{ai: dict(_zero) for ai in MORE_AIS}}
    more.update({ai: _block(block) for ai, block in saved.items() if ai != "since"})
    return None if None in more.values() else more


def _read_record(raw):
    """Return (total, split, more_ais, damaged) from the saved file's bytes. Never raises.

    A group the file does not have is None, and that is no damage: older files have none.
    """
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError):  # not text, not JSON, or nested too deep
        data = None
    if not isinstance(data, dict):
        return dict(_zero), None, None, True
    saved = {name: data[name] if isinstance(data.get(name), dict) else {}
             for name in ("total", "split", "more_ais")}
    others = _sum(saved["more_ais"].values())
    least = _sum([*saved["split"].values(), others])
    figures = {k: _number(saved["total"].get(k)) for k in _zero}
    damaged = None in figures.values()
    total = {k: least[k] if figures[k] is None else type(zero)(figures[k])
             for k, zero in _zero.items()}
    more = _read_more(data["more_ais"]) if "more_ais" in data else None
    if more is None and "more_ais" in data:
        damaged, more, others = True, _new_more(), None  # their part of the total is not known
    split = _read_split(data["split"]) if "split" in data else None
    if split is None and ("split" in data or others is None):
        damaged, split = True, _new_split(total, others)
    return total, split, more, damaged


def _new_more():
    """Return the "more_ais" block as it starts: today, every AI at zero."""
    more = {"since": time.strftime("%Y-%m-%d")}
    more.update({ai: dict(_zero) for ai in MORE_AIS})
    return more


def _load():
    """Start from the saved file. Never writes any file."""
    global _split, _more, _settled, _waiting, _changed, _left, _part_ids, _aside
    with _lock:
        _total.update(_zero)
        _split = _more = None
        _settled = _changed = False
        _waiting, _left, _part_ids, _aside = "", None, [], None
        _settle()


def _settle():
    """Read the saved file once more: (it can be read, its damaged bytes).

    The caller holds _lock. When it is settled, only another program's change is taken. A whole file
    is settled here: what was counted without it is added. A damaged one is settled by _save() only;
    until then its bytes are returned, else None. With no file yet, what was counted stays as it is.
    """
    if _settled:
        _take_changed()
        return True, None
    try:
        raw = _open_record()
        if raw is not None and _read_record(raw)[3] and _in_use():
            raise PermissionError("another program is still writing it")
        _read_left()
    except OSError as e:
        _tell("held", f"cannot be read now ({type(e).__name__}); nothing is written to it until "
                      "it can")
        return False, None
    _add_left(raw or b"")
    if raw is not None:
        *figures, damaged = _with_counted(raw)
        if damaged:
            _tell("damaged", "is damaged; what can be read is kept, and the file is copied "
                             "before it is written")
            return True, raw
        _keep(*figures, _read_record(raw)[:3])
    _tell(None)
    return True, None


def _read_left():
    """Read, once, the parts an earlier run left beside the record. OSError when they are held."""
    global _left, _part_ids
    if _left is not None:
        return
    try:
        with open(USAGE_FILE + WAITING_SUFFIX, "rb") as f:
            found = json.loads(f.read().decode("utf-8"))
    except (FileNotFoundError, ValueError, RecursionError):
        found = []
    parts = []
    for part in found if isinstance(found, list) else []:
        if isinstance(part, dict) and isinstance(part.get("id"), str) and part["id"]:
            total, split, more = _block(part.get("total")), part.get("split"), part.get("more_ais")
            if total is not None:
                parts.append({"id": part["id"], "total": total, "split": _read_split(split),
                              "more_ais": _read_more(more)})
    _left, _part_ids = parts, [part["id"] for part in parts]


def _add_left(raw):
    """Count what an earlier run left, but for a part the record (its bytes) names as added."""
    global _split, _more, _left, _waiting
    for part in _left:
        if part["id"].encode("utf-8") in raw:
            continue
        _merge(_total, part["total"])
        split, more = part["split"], part["more_ais"]
        if split:
            _split = _split or {**_new_split(_zero, None), "since": split["since"]}
            _split["since"] = min(_split["since"], split["since"])
            for family in FAMILIES:
                _merge(_split[family], split[family])
        if more:
            _more = _more or {**_new_more(), "since": more["since"]}
            _more["since"] = min(_more["since"], more["since"])
            for ai in MORE_AIS:
                _merge(_more[ai], more[ai])
        _waiting = _waiting or (split or more or {"since": time.strftime("%Y-%m-%d")})["since"]
    _left = []


def _put_aside():
    """Keep what no saved total holds beside the record, for her next start. The caller holds _lock.

    One try, and nothing is waited for; when it is refused, the next reply or health round tries.
    """
    global _part_ids, _aside
    total, split, more = _total, _split, _more
    if _settled:
        total = _less(_total, _known[0])
        split = _unsaved(_split, _known[1], FAMILIES)
        more = _unsaved(_more, _known[2], MORE_AIS)
    # a difference of two sums can lie a hair below zero, which reads back as no figure
    part = {"total": {k: max(zero, total[k]) for k, zero in _zero.items()}}
    for name, group in (("split", split), ("more_ais", more)):
        part[name] = group and {
            k: {f: max(zero, block[f]) for f, zero in _zero.items()} if isinstance(block, dict)
            else block for k, block in group.items()}
    part = json.loads(json.dumps(part))
    if not part["total"]["turns"] or part == _aside:
        return
    try:
        _read_left()
        parts = [*_left, {"id": uuid.uuid4().hex, **part}]
        write_json(USAGE_FILE + WAITING_SUFFIX, parts, tries=1)
    except OSError as e:
        _tell_refused(f"error: {type(e).__name__}")
        return
    _part_ids, _aside = [p["id"] for p in parts], part


def _drop_aside():
    """Remove the parts beside the record, once it holds them. Left behind, they stay named in it."""
    global _part_ids, _aside
    _aside = None
    if _part_ids:
        with contextlib.suppress(PermissionError):
            with contextlib.suppress(FileNotFoundError):
                os.unlink(USAGE_FILE + WAITING_SUFFIX)
            _part_ids = []


def _take_changed():
    """Take the file's figures when another program changed them since she last read or saved it.

    What was counted since then goes on top, once. A file that is held, gone or damaged changes
    nothing: her own figures stand. The caller holds _lock and has not added its reply yet.
    """
    global _split, _more, _known, _changed
    try:
        raw = _open_record()
    except OSError:
        return
    *found, damaged = _read_record(raw or b"")
    if damaged or tuple(found) == _known:
        return
    if tuple(found) != _writing:
        total, split, more = _known
        print(f"  usage file was changed by another program; its figures are taken (her own were "
              f"{total['turns']} turns, ${total['usd']:.2f})", flush=True)
        _total.update(_less(_total, total))
        _split, _more = _unsaved(_split, split, FAMILIES), _unsaved(_more, more, MORE_AIS)
        _keep(*_with_counted(raw)[:3], None)
        _changed = True
    _known = tuple(found)


def _less(block, saved):
    """Return a block's four figures without those of the saved one."""
    return {k: block[k] - saved[k] for k in _zero}


def _unsaved(group, saved, names):
    """Return what was counted in a group since the last save, or None when that is nothing."""
    if group is None:
        return None
    blocks = {n: _less(group[n], saved[n] if saved else _zero) for n in names}
    counted = any(block["turns"] for block in blocks.values())
    return {"since": _waiting if saved else group["since"], **blocks} if counted else None


def _tell(state, line=""):
    """Say on the console, once, that the file is held or damaged."""
    global _told
    if line and state != _told:
        print(f"  usage file {line}", flush=True)
    _told = state


def _tell_refused(line):
    """Say on the console that a save was refused: once, until a save works again."""
    global _refusal_told
    if not _refusal_told:
        print(f"  usage file {line}", flush=True)
    _refusal_told = True


def _keep(total, split, more, known):
    """Take these figures as the whole count; `known` is what the file holds, read from its bytes."""
    global _split, _more, _settled, _known, _writing
    _total.update(total)
    _split, _more, _settled, _known = split, more, True, known
    _writing = None


def _with_counted(raw):
    """Return _read_record() of the file's bytes with what was counted without it on top."""
    total, split, more, damaged = _read_record(raw)
    if _split is not None:  # replies were counted meanwhile
        if split is None:
            split = {**_new_split(total, _others(more)), "since": _split["since"]}
        if damaged:  # a group that starts again holds what was counted meanwhile too
            split["since"] = min(split["since"], _split["since"])
        for family in FAMILIES:
            _merge(split[family], _split[family])
    if _more is not None:
        more = more or {**_new_more(), "since": _more["since"]}
        if damaged:
            more["since"] = min(more["since"], _more["since"])
        for ai in MORE_AIS:
            _merge(more[ai], _more[ai])
    _merge(total, _total)
    return total, split, more, damaged


def _figures(damaged):
    """Return (total, split, more_ais) as they stand, on top of a damaged file's when given."""
    return (_total, _split, _more) if damaged is None else _with_counted(damaged)[:3]


def _merge(block, counted):
    """Add the four figures of `counted` to a block."""
    for k in _zero:
        block[k] += counted[k]


def _others(more):
    """Return the part of the total that is not Claude's or Gemini's."""
    return _sum((more or {}).values())


def _family(model):
    """'claude' or 'gemini' by the model id's start, else None (counted in the total only)."""
    name = str(model or "").lower()
    return next((f for f in FAMILIES if name.startswith(f)), None)


def _new_split(total, others):
    """The split as it starts: today, with everything saved until now as "before".

    "before" is Claude's and Gemini's together, so `others`, the four others' part, is not in it.
    With `others` None, a part that cannot be told, there is no "before".
    """
    before = {k: max(zero, total[k] - others[k]) if others else zero for k, zero in _zero.items()}
    return {
        "since": time.strftime("%Y-%m-%d"),
        "before": before if before["turns"] else None,
        "claude": dict(_zero),
        "gemini": dict(_zero),
    }


def _backed_up(damaged, tries=None):
    """True when the file on disk may be rewritten; `damaged` is what _settle() gave of it.

    That is when it is whole, hers and of the shape written now, it is not there, or its bytes are
    now copied to the backup beside it. False when the copy could not be made, or the file cannot be
    read or is not as it was read for this save (then nothing is written). `tries` is write_atomic's.
    """
    global _last_copy
    try:
        old = _open_record()
    except OSError as e:
        _tell_refused(f"error: {type(e).__name__}")
        return False
    if old is None:
        return True
    if not _settled and old != damaged:  # it came or changed since: the next reply reads it
        return False
    total, split, more, broken = _read_record(old)
    if _settled and not broken and (total, split, more) != _known:
        return False  # changed since the look: the next try takes it
    if broken and _in_use():  # another program is still writing it
        _tell_refused("is being written by another program")
        return False
    if broken:
        backup = USAGE_FILE + DAMAGED_SUFFIX
    elif split is None:
        backup = USAGE_FILE + BACKUP_SUFFIX
    elif _more is not None and more is None:
        backup = USAGE_FILE + MORE_BACKUP_SUFFIX  # the first save that adds "more_ais"
    elif _changed:
        backup = USAGE_FILE + CHANGED_SUFFIX
    else:
        return True
    try:
        made, held = _last_copy
        if made.startswith(backup) and held == old and os.path.isfile(made):
            return True  # copied before a save that then failed
        if os.path.isfile(backup):
            with open(backup, "rb") as f:
                if f.read() == old:
                    return True
            backup += time.strftime("-%Y%m%d-%H%M%S")  # a copy of something else: keep it too
        if os.path.exists(backup):
            raise IsADirectoryError(backup)
        write_atomic(backup, old, "wb", tries=tries)
        _last_copy = (backup, old)
        return True
    except OSError as e:
        _tell_refused(f"backup failed ({type(e).__name__}); the file was not rewritten")
        return False


def _save(damaged, tries=None):
    """Write the figures, on top of a damaged file's when its bytes are given.

    Only when that is done are they the whole count; until then nothing kept in memory changes.
    `tries` is write_atomic's: with 1 nothing is waited for.
    """
    global _waiting, _refusal_told, _changed, _writing
    total, split, more = _figures(damaged)
    if split is None:  # an older record was put back, and no reply of Claude or Gemini waits
        split = _new_split(total, _others(more))
    try:
        if not _backed_up(damaged, tries):
            return
        data = {"total": total, "updated": time.strftime("%Y-%m-%d %H:%M:%S"), "split": split}
        if more is not None:
            data["more_ais"] = more
        if _part_ids:
            data["added"] = _part_ids
        _writing = _read_record(json.dumps(data).encode("utf-8"))[:3]  # as it will read back
        write_json(USAGE_FILE, data, indent=2, tries=tries)
    except OSError as e:
        _tell_refused(f"error: {type(e).__name__}")
        return
    except BaseException:  # cut off: a first save that is in place already is not added again
        with contextlib.suppress(OSError):
            if not _settled and _read_record(_open_record() or b"")[:3] == _writing:
                _keep(total, split, more, _writing)
        raise
    _keep(total, split, more, _writing)
    _refusal_told = _changed = False
    _waiting = ""
    _drop_aside()


def _today():
    """Return this computer's own day, "YYYY-MM-DD": the day whose price a request pays."""
    return time.strftime("%Y-%m-%d")


def _add(acc, inp, out, usd):
    acc["input_tokens"] += inp
    acc["output_tokens"] += out
    acc["turns"] += 1
    acc["usd"] += usd


def reply_figure(value):
    """Return one usage figure of a reply as a whole number, or None when it is odd or missing.

    Odd is anything but a number from 0 to MOST_TOKENS, given as a number or as text. This is the
    one rule for such a figure: what it turns away is not counted, and not printed as it came.
    """
    try:
        number = -1 if isinstance(value, bool) else int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if 0 <= number <= MOST_TOKENS else None


def _counted(model, usage, name):
    """Return one usage figure of a reply; an odd one counts as 0 and is named once, never raised.

    None or absent is 0 (record() names a missing input or output figure).
    """
    value = getattr(usage, name, None)
    if value is None:
        return 0
    number = reply_figure(value)
    if number is None:
        _tell_odd(model, f"odd {name} figure")
        return 0
    return number


def _tell_odd(model, what):
    """Say on the console, once for each model, what was odd in its reply."""
    if (model, what) not in _odd_seen:
        _odd_seen.add((model, what))
        print(f"  [usage_tracker] {what} in a reply of model {model!r}; counted as 0.", flush=True)


def record(model, usage):
    """Add one turn at the model's price of today (llm.price_on), or from llm.LONG_PROMPT_PRICES
    when the prompt is long enough. Claude's cached tokens add their own price to the dollars, and
    nothing to the tokens. A reply with no usage block, or with something else in its place, is a
    turn with no tokens. Today is the day the reply comes in, on this computer's clock: around
    midnight on the day a price changes, a request can be counted at the other price."""
    global _split, _more, _waiting
    price = llm.price_on(model, _today())
    if price is None:
        if model not in _unpriced_seen:
            _unpriced_seen.add(model)
            print(f"  [usage_tracker] no price for model {model!r}; not counted. Add it to llm.PRICES.", flush=True)
        return
    names = ("input_tokens", "output_tokens")
    missing = [name for name in names if getattr(usage, name, None) is None]
    if missing:
        _tell_odd(model, f"no {missing[0]} figure" if len(missing) == 1
                  else "no input or output figures")
    inp, out = (_counted(model, usage, name) for name in names)
    out += _counted(model, usage, "thought_tokens")  # Gemini gives its thinking apart
    long_prompt = llm.LONG_PROMPT_PRICES.get(model)
    cache_price = llm.client.CACHE_PRICES.get(model)
    read = written = 0
    if long_prompt or cache_price:
        read, written = (_counted(model, usage, name) for name in
                         ("cache_read_input_tokens", "cache_creation_input_tokens"))
    if long_prompt and inp + read + written > long_prompt[0]:
        price = long_prompt[1:]
        cache_price = llm.client.LONG_PROMPT_CACHE_PRICES.get(model)
    usd = inp * price[0] / 1e6 + out * price[1] / 1e6
    if cache_price:
        # what was written is the whole; the part kept 1 hour is in it, the rest is kept 5 minutes
        hour = min(written, _counted(model, getattr(usage, "cache_creation", None),
                                     "ephemeral_1h_input_tokens"))
        usd += (read * cache_price[0] + (written - hour) * cache_price[1]
                + hour * cache_price[2]) / 1e6
    with _lock:
        readable, damaged = _settle()
        if _split is None:  # before this turn: "before" is what was saved until now
            _split = _new_split(_total, _others(_more))
        for acc in (_total, _session):
            _add(acc, inp, out, usd)
        family = _family(model)
        if family:
            _add(_split[family], inp, out, usd)
        ai = _AI_OF_MODEL.get(model)
        if ai:
            if _more is None:
                _more = _new_more()
            _add(_more[ai], inp, out, usd)
        waited = _waiting
        _waiting = waited or time.strftime("%Y-%m-%d")  # a save that fails in any way leaves it
        if readable:
            _save(damaged, 1 if waited else None)
        if _waiting:
            _put_aside()


def save_waiting():
    """Try once, without any wait, to save what a refused save left in memory.

    Each health round comes here, and the closing (last_saves() in services/killswitch.py). With
    nothing waiting no file is touched and no lock asked for.
    """
    if not _waiting:
        return
    if not _lock.acquire(blocking=False):
        log.warning("usage file: the count is in use; what waits was not saved just now")
        return
    try:
        readable, damaged = _settle() if _waiting else (False, None)
        if readable:
            _save(damaged, 1)
        if _waiting:
            _put_aside()
    finally:
        _lock.release()


def _view(acc):
    return {
        "input_tokens": acc["input_tokens"],
        "output_tokens": acc["output_tokens"],
        "total_tokens": acc["input_tokens"] + acc["output_tokens"],
        "turns": acc["turns"],
        "usd": round(acc["usd"], 6),
        "usd_per_turn": round(acc["usd"] / acc["turns"], 6) if acc["turns"] else 0.0,
    }


def _split_view(total, split, more):
    """The split as stats() shows it; before the first new save, the split it will start with."""
    split = split if split is not None else _new_split(total, _others(more))
    view = {"since": split["since"], "before": _view(split["before"]) if split["before"] else None}
    view.update({family: _view(split[family]) for family in FAMILIES})
    return view


def _more_view(more):
    """Return "more_ais" as stats() shows it; before its first turn, all at zero from today."""
    more = more if more is not None else _new_more()
    view = {"since": more["since"]}
    view.update({ai: _view(more[ai]) for ai in MORE_AIS})
    return view


def stats():
    """Return the figures for the cards. Never writes.

    While the saved file is held by another program, and was not read whole before, "cumulative",
    "split" and "more_ais" are None: what is known then is not the total.
    """
    day = _today()
    prices = {model: llm.price_on(model, day) for model in llm.PRICES}
    with _lock:
        readable, damaged = _settle()
        total, split, more = _figures(damaged)
        return {
            "model": "all",
            "pricing_per_million": {m: {"input": p[0], "output": p[1]} for m, p in prices.items()},
            "session": _view(_session),
            "cumulative": _view(total) if readable else None,
            "split": _split_view(total, split, more) if readable else None,
            "more_ais": _more_view(more) if readable else None,
            "session_started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(_started)),
        }


_load()
