# Cricket Player Stats Analyst

**Deliverable:** Individual AI Mini-Project  
**Live Streamlit App:** https://myaiportfolio44110074-arvfweaj2gs4tgmpzzrd9m.streamlit.app/  
**GitHub Repository:** https://github.com/ArulVisakan/my_ai_portfolio_44110074/tree/main/mini_project  

---

## 1. Problem

Cricket generates large volumes of player statistics across `T20`, `ODI`, and `Test` formats (matches, runs, strike rate, wickets, and economy). Manually filtering spreadsheets, comparing players across formats, and writing match previews is slow, while asking a standard chatbot directly risks fabricated statistics from model memory.

---

## 2. Solution (Workflow, Prompts & Implementation)

This application separates **deterministic Pandas computation** from **Groq LLM (`openai/gpt-oss-20b`) language understanding and explanation** inside a Streamlit interface:

1. **CSV Upload & Schema Validation (`validate_cricket_dataframe` in `app.py`):**
   - Loads an uploaded `.csv` via `st.file_uploader` or the project dataset (`data/player_stats.csv`).
   - Verifies all 8 required columns (`player`, `team`, `format`, `matches`, `runs`, `strike_rate`, `wickets`, `economy`), coerces numeric fields, drops invalid rows, and standardizes `T20I` to `T20`.
2. **Deterministic Pandas Leaderboards & Metrics:**
   - Computes dataset totals (`150` records, `50` players, `3` formats), `runs_per_match_proxy`, format-wise batting leaderboards, and team match-preview aggregates (`get_team_summary`) strictly in Pandas.
3. **Natural-Language Query to JSON Filters (`extract_filters` in `app.py`):**
   - Converts natural-language questions into structured JSON filters (`format`, `min_runs`, `min_wickets`, `max_economy`, `min_economy`, `sort_by`, `order`, `top_n`, `player`, `team`, `needs_clarification`, `clarification_message`) using `temperature=0`.
   - `detect_ambiguous_question()` intercepts broad or underspecified prompts (`"Tell me about cricket"`, `"Who is the best player?"`, `"Find the best bowler"`) before calling the API.
4. **JSON Sanitization & Pandas Filtering (`parse_llm_json`, `normalize_filters`, `filter_players`):**
   - Strips optional markdown fences via `parse_llm_json()`.
   - Normalizes `"T20I"` → `"T20"`, safely coerces numeric thresholds, rejects boolean `top_n` values, and performs literal substring matching (`regex=False`).
5. **Grounded AI Explanations, Comparisons & Match Previews:**
   - Sends **only** the Pandas-filtered records (or `get_team_summary` JSON) to `openai/gpt-oss-20b` (`temperature=0.2`) to generate grounded answers, head-to-head player comparisons, and ≤150-word match previews.

All prompts are documented in [`prompts/prompts.md`](prompts/prompts.md).

---

## 3. Working Demo (Live App & Observed Outputs)

- **Live Deployed App:** https://myaiportfolio44110074-arvfweaj2gs4tgmpzzrd9m.streamlit.app/
- **Local Run Command:** `streamlit run app.py`
- **Dataset:** [`data/player_stats.csv`](data/player_stats.csv) — `150` synthetic records (`50` players × `3` formats: `T20I`/`T20`, `ODI`, `Test`).

### Verified Live App Observations (from [`mini_project_documentation.pdf`](mini_project_documentation.pdf))

- **Dataset Overview (Screenshots 1–2):** `150` Total Records, `50` Total Players, `3` Formats Available.
- **ODI Batting Leaderboard (Screenshot 3):** Top 3 in `player_stats.csv` — `Rohit Sharma` (`250` matches, `6,311` runs, `100.61` SR), `Marnus Labuschagne` (`231` matches, `5,644` runs, `98.35` SR), `Travis Head` (`195` matches, `5,406` runs, `99.23` SR).
- **AI Question Answering (Screenshot 4):**
  - Query: `"Find the best T20 bowler with economy under 8"`
  - Extracted JSON Filters: `{"format": "T20", "min_runs": null, "min_wickets": null, "max_economy": 8, "min_economy": null, "sort_by": "wickets", "order": "descending", "top_n": null}`
- **Player Comparison (Screenshot 5):** `Virat Kohli` (`66` matches, `1,185` runs, `91.97` SR, `9` wickets, `6.35` econ) vs. `Rohit Sharma` (`250` matches, `6,311` runs, `100.61` SR, `25` wickets, `4.48` econ) in `ODI`.
- **AI Match Preview (Screenshot 6):** `India vs Australia – ODI` — India (`31,902` combined runs, `836` combined wickets, Top Batter `Rohit Sharma`) vs. Australia (`25,347` combined runs, `1,162` combined wickets, Top Batter `Marnus Labuschagne`).

---

## 4. Testing & Improvements

- **Documented Test Matrix:** [`test-log.md`](test-log.md) defines 10 normal, edge-case, and vague-input test cases.
- **Improvements Applied in `app.py`:**
  - Added `parse_llm_json()` to handle markdown-fenced JSON responses safely.
  - Added `standardize_format()` + `normalize_filters()` so LLM outputs of `"T20I"` match the standardized `"T20"` DataFrame rows.
  - Added `coerce_number()` and `coerce_top_n()` (rejecting `bool` values and safely parsing numeric strings).
  - Added `detect_ambiguous_question()` and `needs_clarification` prompt rules to handle vague inputs (`"Find the best bowler"`, `"Tell me about cricket"`, `"Who is the best player?"`).
  - Added `get_groq_api_key()` so missing local `.streamlit/secrets.toml` files fall back cleanly to `GROQ_API_KEY` environment variables.
- **Verification Note:** Interactive live-API execution of the updated query-clarification cases requires a configured `GROQ_API_KEY` on Streamlit Community Cloud (or a local Python environment with `GROQ_API_KEY`) and is marked `Pending` live re-test in [`test-log.md`](test-log.md).

---

## 5. Responsible AI Checks

- **No LLM Math or Memorized Stats:** All filtering, sorting, leaderboards, and team totals run deterministically in Pandas; prompts explicitly forbid inventing statistics or using external cricket memory.
- **Synthetic Dataset Disclosure:** The UI and [`mini_project_documentation.pdf`](mini_project_documentation.pdf) explicitly label `data/player_stats.csv` as a synthetic demonstration dataset, not official international career statistics.
- **Secret Hygiene:** `GROQ_API_KEY` is loaded via `st.secrets` or environment variables; `.streamlit/secrets.toml` and `.env` are excluded via [`.gitignore`](.gitignore), with [`.env.example`](.env.example) provided as a safe template.

---

## Project Files

- [`app.py`](app.py) — Streamlit application, Groq extraction/explanation calls, and Python validation guards
- [`prompts/prompts.md`](prompts/prompts.md) — Prompt templates and prompt change log
- [`test-log.md`](test-log.md) — 10-case test matrix and honest verification status
- [`data/player_stats.csv`](data/player_stats.csv) — 150 synthetic cricket records
- [`mini_project_documentation.pdf`](mini_project_documentation.pdf) — Full documentation with 8 live app screenshots
- [`requirements.txt`](requirements.txt) — Python dependencies (`streamlit`, `pandas`, `groq`)
- [`.env.example`](.env.example) & [`.gitignore`](.gitignore) — Safe environment template and secret exclusions
