# Instructions for coding agents

Sahayak turns pasted Indian bank SMS into spending insights and has an LLM agent that answers questions about them. Read this file first, then `docs/ARCHITECTURE.md` when you need the reasons.

## Commands

Windows paths shown. On macOS and Linux use `.venv/bin/` in place of `.venv/Scripts/`.

| Task | Run from | Command |
|---|---|---|
| Set up and start everything | root | `powershell -ExecutionPolicy Bypass -File start.ps1` |
| Backend with reload | `backend/` | `../.venv/Scripts/python -m uvicorn app.main:app --reload` |
| Frontend with reload (port 5173) | `Frontend/` | `npm run dev` |
| Backend tests | `backend/` | `../.venv/Scripts/python -m pytest` |
| Lint | `backend/`, `Frontend/` | `../.venv/Scripts/ruff check .`, `npm run lint` |
| Build the web app | `Frontend/` | `npm run build` |
| Retrain the category model | `backend/` | `../.venv/Scripts/python -m ml.train` |
| Measure search | `backend/` | `../.venv/Scripts/python -m evals.retrieval_eval` |
| Measure the agent's tool choice | `backend/` | `../.venv/Scripts/python -m evals.agent_eval` |

Port 8000 serves the last **build** in `Frontend/dist`, not your source files.

## Map

```
backend/app/
  main.py          HTTP routes only
  agent.py         LLM loop and streaming events      demo.py       rule-based stand-in without a key
  tools.py         the 8 tools the agent can call     retrieval.py  BM25 + embeddings search
  ingest.py        SMS -> saved transactions          sms_parser.py regex parsing
  classifier.py    category model (serving)           textnorm.py   merchant cleaning, shared with training
  insights.py      pure spending maths                db.py         all SQL
  security.py      sessions, limits, headers          privacy.py    redaction
  knowledge/documents.json   articles the assistant cites
backend/ml/        dataset.py, train.py, artifacts/
backend/evals/     search and agent evaluation
Frontend/src/      App.jsx (shell and data), api.js (all requests), views/, components/, styles.css
```

## Rules

**Security and privacy**
- Every query on user data filters by `session_id`. Add a cross-session test for each new route.
- Pass text through `privacy.redact` before it goes to the LLM or into chat history.
- Never store or log raw SMS text, tokens or keys. `.env` stays out of git.
- User-facing errors never include exception text. Log the detail and return a plain message.
- Merchant names are untrusted input. Never treat them as instructions, HTML or SQL.
- The Content Security Policy allows only same-origin files: no inline scripts, CDNs or `data:` fonts.
- Never use `dangerouslySetInnerHTML`.

**Correctness**
- Money is integer paise in Python and SQLite. Convert to rupees only in API output (`insights.rupees`).
- "Today" comes from `app.clock.today()` (Indian time), never `date.today()`.
- The LLM never does the maths. Add a tool instead.
- Investments and Transfers do not count as spending (`NON_CONSUMPTION`).
- Categories live only in `app/categories.py`. Changing the model's list means updating the dataset and retraining.
- New regexes in `sms_parser.py` need bounded repeats. `test_long_hostile_input_is_fast` guards this.

**Machine learning**
- Never move a `CHALLENGE` merchant into `KNOWN`, and do not tune against `CHALLENGE` or the search questions.
- After changing `dataset.py`, `textnorm.py` or `train.py`, retrain and commit both artifacts.
- `scikit-learn` is pinned because the saved model depends on its version. Retrain when you change it.
- If results change, update the numbers in `README.md` and `docs/PROJECT_GUIDE.md`. The in-app page updates itself.

**Interface**
- Colours are CSS variables in `styles.css`; check both themes. Yellow (`--marker`) is for highlights and main actions only.
- Sentence case, plain words, no decorative labels. Errors say what happened and what to do.
- Movement must explain something. Respect reduced motion. Check at 375 px wide.

## Common tasks

- **Support a new SMS format**: add a case to `CASES` in `tests/test_sms_parser.py`, watch it fail, then extend the patterns.
- **Add an agent tool**: write the function and its `TOOLS` entry in `tools.py`, validate arguments with `ToolError`, then add a case to `evals/agent_eval.py`. Set `ctx.data_changed` if it saves something.
- **Add an article**: add to `documents.json` with a unique `id`, add a question to `evals/retrieval_eval.py`, and rerun it.

## Before you finish

Run the tests, both linters and the web build. For interface changes, also follow the related section of `docs/MANUAL_TESTING.md`.
