"""FastAPI-приложение: тренажёр, словарь, аналитика."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from . import services
from .db import db_path, get_conn, init_db, seed_from_txt
from .parsing import ParseError

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = Jinja2Templates(directory=str(ROOT / "templates"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    with get_conn() as conn:
        init_db(conn)
        count = conn.execute("SELECT COUNT(*) AS c FROM words").fetchone()["c"]
        # Seed только в пустую БД — удаления через UI не «воскресают» после рестарта
        if count == 0:
            seed_from_txt(conn)
    yield


app = FastAPI(title="Проверятор", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")


class WordCreate(BaseModel):
    raw: str = Field(..., min_length=2, description="Слово в формате бр[а]ла")


class AnswerBody(BaseModel):
    word_id: int
    chosen_index: int


def _page(request: Request, name: str, **ctx: Any) -> HTMLResponse:
    return TEMPLATES.TemplateResponse(
        request=request,
        name=name,
        context={"request": request, **ctx},
    )


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "db": str(db_path())}


@app.get("/", response_class=HTMLResponse)
def trainer_page(request: Request) -> HTMLResponse:
    return _page(request, "trainer.html", active="trainer")


@app.get("/words", response_class=HTMLResponse)
def words_page(request: Request) -> HTMLResponse:
    return _page(request, "words.html", active="words")


@app.get("/analytics", response_class=HTMLResponse)
def analytics_page(request: Request) -> HTMLResponse:
    return _page(request, "analytics.html", active="analytics")


@app.get("/how", response_class=HTMLResponse)
def how_page(request: Request) -> HTMLResponse:
    return _page(request, "how.html", active="how")


@app.get("/api/words")
def api_list_words(q: str | None = Query(default=None)) -> dict[str, Any]:
    with get_conn() as conn:
        items = services.list_words(conn, q)
        summary = services.progress_summary(conn)
    return {"items": items, "summary": summary}


@app.post("/api/words")
def api_add_word(body: WordCreate) -> dict[str, Any]:
    try:
        with get_conn() as conn:
            item = services.add_word(conn, body.raw)
        return {"item": item}
    except ParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/words/{word_id}")
def api_delete_word(word_id: int) -> dict[str, str]:
    with get_conn() as conn:
        ok = services.delete_word(conn, word_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Слово не найдено")
    return {"status": "deleted"}


@app.get("/api/trainer/next")
def api_next_word() -> dict[str, Any]:
    with get_conn() as conn:
        word = services.pick_next_word(conn)
        summary = services.progress_summary(conn)
    return {"word": word, "summary": summary, "done": word is None}


@app.post("/api/trainer/answer")
def api_answer(body: AnswerBody) -> dict[str, Any]:
    try:
        with get_conn() as conn:
            result = services.answer_word(conn, body.word_id, body.chosen_index)
            summary = services.progress_summary(conn)
        return {"result": result, "summary": summary}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/progress/reset")
def api_reset_progress() -> dict[str, Any]:
    with get_conn() as conn:
        services.reset_progress(conn)
        summary = services.progress_summary(conn)
    return {"status": "ok", "summary": summary}


@app.get("/api/analytics")
def api_analytics() -> dict[str, Any]:
    with get_conn() as conn:
        return services.analytics(conn)
