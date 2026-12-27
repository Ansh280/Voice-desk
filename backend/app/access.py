"""Asks for one shared password before showing anything."""

import base64
import binascii
import secrets

from fastapi.responses import JSONResponse

OPEN_PATHS = {"/api/health"}  # Render checks this one without a password


class RequirePassword:
    def __init__(self, app, username: str, password: str):
        self.app = app
        self.expected = f"{username}:{password}".encode()

    def _allowed(self, scope) -> bool:
        if scope["path"] in OPEN_PATHS:
            return True
        header = dict(scope["headers"]).get(b"authorization", b"")
        kind, _, value = header.partition(b" ")
        if kind.lower() != b"basic":
            return False
        try:
            given = base64.b64decode(value.strip(), validate=True)
        except binascii.Error:
            return False
        # Takes the same time however much of the password is right, so timing gives nothing away.
        return secrets.compare_digest(given, self.expected)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and not self._allowed(scope):
            response = JSONResponse(
                {"detail": "Sign in to use VoiceDesk."},
                401,
                {"WWW-Authenticate": 'Basic realm="VoiceDesk", charset="UTF-8"'},
            )
            return await response(scope, receive, send)
        return await self.app(scope, receive, send)
