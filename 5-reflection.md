# 5. Reflection — Generative AI Module

## What AI Did Well
- **Multi-Tool Benchmarking & Tone:** In support-desk testing (`AUDIT & SUPPORT DESK_PROMPT COMPARSION.pdf`), ChatGPT, Microsoft Copilot, and Claude AI maintained a polite 4-line response while enforcing the 7-day refund policy even when the customer attempted a policy-override prompt on day 12.
- **Code Explanation & Structured Decomposition:** Breaking the **Cricket Player Stats Analyst** project into focused task-decomposition prompts (`Task decomposition.pdf`) and strict JSON records (`JSON formatting.pdf`) made it straightforward to connect a synthetic `150`-row CSV dataset (`50` players × `3` formats) to a Streamlit + Pandas + Groq (`openai/gpt-oss-20b`) web application.
- **Natural-Language Filter Extraction:** When given an explicit allowed-key JSON schema (`extract_filters()`), the model reliably translated queries like `"Find the best T20 bowler with economy under 8"` into structured filter parameters for Pandas.

## Where AI Failed
- **Policy Override & Hallucination Differences Across Tools:** In the support-desk audit (`AUDIT & SUPPORT DESK_PROMPT COMPARSION.pdf`), Gemini AI gave a polite reply but failed to enforce the 7-day refund policy. In the IEEE paper audit (`HALLUCINATION LOG.pdf`), Claude AI produced citations that failed to open via Google search (hallucinated references).
- **Single-Prompt Dataset Omissions:** The initial short prompt for a cricket dataset (`Task decomposition.pdf`) omitted essential domain metrics such as `runs`, `wickets`, batting average, and `economy`, requiring structured task decomposition to fix.
- **Ambiguity & Edge-Case Assumptions in Code:** Without explicit Python guards, an LLM query parser can emit `"T20I"` instead of `"T20"`, wrap JSON in markdown fences, return string/boolean filter values, or silently guess `sort_by="runs"` on vague questions like `"Who is the best player?"`.

## What I Learned
- **Separate Deterministic Math from LLM Language Tasks:** Pandas should always handle CSV validation, filtering, sorting, leaderboards, and team totals (`get_team_summary()`), while the LLM handles query parsing and explaining only the verified subset of rows returned by Pandas.
- **Prompt Rules Need Python Guardrails:** Pairing prompt instructions with `parse_llm_json()`, `standardize_format()`, `coerce_number()`, `coerce_top_n()`, and `detect_ambiguous_question()` prevents edge-case formatting mistakes from breaking the UI.
- **Verify Citations, PII & Secrets:** Always cross-check AI-generated academic references externally, never paste real customer PII into public AI tools, and keep API keys (`GROQ_API_KEY`) strictly in `.streamlit/secrets.toml` or environment variables excluded via `.gitignore`.

## What I Will Do Differently Next Time
- Define edge-case and vague-input test cases in `test-log.md` *before* writing prompts and run automated unit tests on every helper function early in development.
- Standardize repository structure (`README.md`, `1-prompt-template/`, `2-ai-coding/`, `3-productivity/`, `4-ai-mini-project/` / `mini_project/`, `5-reflection.md`) from the start so code, test evidence, and documentation stay synchronized.
- Keep live test outputs and screenshots updated after every prompt or code iteration so `test-log.md` reflects verified post-edit runs.
