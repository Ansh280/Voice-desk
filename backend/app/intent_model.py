"""Our own model: works out which action a sentence asks for, and how sure it is.

It is trained by model/train.py and stored as plain numbers in intent_model.json, so the live app
needs no machine learning library. The same `features` function is used in training and here.
"""

import json
import math
import re
from collections import Counter
from pathlib import Path

MODEL_FILE = Path(__file__).with_name("intent_model.json")
LEVELS = {"low", "medium", "high", "urgent"}


def features(text: str) -> list[str]:
    """Splits a sentence into words, word pairs and word pieces.

    Ticket numbers become "num" and priorities become "level", because which number or priority
    it is says nothing about the action.
    """
    text = text.lower().replace("’", "'").replace("#", " number ")
    words = []
    for word in re.findall(r"[a-z']+|\d+", text):
        words.append("num" if word.isdigit() else "level" if word in LEVELS else word)
    pairs = zip(["<start>", *words], [*words, "<end>"])
    pieces = [
        f"piece:{padded[i:i + 4]}"
        for word in words
        if len(word) > 3
        for padded in [f" {word} "]
        for i in range(len(padded) - 3)
    ]
    return [f"word:{w}" for w in words] + [f"pair:{a} {b}" for a, b in pairs] + pieces


class IntentModel:
    def __init__(self, data: dict):
        self.labels: list[str] = data["labels"]
        self.bias: list[float] = data["bias"]
        self.min_confidence: float = data["min_confidence"]
        # feature name -> [how rare it is, then one weight per label]
        self.weights: dict[str, list[float]] = data["weights"]

    @classmethod
    def load(cls, path: Path = MODEL_FILE) -> "IntentModel":
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def predict(self, text: str) -> tuple[str, float]:
        """Returns the most likely label and its confidence, from 0 to 1."""
        counts = Counter(f for f in features(text) if f in self.weights)
        values = {f: (1 + math.log(n)) * self.weights[f][0] for f, n in counts.items()}
        length = math.sqrt(sum(v * v for v in values.values())) or 1.0

        scores = list(self.bias)
        for feature, value in values.items():
            for i, weight in enumerate(self.weights[feature][1:]):
                scores[i] += weight * value / length

        # Softmax turns the scores into probabilities that add up to 1.
        top = max(scores)
        odds = [math.exp(score - top) for score in scores]
        best = odds.index(max(odds))
        return self.labels[best], odds[best] / sum(odds)
