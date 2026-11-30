# MiniMind — UI/UX Design Specification

**Version:** 1.0 | **Direction:** Agentic Intelligence Workspace

## Phase 5 implementation

The shell displays MiniMind branding, page navigation, execution mode, configuration state, and recent runs in the sidebar. The Workspace uses native Streamlit columns with a 65:35 split between conversation and the Agent Inspector. Native columns and widgets handle narrow layouts. Browser verification at the target widths is pending.

The palette uses a #101010 canvas, #191919 sidebar, #232323 elevated sidebar surface, #303030 borders, and #FF3B10 primary actions. Native semantic colors indicate success, warnings, errors, evidence, and information. Widget borders and 10px radius are configured in Streamlit. System fonts and native focus behavior keep the app independent of external font and script assets.

The Inspector reads one stored run and presents activity, evidence filters, verification checks, duration and usage, report downloads and recorded replay. The graph renders up to 24 nodes from actual evidence links and includes a tabular fallback. Product tables come from validated inventory observations. The compact settings panel shows effective application limits and allows a mode choice. It does not edit configuration files.

Session history retains 12 runs. Starting a conversation clears the active context. Explicit history deletion requires confirmation. Artifact previews neutralize resource embeds, preserve the original bytes for download, and validate the artifact's run, basename, MIME, and byte count. Browser telemetry is disabled in local configuration.

## 1. Design purpose

Make the difference between a chatbot and a tool-using agent visible. The interface prioritizes user goals, verified results, tool inputs/outputs and the action-observation cycle over decoration. A developer should be able to understand what the application actually executed without needing to read terminal logs. Do not expose private chain-of-thought, provider thought signatures or raw credentials.

## 2. Visual system

| Token | Value | Usage |
|---|---|---|
| Background | #101010 | App canvas |
| Surface | #191919 | Cards, panels |
| Raised surface | #252525 | Selected items, user messages |
| Accent | #FF3B10 | Focus, primary action, active tool |
| Text | #F5F5F5 | Primary labels and answers |
| Muted text | #A1A1AA | Metadata and secondary labels |
| Border | #303030 | Panel separation |
| Success | #22C55E | Actual successful completion |
| Error | #EF4444 | Failure and validation errors |
| Warning | #F59E0B | Incomplete result, limits |

Use Inter or a system sans-serif fallback; use JetBrains Mono or a system monospace fallback for tool names/JSON. No external font download required. Use 4/8/12/16/24/32 px spacing rhythm; approximately 8 px rounded corners. Avoid excessive gradients, glow, elaborate animations and custom JS. Prefer Streamlit native components and theme settings. In `.streamlit/config.toml`, map the theme to dark base, primaryColor, backgroundColor, secondaryBackgroundColor and textColor. The design tokens are guidance, not a requirement to override every native component. Maintain contrast, keyboard access, focus visibility and text labels for all states; do not rely only on color.

## 3. Workspace layout

```text
+---------------------------------------------------------------+
| MiniMind / Agentic intelligence workspace    Model / Status   |
+---------------------+-------------------+---------------------+
| Tool calls          | Model iterations  | Duration            |
+------------------------------------------+--------------------+
| Goal / conversation                      | Execution trace    |
|                                          | 01 Goal received   |
| User: ...                                | 02 Tool requested  |
| MiniMind: answer grounded in tools       | 03 Tool succeeded  |
|                                          | 04 Observation     |
| Report preview / Download Markdown       | 05 Completed       |
|                                          | Expand for details |
+------------------------------------------+--------------------+
| Give your agent a goal...                                     |
+---------------------------------------------------------------+
| Sidebar: registered tools, examples, new session, limitations  |
+---------------------------------------------------------------+
```

Desktop: use native Streamlit wide layout and roughly 3:2 columns for chat and trace. On narrow screens favor a readable single-column flow or native responsive behavior; avoid brittle CSS targeting generated class names. Sidebar holds tool descriptions, example prompts and reset. Chat input remains easy to find. Use native Streamlit chat messages, status indicators, expanders, metrics and download button; no custom frontend build.

