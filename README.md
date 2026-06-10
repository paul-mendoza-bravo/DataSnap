# DataSnap

> An open-source AI copilot that auto-fills any web form from a structured
> profile and answers questions grounded in your own knowledge base.

Data entry across web portals is slow, repetitive, and error-prone. DataSnap
turns it into two clicks: load a **record**, open any form, and let the copilot
**scan and fill it** — while a RAG assistant answers questions and drafts
messages grounded only in documents you provide (no hallucinations).

Industry-agnostic: insurance intake, healthcare onboarding, real-estate, KYC,
government forms, recruiting/ATS — anywhere structured data meets a web form.

## ✨ Features

- **Form autofill engine** — scans any page (inputs, selects, shadow DOM),
  maps fields against a profile with confidence scoring, and fills them.
- **RAG copilot** — answers and drafts text grounded in your uploaded docs,
  with anti-hallucination guardrails and structured JSON output.
- **PII-safe** — sensitive data is redacted before it ever reaches the LLM.
- **Bring-your-own-keys** — configure the LLM + vector DB from a Settings UI.
- **Flexible intake** — create a record via form, pasted JSON, or API.

## 🏗️ How it works

```
Record (JSON) ─┐
               ├─►  Field Mapper ──►  Autofill (Playwright)
Web form ──────┘                          ▲
                                          │
Your docs ──► Chunk ──► Embed ──► Vector DB ──► RAG Copilot (LLM)
```

## 🧰 Tech stack

FastAPI · Playwright · React + TypeScript + Tailwind · Qdrant · OpenAI ·
Pydantic

## 🚀 Quickstart

```bash
git clone <repo> && cd datasnap
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt   # Windows
playwright install chromium
python -m backend.main                           # → http://localhost:8000
```

Open the app, paste your LLM + vector-DB keys in **Settings**, upload a doc,
create a **record**, then **Open → Scan → Fill** on any form.

## 🗺️ Roadmap

- [ ] Iframe-aware scanning
- [ ] Reranker for higher-precision retrieval
- [ ] Per-target field-mapping memory
- [ ] Multi-record batch mode

## 📐 Architecture notes

The scan/map/fill pipeline, the RAG design, and how PII is handled are
documented in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## License

MIT — see [LICENSE](LICENSE).
