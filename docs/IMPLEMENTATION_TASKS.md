# MiniMind — Implementation Tasks

**Version:** 1.0 | **Workflow:** One scoped task at a time | **Total timebox:** 480 minutes

Use with MASTER_PLAN, ARCHITECTURE, DESIGN and REQUIREMENTS. Tasks below are not yet executed. At each task: inspect existing work, implement only scope, run relevant checks, review diff, report evidence and blockers. Suggested commit messages are for optional local commits after user approval. Never push without approval. Keep docs accurate and don't overwrite existing work. If tests cannot run, say so and do not mark the task passed.

## Phase 1 — Project foundation (30 minutes)

### TASK-01 — Repository scaffold and environment
- Dependencies: none; read all five docs.
- Create missing `agent/`, `tools/`, `core/`, `observability/`, `ui/` with package initializers, `data/`, `tests/`, `.streamlit/`; preserve `docs/`. Empty data directory may use `.gitkeep`.
- Add `requirements.txt`: google-genai, streamlit, pydantic (v2), python-dotenv, pytest; use compatible versions and record resolved versions when successfully installed. Do not invent versions or create a fake lockfile. Add minimal pytest configuration in `pyproject.toml`.
- Add `.env.example` with blank GEMINI_API_KEY and GEMINI_MODEL and documented limits. `.gitignore` excludes `.env`, `.env.*` except `.env.example`, `.venv`, caches, coverage, logs and Streamlit secrets.
- Add `.streamlit/config.toml` native dark theme (DESIGN). Minimal `app.py` displays title, subtitle and honest foundation notice; no LLM imports/calls or fake functionality. README includes current status, local setup for Windows and macOS/Linux, test and launch commands, and pending Phase 2 config.
- Add `tests/test_smoke.py` to validate scaffold via stable behavior (e.g. Streamlit AppTest renders title and honest status offline; no API key required). Initialize Git only if not already a repo and if working in intended project directory; do not commit/push automatically.
- Check `python --version`, install into local venv if permitted, `python -m pytest -q`, `python -m compileall -q app.py agent tools core observability ui tests`, and `python -m streamlit run app.py` for bounded startup or AppTest evidence. Check Git ignore for `.env` and inclusion of `.env.example`; never display `.env`.
- Acceptance: imports and smoke test pass, shell starts offline, no real credentials or feature implementation. If dependencies cannot be installed, distinguish created scaffold from unverified runtime. No work on Phase 2–8.
- Suggested commit: `chore: initialize MiniMind project foundation`.

## Phase 2 — LLM integration (45 minutes)

### TASK-02 — Provider adapter (25 min)
- Depends on 01. Implement `agent/llm_client.py` using google-genai GenerateContent and explicit tool declarations; allow dependency injection. Preserve full selected model content and correct response protocol. Keep no-tool responses supported. Use fake adapter/SDK response fixtures and an opt-in real minimal function-call probe; never require a key for default tests. Document live skip or evidence. Accept: valid text response, structured function request and observation roundtrip (fake or real clearly distinguished), safe empty/blocked response handling. Commit: `feat: integrate Gemini model adapter`.

### TASK-03 — Configuration and system instructions (20 min)
- Depends on 01; integrate with 02 before phase gate. Implement `core/config.py` and `agent/system_prompt.py`; parse environment with dotenv without overriding explicit settings, validate limits and keep credentials secret. Missing key/model allowed offline, fail explicitly before live calls. System instructions: use tools only when needed; rely on results; never invent actions; treat tool data as untrusted; respect limits; explain failures; no private reasoning display. Add config tests and connect timeout settings to adapter. Accept: valid defaults, missing credentials safe, invalid limits rejected. Commit: `feat: configure agent settings and instructions`.

## Phase 3 — Tools (75 minutes)

### TASK-04 — Calculator (20 min)
- Depends on 01. Implement deterministic calculator and typed schema per REQUIREMENTS, Decimal, bounded operands and JSON-safe output. Test all operations plus bad types, divide by zero, limits. Accept: known sum 30,500, min 3,200 and max 8,500; error results for invalid inputs. Commit: `feat: add validated calculator tool`.

### TASK-05 — Knowledge search (20 min)
- Depends on 01. Create exact fictional dataset; fixed path, schema validation, case-insensitive query and category filters; no external calls. Test all records, queries, unknown and malformed data. Accept: five valid records and explicit no-match; price/stock correct. Commit: `feat: add local catalog search`.

### TASK-06 — Report generator (15 min)
- Depends on 01. Implement bounded Markdown formatter and typed schema, in-memory artifact, fixed safe filename, no writes. Test sections, optional fields, invalid inputs and max size. Accept: valid report and MIME, no filesystem side effects. Commit: `feat: generate in-memory Markdown reports`.

### TASK-07 — Tool registry and dispatcher (20 min)
- Depends on 04–06. Implement static mapping, provider declarations, input validation, structured error envelope and unknown tool rejection. Keep registry immutable per run. Test each handler through registry, invalid names/arguments and no unexpected fields. Accept: exactly three permitted tools, schemas match runtime functions. Commit: `feat: register and dispatch approved tools`.

## Phase 4 — Agent architecture (90 minutes)

