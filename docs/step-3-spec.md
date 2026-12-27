# Step 3 spec: our own intent model

**Goal:** understand more ways of saying a command without sending the words to Groq.

## Order of understanding
1. **Rules** (`rules.py`): exact, clear phrasings.
2. **Our model** (`intent_model.py`): works out which action is meant, with a confidence.
   `details.py` then finds the ticket, name and priority.
3. **Groq**, if there is a key: everything the first two aren't sure about.

Our model passes a command on when its confidence is low, when a detail is missing, or when the
sentence says "do not", or has a condition, a question or a second command. New tickets are also passed on,
because writing a good title needs a language model.

## The model
- Seven labels: create, assign, unassign, set_priority, close, reopen and unknown.
- Logistic regression over words, word pairs and word pieces. It is small, fast and explainable.
- Trained with scikit-learn, then saved as plain JSON. The live app runs it without scikit-learn.

## How accuracy is measured
1. `model/test_commands.csv` was written before training and is never trained on.
2. Settings and the confidence limit are chosen with cross-validation on training data. All versions
   of one phrase stay in the same fold, so near-copies can't inflate the score.
3. Two things are scored: the model's label, and the whole command (rules, model and details).
   For the whole command, a **wrong** answer is worse than a **passed on** one.

If the model is changed because of mistakes seen in the test set, that set is no longer unseen.
Write new test commands before quoting a new score.

## What happened (27 December 2026)
1. The first version got 72 of 86 labels right (84%), but its confidence limit was so strict that
   it acted on only 2 commands. The limit had been measured on the label alone, ignoring the safety
   checks that run after it.
2. That test set became `model/practice_commands.csv`. Its mistakes, and the cross-validation
   mistakes, led to 50 more training phrases, new safety checks and a better way to set the limit.
3. A new `model/test_commands.csv` was written before retraining and scored once. Those scores are
   in [step-3-results.md](step-3-results.md). Nothing was tuned after seeing them.
