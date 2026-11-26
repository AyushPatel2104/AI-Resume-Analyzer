# Career Assistant — product model

## What ships today

Career Assistant is **deterministic, grounded coaching** over data already in this product:

- Parsed resume profile and Resume Intelligence signals
- Optional saved job and job match scores
- The `rule_based` provider (`app/services/career_assistant/providers/rule_based.py`)

**“Ask”** (`POST /api/v1/career/ask`) is **not** open-ended chat. The engine routes messages with keyword/intent heuristics to structured actions (review, rewrite, match explanation). Responses are built from stored analysis output, not from a paid third-party LLM.

The UI labels provider name where shown. Do not market Ask as general AI chat.

## Future conversational provider (design sketch, not implemented)

Smallest safe evolution path:

1. Keep `get_career_assistant_provider(settings)` as the single factory.
2. Add a `llm` provider behind feature flag + API key settings (no keys shipped in this repo).
3. Limit LLM calls to **context already assembled** by `build_career_context()` (resume text, match, intelligence) with strict token caps.
4. Preserve `rule_based` as default fallback when the flag is off or the provider errors.
5. Expose `provider` in API responses and surface the same honesty in the UI.

No spend or external API wiring is included in the current release.