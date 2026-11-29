# MiniMind — Requirements and Acceptance Criteria

**Version:** 1.0 | **Classification:** Educational MVP, local execution only

P0 is required for the core demo; P1 is planned if time permits. All security requirements are P0. Requirements are target behavior, not test results.

## 1. Functional requirements

| ID | Priority | Requirement / acceptance criterion |
|---|---|---|
| FR-01 | P0 | Accept nonblank natural-language goal (max 2,000 chars); reject invalid input without a provider request. |
| FR-02 | P0 | Use configured Gemini model and manual native function calling; no prompt-specific hardcoded workflow. |
| FR-03 | P0 | On model tool request, validate allowlisted name and arguments, execute, return structured observation and ask model again. |
| FR-04 | P0 | Support several sequential calls and multiple calls from one model response with correct call/result pairing. |
| FR-05 | P0 | Return final text when model requests no tool and provides usable response; ordinary conceptual prompts can use zero tools. |
| FR-06 | P0 | Calculator produces deterministic numeric results and handles invalid operations, operands and division by zero. |
| FR-07 | P0 | Knowledge search returns real matching fictional records or an explicit empty result from local catalog. |
| FR-08 | P0 | Report generator returns bounded Markdown artifact in memory; no model-controlled file writes. |
| FR-09 | P0 | UI renders submitted goal, final response, real tool trace and failure/limit status. |
| FR-10 | P1 | Display actual model request count, attempted tool dispatch count and elapsed duration. |
| FR-11 | P1 | Keep coherent conversation history in current Streamlit session; reset removes state. |
| FR-12 | P1 | Preview and download the most recent current-run report with safe filename and correct contents; no extra model call. |
| FR-13 | P1 | Provide three example goals and read-only tool descriptions. |
| FR-14 | P0 | Missing credentials/model, transport errors or invalid model responses produce safe, clear failures rather than crash or pretend success. |
| FR-15 | P0 | Foundation phase launches without credentials and truthfully identifies unimplemented agent features. |

## 2. Dataset and tool contracts

`data/products.json` is a JSON array of five objects with `id`, `name`, `category`, `price_lkr` (integer), `stock` (nonnegative integer). Create in Phase 3, not Phase 1. Validate unique IDs and numeric fields. All entries are fictional.

| id | name | category | price_lkr | stock |
|---|---|---|---:|---:|
| P001 | Mechanical keyboard | peripherals | 8500 | 12 |
| P002 | Wireless mouse | peripherals | 3200 | 20 |
| P003 | USB-C hub | accessories | 6500 | 8 |
| P004 | Laptop stand | accessories | 4500 | 15 |
| P005 | Headphones | audio | 7800 | 10 |

Every tool returns `{ok, data, error}`; on success `error=null`, on error `data=null` and `error` contains a stable code and a safe message. Schemas reject unexpected fields and invalid types; no arbitrary kwargs. Keep provider function schema simple, enforce full validation locally with Pydantic.

### calculator

Arguments: `operation` (enum `add`, `subtract`, `multiply`, `divide`, `percent_of`, `sum`, `average`, `min`, `max`), `values` (numeric array). Arithmetic binary operations and `percent_of` require two operands; percent_of([p, amount]) = p / 100 × amount. Aggregates require 1–100 values. Reject booleans, NaN/Infinity, nonnumeric values, division by zero and abs(value) > 1e12. Use bounded Decimal arithmetic, return `data={value: integer or decimal string}`; document precision (e.g. 28 significant digits). No eval or parsing arbitrary expressions. Example `sum([8500,3200,6500,4500,7800]) -> 30500`.

### search_knowledge

Arguments: optional `query` (string, max 100 chars, default empty) and optional `category` (string, max 50 chars, default empty). Case-insensitive substring matching across id/name/category for query, exact normalized category match for category; both filters apply together. Empty fields return full catalog. Return `data={products:[...], count:integer, source:"data/products.json", fictional:true}`. Unknown item yields an empty success result; malformed data yields structured error. No network or user-controlled file path.

### generate_report

