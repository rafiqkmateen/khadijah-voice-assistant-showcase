"""The sorter's questions, models and checks (CL-067, R-SRT-01 to 11).

A sorter answers a fixed question about a piece of text with a probability: yes or no, one of
a list, or a level on a scale. It is trained on labeled examples, runs on this laptop and makes
no network call. Code decides what to do with an answer; the sorter never acts.
"""

from __future__ import annotations

import datetime
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

VERSION = "0.1.0"
UNSURE = "unsure"
MAX_TEXT_CHARS = 2000  # longer text is cut, so one answer always takes about the same time
DEFAULT_THRESHOLD = 0.6
MIN_EXAMPLES_TO_REPLACE = 100  # R-SRT-09
MAX_CALIBRATION_ERROR = 0.10  # R-SRT-10
REQUIRED_META = ("version", "date", "accuracy", "ece", "examples")  # R-SRT-11


@dataclass(frozen=True)
class Question:
    """A fixed question: its name, its allowed options and the confidence needed to answer."""

    name: str
    options: tuple[str, ...]
    threshold: float = DEFAULT_THRESHOLD
    kind: str = "choice"

    def __post_init__(self):
        """Refuse a question that cannot be answered with distinct options."""
        if len(self.options) < 2 or len(set(self.options)) != len(self.options):
            raise ValueError("a question needs at least two different options")
        if len(self.options) > 255:
            raise ValueError("a question has at most 255 options")
        if not 0.0 <= self.threshold <= 1.0:
            raise ValueError("the threshold is a probability between 0 and 1")


def YesNo(name: str, threshold: float = DEFAULT_THRESHOLD) -> Question:  # noqa: N802
    """Return a yes or no question."""
    return Question(name, ("yes", "no"), threshold, "yes_no")


def Choice(name: str, options, threshold: float = DEFAULT_THRESHOLD) -> Question:  # noqa: N802
    """Return a pick-one question over the given options."""
    return Question(name, tuple(options), threshold, "choice")


class Score(Question):
    """A question answered on an ordered scale of 2 to 10 levels, named "1", "2" and so on."""

    def __init__(self, name: str, levels: int, threshold: float = DEFAULT_THRESHOLD):
        """Build a scale question; a scale outside 2 to 10 levels is refused."""
        if not isinstance(levels, int) or not 2 <= levels <= 10:
            raise ValueError("a scale has between 2 and 10 levels")
        super().__init__(name, tuple(str(i) for i in range(1, levels + 1)), threshold, "score")

    @property
    def levels(self) -> int:
        """Return the number of levels."""
        return len(self.options)


@dataclass(frozen=True)
class Answer:
    """One answer: the option chosen (or "unsure"), every probability and the confidence."""

    question: str
    kind: str
    answer: str
    probabilities: dict
    confidence: float
    score: float | None = None

    @property
    def unsure(self) -> bool:
        """Return True when the confidence was below the question's threshold."""
        return self.answer == UNSURE


def _clean(text) -> str:
    return str(text or "")[:MAX_TEXT_CHARS]


def _normal(text: str) -> str:
    # NFC: an accent kept as a sign of its own joins its letter, or it would split the word
    one_form = unicodedata.normalize("NFC", str(text))
    return " ".join(re.sub(r"[\W_]+", " ", one_form.casefold()).split())


def expected_calibration_error(confidences, correct, bins: int = 10) -> float:
    """Return the gap between stated confidence and how often the answer was right.

    Answers are grouped by confidence into equal bins; each bin's gap counts in proportion to
    how many answers it holds. Zero means the percentages can be taken at face value.
    """
    confidences = np.asarray(confidences, dtype=float)
    correct = np.asarray(correct, dtype=float)
    if len(confidences) == 0:
        return 0.0
    index = np.minimum((confidences * bins).astype(int), bins - 1)
    total = 0.0
    for b in range(bins):
        mask = index == b
        if mask.any():
            total += abs(correct[mask].mean() - confidences[mask].mean()) * mask.sum()
    return float(total / len(confidences))


