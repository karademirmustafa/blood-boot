"""The API of template-postgres with FastAPI and asyncpg: notes that belong to the caller."""
import hmac
import math
import os
from contextlib import asynccontextmanager
from typing import Annotated

import asyncpg
from fastapi import FastAPI, HTTPException, Request
from pydantic import AfterValidator, BaseModel, StringConstraints
from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse, Response

USERS = [entry.split("=", 1) for entry in os.environ["API_TOKENS"].split(",")]
CONNECTIONS = math.ceil(10 / int(os.environ.get("WEB_CONCURRENCY", 1)))


def without_zero(text: str) -> str:
    assert "\0" not in text, "text has a zero character"
    return text


class Input(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200), AfterValidator(without_zero)]


class Note(BaseModel):
    id: int
    text: str


class Guard:
    """Checks the origin and the token before anything reads the body."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = Headers(scope=scope)
            if "origin" in headers:
                return await Response(status_code=403)(scope, receive, send)
            if scope["path"] != "/healthz":
                scheme, _, sent = headers.get("authorization", "").partition(" ")
                user = next((user for user, token in USERS if hmac.compare_digest(token.encode(), sent.encode())), None)
                if scheme.lower() != "bearer" or user is None:
                    return await Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
                scope["state"]["user"] = user
        await self.app(scope, receive, send)


async def keep(connection):
    """Otherwise each request also resets its connection, which the drivers of the other languages do not do."""


@asynccontextmanager
async def lifespan(app):
    async with asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=1, max_size=CONNECTIONS, reset=keep) as app.state.db:
        yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(Guard)


@app.get("/healthz")
async def health():
    return PlainTextResponse("ok")


@app.post("/notes", status_code=201)
async def create(request: Request, body: Input) -> Note:
    row = await app.state.db.fetchrow("INSERT INTO notes(owner, text) VALUES($1, $2) RETURNING id, text", request.state.user, body.text)
    return Note(**row)


@app.get("/notes/{id:int}")
async def read(request: Request, id: int) -> Note:
    row = await app.state.db.fetchrow("SELECT id, text FROM notes WHERE id = $1 AND owner = $2", id, request.state.user)
    if row is None:
        raise HTTPException(404)
    return Note(**row)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("notes:app", host="127.0.0.1", port=int(os.environ["PORT"]), workers=int(os.environ.get("WEB_CONCURRENCY", 1)))
