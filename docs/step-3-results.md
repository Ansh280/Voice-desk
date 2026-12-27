# Step 3 results: intent model

Written by `model/train.py`. Do not edit by hand.

**Label accuracy on unseen commands: 57 of 69 (83%).** With only 69 commands, the true figure is likely between 72% to 90%.

- Always guessing the most common label would score 23%.
- Cross-validation on the training phrases scored 75%.
- Trained on 287 phrases, filled in to make 1993 sentences.
- Confidence limit: 50%. Below this, the command is passed on.

## Whole command, without Groq

Right means the action, ticket, name and priority all match. Passed on means Groq would be
asked, or the person told it wasn't understood. That is the correct result for the 16
unknown sentences. Wrong means a wrong change would be shown, which the person can cancel.

| | Right | Passed on | Wrong |
|---|---|---|---|
| Rules only | 0 | 69 | 0 |
| Rules and our model | 29 | 38 | 2 |

## By label

| Label | Test commands | Label right |
|---|---|---|
| assign | 10 | 7 |
| close | 9 | 9 |
| create | 8 | 7 |
| reopen | 8 | 6 |
| set_priority | 10 | 10 |
| unassign | 8 | 8 |
| unknown | 16 | 10 |

## Every label mistake

| Command | Should be | Model said | Confidence |
|---|---|---|---|
| Get this logged as a ticket the video does not play | create | unknown | 53% |
| Zoya is going to do ticket 5 | assign | unknown | 42% |
| Ticket 31 should be with Nikhil | assign | unassign | 23% |
| From now on Kabir owns ticket 7 | assign | unassign | 76% |
| Revive ticket 7 | reopen | assign | 50% |
| The parcel ticket has to be reopened | reopen | unknown | 65% |
| Close the parcel ticket after the refund is done | unknown | close | 55% |
| Give ticket 7 to Zoya and mark it high | unknown | set_priority | 78% |
| Ticket 44 is with the vendor | unknown | close | 54% |
| Clear all the filters | unknown | unassign | 60% |
| One second please | unknown | create | 39% |
| Print ticket 18 | unknown | assign | 43% |

## Every wrong command

- From now on Kabir owns ticket 7
- Ticket 44 is with the vendor

## Limits of this test

- Claude wrote both the training phrases and the test commands, so they may share habits.
  Commands from real people are likely to score lower.
- All of it is typed text. Speech recognition mistakes are not included.