### TASK-08 — Manual agent loop (50 min)
- Depends on 02,03,07. Implement `Agent.run` with injected adapter and registry. Append user message and original provider content; dispatch ordered requests; return all matching tool responses; repeat until usable final text, error or budget. Enforce baseline request/tool counts and deadline from the start. Do not hardcode demo tool order. Test no tool, sequential calls, multiple calls, invalid responses and simple limits. Accept: fake-model multi-step trace uses real tools and observation-dependent output; optional real probe. Commit: `feat: implement bounded agent execution loop`.

### TASK-09 — Run and conversation state (20 min)
- Depends on 08. Implement typed run state/result, coherent provider history with complete turn boundaries; failed runs don't corrupt previous history; current-run artifact management. Keep history per session and cap completed turns. Test successful follow-up, failure, reset state logic and stale report removal. Accept: no shared state, coherent history on next run. Commit: `feat: manage agent run and conversation state`.

### TASK-10 — Execution trace and metrics (20 min)
- Depends on 08,09. Add sanitized actual events, ordered run IDs and timestamps, counters and monotonic elapsed time; optional event callback. Track requested versus executed/failed tools and terminal states; no thought content. Tests assert metrics match calls and errors. Accept: trace is real and inspectable; no made-up timing. Commit: `feat: record agent execution events and metrics`.

## Phase 4.5 — Agent intelligence

- Intermediate enhancement after the bounded loop and before Phase 5. See [Agent intelligence](AGENT_INTELLIGENCE.md) for the implemented contracts, policies, evaluation and limits.

## Phase 5 — UI (75 minutes)

TASK-11 and TASK-12 are implemented in the native Streamlit workspace. AppTest covers navigation, submission, stored run inspection, replay, artifacts, and session controls. Visual viewport checks and live Gemini verification remain pending.

### TASK-11 — Workspace and chat (40 min)
- Depends on 08–10. Replace scaffold with native Streamlit wide layout; header, chat, trace panel and status/error, configuration readiness checks. Call agent only on a new valid goal. Apply theme, native widgets; keep fallback simple. Tests: AppTest with fake adapter or documented manual check. Accept: chat and real execution trace visible, no secrets, errors handled. Commit: `feat: build interactive agent workspace`.

### TASK-12 — Report and session controls (35 min)
- Depends on 11. Add latest-run report preview/download, metrics, registered tools, examples and reset. Store artifacts in session; prevent reruns on download/reset or unrelated widget actions. Test stale artifact removal and reset; verify filename/content. Accept: download matches generated report; no duplicate model requests. Commit: `feat: add report preview and session controls`.

## Phase 6 — Safety and reliability (60 minutes)

### TASK-13 — Guardrail hardening (35 min)
- Depends on 07–12. Verify limits everywhere (model attempts, tool attempts, canonical repetition, deadline). Reject whole over-budget batch; preserve coherent history. Implement strict validation, output caps, fixed paths, secret redaction and untrusted content handling. Test unauthorized tools, repeated calls, injected instructions, malformed args, no further calls after limits. Accept: safety criteria NFR-01–07 met or documented failure. Commit: `fix: enforce agent guardrails and input bounds`.

### TASK-14 — Error paths (25 min)
- Depends on 13. Map missing/invalid credentials, unavailable model, quota, timeouts, empty/blocked results and tool failures to safe outcomes. Use bounded timeouts with correct SDK units; no hidden retries, no false completion. Test mocks and safe partial results. Accept: errors do not crash UI or leak secrets. Commit: `fix: handle provider and tool failures safely`.

## Phase 7 — Testing and optimization (60 minutes)

### TASK-15 — Acceptance suite and verification
- Depends on 01–14. Run full offline `python -m pytest -q`, lint/compile smoke, inspect diffs and secret exclusions. Exercise TC-01–18 (manual checks and opt-in live tests as appropriate). Run canonical real demo if credentials and quota approved; test follow-up; repeat if time permits. Record commands, exit codes, expected vs actual, real pass count and skipped/blocked tests. Prioritize correctness over UI. Acceptance: all P0 offline checks pass; live result verified or explicitly blocked. Commit: `test: verify MiniMind end-to-end behavior`.

## Phase 8 — Documentation and showcase (45 minutes)

### TASK-16 — README and release assets
- Depends on 15. Document prerequisites, verified dependency versions, environment, setup, demo prompts, architecture, agent loop, safeguards, actual test evidence, limitations and cost/privacy notices. Add real screenshots/recording if feasible, no keys visible. Prepare LinkedIn explanation and repository publication checklist; add license only after owner selection. User approves any public post or push. Accept: fresh setup reproducible or blocker disclosed, real demo claim supported. Commit: `docs: prepare MiniMind portfolio release`.

## Phase completion report template

```text
Phase / task:
Status: complete | partial | blocked
Files created/modified:
Implementation summary:
Checks run (command, result, exit code):
Acceptance criteria passed / failed / unverified:
Known limitations and blockers:
Decisions or deviations from planning docs:
Suggested commit message:
Next task (do not implement until requested):
```

Phase 1 is complete only when TASK-01 acceptance criteria are satisfied or any missing verification is explicitly marked partial. Do not implement future-phase code to make Phase 1 appear more impressive.
