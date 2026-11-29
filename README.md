# MiniMind

MiniMind is a local, educational single-agent AI assistant project. Its planned agent will use Gemini function calling to select approved local tools, observe their results, and show an honest execution trace.

## Current status

Phase 1 establishes the repository, Python environment, theme, and a launchable Streamlit shell. The agent, Gemini connection, calculator, catalog search, report generator, chat, and execution trace are planned features; none are active yet. The shell requires no API key and makes no API request.

## Objectives and roadmap

The project aims to demonstrate a real, bounded tool-use loop with deterministic local tools and transparent results. Development follows the [implementation tasks](docs/IMPLEMENTATION_TASKS.md): Phase 2 integrates the LLM, Phase 3 adds tools, Phase 4 builds the agent loop, Phase 5 adds the interactive UI, Phase 6 hardens reliability, Phase 7 verifies behavior, and Phase 8 prepares documentation and showcase assets.

## Stack and structure

Python 3.12+ (tested environment: Python 3.13.7), Streamlit, Google Gen AI SDK, Gemini API, Pydantic v2, python-dotenv, pytest, and Git. `requirements.txt` is the dependency manifest; `pyproject.toml` configures pytest.

The initial Windows Python 3.13.7 environment resolved `google-genai` 1.75.0, `streamlit` 1.67.0, `pydantic` 2.14.4, `python-dotenv` 1.2.4, and `pytest` 9.2.0. The manifest uses compatible version ranges, so a later fresh installation may resolve newer releases within those ranges.

```text
MiniMind/
├── agent/             # Future LLM adapter and agent loop
├── tools/             # Future approved local tools
├── core/              # Future configuration and safeguards
├── observability/     # Future trace and metrics
├── ui/                # Future interactive interface
├── data/              # Future fictional local catalog
├── tests/             # Phase 1 smoke test
├── docs/              # Five planning documents
├── .streamlit/         # Native dark theme
├── app.py              # Honest Phase 1 application shell
├── .env.example        # Configuration template
├── pyproject.toml      # Pytest configuration
└── requirements.txt    # Python dependencies
```

## Local setup

Install Python 3.12 or newer and Git. From the repository root, create and activate a local environment:

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Then install dependencies and launch the shell:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL printed by Streamlit. To run the offline smoke test and syntax check:

```bash
python -m pytest -q
python -m compileall -q app.py agent tools core observability ui tests
```

## Environment configuration

`.env.example` documents the future Gemini settings and execution limits. For Phase 1, no `.env` file is needed. In Phase 2, copy the template to `.env`, obtain your own Gemini API key, and select a supported model ID. Keep `.env` local and private; never commit credentials. The listed bounds are configuration defaults for future phases and are not active in this shell.

User goals sent to Gemini in later phases may leave the local machine and incur provider costs. The planned catalog is fictional. Do not put sensitive information into goals, screenshots, logs, or reports.

## Planning documents

- [Master plan](docs/MASTER_PLAN.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Design](docs/DESIGN.md)
- [Requirements](docs/REQUIREMENTS.md)
- [Implementation tasks](docs/IMPLEMENTATION_TASKS.md)
