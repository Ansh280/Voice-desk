# Build the screen with Node, then keep only the finished files.
FROM node:24-slim AS screen
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./backend/app
COPY --from=screen /build/dist ./frontend/dist

# Run without admin rights, with one folder the app may write to.
RUN useradd --system --no-create-home voicedesk && mkdir /data && chown voicedesk /data
USER voicedesk

# LOG_FILE is empty because Render keeps what is printed to the terminal.
ENV DATABASE_URL=sqlite:////data/voicedesk.db LOG_FILE= REQUIRE_PASSWORD=1 PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:create_app --factory --app-dir backend --host 0.0.0.0 --port $PORT --no-access-log"]
