# MiniMind — Master Plan

**Version:** 1.0 | **Status:** Approved for planning, not yet implemented | **Timebox:** 480 focused minutes (one day)

## 1. Vision and outcomes

MiniMind is a local, single-agent educational application that demonstrates an LLM selecting tools, receiving their results and deciding whether to take another action. It is an agentic system built around an existing language model, not a newly trained LLM or a general autonomous platform. The core deliverable is a reproducible, real multi-step execution and a truthful execution trace suitable for a GitHub portfolio and LinkedIn explainer.

Success means a user can ask a natural-language question about a fictional product catalog, see the LLM request appropriate tools, obtain correct calculated results, and download a report when requested. The same agent can answer a conceptual question without tools. It must not use a hardcoded sequence tailored to a demo prompt.

## 2. Scope and priorities

| Priority | Included work |
|---|---|
| P0 — mandatory | Gemini function calling; manual bounded agent loop; calculator, knowledge search, report generation; basic Streamlit chat; real execution trace; safe tool dispatch; deterministic tests; one live multi-tool demonstration; README |
| P1 — within timebox | Session memory, report preview/download, status and metrics, example prompts, reset, polished theme, additional live repetitions, demo recording |
| Out of scope | Training a model, LangChain/LangGraph, agents collaborating, web search, vector DB, external writes, arbitrary code execution, authentication, persistent storage, public deployment |

Report creation is in memory; a user downloads it explicitly. No shopping, stock purchase, messaging, network-connected tools or irreversible actions are supported. The dataset is fictional and not a live price source.

## 3. Stack and prerequisites

Python 3.12 (target; compatible newer versions may be verified), `google-genai`, Streamlit, Pydantic v2, python-dotenv, pytest, Git and Codex. Local JSON is the only knowledge store. Use an available Gemini model with native function calling, configured through `GEMINI_MODEL`; do not assume a particular model ID is available on the user's account. An API key, internet access and sufficient quota are required for live runs; offline tests must not need these. Provider usage can incur charges.

Developer owns API key creation, repository publication and recording. Codex handles scoped implementation, tests and documentation; never give it actual secrets in a prompt or commit them.

## 4. One-day schedule and gates

| Phase | Minutes | Cumulative | Output / gate |
|---|---:|---:|---|
| 1 — Foundation | 30 | 00:30 | Scaffold, environment template, installable dependencies, launchable honest shell, smoke test |
| 2 — LLM integration | 45 | 01:15 | Validated config, provider adapter, tool-call probe and system instructions |
| 3 — Tools | 75 | 02:30 | Three independently tested tools and registry |
| 4 — Agent architecture | 90 | 04:00 | Real manual loop, context, trace and metrics; multi-step CLI or test probe |
| 4.5 — Agent intelligence | Separate enhancement | — | Goal checks, evidence, deterministic inventory analytics, bounded repair and replay |
| 5 — UI | 75 | 05:15 | Chat and trace, report preview/download, session controls |
| 6 — Reliability | 60 | 06:15 | Limits, validation, safe failures, privacy checks |
| 7 — Testing | 60 | 07:15 | Offline suite and live demo results, known issues |
| 8 — Documentation and showcase | 45 | 08:00 | Reproducible README, demo assets and publication checklist |

The schedule excludes breaks, account setup delays and unexpected provider issues. Timebox estimates are not guarantees. At hour four, prioritize getting a real tool loop working; if necessary remove extra styling, example buttons, advanced metrics, repeated live trials and video polish. Do not remove safeguards or fabricate a trace to meet the deadline. If a live run is blocked, label the release as offline-tested only, and defer claims about real LLM integration.

## 5. Work sequence

Use `IMPLEMENTATION_TASKS.md` for the 16 tasks and gates. Complete and test each task before moving on. Keep changes small and inspect diffs. Suggested Git commits are optional; commit locally only if authorized, and push or publish only with explicit user approval. Never overwrite existing code or docs blindly. Phase 1 must not implement the provider, tools or agent loop.

## 6. Demonstration and deliverables

Canonical prompt: “Using the local catalog, find the total cost of one unit of every product, identify the most expensive product, and generate a Markdown report.”

Expected facts: five products, total LKR 30,500, mechanical keyboard at LKR 8,500. A valid run should use search, calculator (sum and max, potentially separate calls) and report generation. The ordering and call count may differ; the model should use the retrieved facts and calculations, not memorize the answer. A second demonstration asks what an AI agent is (no tool needed). A third asks for the price of three wireless mice (LKR 9,600).

Release artifacts: source code, these five planning docs, README, environment template, dependency manifest, fictional dataset, offline tests and actual test evidence. If time permits, add one screenshot, a 30–60 second recorded demo and a concise LinkedIn post explaining the model/tool/observation loop. Do not represent mockups, simulated traces or planned features as implemented.

## 7. Definition of done

- P0 scope complete; P1 omissions documented; all mandatory offline tests pass.
- Live run with user-authorized credentials demonstrates correct multi-step results and actual trace; if blocked, clearly disclose the blocker.
- Tool dispatch is allowlisted and validated; loops and provider calls bounded; no arbitrary eval, secrets in repo or unintended writes.
- Fresh setup documented and tested where possible; report content matches actual tool results; reset/download do not rerun previous goals.
- No claim of production readiness or unrestricted autonomy. Publish only after reviewing code, screenshots, logs and costs.

## 8. Documentation map

- `ARCHITECTURE.md`: component boundaries, model adapter and execution contracts.
- `DESIGN.md`: visual direction, interaction states and accessibility.
- `REQUIREMENTS.md`: measurable behavior, dataset and acceptance tests.
- `IMPLEMENTATION_TASKS.md`: dependency-ordered tasks and phase gates.

For conflicts, safety constraints and acceptance requirements take precedence, then architecture contracts, then visual preferences. Record changes to the plan explicitly. Future versions may add external search (V1.1), agentic RAG (V2), MCP, persistent memory and multi-agent orchestration (V3); none belong in V1.
