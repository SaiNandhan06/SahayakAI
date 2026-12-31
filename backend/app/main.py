"""HTTP layer only: routes, validation and streaming. Logic lives in the other modules.

Run from backend/:  uvicorn app.main:app --reload
"""

import asyncio
import json
import logging
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

from app import agent, classifier, db, ingest, insights
from app.categories import NON_CONSUMPTION, SPEND_CATEGORIES
from app.clock import today
from app.config import BACKEND_DIR, settings
from app.privacy import redact
from app.retrieval import knowledge_base
from app.schemas import BudgetUpdate, CategoryUpdate, ChatRequest, MessagesRequest
from app.security import GuardMiddleware, client_ip, current_session, limiter
from app.tools import ToolContext

logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("sahayak")


def _warm_up() -> None:
    knowledge_base()
    classifier.predict("warm up")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    warm = asyncio.create_task(asyncio.to_thread(_warm_up))  # the first question should not wait for models
    logger.info("Sahayak started in %s mode", "demo" if settings.demo_mode else f"live ({settings.llm_model})")
    yield
    warm.cancel()


app = FastAPI(title="Sahayak API", version="2.0.0", lifespan=lifespan,
              docs_url="/docs" if settings.enable_docs else None, redoc_url=None,
              openapi_url="/openapi.json" if settings.enable_docs else None)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])
app.add_middleware(GuardMiddleware)


@app.exception_handler(RequestValidationError)
async def invalid_input(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    where = ".".join(str(part) for part in first["loc"][1:])
    message = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{where}: {message}" if where else message}, 422)  # never echoes the input back


@app.exception_handler(Exception)
async def unexpected(_: Request, error: Exception):
    logger.error("Unhandled error", exc_info=error)
    return JSONResponse({"detail": "Something went wrong on the server. Try again."}, 500)


# ── Public ──────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "demo" if settings.demo_mode else "live", "model": None if settings.demo_mode else settings.llm_model}


@app.get("/api/report")
def model_report():
    """Measured quality of the classifier and search, written by ml.train and evals.retrieval_eval."""
    def read(path: Path):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    return {"classifier": read(BACKEND_DIR / "ml" / "artifacts" / "metrics.json"),
            "retrieval": read(BACKEND_DIR / "evals" / "retrieval_report.json")}


@app.post("/api/session", status_code=201)
def create_session(request: Request):
    limiter.check(f"session:{client_ip(request)}", settings.sessions_per_hour, 3600)
    db.purge_expired()
    return {"token": db.create_session()}


# ── Needs a session ─────────────────────────────────────────────────────────

@app.delete("/api/session", status_code=204)
def delete_session(session: str = Depends(current_session)):
    """Deletes the workspace and everything in it."""
    db.delete_session(session)


@app.get("/api/overview")
def overview(month: str | None = Query(None, pattern=r"^20\d{2}-(0[1-9]|1[0-2])$"), session: str = Depends(current_session)):
    return insights.overview(db.list_transactions(session), db.get_budgets(session), today(), month)


def _public(row: dict) -> dict:
    keep = ("txn_date", "direction", "merchant", "category", "confidence", "bank", "account_last4")
    return {"id": row.get("id"), **{k: row[k] for k in keep}, "amount": insights.rupees(row["amount_paise"]), "needs_review": bool(row["needs_review"])}


@app.get("/api/transactions")
def transactions(session: str = Depends(current_session)):
    return {"items": [_public(r) for r in db.list_transactions(session)], "categories": SPEND_CATEGORIES,
            "budget_categories": [c for c in SPEND_CATEGORIES if c not in NON_CONSUMPTION]}


@app.post("/api/messages/preview")
def preview_messages(body: MessagesRequest, session: str = Depends(current_session)):
    """Shows what would be read, without saving anything."""
    return {"items": [{"text": p.raw, "ok": p.ok, "reason": p.reason, "spans": p.spans, "transaction": _public(row) if row else None}
                      for p, row in ingest.analyse(session, body.text)]}


@app.post("/api/messages")
def import_messages(body: MessagesRequest, session: str = Depends(current_session)):
    try:
        result = ingest.import_text(session, body.text)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    return {k: result[k] for k in ("added", "duplicates", "needs_review", "skipped")}


@app.post("/api/sample")
def load_sample(session: str = Depends(current_session)):
    try:
        result = ingest.import_text(session, ingest.sample_messages())
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    existing = db.get_budgets(session)
    for category, limit in ingest.SAMPLE_BUDGETS.items():
        if category not in existing:
            db.set_budget(session, category, limit * 100)
    return {"added": result["added"]}


@app.patch("/api/transactions/{txn_id}")
def fix_category(txn_id: int, body: CategoryUpdate, session: str = Depends(current_session)):
    updated = db.set_category(session, txn_id, body.category)
    if updated is None:
        raise HTTPException(404, "That transaction was not found.")
    return {"updated": updated}


@app.delete("/api/transactions/{txn_id}", status_code=204)
def remove_transaction(txn_id: int, session: str = Depends(current_session)):
    if not db.delete_transaction(session, txn_id):
        raise HTTPException(404, "That transaction was not found.")


@app.put("/api/budgets")
def update_budget(body: BudgetUpdate, session: str = Depends(current_session)):
    db.set_budget(session, body.category, round(body.limit * 100) if body.limit else None)
    return {"category": body.category, "limit": body.limit}


@app.get("/api/chat")
def chat_history(session: str = Depends(current_session)):
    return {"items": db.get_messages(session)}


@app.delete("/api/chat", status_code=204)
def clear_chat(session: str = Depends(current_session)):
    db.clear_messages(session)


@app.post("/api/chat")
async def chat(body: ChatRequest, request: Request, session: str = Depends(current_session)):
    limiter.check(f"chat:{session}", settings.chat_per_minute, 60)
    limiter.check(f"chat-ip:{client_ip(request)}", settings.chat_per_minute * 2, 60)  # new sessions do not reset the limit
    history = await asyncio.to_thread(db.get_messages, session, agent.HISTORY_MESSAGES)

    async def events():
        ctx, answer, steps = ToolContext(session, body.message), "", {}
        async for event in agent.run(ctx, history):
            if event["type"] == "token":
                answer += event["text"]
            elif event["type"] == "step":
                steps[event["id"]] = event
            elif event["type"] == "done":
                cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
                meta = {"steps": list(steps.values()), "sources": [s for s in ctx.sources if s["n"] in cited]}
                try:
                    await asyncio.to_thread(db.add_exchange, session, redact(body.message), answer.strip(), meta)
                except Exception:
                    logger.exception("Could not save the chat")  # the user still has the answer on screen
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


# ── Built frontend (production) ─────────────────────────────────────────────

@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "Not found.")
    root = settings.dist_dir.resolve()
    target = (root / path).resolve()
    if path and target.is_file() and target.is_relative_to(root):  # blocks ../ escapes
        cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
        return FileResponse(target, headers={"Cache-Control": cache})
    index = root / "index.html"
    if not index.is_file():
        raise HTTPException(404, "The web app is not built. Run: npm run build (in Frontend)")
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
