# Google Classroom Assignment Automation Agent

An intelligent multi-agent automation agent built with **LangGraph, Google Classroom APIs, SQLite, Watchdog, Qwen/Ollama, document processing, artifact matching, and Playwright** that monitors classrooms, manages local learning artifacts, finds/generates relevant documents, and automates submissions with human-in-the-loop (HITL) review.

---

## 🚀 Key Capabilities

- **Intelligent Triage & Routing**: Automatically categorizes Classroom assignments and study materials.
- **Local Artifact Indexing**: Real-time filesystem monitoring via Watchdog indexing PDFs, DOCX, PPTX, and XLSX files.
- **Artifact Matching & Generation**: Uses RapidFuzz and LLMs to match existing local documents or generate new DOCX/PPTX/PDF drafts when needed.
- **Human-in-the-Loop (HITL) Review**: Pauses before final submission using SQLite checkpointer persistence for manual safety review.
- **Robust Security Guardrails**: Built-in input sanitization (`input_guard`), path traversal prevention (`path_guard`), and sensitive data redaction (`redactor`).
- **FDE Evaluation Suite**: Comprehensive offline and live evaluation suite with routing accuracy, retrieval precision, and guardrail block rate metrics.
- **Telegram Notifications**: Real-time alerts for workflow statuses, generated summaries, and pending reviews.
- **Containerized Deployment**: Full Docker support with Docker Compose and local Ollama LLM integration.

---

## 📐 LangGraph Architecture

```mermaid
graph TD
    START --> Triage[Triage Node & Input Guard]
    Triage -->|Study Material| Notes[Notes Summary Node]
    Triage -->|Assignment| Retrieval[Artifact Retrieval Node]
    
    Retrieval -->|High Confidence Match| Upload[Upload Node]
    Retrieval -->|No Match / Low Confidence| Generator[Document Generator Node]
    
    Generator -->|Draft Generated| Upload
    Generator -->|Manual Task / External| END
    
    Upload --> TurnIn{Turn In (HITL Pause)}
    TurnIn --> END
    Notes --> END
```

---

## 📁 Project Structure

```text
core/                 # Reusable plugin engine (AutomationPlugin, load_plugins)
plugins/classroom/    # Google Classroom plugin (API, poller, LangGraph agent, summarizer)
config/               # Pydantic settings & environment configuration
llm/                  # Provider-agnostic LLM client (Ollama / OpenAI-compatible + fallback)
artifacts/            # Local artifact discovery, SQLite registry & RapidFuzz/LLM matcher
browser_automation/   # Playwright classroom browser automation
notifications/        # ApprovalChannel & Telegram/CLI HITL notifications
security/             # Input guard, path guard & log redactor
observability/        # Structured logging & preflight health checks
main.py               # Generic plugin runner & daemon loop
```

---

## 🛡️ Security Guardrails

- **`security/input_guard.py`**: Scans untrusted assignment text and external inputs against regex patterns to detect prompt injection attempts, system prompt exfiltration, and jailbreaks.
- **`security/path_guard.py`**: Validates file paths to prevent directory traversal attacks outside approved workspace directories.
- **`security/redactor`**: Redacts API keys, tokens, credentials, and PII from logs and payloads.
- **HITL Checkpoints**: SQLite-backed state checkpointer ensures the agent halts before executing final submission (`turn_in`), allowing human verification.

---

## 📊 FDE Evaluation Suite (`evals/`)

The evaluation suite validates agent robustness across 15 diverse test cases covering artifact matching, document generation triggers, manual tasks, and adversarial prompt injections.

### Run Evaluations (Offline Mock Mode)
```bash
python -m evals.run_evals --mock
```

### Run Evaluations (Live LLM Mode)
```bash
python -m evals.run_evals --live
```

Reports are automatically saved to `outputs/eval_report.json`.

---

## 🐳 Docker & Docker Compose Quickstart

### Build & Run Container
```bash
docker compose up --build
```

### Run with Local Ollama LLM
```bash
docker compose --profile local-llm up --build
```

---

## 🧪 Testing & Quality Assurance

Run all linter checks, type checking, and unit tests:
```bash
ruff check .
mypy .
python -m pytest tests/
python -m evals.run_evals --mock
```