def may_replace(sorter_accuracy, rule_accuracy, examples, ece) -> list[str]:
    """Return the reasons the sorter may not yet replace a rule (empty when it may)."""
    problems = []
    if examples < MIN_EXAMPLES_TO_REPLACE:
        problems.append(f"only {examples} held-back examples; {MIN_EXAMPLES_TO_REPLACE} needed")
    if sorter_accuracy < rule_accuracy:
        problems.append(f"accuracy {sorter_accuracy:.3f} is below the rule's {rule_accuracy:.3f}")
    if ece > MAX_CALIBRATION_ERROR:
        problems.append(f"calibration error {ece:.3f} is above {MAX_CALIBRATION_ERROR}")
    return problems


def overlap(train_texts, test_texts) -> list[str]:
    """Return the texts in both lists, ignoring case, spacing, signs and how accents are stored."""
    seen = {_normal(t) for t in train_texts}
    return sorted({_normal(t) for t in test_texts} & seen)


@dataclass
class Model:
    """A trained sorter for one question."""

    question: Question
    pipeline: object
    meta: dict = field(default_factory=dict)

    def ask(self, text) -> Answer:
        """Return the answer to this model's question about the text."""
        found = self.pipeline.predict_proba([_clean(text)])[0]
        known = dict(zip(self.pipeline.classes_, found))
        probabilities = {o: float(known.get(o, 0.0)) for o in self.question.options}
        total = sum(probabilities.values()) or 1.0
        probabilities = {o: p / total for o, p in probabilities.items()}
        best = max(probabilities, key=probabilities.get)
        confidence = probabilities[best]
        chosen = best if confidence >= self.question.threshold else UNSURE
        score = None
        if self.question.kind == "score":
            score = sum(int(o) * p for o, p in probabilities.items())
        return Answer(
            self.question.name, self.question.kind, chosen, probabilities, confidence, score
        )

    def record(self, texts, labels) -> dict:
        """Measure accuracy and calibration on held-back examples and keep them with the model."""
        picks, confidences = [], []
        for text in texts:
            answer = self.ask(text)
            picks.append(max(answer.probabilities, key=answer.probabilities.get))
            confidences.append(answer.confidence)
        right = [p == lab for p, lab in zip(picks, labels)]
        result = {
            "accuracy": float(np.mean(right)) if right else 0.0,
            "ece": expected_calibration_error(confidences, right),
            "examples": len(right),
        }
        self.meta.update(result)
        return result


def train(question: Question, texts, labels) -> Model:
    """Train a model for the question from labeled examples."""
    texts = [_clean(t) for t in texts]
    labels = [str(lab) for lab in labels]
    if len(texts) != len(labels) or not texts:
        raise ValueError("the examples and their labels must be the same, non-zero length")
    stray = sorted(set(labels) - set(question.options))
    if stray:
        raise ValueError(f"labels outside the question's options: {stray}")
    counts = [labels.count(o) for o in set(labels)]
    classifier = LogisticRegression(C=10.0, max_iter=2000)
    folds = min(5, min(counts)) if len(counts) > 1 else 0
    if folds >= 3:  # enough of each kind to learn honest percentages
        classifier = CalibratedClassifierCV(classifier, method="sigmoid", cv=folds)
    pipeline = make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True,
                        strip_accents="unicode"),
        classifier,
    )
    pipeline.fit(texts, labels)
    meta = {
        "version": VERSION,
        "date": datetime.date.today().isoformat(),
        "question": question.name,
        "trained_on": len(texts),
    }
    return Model(question, pipeline, meta)


def save_model(model: Model, path) -> None:
    """Save the model; refused until its accuracy and calibration have been recorded."""
    missing = [k for k in REQUIRED_META if k not in model.meta]
    if missing:
        raise ValueError(f"record the accuracy and calibration first; missing {missing}")
    joblib.dump({"question": model.question, "pipeline": model.pipeline, "meta": model.meta},
                Path(path))


def load_model(path) -> Model:
    """Load a model saved by `save_model`. Only load files this project wrote itself."""
    saved = joblib.load(Path(path))
    return Model(saved["question"], saved["pipeline"], saved["meta"])


class Sorter:
    """Several models side by side; each question is answered by its own model alone."""

    def __init__(self):
        """Start with no models."""
        self._models: dict[str, Model] = {}

    def add(self, model: Model) -> None:
        """Add a model under its question's name."""
        self._models[model.question.name] = model

    def ask(self, text, names) -> dict[str, Answer]:
        """Return an answer for each named question about the same text."""
        return {name: self._models[name].ask(text) for name in names}
