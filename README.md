# VoiceDesk

A support ticket app that will be controlled by voice. Built with FastAPI, React and SQL.

**Status:** step 1 of 5. Tickets can be created, found, assigned, updated and closed by hand.
Voice commands come next. See [the step 1 spec](docs/step-1-spec.md).

## Run it

Needs Python 3.12+ and Node.js 22+. In PowerShell, from this folder:

```powershell
cd frontend
npm install
npm run build
cd ../backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:create_app --factory --port 8000
```

Open http://localhost:8000. The API documentation is at http://localhost:8000/docs.
Tickets are saved in `voicedesk.db`. Set `DATABASE_URL` to use another SQLite file.

## Test it

```powershell
cd backend
.venv\Scripts\python -m pytest
```

## Where things are

- `backend/app/service.py`: the ticket rules
- `backend/app/main.py`: the API routes
- `backend/app/models.py`: the database table and input checks
- `frontend/src/`: the React screen
