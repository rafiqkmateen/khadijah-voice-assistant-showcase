"""Run the sorter beside a current rule and record both answers; change nothing.

The caller keeps using the rule (R-SRT-12 to R-SRT-15). This module only writes one line per text
to a log file. It never raises.
"""

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path

QUESTION = "emergency"  # R-SRT-16: is this headline an acute emergency for people in Springfield?
TIMEOUT_SECONDS = 0.2  # R-SRT-14
_MODEL_FILE = Path(__file__).resolve().parent.parent / "data" / "sorter" / "emergency.joblib"

log = logging.getLogger("assistant.sorter")
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sorter-shadow")
_cached = {}
_recorded = set()  # what this run has already written, so a refresh does not repeat a line


def _default_model():
    """Load the saved model once; None when there is none yet."""
    if "model" not in _cached:
        try:
            from sorter.core import load_model

            _cached["model"] = load_model(_MODEL_FILE) if _MODEL_FILE.exists() else None
        except Exception as exc:  # noqa: BLE001 - never break the caller
            log.warning("sorter trial: no model: %s", str(exc)[:160])
            _cached["model"] = None
    return _cached["model"]


def _ask(model, text):
    """Return (answer, confidence); the answer is yes, no, unsure, error or timeout."""
    if model is None:
        return "error", None
    future = _pool.submit(model.ask, text)
    try:
        got = future.result(timeout=TIMEOUT_SECONDS)
        return got.answer, round(float(got.confidence), 4)
    except FutureTimeout:
        future.cancel()
        return "timeout", None
    except Exception:  # noqa: BLE001 - the rule's answer stands
        return "error", None


def record(texts, rule, *, log_path, model=None, source="news"):
    """Append one line per text: the rule's answer, the sorter's answer and its confidence.

    `rule` is the current rule: a function from text to True or False. For source "whatsapp"
    the text itself is never written (R-SRT-13). Nothing here can raise or change what is shown.
    """
    try:
        model = model if model is not None else _default_model()
        path = Path(log_path)
        rows = []
        for text in texts or []:
            text = str(text or "")
            key = (str(path), source, text)
            if key in _recorded:  # one line per headline, not one per refresh
                continue
            _recorded.add(key)
            try:
                rule_answer = "yes" if rule(text) else "no"
            except Exception:  # noqa: BLE001
                rule_answer = "error"
            sorter_answer, confidence = _ask(model, text)
            row = {"t": round(time.time(), 1), "question": QUESTION, "source": source,
                   "rule": rule_answer, "sorter": sorter_answer, "confidence": confidence}
            if source != "whatsapp":
                row["headline"] = text[:300]
            rows.append(json.dumps(row, ensure_ascii=False))
        if rows:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as handle:
                handle.write("\n".join(rows) + "\n")
    except Exception as exc:  # noqa: BLE001
        log.warning("sorter trial: could not record: %s", str(exc)[:160])
