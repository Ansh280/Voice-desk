"""Trains the intent model, measures it on unseen commands and writes the report.

Run from the project folder:  python model/train.py
"""

import csv
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import details, rules  # noqa: E402
from app.intent_model import MODEL_FILE, IntentModel, features  # noqa: E402

SEED = 7
COPIES = 8  # filled-in versions of each training phrase
NAMES = ["Riya", "Sam", "Priya", "Rahul Verma", "Anita", "John", "Meera Shah", "Alex", "Imran", "Sara"]
TOPICS = [
    "the failed payment", "a broken link", "the login page", "slow loading", "a missing invoice",
    "the wrong address", "password reset", "a refund request", "the mobile app crash",
    "a spelling mistake", "late delivery", "the checkout error", "duplicate orders",
]
TICKETS = ["ticket {n}", "ticket {n}", "ticket number {n}", "number {n}", "#{n}", "the {w} ticket"]
WORDS = ["login", "payment", "checkout", "invoice", "delivery", "password reset"]


def fill(phrase: str, rng: random.Random) -> str:
    def value(match):
        return {
            "t": lambda: rng.choice(TICKETS).format(n=rng.randint(1, 60), w=rng.choice(WORDS)),
            "name": lambda: rng.choice(NAMES),
            "level": lambda: rng.choice(["low", "medium", "high", "high", "urgent"]),
            "topic": lambda: rng.choice(TOPICS),
        }[match[1]]()

    return re.sub(r"\{(\w+)\}", value, phrase)


def read(name: str) -> list[dict]:
    with open(ROOT / "model" / name, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def build(strength: float):
    return make_pipeline(
        TfidfVectorizer(analyzer=features, sublinear_tf=True),
        LogisticRegression(alpha=1 / strength, max_iter=2000, class_weight="balanced"),
    )


def likely_range(right: int, total: int) -> str:
    """95% Wilson interval: how far the true score could be from this one by chance."""
    z, p = 1.96, right / total
    middle = (p + z * z / (2 * total)) / (1 + z * z / total)
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total**2)) / (1 + z * z / total)
    return f"{middle - spread:.0%} to {middle + spread:.0%}"


def share(count: int, total: int) -> str:
    return f"{count} of {total} ({count / total:.0%})"


def expected(row: dict) -> dict | None:
    if row["label"] == "unknown":
        return None
    unassign = row["label"] == "unassign"
    want = {"action": "assign" if unassign else row["label"]}
    if row["ticket_id"]:
        want["ticket_id"] = int(row["ticket_id"])
    for key in ("ticket_words", "priority", "assignee"):
        if row[key]:
            want[key] = row[key]
    return want | {"assignee": ""} if unassign else want


def outcome(row: dict, model: IntentModel | None) -> str:
    """Scores the whole command as right, wrong or passed on, without using Groq."""
    intent = rules.parse(row["text"])
    if intent is None and model:
        label, confidence = model.predict(row["text"])
        if confidence >= model.min_confidence:
            intent = details.find(label, row["text"])
    if intent is None:
        return "passed on"
    got = intent.model_dump(exclude_none=True, mode="json")
    return "right" if got == expected(row) else "wrong"


