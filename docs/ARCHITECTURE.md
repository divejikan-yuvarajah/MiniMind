# MiniMind — System Architecture

**Version:** 1.0 | **Target:** Local Python / Streamlit application

## 1. Architectural overview

```mermaid
flowchart TD
    U[User goal] --> UI[Streamlit UI]
    UI --> A[Agent orchestrator]
    A --> L[Gemini adapter]
    L --> M[Gemini API]
    M --> L
    L --> D{Tool calls requested?}
    D -->|Yes| V[Allowlist and argument validation]
    V --> T[Tool dispatcher]
    T --> C[Calculator]
    T --> K[Knowledge search]
    T --> R[Report generator]
    K --> J[(Local JSON catalog)]
    C --> O[Structured observations]
    K --> O
    R --> O
    O --> A
    D -->|No, valid final text| F[Final answer]
    A -->|Failure or budget exceeded| E[Safe partial result / error]
    A -. Actual events .-> X[Trace and metrics]
    X --> UI
    F --> UI
    E --> UI
```

The orchestrator owns control flow. The LLM chooses from explicit function declarations or produces a final answer. Tools are ordinary Python functions; the model cannot execute them directly. The application validates, dispatches and observes calls before another model turn. No agent framework or parallel workers are required. Calls in one model response are processed sequentially, in provider order, then returned together according to the SDK protocol.

## 2. Target repository

```text
MiniMind/
├── app.py
├── agent/
│   ├── __init__.py
│   ├── llm_client.py
│   ├── system_prompt.py
│   ├── orchestrator.py
│   ├── execution_loop.py
│   └── state.py
├── tools/
│   ├── __init__.py
│   ├── calculator.py
│   ├── knowledge_search.py
│   ├── report_generator.py
│   ├── schemas.py
│   └── registry.py
├── core/
│   ├── __init__.py
│   ├── config.py
│   ├── guardrails.py
│   └── exceptions.py
├── observability/
│   ├── __init__.py
│   ├── execution_trace.py
│   └── metrics.py
├── ui/
│   ├── __init__.py
│   ├── components.py
│   ├── chat.py
│   └── trace_panel.py
├── data/products.json
├── tests/
│   ├── test_smoke.py
│   ├── test_config.py
│   ├── test_calculator.py
│   ├── test_knowledge.py
│   ├── test_report.py
│   ├── test_agent.py
│   └── test_guardrails.py
├── docs/ (five planning documents)
├── .streamlit/config.toml
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
└── README.md
```

Target tree, not a requirement to create empty feature modules in Phase 1. Create package `__init__.py` files and scaffold only; implement feature files when their tasks begin. Combine trivial modules if it simplifies work and document changes. `pyproject.toml` configures pytest discovery/imports (not a second dependency source); requirements.txt is the install manifest. Add a license only after owner chooses one.

## 3. Module boundaries

