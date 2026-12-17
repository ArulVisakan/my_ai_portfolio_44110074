# Cricket Player Stats Analyst – Test Log

This test log tracks the 10 planned functional, edge-case, and vague-input tests for [`app.py`](app.py) against [`data/player_stats.csv`](data/player_stats.csv) and Groq model `openai/gpt-oss-20b`.

> **Verification Status Note:** Live Streamlit UI workflows (`Dataset Overview`, `ODI Batting Leaderboard`, `"Find the best T20 bowler with economy under 8"`, `Virat Kohli vs Rohit Sharma` ODI comparison, and `India vs Australia – ODI` Match Preview) were captured in [`mini_project_documentation.pdf`](mini_project_documentation.pdf) (Screenshots 1–8). Automated Python execution and live Groq API re-tests for the updated `app.py` clarification and normalization rules remain **Pending** in an environment with Python + `GROQ_API_KEY` configured.

---

## 1. Normal Test Cases

| Test | Input | Expected Result | Observed Evidence / Code Coverage | Status |
|---|---|---|---|---|
| 1 | `Find the best T20 bowler with economy under 7` | Filter `T20` players by `economy <= 7` and rank by `wickets` descending | Similar query (`economy under 8`) verified in `mini_project_documentation.pdf` Screenshot 4 (`format: "T20"`, `sort_by: "wickets"`); `standardize_format()` now also normalizes `T20I -> T20`. | Pending live re-test (`under 7`) |
| 2 | `Show the top 5 ODI batsmen by runs` | Display top 5 ODI run scorers | ODI batting leaderboard verified in Screenshot 3 (`Rohit Sharma` `6311`, `Marnus Labuschagne` `5644`, `Travis Head` `5406`, etc.); `top_n` handling in `filter_players()`. | Pending live AI re-test |
| 3 | `Find the top 5 Test wicket takers` | Display top 5 Test wicket takers | Handled by `extract_filters()` (`format: "Test"`, `sort_by: "wickets"`, `top_n: 5`) + `filter_players()`. | Pending live re-test |
| 4 | `Find India players in ODI format` | Display matching Indian ODI records | Handled by `filter_players()` (`format: "ODI"`, `team: "India"`); `10` Indian players exist in `player_stats.csv`. | Pending live re-test |
| 5 | `Compare Virat Kohli and Babar Azam in ODI` | Display both players and AI comparison | Player Comparison workflow verified in Screenshot 5 (`Virat Kohli` vs `Rohit Sharma` in `ODI`). | Pending live re-test (`Babar Azam`) |

## 2. Edge Cases

| Test | Input | Expected Result | Observed Evidence / Code Coverage | Status |
|---|---|---|---|---|
| 6 | `Find players with more than 100000 runs` | Display `"No matching players found."` | `filter_players()` returns empty DataFrame when `min_runs > max(runs)` (`6311` in `player_stats.csv`), triggering `st.warning("No matching players found.")`. | Pending live re-test |
| 7 | `Find a player named Lionel Messi` | Display `"No matching players found."` | `filter_players()` uses literal substring match (`regex=False`) and returns empty DataFrame. | Pending live re-test |
| 8 | `Find the best bowler` | Ask for clarification on missing format | `detect_ambiguous_question()` in `app.py` now intercepts `"best bowler"` without a format and prompts the user to specify `T20`, `ODI`, or `Test`. | Implemented; pending live re-test |

## 3. Vague Inputs

| Test | Input | Expected Result | Observed Evidence / Code Coverage | Status |
|---|---|---|---|---|
| 9 | `Tell me about cricket` | Handle broad question without inventing statistics | `detect_ambiguous_question()` intercepts broad queries without format/metrics before calling Groq and prompts for dataset-specific criteria. | Implemented; pending live re-test |
| 10 | `Who is the best player?` | Explain that format and performance criteria are needed | `detect_ambiguous_question()` + updated `extract_filters()` `needs_clarification` rule instruct the user to specify a format and metric. | Implemented; pending live re-test |

---

## 4. Prompt & Code Improvement Summary

- **Original Query Prompt:** `Convert the user's question into JSON filters.`
- **Improvements Applied in `app.py` and `prompts/prompts.md`:**
  1. Explicitly separated format, metric, sorting order, and numerical constraints (`null` for unspecified filters) and converted `T20I` → `T20`.
  2. Added `parse_llm_json()` to strip markdown fences before `json.loads()`, `coerce_number()` / `coerce_top_n()` to prevent string/boolean `TypeError`s, and `get_groq_api_key()` for safe local fallback when `.streamlit/secrets.toml` is absent.
  3. Added deterministic `detect_ambiguous_question()` plus `needs_clarification` / `clarification_message` in `extract_filters()` so vague prompts like `"Find the best player."` or `"Who is the best player?"` request a format (`T20`, `ODI`, `Test`) and metric (`runs`, `wickets`, `strike_rate`, `economy`) instead of defaulting silently to batting runs.

## 5. Improvement and Retest Status

- **Original Test:** `Find the best player.`
- **Expected:** Identify that the question is ambiguous and request a cricket format or performance criterion.
- **Current Status:** Clarification logic implemented in [`app.py`](app.py) (`detect_ambiguous_question` + `needs_clarification` schema); live Streamlit + Groq re-test to be recorded after deploying to Streamlit Cloud with `GROQ_API_KEY`.