def main():
    rng = random.Random(SEED)
    phrases, tests = read("training_phrases.csv"), read("test_commands.csv")
    practice = read("practice_commands.csv")
    texts, labels, groups = [], [], []
    for group, row in enumerate(phrases):
        for text in {fill(row["phrase"], rng) for _ in range(COPIES)}:
            texts.append(text)
            labels.append(row["label"])
            groups.append(group)
    order = sorted(range(len(texts)), key=lambda i: (groups[i], texts[i]))
    texts, labels, groups = ([x[i] for i in order] for x in (texts, labels, groups))

    seen = {" ".join(features(text)) for text in texts}
    leaked = [row["text"] for row in tests if " ".join(features(row["text"])) in seen]
    if leaked:
        sys.exit(f"These test commands are also in the training data: {leaked}")

    # Choose settings using training data only.
    folds = list(
        StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(texts, labels, groups)
    )
    truth = np.array(labels)
    best = None
    for strength in (1, 3, 10, 30):
        chances = cross_val_predict(
            build(strength), texts, labels, cv=folds, method="predict_proba"
        )
        guesses = np.array(sorted(set(labels)))[chances.argmax(axis=1)]
        score = (guesses == truth).mean()
        print(f"cross-validation, strength {strength}: {score:.1%}")
        if best is None or score > best[0]:
            best = (score, strength, chances.max(axis=1), guesses)
    cv_score, strength, confidence, guesses = best

    # What reaches a person is not every guess: rules go first, and details.py rejects unclear
    # sentences. So the limit is the lowest one where 99% of what gets through has the right label.
    reaches = np.array(
        [
            rules.parse(text) is None and details.find(guess, text) is not None
            for text, guess in zip(texts, guesses)
        ]
    )
    if "--limits" in sys.argv:
        for limit in np.arange(0.30, 0.96, 0.05):
            accepted = reaches & (confidence >= limit)
            right = (guesses == truth)[accepted].mean()
            print(f"limit {limit:.2f}: acts on {accepted.sum()} of {reaches.sum()}, {right:.1%} right")
        wrong = reaches & (guesses != truth) & (confidence >= 0.5)
        for i in np.flatnonzero(wrong):
            print(f"  {texts[i]} | should be {truth[i]}, said {guesses[i]} {confidence[i]:.0%}")
        return

    for limit in np.arange(0.30, 0.96, 0.05):
        accepted = reaches & (confidence >= limit)
        if (guesses == truth)[accepted].mean() >= 0.99:
            break
    else:
        sys.exit("No confidence limit was accurate enough. Add more training phrases.")
    limit = round(float(limit), 2)

    trained = build(strength).fit(texts, labels)
    vectorizer, classifier = trained[0], trained[1]
    data = {
        "labels": classifier.classes_.tolist(),
        "min_confidence": limit,
        "bias": [round(b, 4) for b in classifier.intercept_],
        "weights": {
            name: [round(float(vectorizer.idf_[i]), 3), *(round(float(w), 3) for w in classifier.coef_[:, i])]
            for name, i in sorted(vectorizer.vocabulary_.items())
        },
    }
    MODEL_FILE.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8", newline="\n")

    model = IntentModel.load()
    # The app's own arithmetic must agree with scikit-learn.
    sample = [row["text"] for row in practice]
    for text, chance in zip(sample, trained.predict_proba(sample).max(axis=1)):
        assert abs(model.predict(text)[1] - chance) < 0.01, f"The app disagrees about: {text}"

    # Score the file the app will really use on the unseen commands.
    results = [(row, *model.predict(row["text"])) for row in tests]
    right = sum(row["label"] == label for row, label, _ in results)
    total = len(tests)
    common = Counter(row["label"] for row in tests).most_common(1)[0][1]
    only_rules = Counter(outcome(row, None) for row in tests)
    whole = Counter(outcome(row, model) for row in tests)
    practice_right = sum(row["label"] == model.predict(row["text"])[0] for row in practice)
    practice_whole = Counter(outcome(row, model) for row in practice)
    print(f"practice set: labels {share(practice_right, len(practice))}, commands {practice_whole}")
    for row in practice:
        if row["label"] not in ("unknown", "create") and outcome(row, model) != "right":
            print("  practice", outcome(row, model), "|", row["text"], "|", model.predict(row["text"]))
    if "--practice" in sys.argv:
        return

    lines = [
        "# Step 3 results: intent model",
        "",
        "Written by `model/train.py`. Do not edit by hand.",
        "",
        f"**Label accuracy on unseen commands: {share(right, total)}.** "
        f"With only {total} commands, the true figure is likely between {likely_range(right, total)}.",
        "",
        f"- Always guessing the most common label would score {common / total:.0%}.",
        f"- Cross-validation on the training phrases scored {cv_score:.0%}.",
        f"- Trained on {len(phrases)} phrases, filled in to make {len(texts)} sentences.",
        f"- Confidence limit: {limit:.0%}. Below this, the command is passed on.",
        "",
        "## Whole command, without Groq",
        "",
        "Right means the action, ticket, name and priority all match. Passed on means Groq would be",
        "asked, or the person told it wasn't understood. That is the correct result for the "
        f"{sum(row['label'] == 'unknown' for row in tests)}",
        "unknown sentences. Wrong means a wrong change would be shown, which the person can cancel.",
        "",
        "| | Right | Passed on | Wrong |",
        "|---|---|---|---|",
        *(
            f"| {name} | {c['right']} | {c['passed on']} | {c['wrong']} |"
            for name, c in (("Rules only", only_rules), ("Rules and our model", whole))
        ),
        "",
        "## By label",
        "",
        "| Label | Test commands | Label right |",
        "|---|---|---|",
        *(
            f"| {name} | {sum(r['label'] == name for r, *_ in results)} | "
            f"{sum(r['label'] == name == label for r, label, _ in results)} |"
            for name in model.labels
        ),
        "",
        "## Every label mistake",
        "",
        "| Command | Should be | Model said | Confidence |",
        "|---|---|---|---|",
        *(
            f"| {row['text']} | {row['label']} | {label} | {sure:.0%} |"
            for row, label, sure in results
            if row["label"] != label
        ),
        "",
        "## Every wrong command",
        "",
        *([f"- {row['text']}" for row in tests if outcome(row, model) == "wrong"] or ["None."]),
        "",
        "## Limits of this test",
        "",
        "- Claude wrote both the training phrases and the test commands, so they may share habits.",
        "  Commands from real people are likely to score lower.",
        "- All of it is typed text. Speech recognition mistakes are not included.",
        "",
    ]
    (ROOT / "docs" / "step-3-results.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
