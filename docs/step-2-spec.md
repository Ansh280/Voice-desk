# Step 2 spec: voice commands

**Goal:** a team member can say what they want, check what the app understood, and confirm it.

## Commands
| Say something like | What happens after Confirm |
|---|---|
| Create a high priority ticket for the failed payment and assign it to Riya | New ticket |
| Assign ticket 5 to Riya / Unassign ticket 5 | Assignee changes |
| Set ticket 5 to high priority | Priority changes |
| Close ticket 5 / Close the login page ticket | Ticket closes |
| Reopen ticket 5 | Ticket opens again |

## Flow
1. **Hear:** the mic button records up to 15 seconds. Groq Whisper turns it into text.
2. **Understand:** `rules.py` handles clear phrasings on this computer. Anything else goes to a
   language model on Groq, which can only answer in a fixed format.
3. **Check:** the app finds the ticket and describes the change in one sentence.
4. **Confirm:** nothing is saved until the person presses Confirm. The check runs again first,
   because someone else may have changed the ticket.

## Rules
1. Understanding a command never changes data. Only `/api/voice/confirm` does.
2. If the app isn't sure, it says so. It never picks between two matching tickets.
3. Voice follows the same ticket rules as clicking, through `service.py`.
4. The heard text can be edited, and commands can be typed, so the app works without a mic.
5. The Groq key stays on the server. Without a key, typed commands that match the rules still work.

## Fixed after the first live test (27 December 2026)
The app heard "Assign ticket 12." from a recording that didn't work. Our request to Whisper included
example commands as a hint, and Whisper can repeat its hint when a recording is quiet or unclear.
- The hint is gone.
- Words are dropped when Whisper reports silence or low confidence.
- A silent microphone is caught before anything is sent, and the button shows the voice level.

## Privacy
Recordings go to Groq. So does the text of commands the rules can't handle. Existing tickets
are never sent. The app doesn't save recordings.

## API
| Method | Path | Does |
|---|---|---|
| GET | /api/voice/status | Says whether speech is set up |
| POST | /api/voice/transcribe | Audio in, text out |
| POST | /api/voice/understand | Text in, proposed change out |
| POST | /api/voice/confirm | Makes the proposed change |

## Not in this step
Our own intent model (step 3) and measured accuracy on real speech.
