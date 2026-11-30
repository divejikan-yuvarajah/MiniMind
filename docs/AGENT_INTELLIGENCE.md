# Phase 04.5 · Agent intelligence

This intermediate phase sits between the Phase 4 orchestrator and the Phase 5 workspace.

## Pipeline

The orchestrator owns one model decision loop. It builds a goal contract, chooses complete prior provider turns, sends the current goal and approved declarations, executes requested domain tools, and appends an ordered response batch. Before accepting final text it checks supported completion criteria. Missing checks can prompt a bounded repair within the same loop. An incomplete run preserves its observations and reports without becoming a committed conversation turn.

The optional `propose_goal_contract` control is separate from the four domain tools. It uses the same decision request as ordinary tool selection, can coexist in a response batch, and accepts typed operational summaries, deliverables, dependencies, constraints, gaps and criteria. Proposals are interpretations. Explicit report requests and supported LKR budget forms receive deterministic checks independently of the proposal. Semantic constraints outside these supported forms still require interpretation or clarification.

## Evidence and reports

Every dispatched result receives a run-scoped evidence ID and an observation index. Catalog and inventory observations include source and dataset version. Evidence-backed report claims refer to scalar fields of successful observations. The dispatcher validates the ID and field in the current run and, when supplied, compares the expected value. The report copies the observed value and lists the evidence reference. The report artifact links to its source observations. Its summary, labels, interpretation, and recommendations remain unverified narrative.

Report verification checks that a real artifact exists and, when required, links to current-run evidence. Budget verification checks a matching deterministic optimization result and its constraints. Proposed source and calculation criteria can require actual tool observations or typed claim references. Coverage is the share of explicit supported checks that passed, independent of narrative correctness. General answers can have no applicable checks. Manual reports still support the previous string fields and filename. Evidence-backed reports use a safe descriptive basename. Gemini receives artifact metadata instead of full Markdown on continuation.

## Deterministic tools

- `calculator` retains `data.value` and adds median, range, weighted average, dot product, population variance and standard deviation, discount, and percentage difference. Percentage difference divides the absolute difference by the mean of the absolute operands and multiplies by 100. Optional LKR rounding uses two decimal places and ROUND_HALF_UP.
- `search_knowledge` supports partial, exact or all-keyword matching, normalized filters, offsets, projection, and page completeness. The fixed fictional catalog is loaded and validated once per run when first needed.
- `analyze_inventory` supports summary, valuation, category breakdown, price statistics, stock analysis, comparison, and budget optimization. For at most one unit per distinct product, mandatory items are fixed first. The cheapest prefix of the remaining eligible products maximizes count and minimizes cost, with price ties ordered by product ID.
- `generate_report` formats evidence and supplied narrative in memory, including optional assumptions and limitations. The existing report and serialized output limits still apply.

## Modes and budgets

Fast limits a run to three model requests and three domain calls, and omits the planning declaration and verification repairs. Balanced permits one verification repair and two control requests. Deep permits two repairs and three control requests. Global request, dispatch, deadline and repair settings still apply.

Each request has an output token cap and a size check against the context byte limit. Local preflight estimates use about four serialized UTF-8 bytes per token and include the system prompt and declarations. The stopping threshold uses reported usage where available and estimates for responses with missing usage. Provider usage arrives after a response, so this threshold can be exceeded by the last request. Total usage stays unknown when provider metadata is incomplete. No token-counting or summarization API request is added.

Memory prioritizes recent complete turns, then keyword overlap among older retained turns. It drops whole turns to fit the request size. Earlier observations can inform conversation but cannot serve as current-run evidence IDs.

## Trace, replay and evaluation

The preview displays recorded events, proposed plans, bounded evidence, completion checks, metrics and artifacts. Replay exports the event order, selected reference metadata, metrics and an explicit artifact-evidence graph. It excludes full arguments, full observations, chat text and provider-native messages. The graph records provenance and explicit references. Dependency edges between intermediate calculations are deferred when no explicit relationship was collected.

Run `python -m pytest -q tests/test_intelligence.py` for scripted model decisions and real local tools, or select `-m "not integration"` for the offline regression suite. The opt-in Gemini test uses `MINIMIND_RUN_LIVE_TESTS=1`. Offline verification measures behavior of the application and tools. Live autonomous model behavior remains a separate check.

The agent blocks known credentials in outbound content and sanitizes its public trace and replay. These checks cannot detect every possible secret or establish the truth of free-form language. Time limits remain cooperative for synchronous work. The final workspace and richer graph presentation belong to Phase 5.
