# 2. AI Coding — Code Written by AI, Bugs Found & Fixes

## Code Written by AI
While building **Cricket Player Stats Analyst** ([`mini_project/app.py`](../mini_project/app.py)), AI-assisted Python code was used to translate natural-language cricket questions into structured JSON filters via the Groq API (`openai/gpt-oss-20b`), filter and aggregate `data/player_stats.csv` with Pandas, and generate grounded comparisons and match previews.

## Bugs & Edge-Case Failures Found & Fixed

### Bug 1: `T20I` Format Mismatch & Unsafe Filter Coercion in `filter_players()`
- **How It Was Found:** Inspecting `app.py` against `data/player_stats.csv` showed that `app.py` standardizes `"T20I"` rows in the DataFrame to `"T20"`, yet `filter_players()` compared `filters["format"]` directly without normalizing `"T20I"` back to `"T20"`. In addition, numeric thresholds (`min_runs`, `max_economy`) returned as strings by an LLM would raise a Pandas `TypeError`, and `isinstance(True, int)` in Python allowed boolean `top_n` values to pass validation.
- **Fix Applied (`mini_project/app.py`):**
  1. Added `standardize_format()` and `normalize_filters()` so `"T20I"` / `"t20i"` / `"t20"` always normalize to `"T20"`.
  2. Added `coerce_number()` and `coerce_top_n()` to safely parse numeric strings while rejecting booleans (`isinstance(value, bool)`).
  3. Added `regex=False` to `.str.contains()` for `player` and `team` filters so special characters never trigger regex errors.

```python
def coerce_top_n(value: object, default: int = 10) -> int:
    """Validate top_n as an integer in [1, 20], rejecting booleans."""
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value if 1 <= value <= 20 else default
    if isinstance(value, float) and value.is_integer():
        int_val = int(value)
        return int_val if 1 <= int_val <= 20 else default
    if isinstance(value, str) and value.strip().isdigit():
        int_val = int(value.strip())
        return int_val if 1 <= int_val <= 20 else default
    return default
```

### Bug 2: Unguarded `json.loads()` and `st.secrets.get()` Crashes
- **How It Was Found:** Reviewing `extract_filters()` and Groq configuration in `app.py` showed two runtime failure risks:
  1. If the LLM wraps JSON in markdown fences (```` ```json ... ``` ````), `json.loads()` raises `JSONDecodeError`.
  2. Calling `st.secrets.get("GROQ_API_KEY", ...)` without a `try/except` block fails locally when `.streamlit/secrets.toml` is absent.
- **Fix Applied (`mini_project/app.py`):**
  1. Added `parse_llm_json()` to strip optional markdown code fences and extract the JSON object safely before `json.loads()`.
  2. Added `get_groq_api_key()` to check `st.secrets` inside `try/except` and fall back cleanly to `os.getenv("GROQ_API_KEY", "")`.

### Bug 3: Ambiguous & Broad Queries Defaulting to Arbitrary Leaderboards
- **How It Was Found:** Reviewing `mini_project/test-log.md` Tests 8–10 (`"Find the best bowler"`, `"Tell me about cricket"`, `"Who is the best player?"`) showed that `extract_filters()` previously fell back to `sort_by="runs"` and returned top batsmen instead of asking the user to clarify missing format or metric criteria.
- **Fix Applied (`mini_project/app.py`):**
  1. Added `detect_ambiguous_question()` to catch broad non-dataset queries (`"Tell me about cricket"`) and underspecified superlative queries (`"Who is the best player?"`, `"Find the best bowler"`) before calling the API.
  2. Updated `extract_filters()` with `needs_clarification` and `clarification_message` fields and wrapped the Streamlit UI inside `main()` under `if __name__ == "__main__":` so pure helper functions remain cleanly importable.
