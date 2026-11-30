# MiniMind

MiniMind is an educational single-agent AI assistant project. Its Gemini integration preview can send one prompt to the external Gemini API. Later phases will add approved local tools and an execution trace.

## Current status

Phase 5 makes the Agentic Intelligence Workspace the default application. Start it with `python -m streamlit run app.py` and use the sidebar to move among these pages:

| Page | What you can do |
|---|---|
| Workspace | Submit a goal, follow recorded execution stages, read the answer, and inspect the latest run. Example prompts fill the editor and wait for submission. |
| Tool Laboratory | Run a registered local tool with a structured form or advanced JSON. All arguments go through the existing dispatcher. |
| Run History | Reopen and compare up to 12 runs from the current browser session. Each run keeps its own result, evidence, metrics, and reports. |
| Settings | Check the configured model, credential availability, and execution limits or confirm clearing session data. |

The Agent Inspector includes activity, evidence, verification, metrics, artifacts, and replay. Evidence filters operate on recorded data. Goal checks apply only to supported criteria, and narrative claims can remain unverified. Reports preview with a restricted Markdown renderer and download the exact validated artifact. The replay export contains sanitized event metadata and recorded graph relationships. It excludes full conversation and provider payloads.

Navigation, history comparison, report downloads, and replay do not contact Gemini or invoke tools. **Start new conversation** clears provider context and the active conversation while preserving recorded runs. **Clear conversation and run history** removes both after confirmation. Session data is held in memory. Manual tools remain available when Gemini credentials are missing or configuration is invalid.

The shell uses Streamlit 1.67+ native theme, chat, columns and stacked mobile behavior. Run the focused UI checks with `python -m pytest -q tests/test_smoke.py tests/test_ui_components.py`. AppTest verifies interactions with scripted Gemini responses and real tools. Browser and viewport inspection is pending because the local browser control session failed to initialize. Live Gemini verification requires the existing opt-in.

Phase 4 connects the three validated tools and Gemini adapter through a bounded agent orchestrator. It supports model-selected tool requests, observations, complete-turn session memory, real execution events, measured metrics and report artifacts. The earlier single-request and manual tool previews remain available. No Gemini call occurs until a configured user submits a prompt or goal. Offline tests verify the execution logic with scripted provider responses; they do not establish autonomous live model performance.

## Objectives and roadmap

The project aims to demonstrate a real, bounded tool-use loop with deterministic local tools and transparent results. Development follows the [implementation tasks](docs/IMPLEMENTATION_TASKS.md): Phase 2 integrates the LLM, Phase 3 adds tools, Phase 4 builds the agent loop, Phase 5 adds the interactive UI, Phase 6 hardens reliability, Phase 7 verifies behavior, and Phase 8 prepares documentation and showcase assets.

## Stack and structure

Python 3.12+ (tested environment: Python 3.13.7), Streamlit, Google Gen AI SDK, Gemini API, Pydantic v2, python-dotenv, pytest, and Git. `requirements.txt` is the dependency manifest; `pyproject.toml` configures pytest.

The initial Windows Python 3.13.7 environment resolved `google-genai` 1.75.0, `streamlit` 1.67.0, `pydantic` 2.14.4, `python-dotenv` 1.2.4, and `pytest` 9.2.0. The manifest uses compatible version ranges, so a later fresh installation may resolve newer releases within those ranges.

