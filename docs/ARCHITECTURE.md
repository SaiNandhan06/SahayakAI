# Architecture

## Overview

One Python process serves both the API and the built web app. SQLite holds the data. The only outside service is the LLM provider, and only when a key is set.

```mermaid
flowchart LR
  UI[React app] -->|JSON and SSE| API[FastAPI: main.py]
  API --> Guard[security.py<br/>session, limits, headers]
  API --> Ingest[ingest.py]
  Ingest --> Parser[sms_parser.py]
  Ingest --> Model[classifier.py]
  API --> Insights[insights.py]
  API --> Agent[agent.py]
  Agent -->|redacted text| LLM[(Groq or any<br/>OpenAI-compatible API)]
  Agent --> Tools[tools.py]
  Tools --> Insights
  Tools --> Search[retrieval.py]
  Tools --> Ingest
  Ingest --> DB[(SQLite)]
  Insights -.reads.-> DB
```

## Adding messages

1. `split_messages` separates the pasted text.
2. `parse_sms` rejects OTPs, failed payments and reminders, then extracts the amount, direction, merchant, date and account ending, with character positions for highlighting.
3. `classifier.predict_many` picks a category and a confidence. Below the threshold the payment is marked for review.
4. A saved correction for that merchant overrides the model.
5. Rows are inserted with a hash of the message as a fingerprint, so pasting the same message twice adds nothing.

## Answering a question

1. The message is redacted and sent with the system prompt, the last 10 chat messages and 8 tool descriptions.
2. The model either answers or asks for tools. Tools run in a worker thread, limited to the current session, and their JSON results go back to the model.
3. This repeats up to 5 rounds. After that, tool requests are ignored so the loop always ends.
4. Events stream to the browser as they happen: `step`, `sources`, `token`, then `done` or `error`.
5. The question and answer are saved together, only if the answer finished.

Without a key, `demo.py` chooses tools using keyword rules and fills in templates. It emits the same events, so the interface is identical and can be tested offline.

## The category model

Two logistic regression models vote by averaging their probabilities. One sees character and word patterns (TF-IDF), which is good at spelling and shop words. The other sees sentence embeddings (`bge-small-en-v1.5`), which is good at meaning. Training text and live text go through the same `clean_merchant` function.

Cross-validation splits by merchant, not by row. Splitting by row would put `SWIGGY` and `SWIGGY HYDERABAD` on both sides and give a falsely high score.

## API

| Method and path | Purpose |
|---|---|
| `GET /api/health`, `GET /api/report` | Status and mode; model results (public) |
| `POST /api/session`, `DELETE /api/session` | Create a workspace; delete it with all its data |
| `GET /api/overview?month=YYYY-MM` | Totals, daily series, budgets, bills, unusual payments |
| `GET /api/transactions`, `PATCH` or `DELETE /api/transactions/{id}` | List, correct a category, delete |
| `POST /api/messages/preview`, `POST /api/messages` | Read without saving; read and save |
| `POST /api/sample` | Load sample data |
| `PUT /api/budgets` | Set a limit, or remove it with `null` |
| `GET`, `POST`, `DELETE /api/chat` | History, ask (event stream), clear |

All but the public routes and `POST /api/session` need `Authorization: Bearer <token>`. Set `ENABLE_DOCS=true` for interactive docs at `/docs`.

## Security

| Risk | Protection |
|---|---|
| Reading another person's data | Random 256-bit token; only its hash is stored; every query filters by session |
| Cross-site requests | Token in a header, not a cookie; CORS allows only listed origins |
| Injected scripts | Strict Content Security Policy; answers are rendered as elements, never HTML |
| Prompt injection through SMS text | Tools only reach the current session; the most a bad instruction could change is that session's own budgets or payments |
| Personal data sent to the LLM | Phone, card, PAN, Aadhaar, email, UPI ID and OTP patterns are removed from chat text |
| Abuse and cost | Limits per session and per address; 64 KB request limit; capped agent rounds and tokens |
| Slow regex attacks | 1,000-character limit per message, bounded patterns, a timing test |
| Leaked internals | Generic error messages; key hidden from settings output; API docs off by default |
| Path traversal | Files are served only from inside `Frontend/dist` |

Known gaps:
- The token is in `localStorage`, so a script running on the page could read it. A cookie would be blocked when Hugging Face shows the app in a frame. The security policy is the main defence.
- Redaction covers chat text you type. Merchant names returned by tools, which can include a person's name, do reach the provider.
- Rate limits are held in memory, so they reset on restart and apply per process.
- The database is not encrypted.
- `pillow`, installed by FastEmbed, had an open advisory (CVE-2026-137940) with no fix available on 31 December 2026. Sahayak never opens images. Check again with `pip-audit`.

## Decisions

| Decision | Reason |
|---|---|
| Rules for parsing, not an LLM | Amounts must be exact and repeatable, it is instant and free, and messages stay on the server |
| No LangChain | One provider-neutral client and a short loop are easier to read, test and debug |
| No ChromaDB | 31 articles fit in memory. Move to a vector database at tens of thousands |
| SQLite, not memory | The first version lost everything on restart. Move to Postgres for several servers |
| Session tokens, not accounts | Lets people try it at once and collects no identity. The cost: no sync between devices |
| Demo mode | The app always runs, even when a visitor or a test has no key |

## Deployment

The `Dockerfile` targets Hugging Face Spaces. Create a Docker Space, set `app_port: 7860` in the Space's README header, and add `LLM_API_KEY` as a secret. Space storage is temporary by default, so saved data is lost on restart unless you attach persistent storage and point `DB_PATH` at it. The image has not been built yet, because Docker was not available on the development machine.
