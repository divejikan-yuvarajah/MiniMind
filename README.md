# MiniMind

MiniMind is an educational single-agent AI assistant project. Its Gemini integration preview can send one prompt to the external Gemini API. Later phases will add approved local tools and an execution trace.

## Current status

Phase 2 adds validated configuration, a centralized system prompt, a reusable Gemini GenerateContent client, normalized text and structured function requests, safe error handling, and a minimal Streamlit preview. The app starts without credentials and sends no request until a configured user presses **Send to Gemini**. Actual tools, their execution, the agent loop, chat history, and execution trace remain planned. Live Gemini communication has not been verified by the offline suite.

## Objectives and roadmap

The project aims to demonstrate a real, bounded tool-use loop with deterministic local tools and transparent results. Development follows the [implementation tasks](docs/IMPLEMENTATION_TASKS.md): Phase 2 integrates the LLM, Phase 3 adds tools, Phase 4 builds the agent loop, Phase 5 adds the interactive UI, Phase 6 hardens reliability, Phase 7 verifies behavior, and Phase 8 prepares documentation and showcase assets.

## Stack and structure

Python 3.12+ (tested environment: Python 3.13.7), Streamlit, Google Gen AI SDK, Gemini API, Pydantic v2, python-dotenv, pytest, and Git. `requirements.txt` is the dependency manifest; `pyproject.toml` configures pytest.

The initial Windows Python 3.13.7 environment resolved `google-genai` 1.75.0, `streamlit` 1.67.0, `pydantic` 2.14.4, `python-dotenv` 1.2.4, and `pytest` 9.2.0. The manifest uses compatible version ranges, so a later fresh installation may resolve newer releases within those ranges.

```text
MiniMind/
├── agent/             # Gemini client, response contracts and system prompt
├── tools/             # Future approved local tools
├── core/              # Validated settings and safe error types
├── observability/     # Future trace and metrics
├── ui/                # Future interactive interface
├── data/              # Future fictional local catalog
├── tests/             # Offline tests and opt-in live probes
├── docs/              # Five planning documents
├── .streamlit/         # Native dark theme
├── app.py              # Single-request Gemini preview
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

Open the local URL printed by Streamlit. To run the offline suite and syntax check:

```bash
python -m pytest -q -m "not integration"
python -m compileall -q app.py agent tools core observability ui tests
```

## Environment configuration

Copy `.env.example` to `.env` and set your own `GEMINI_API_KEY` and `GEMINI_MODEL` to use the preview. Choose a currently supported model with function calling from [Gemini model documentation](https://ai.google.dev/gemini-api/docs/models); model availability depends on your account. The app shows "configured" before a successful request and "verified" only after one. Keep `.env` local and private; never commit credentials.

`MAX_ITERATIONS=8`, `MAX_TOOL_CALLS=12`, and `MAX_EXECUTION_SECONDS=90` are validated defaults for a future agent loop, not enforced yet. `REQUEST_TIMEOUT_SECONDS=30` is enforced for each SDK request (converted to milliseconds). SDK HTTP retries are limited to one total attempt. `LOG_LEVEL=INFO` and `APP_ENV=development` are validated or retained for later phases. OS environment variables take precedence over `.env`.

To explicitly run two live, potentially billable integration probes after configuring credentials:

```powershell
$env:MINIMIND_RUN_LIVE_TESTS = "1"
python -m pytest -q -m integration
Remove-Item Env:MINIMIND_RUN_LIVE_TESTS
```

The second probe declares a test-only calculator and checks whether Gemini requests it; it does not execute the function. Model choice can affect natural tool selection. No specific response text is guaranteed.

Submitted prompts leave the local machine for Gemini and may incur provider costs. Do not put sensitive information into prompts, screenshots, logs, or reports. The planned catalog is fictional. See the official [Gemini API](https://ai.google.dev/gemini-api/docs), [function calling](https://ai.google.dev/gemini-api/docs/function-calling), and [Python SDK](https://googleapis.github.io/python-genai/) documentation. Next is Phase 3: calculator, local catalog search, Markdown report generation, and an allowlisted tool registry.

## Planning documents

- [Master plan](docs/MASTER_PLAN.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Design](docs/DESIGN.md)
- [Requirements](docs/REQUIREMENTS.md)
- [Implementation tasks](docs/IMPLEMENTATION_TASKS.md)
