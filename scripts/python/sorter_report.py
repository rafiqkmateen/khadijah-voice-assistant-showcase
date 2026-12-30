r"""Train the first sorter questions on the labeled headlines and judge them (R-SRT-08 to 11, 16).

Reads `data/sorter/examples.jsonl` (made by hand; the data folder is not tracked by Git), trains
a model for each question on the training headlines, scores it on the held-back headlines next to
the Cartagena digest's current word list, saves the models and writes `data/sorter/report.txt`.

Run: .venv\\Scripts\\python.exe scripts\\python\\sorter_report.py
"""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from sorter import YesNo, may_replace, overlap, save_model, train  # noqa: E402

DATA = ROOT / "data" / "sorter"
QUESTIONS = {
    # question name -> labels that mean "yes" (E = emergency, S = water or power cut)
    "emergency": {"E"},
    "cut": {"S"},
}
MIN_HELD_BACK = 95  # the 95th-percentile time is the 95th of these


def load_examples():
    """Return the labeled headlines as a list of dicts, each with its line number in the file."""
    lines = (DATA / "examples.jsonl").read_text(encoding="utf-8").splitlines()
    return [{**json.loads(text), "line": n} for n, text in enumerate(lines, 1) if text]


def current_rule():
    """Return the digest's present alert test, the thing the sorter has to beat."""
    from services.cartagena_digest import is_alert, record_words

    words = record_words().alerts  # read once, not for each headline
    return lambda title: is_alert(title, words)


def counts(predicted, actual):
    """Return (caught, false alarms, missed, right) for yes/no predictions."""
    caught = sum(p and a for p, a in zip(predicted, actual))
    false_alarms = sum(p and not a for p, a in zip(predicted, actual))
    missed = sum(a and not p for p, a in zip(predicted, actual))
    right = sum(p == a for p, a in zip(predicted, actual))
    return caught, false_alarms, missed, right


def line(name, predicted, actual):
    """Return one report line for a yes/no test."""
    caught, false_alarms, missed, right = counts(predicted, actual)
    return (f"  {name:<22} right {right}/{len(actual)} ({right / len(actual):.1%})   "
            f"caught {caught}   false alarms {false_alarms}   missed {missed}")


def where(rows, headline):
    """Return the numbers of the file's lines on which the headline stands, as text."""
    return ", ".join(str(r["line"]) for r in rows if overlap([r["title"]], [headline]))


def finish(out, faults) -> int:
    """Write and show the report, faults last; return 0, or 1 when there is a fault."""
    if faults:
        out += ["", *(f"NOT GOOD: {fault}" for fault in faults)]
    text = "\n".join(out)
    (DATA / "report.txt").write_text(text + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    return 1 if faults else 0


def main() -> int:
    """Train, judge, save and report; return 0, or 1 when the scores cannot be trusted.

    That is when a headline is in both batches, or when too few are held back to judge at all.
    """
    rows = load_examples()
    train_rows = [r for r in rows if r["set"] == "train"]
    test_rows = [r for r in rows if r["set"] == "test"]
    out = [
        "Sorter report",
        f"Headlines: {len(train_rows)} to train, {len(test_rows)} held back.",
        "",
    ]

    shared = overlap([r["title"] for r in train_rows], [r["title"] for r in test_rows])
    out.append(f"Headlines in both batches: {len(shared)} (must be 0).")
    out += [
        f"  {text}: to train on line {where(train_rows, text)}, "
        f"held back on line {where(test_rows, text)}"
        for text in shared
    ]
    faults = []
    if shared:
        faults.append(f"{len(shared)} in both batches, which can make the scores look better than "
                      "they are. Take each out of one batch (lines above) and run this again.")
    if len(test_rows) < MIN_HELD_BACK:
        faults.append(f"{len(test_rows)} held back, {MIN_HELD_BACK} needed: too few to judge. "
                      "No model was trained or saved.")
        return finish(out, faults)
    for name, yes_labels in QUESTIONS.items():
        kinds = {r["label"] in yes_labels for r in train_rows}
        if len(kinds) < 2:
            faults.append(f"the headlines to train on hold no two kinds of answer for {name}: "
                          "both a yes and a no are needed. No model was trained or saved.")
    if any("no two kinds" in fault for fault in faults):
        return finish(out, faults)
    rule = current_rule()
    rule_says = [bool(rule(r["title"])) for r in test_rows]
    models, answers = {}, {}
    for name, yes_labels in QUESTIONS.items():
        question = YesNo(name)
        labels = ["yes" if r["label"] in yes_labels else "no" for r in train_rows]
        model = train(question, [r["title"] for r in train_rows], labels)
        test_labels = ["yes" if r["label"] in yes_labels else "no" for r in test_rows]
        result = model.record([r["title"] for r in test_rows], test_labels)
        models[name] = model
        asked = [model.ask(r["title"]) for r in test_rows]
        answers[name] = asked
        truth = [lab == "yes" for lab in test_labels]
        says_yes = [a.probabilities["yes"] >= 0.5 for a in asked]
        unsure = sum(a.confidence < question.threshold for a in asked)
        times = []
        for r in test_rows[:100]:
            start = time.perf_counter()
            model.ask(r["title"])
            times.append(time.perf_counter() - start)
        time_95 = sorted(times)[MIN_HELD_BACK - 1] * 1000
        meaning = "an emergency" if name == "emergency" else "a water or power cut"
        out += [
            "",
            f"Question: {name} (yes means: {meaning})",
            f"  positives in the held-back batch: {sum(truth)} of {len(truth)}",
            line("sorter", says_yes, truth),
        ]
        if name == "emergency":
            out.append(line("current word list", rule_says, truth))
            right_rule = sum(p == a for p, a in zip(rule_says, truth)) / len(truth)
            problems = may_replace(
                result["accuracy"], right_rule, result["examples"], result["ece"]
            )
            if shared:
                problems.append(f"{len(shared)} in both batches")
            verdict = "yes" if not problems else "NO: " + "; ".join(problems)
            out.append(f"  may it replace the word list? {verdict}")
        out += [f"  calibration error {result['ece']:.3f} (needs 0.10 or less)",
                f"  unsure on {unsure} of {len(asked)} at the {question.threshold:.0%} threshold",
                f"  95th-percentile time {time_95:.1f} ms (needs under 100)"]
        save_model(model, DATA / f"{name}.joblib")

    truth_alert = [r["label"] in ("E", "S") for r in test_rows]
    sorter_alert = [
        answers["emergency"][i].probabilities["yes"] >= 0.5
        or answers["cut"][i].probabilities["yes"] >= 0.5
        for i in range(len(test_rows))
    ]
    out += ["", "Both together: is it any kind of alert (emergency or cut)?",
            line("sorter (either yes)", sorter_alert, truth_alert),
            line("current word list", rule_says, truth_alert), ""]
    out.append("Note: every label is Claude's. A second reader differed on 5 of 20 close calls.")
    return finish(out, faults)


if __name__ == "__main__":
    sys.exit(main())