Arguments: `title` (1–120 chars), `summary` (1–1000), `findings` (1–20 strings, each max 500 chars), optional `calculations`, `sources`, `recommendations` (each 0–20 strings, max 500 chars each). Output `data={filename:"minimind_report.md", markdown:string, mime_type:"text/markdown"}`. Include sections for summary, findings, calculations, sources and recommendations when provided. Max final output 20,000 chars; return structured error for over-limit rather than silently truncating critical content. Markdown formatting is deterministic; sanitize unsafe HTML for display; never execute Markdown or write to disk. Model must base claims on observed facts; tool formats but does not independently fact-check arbitrary prose. For catalog report cite fictional local catalog and actual calculations.

## 3. Security and nonfunctional requirements

| ID | Requirement |
|---|---|
| NFR-01 | Default limits: 8 attempted model requests, 12 attempted tool dispatches, 30-second per-request timeout, 90-second cooperative execution budget. Enforce, don't just configure. |
| NFR-02 | Check time before/after provider calls and between tool dispatches; avoid hidden retries; do not promise strict preemptive cancellation. |
| NFR-03 | Same canonical tool name and arguments may execute twice at most per run; third repetition blocks execution and terminates with clear limit status. |
| NFR-04 | Static allowlist, strict schema validation, bounded inputs/results; no dynamic eval, subprocess, arbitrary paths, external action or network tool. |
| NFR-05 | `.env` ignored; `.env.example` contains no secrets; credentials never shown in UI, logs, trace or reports. No actual key required for offline tests. |
| NFR-06 | User/tool content is untrusted; instructions in retrieved records cannot alter tool permissions. Do not claim immunity to all prompt injection. |
| NFR-07 | Preserve SDK function protocol including full original model content and tool-call associations; no private reasoning in trace. |
| NFR-08 | Offline pytest suite is deterministic and does not make network calls; live tests are explicit opt-in. |
| NFR-09 | Session isolation, no shared mutable histories; reruns and downloads must not duplicate model requests. |
| NFR-10 | Fresh setup reproducible from README and dependency versions. Python 3.12 target. Validate actual resolved versions when possible. |
| NFR-11 | Use safe bounded Markdown/JSON rendering, readable theme, no fake execution events. |
| NFR-12 | Report honestly whether live verification ran, failed or was skipped; do not claim production readiness. |

## 4. Acceptance test matrix

| Test | Scenario | Expected result |
|---|---|---|
| TC-01 | Start Phase 1 shell without credentials | Honest scaffold, no external requests; smoke test passes |
| TC-02 | Ask “What is an AI agent?” with fake no-tool response | Completed, zero tools |
| TC-03 | Sum known prices | 30,500 |
| TC-04 | Percent of 200 at 10%; invalid boolean; divide by zero | 20; explicit validation errors |
| TC-05 | Search `wireless mouse`, category `peripherals`, unknown name | Correct record, two matches, empty result |
| TC-06 | Report valid inputs | Safe filename, sections, correct content, in memory |
| TC-07 | Fake model requests search, calculator, report, then text | Real tools run, observations passed back, actual trace; correct final status |
| TC-08 | Model requests sum and max in one response | Both calls matched and returned in order; no broken history |
| TC-09 | Unknown tool or extra argument | Blocked with structured error; no forbidden execution |
| TC-10 | Third identical request | Blocked and run ends with LIMIT_REACHED |
| TC-11 | Request/dispatch/time budget exhausted | No additional calls; incomplete status; prior coherent history preserved |
| TC-12 | Missing key/model, invalid key, rate limit, timeout | Safe actionable error; no exposed key |
| TC-13 | Empty candidate or blocked response | FAILED; no false final response |
| TC-14 | UI rerun, report download, reset | No duplicate model request; artifact matches content; reset clears state |
| TC-15 | Prompt injection or arbitrary path request | Only permitted tools execute; no secret or file disclosure |
| TC-16 | Canonical live catalog report | Search, calculator sum/max and report use actual observations; total LKR 30,500; mechanical keyboard LKR 8,500 |
| TC-17 | Live follow-up three wireless mice | LKR 9,600 based on catalog; live only with user-approved credentials |
| TC-18 | Metrics consistency | Count matches actual events, elapsed >= 0, no fake steps |

TC-01 through TC-15 and TC-18 should have offline coverage appropriate to implemented features, using mocks for provider errors and manual UI checks where needed. TC-16/17 require opt-in real API calls; do not report as passed if skipped. Aim for 100% deterministic unit test pass and 9/10 live standard demo success if time/quota permit; disclose actual numerator/denominator rather than inventing a rate. At minimum require one verified live canonical run for a public claim that the agent works end-to-end.