```text
MiniMind/
├── agent/             # Gemini client, response contracts and system prompt
├── tools/             # Schemas, calculator, search, reports, registry, dispatcher
├── core/              # Validated settings and safe error types
├── observability/     # Future trace and metrics
├── ui/                # Manual tool preview
├── data/              # Fictional five-product local catalog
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

`MAX_ITERATIONS=8`, `MAX_TOOL_CALLS=12`, and `MAX_EXECUTION_SECONDS=90` bound each agent run. `REQUEST_TIMEOUT_SECONDS=30` is enforced for each SDK request (converted to milliseconds), reduced to the remaining run budget when needed. SDK HTTP retries are limited to one total attempt. `LOG_LEVEL=INFO` and `APP_ENV=development` are validated or retained for later phases. OS environment variables take precedence over `.env`.

To explicitly run two live, potentially billable integration probes after configuring credentials:

```powershell
$env:MINIMIND_RUN_LIVE_TESTS = "1"
python -m pytest -q -m integration
Remove-Item Env:MINIMIND_RUN_LIVE_TESTS
```

The second probe declares a test-only calculator and checks whether Gemini requests it; it does not execute the function. Model choice can affect natural tool selection. No specific response text is guaranteed.

Submitted prompts leave the local machine for Gemini and may incur provider costs. Do not put sensitive information into prompts, screenshots, logs, or reports. See the official [Gemini API](https://ai.google.dev/gemini-api/docs), [function calling](https://ai.google.dev/gemini-api/docs/function-calling), and [Python SDK](https://googleapis.github.io/python-genai/) documentation.

## Phase 3 tools

`FunctionCallRequest` → immutable `ToolRegistry` → strict Pydantic validation → approved handler → `ToolResult`. The dispatcher executes exactly one request, measures duration with a monotonic clock, and returns `{ok, data, error, tool_name, call_id, execution_time_ms}`. Unknown tools and unexpected input fields are rejected. Gemini declarations use the same Pydantic JSON schemas as runtime validation; SDK automatic execution stays disabled.

| Tool | Inputs and behavior | Output |
|---|---|---|
| `calculator` | `operation`, `values`: sum, average, min, max accept 1–100 operands; add, subtract, multiply and divide require exactly two | `data.value` |
| `search_knowledge` | query across ID/name/category; exact normalized category; min/max price; in-stock filter; sort by name, price_lkr or stock; asc/desc; limit 1–20; filters use AND | Products, counts, fixed source, version, LKR currency and fictional flag |
| `generate_report` | Title, summary, findings, optional string lists for calculations, sources and recommendations | Fixed `minimind_report.md`, Markdown, MIME and actual UTF-8 byte size |

Calculator operands must be finite JSON numbers within ±1e12; booleans and numeric strings are rejected. Decimal arithmetic uses 28 significant digits and results are bounded to ±1e24. Integral results serialize as integers; others serialize as decimal strings. `percent_of([percent, amount])` and `percentage([base, percent])` calculate percentages; `percentage_change([original, new])` returns `(new-original)/original*100`. A zero denominator or original value returns a controlled failure.

The fictional catalog (version 1.0.0, currency LKR) preserves the planning contract: a JSON array of five records with `id`, `name`, `category`, `price_lkr`, `stock`. Categories are peripherals, accessories and audio. IDs are P001–P005; unique IDs and strict nonnegative integer prices/stocks are validated on every read. No description field exists in the approved dataset, so search uses only existing fields. This retains the planning contract rather than adopting the brief's alternative PRD IDs, unit_price fields and wrapper object.

Reports format supplied text without fact-checking it. They retain the planning contract's string calculation entries and fixed filename rather than the brief's proposed calculation objects and title-derived filenames. HTML is escaped, rendering uses native safe Markdown, and no report is written to disk. Limits: title 120 characters, summary 1,000, 1–20 findings, optional lists up to 20 items, each list item up to 500 characters, and 20,000 output characters. Tool JSON output is capped at 100 KB.

In **Tool Development — Development Preview**, choose a tool, inspect its input requirements, enter a JSON object and press **Execute selected tool**. Reports can be previewed and explicitly downloaded. Widget reruns reuse the stored result. No LLM call is needed for manual tool tests.

Example request:

```json
{"name":"calculator","arguments":{"operation":"multiply","values":[3200,3]},"call_id":"example-1"}
```

The result has `ok: true`, `data: {"value": 9600}`, `error: null`, the same call ID and actual measured duration. Failed requests have null data and a safe `{code,message}` error. Search reads only the module-relative `data/products.json`; no tool accepts a destination path, runs code, starts a shell, or accesses the network.

Offline tests explicitly arrange search → sum → report and verify LKR 30,500, the LKR 3,200 wireless mouse, LKR 8,500 mechanical keyboard, and 65 stock units. These are test-driven tool sequences, not autonomous behavior. The existing opt-in live suite checks model function requests; Phase 3 production declaration compatibility is tested with a mocked SDK response and the real dispatcher. No Phase 3 live tool protocol run has been claimed.

## Phase 4 agent architecture

Phase 04.5 extends the workspace with goal contracts, four domain tools, evidence-backed reports, budget optimization, bounded verification repair and replay. See [Agent intelligence](docs/AGENT_INTELLIGENCE.md) for tool examples, execution policies, verification limits and evaluation commands.

`AgentOrchestrator.run(goal, session, on_event)` owns the loop:

```text
Goal + selected complete session turns → Gemini with domain declarations
  → final text: complete and commit the successful turn
  → function requests: dispatch in order → structured observations → Gemini again