## 4. Component behavior

| Component | Required behavior |
|---|---|
| Header | MiniMind wordmark, subtitle, configured model or “Not configured”, status text |
| Chat | Submit nonempty goal once; render role-separated history and final answer; preserve on reruns |
| Status | IDLE, ANALYZING, TOOL_SELECTED, EXECUTING, OBSERVING, COMPLETED, FAILED or LIMIT_REACHED, tied to actual events |
| Metrics | Tool dispatch attempts, model request attempts, elapsed seconds from monotonic run timestamps; show dashes before run |
| Trace | Chronological events; tool name, status, time and sanitized arguments/results in expanders; distinguish request, actual execution and result |
| Tools | Read-only list: calculator, search_knowledge, generate_report, descriptions and sample use |
| Report | Render safe Markdown and explicit download of stored latest successful artifact; no arbitrary filesystem write |
| Examples | Catalog report; price of three wireless mice; what is an AI agent? Prefill or explicitly run once; no hidden auto-submit |
| Reset | Clear chat, provider history, trace, report and metrics; no API request |
| Error | Friendly summary and actionable next step; no traceback, raw provider payload or key |

The trace can update synchronously as events arrive or render after the run if streaming UI is not ready. Never simulate live steps to look faster. Status badges and metrics reflect real state only. Make clear that tools are local and the catalog is fictional.

## 5. Interaction flows and states

### First launch / Phase 1

Render title, short description, honest “Foundation ready — agent not implemented” notice and a hint to consult README. No API calls, fake answer, fake trace, fabricated metrics or active chat submission. App must start without credentials. Later, remove scaffold notice only when actual agent integration exists.

### Configured, idle

Present examples, registered tool descriptions and empty state: “Give MiniMind a goal to see its tool execution.” Metrics use dashes, not invented zeros presented as prior measurements. If credentials or model missing, show setup instructions and do not send a request.

### Running

Prevent duplicate processing of the same submission. Display actual progress, avoid misleading percent-complete indicator when total steps unknown. A requested tool is not necessarily executed successfully. Tool failures must show error status even if the agent later recovers. Do not offer a fake cancellation control.

### Complete / failed

On complete, show final text, measured metrics and actual chronological trace. Show report only if generated in that run. On failure or limit reached, label result incomplete, preserve available safe trace, and give clear retry/setup guidance. Do not show a completion check if the run failed. Clear stale report state when new run starts; retain successful current-run artifact on a later failure only if marked partial.

### Rerun / reset / download

Widget interactions must not send a new model request except a newly submitted goal. Store artifact in session state and download it directly. Reset returns to idle, clears prior history and report, and does not create an API request. Session state is temporary and may reset on browser reconnect.

## 6. Accessibility, privacy and quality

- No `unsafe_allow_html=True` for user/model/tool content. Render bounded Markdown and sanitized JSON with native widgets. Do not display raw HTML from a report.
- Ensure color contrast and meaningful labels, small-screen readability, logical tab order, and visible error states.
- Avoid logging or displaying keys, private reasoning, or raw SDK response metadata. Redact and truncate tool details where appropriate; advise users not to enter sensitive data sent to Gemini.
- Confirm title, model label, trace, final results, status and report all refer to the same latest run.
- For screenshots and demos use fictional data and sanitized execution logs. Label mockups separately from actual screenshots.

## 7. Acceptance and implementation priorities

P0: chat, actual trace, clear status/error, honest empty state and basic readable layout. P1: full visual polish, example prompts, metrics and responsive refinements; report preview/download remains a planned feature. If constrained, defer decoration before removing essential behavior. Use native components rather than spending hours on unsupported CSS. Design review is complete when a new viewer can follow the request → tool → observation → answer cycle, with no misleading execution claims.

References: [Streamlit chat API](https://docs.streamlit.io/develop/api-reference/chat), [Session State](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state), [Download button](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button).
