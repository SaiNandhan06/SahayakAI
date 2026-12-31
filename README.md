# Sahayak: know where your money goes

![Sahayak logo](./Frontend/public/icon.png)

Indian banks text you about every payment. Sahayak reads those messages and turns them into spending by category, budget alerts, upcoming bills, and an assistant you can ask about your money. No bank login needed.

## What it does

- **Reads bank SMS**: HDFC, SBI, ICICI and UPI formats, with the amount, merchant and date highlighted so you can check them.
- **Chooses a category** with a small model trained for this project. It asks you when it is unsure and remembers your corrections.
- **Shows your money**: spending pace against last month, category limits, unusual payments and predicted bills.
- **Answers questions** with an AI agent that calls real tools, streams its answer, shows each step and cites its sources.

## Measured results

| Part | Test | Result |
|---|---|---|
| Category model | 139 merchants it never saw in training | 82% correct |
| Same, only when confident enough to skip review | 68% of those cases | 95% correct |
| Keyword list, for comparison | same test | 55% correct |
| Knowledge search | 40 questions, right article in the top four | 93% |

The names are real but the bank-style noise around them is synthetic. Details and limits are in the [project guide](docs/PROJECT_GUIDE.md).

## Run it on Windows

You need Python 3.12 and Node.js 22 or newer. No Docker, Ollama or database.

```powershell
powershell -ExecutionPolicy Bypass -File start.ps1
```

Open http://localhost:8000 and press **Try with sample data**. The first run downloads a 67 MB language model file.

### Turn on the AI assistant

Without a key the app runs in demo mode: everything works, but chat answers come from templates.

1. Create a key at https://console.groq.com/keys
2. Open `backend/.env` and set `LLM_API_KEY=` to your key
3. Restart the app

For fully local AI, install [Ollama](https://ollama.com) and use the Ollama lines in `backend/.env.example`.

### macOS and Linux

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
npm --prefix Frontend ci && npm --prefix Frontend run build
.venv/bin/python -m uvicorn app.main:app --app-dir backend --port 8000
```

## Technology

React 19, Vite, Motion, FastAPI, SQLite, scikit-learn, FastEmbed (ONNX) and any OpenAI-compatible model (Groq by default).

## Documentation

| Document | For |
|---|---|
| [Project guide](docs/PROJECT_GUIDE.md) | Understanding and explaining the whole project |
| [Manual testing](docs/MANUAL_TESTING.md) | Checking every feature by hand |
| [Architecture](docs/ARCHITECTURE.md) | Design, data flow, security and decisions |
| [AGENTS.md](AGENTS.md) | Rules for AI coding agents and contributors |

## Author

**M. Sai Nandhan**, Agentic AI BootCamp 2026. [LinkedIn](https://www.linkedin.com/in/sainandhan/)

Sahayak gives general information, not financial advice.