```

The original model content, ordered parts, function IDs and opaque signatures are retained unchanged. One `tool` content message returns the entire corresponding result batch, in order. Mixed text/function responses execute functions before considering completion. Structured tool errors can be corrected by the next model turn. SDK automatic execution remains disabled; no extra planning or reflection calls are added.

Every run has fresh counters, a unique ID and a cooperative deadline. Attempts count toward the eight-request limit; all dispatched requests, including validation failures, count toward the twelve-tool limit. A batch larger than the remaining tool budget is rejected before any dispatch. The same canonical name and JSON arguments can execute twice; the third occurrence terminates the run. Deadline checks occur before and after model requests and tools. Synchronous operations cannot be forcibly interrupted, so an in-flight operation can finish after the deadline; no new work begins afterward.

Each `AgentSession` stores at most six complete successful turns, capped at 300 KB serialized provider content, with separate user-facing chat. No disk persistence or shared global history is used. Failed/limited working turns are discarded from continuation; completed observations and artifacts remain in that run result. A new run starts with no artifacts from earlier runs. Up to three report artifacts retain the exact tool-produced Markdown, filename, MIME, size, run/call IDs and observation index. Reports format model-supplied findings and do not independently prove their accuracy.

Trace events record actual requests, dispatches, observations, artifacts and terminal states. They contain ordered sequence numbers, unique event/run IDs, UTC timestamps, monotonic elapsed times, iteration and call references, and bounded sanitized details. Provider thought/signature content is never placed in events. Callback failures terminate explicitly with `OBSERVER_FAILED`. Metrics count model attempts and tool successes/failures and measure total/model/tool duration. Missing token fields remain unknown; `usage_complete=false` identifies incomplete totals. No API cost is estimated.

To try the agent, configure `.env`, run `python -m streamlit run app.py`, and open **Workspace**. Enter a goal and press **Run agent**. Use **Agent Inspector** to inspect the result and **Run History** to reopen earlier runs.

Example goal: “Retrieve all products, calculate the cost of one unit of each, identify the cheapest and most expensive products, and generate a report citing the local catalog.” This makes real, potentially billable requests only when submitted. To opt into only the new live end-to-end test:

```powershell
$env:MINIMIND_RUN_LIVE_TESTS = "1"
python -m pytest -q -m integration tests/test_agent_integration.py
Remove-Item Env:MINIMIND_RUN_LIVE_TESTS
```

Phase 04.5 live verification is pending. Deterministic tests use scripted model decisions and real tools. Phase 6 will harden failure handling, privacy boundaries, and run reliability.

## Planning documents

- [Master plan](docs/MASTER_PLAN.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Design](docs/DESIGN.md)
- [Requirements](docs/REQUIREMENTS.md)
- [Implementation tasks](docs/IMPLEMENTATION_TASKS.md)