| Module | Responsibility |
|---|---|
| app / ui | Render, accept goals, store session state, call orchestrator once per submitted goal; no SDK or tool implementation |
| core/config | Parse validated environment settings without exposing secrets; explicit live-readiness check |
| agent/llm_client | SDK integration, function declarations conversion, transport, full provider message preservation; testable interface |
| agent/orchestrator / execution_loop | Own per-run state and budgets, request model turns, dispatch calls, append observations, finish safely |
| agent/state | Conversation history, run state, report artifacts and typed result contracts |
| tools/registry | Static mapping of names to schemas and handlers; no dynamic imports or attribute lookup from model input |
| tools/* | Deterministic computation, read-only lookup and Markdown generation |
| observability | Sanitize and record actual events; derive metrics from those events and a monotonic clock |

## 4. Provider integration

Use `google-genai` (not legacy `google-generativeai`), `genai.Client`, and the `client.models.generate_content` interface. Use explicit `types.FunctionDeclaration` schemas and manual handling, with SDK automatic function calling disabled if relevant. Default tool-calling mode should allow no calls (`AUTO`). Do not force a function on every prompt. Model ID remains configuration; verify the selected model's availability and function support with a live probe. Keep SDK-specific types inside the adapter where practical.

On each model response, retain the complete selected candidate content as returned, including parts, tool calls, provider identifiers and opaque thought signatures. Never reconstruct the model content from only `.text` or the extracted call name. Do not display private reasoning or thought metadata. Construct one structured function response per call, preserving names, IDs where supplied and required, order and the proper response content role. For multiple calls, send the full set of corresponding responses together. Follow the pinned SDK version and model documentation; write an integration test for the actual message protocol. Do not mix the Interactions API with the chosen GenerateContent flow. Handle missing candidates, blocked responses, empty output and unexpected termination without treating them as success.

Reference links: [Function calling](https://ai.google.dev/gemini-api/docs/function-calling), [Thought signatures](https://ai.google.dev/gemini-api/docs/thought-signatures), [Python SDK](https://googleapis.github.io/python-genai/). Verify exact constructor options against the installed SDK. Do not log provider payloads verbatim.

## 5. Logical contracts

Use typed dataclasses or Pydantic models. These are semantic interfaces, not prescribed constructor syntax.

- `Settings`: api key (secret), model ID, validated positive limits and app/log settings.
- `ToolRequest`: call ID when available, name, arguments dictionary.
- `ToolResult`: `{ok: bool, data: object|null, error: {code, message}|null}`. JSON serializable, bounded, no traceback or credential. Tool failures return `ok=false` rather than fabricated values.
- `TraceEvent`: run ID, monotonic sequence, event type, elapsed_ms, optional tool name, sanitized arguments/result summary and status. Use actual calls and results only. Do not include hidden reasoning.
- `ReportArtifact`: safe basename, Markdown text, MIME `text/markdown`; store in the current run, never write to a model-selected path.
- `RunResult`: run ID, status (`COMPLETED`, `FAILED`, `LIMIT_REACHED`), final user-facing text, trace list, optional latest successfully generated report, metrics, coherent provider history when available.
- `Agent.run(goal, history, on_event=None) -> RunResult`: UI entry point; inject model client and tool registry for tests. UI owns session persistence. Tool registry is immutable during a run.

## 6. Execution algorithm

```text
validate input and configuration; initialize fresh run and budget
append user message to a working copy of history
repeat while model-call budget and deadline permit:
    request model response (timeout <= remaining budget)
    record actual response event; validate usable candidate
    retain full model content in working history
    if tool requests exist:
        if whole batch exceeds remaining call budget: stop safely
        for each request in provider order:
            check time and repetition limit; record request
            validate name and arguments against static registry
            dispatch approved handler or return structured error
            record outcome; collect corresponding provider response
            store report artifact only on successful report call
        append complete tool response batch to history
        continue
    if usable final answer exists: complete
    otherwise: fail safely
on limit/error: return partial evidence and clear incomplete status
```

Count every attempted model request (including retries) toward the model iteration limit, and each attempted tool dispatch (including invalid requests) toward tool-call limit. Check deadline before and after external calls and before each tool. Use monotonic time and configure the transport timeout for remaining budget; verify units in installed SDK. Avoid automatic retries that evade budgets. Local bounded tools are synchronous; do not claim a hard preemptive deadline unless cancellation is actually implemented. No new calls after a limit. Never send an incomplete batch back to the provider; discard incomplete working history from conversational continuation and retain safe displayed results. Commit coherent provider history on successful completion; failed runs keep previous coherent history and visible error separately. Cap history at complete turn boundaries (e.g. latest six successful turns) rather than truncating call/result pairs.

## 7. Configuration defaults and lifecycle

| Environment variable | Default / behavior |
|---|---|
| `GEMINI_API_KEY` | blank in template; required for live calls only |
| `GEMINI_MODEL` | blank until a supported ID is selected |
| `MAX_ITERATIONS` | 8 model requests per goal |
| `MAX_TOOL_CALLS` | 12 attempted dispatches per goal |
| `REQUEST_TIMEOUT_SECONDS` | 30 |
| `MAX_EXECUTION_SECONDS` | 90 cooperative run budget |
| `LOG_LEVEL` | INFO |
| `APP_ENV` | development |

Other bounds: maximum 2,000 user input characters, 100 numeric operands, 20 report findings, 20,000 report characters, at most two executions of the same canonical name/arguments per run (block the third). Reject invalid configuration rather than silently disabling limits. No retry by default; if added, count it explicitly. Use `Decimal` for money calculations and convert JSON numeric output safely (integer for integral amounts; decimal string otherwise). UI states: IDLE, ANALYZING, TOOL_SELECTED, EXECUTING, OBSERVING, COMPLETED, FAILED, LIMIT_REACHED. A trace is an execution record, not a transcript of internal thought.

## 8. Data and security

Load `data/products.json` through a fixed path relative to the project, not a user-provided filesystem path. Catalog is read-only. Validate records and reject malformed data; return explicit no-match result rather than inventing data. All results and user input are untrusted; model prompts are not authorization. Report data is built from run observations supplied by the model and validated at tool boundary; verify demo facts, but do not describe this as a proof that every model-generated sentence is correct. No shell, network tools, arbitrary file reads, eval, global shared conversation or unsafe HTML. Redact API keys and secrets from diagnostics; limit trace size and omit raw provider metadata.

## 9. Session and testing design

Use `st.session_state` for UI history, coherent provider history, latest run and report bytes; no persistence across browser reconnects is promised. On widget rerun, never rerun a completed goal. Reset clears state and artifacts. A failed run can be shown but must not corrupt SDK history. Live tests are opt-in; offline tests use a fake model adapter with predetermined responses and real deterministic tools. Assert actual tool calls, result propagation, final answer status, call budgets and errors. See `REQUIREMENTS.md` for acceptance cases.
