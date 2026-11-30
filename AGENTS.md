# MiniMind engineering instructions

- Keep changes within the requested phase and use a separate phase branch. Use the agreed review workflow for publication.
- Reuse the Google Gen AI SDK and the existing dispatcher. Preserve complete native model turns and ordered function responses.
- Keep execution bounded and domain tools allowlisted, validated, deterministic, and free of external side effects.
- Keep credentials and provider internals out of committed files, UI traces, and exports. Treat tool inputs and outputs as untrusted.
- Run offline tests with the project virtual environment. Run paid Gemini checks only with explicit authorization and the existing opt-in.
- Report observed results, unresolved limitations, and pending live verification accurately.
