# VoiceDesk

A support ticket app you can control by voice. Say "close the login page ticket", check what it
understood, and confirm.

Built with FastAPI, React, SQL, Docker and a small intent model trained for this app.
Made by Ansh Kundu with help from Claude Code.

## What it does

- **Tickets:** create, search, filter, assign, prioritise, close and reopen.
- **Voice commands:** speak or type. Nothing changes until you press Confirm.
- **Its own model:** understands looser phrasing without sending the words to an outside service.
- **Health page:** groups errors and slow requests, and keeps notes on what fixed them.

## How a command is understood

```
speech -> Groq Whisper -> text -> 1. exact rules -> 2. our own model -> 3. Groq language model
                                          |                |                     |
                                          +----------------+---------------------+
                                                           |
                                       check against the tickets -> Confirm -> save
```

Each step passes the command on if it isn't sure. If none is sure, the app says so.

On 69 typed commands it had not seen, our model picked the right kind of command for 57 (83%).
With the rules, and without Groq, it suggested 29 correct changes and 2 wrong ones, and passed on
the rest. See [every mistake and the limits of the test](docs/step-3-results.md).

## Run it

Needs Python 3.12+ and Node.js 22+. In PowerShell, from this folder:

```powershell
cd frontend
npm install
npm run build
cd ../backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:create_app --factory --port 8000 --no-access-log
```

Open http://localhost:8000. The API documentation is at http://localhost:8000/docs.

### Settings

Put these in a file named `.env` in this folder. All are optional. Git ignores the file.

| Name | What it does |
|---|---|
| `GROQ_API_KEY` | Turns on speech. Get a key at https://console.groq.com |
| `APP_PASSWORD` | Asks for this password. The username is `guest`, or `APP_USERNAME` |
| `SAMPLE_TICKETS` | `1` adds example tickets when there are none |
| `DATABASE_URL` | Uses another SQLite file instead of `voicedesk.db` |
| `LOG_FILE` | Uses another log file. Leave the value empty to only print |

With a key, recordings are sent to Groq, and so is the text of commands that the rules and our model
can't work out. Use made-up tickets, not real customer details.

## Test it

```powershell
cd backend
.venv\Scripts\python -m pytest
```

GitHub also runs these tests, builds the screen and starts the Docker image on every push.

## Put it online

1. In Render, choose **New > Blueprint** and pick this repository. It reads `render.yaml`.
2. Enter a password of 8 or more characters, and a Groq key if you want speech.
3. After that, each push to `main` goes live once the GitHub tests pass.

On Render's free plan the app sleeps after 15 idle minutes, takes about a minute to wake, and
starts again with the sample tickets.

## When something breaks

1. Open the Health page and find the problem. It shows the place in the code and a code like `3fa9c1d2`.
2. Search for that code in `logs/voicedesk.log`, or in Render's logs, to see the full error.
3. Fix it, add a test, then write the cause and the fix in the problem's note.

## Retrain the model

Only needed after changing `model/training_phrases.csv`. The trained model is already included.

```powershell
backend\.venv\Scripts\python -m pip install -r model/requirements.txt
backend\.venv\Scripts\python model/train.py --practice
```

`--practice` checks against commands we can learn from. Run it without `--practice` only for a
final score, because `model/test_commands.csv` stops being a fair test once we tune against it.

## Where things are

- `backend/app/main.py`: starts the app, and the ticket routes
- `backend/app/service.py`: the ticket rules, used by both clicks and voice
- `backend/app/voice.py`: the voice routes
- `backend/app/rules.py`: understands clear commands
- `backend/app/intent_model.py`, `details.py`: our own model, and finding the ticket and name
- `backend/app/groq.py`: speech to text, and understanding everything else
- `backend/app/commands.py`: checks, describes and carries out a command
- `backend/app/monitor.py`, `health.py`: notices problems and shows them
- `backend/app/access.py`: the password
- `model/`: training phrases, test commands and the training script
- `frontend/src/`: the React screen

Design notes for each step: [tickets](docs/step-1-spec.md), [voice](docs/step-2-spec.md),
[model](docs/step-3-spec.md), [health](docs/step-4-spec.md) and [going online](docs/step-5-spec.md).
