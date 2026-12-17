# 4. AI Mini-Project — Cricket Player Stats Analyst

**Live Streamlit App:** https://myaiportfolio44110074-arvfweaj2gs4tgmpzzrd9m.streamlit.app/  
**Application Source Directory:** [`../mini_project/`](../mini_project/) *(kept in `mini_project/` as the active Streamlit Community Cloud deployment entrypoint)*

---

## Overview

**Cricket Player Stats Analyst** is a Streamlit + Pandas + Groq (`openai/gpt-oss-20b`) web application that lets users analyze cricket player records across `T20`, `ODI`, and `Test` formats using natural-language queries, head-to-head player comparisons, team match previews, and interactive visualizations—while keeping all filtering and numerical math deterministic in Pandas.

---

## Deliverable Files (Located in [`mini_project/`](../mini_project/))

- [`../mini_project/README.md`](../mini_project/README.md) — Full project documentation (problem, architecture, working demo, testing, improvements, Responsible AI checks)
- [`../mini_project/app.py`](../mini_project/app.py) — Streamlit application, Groq integration, JSON parsing, and Pandas filtering/aggregation
- [`../mini_project/data/player_stats.csv`](../mini_project/data/player_stats.csv) — 150 synthetic cricket records (50 players × 3 formats)
- [`../mini_project/prompts/prompts.md`](../mini_project/prompts/prompts.md) — Query parser, grounded analyst, comparison, and match-preview prompts
- [`../mini_project/test-log.md`](../mini_project/test-log.md) — 10-case test matrix, observed UI screenshots, and prompt/code improvements
- [`../mini_project/mini_project_documentation.pdf`](../mini_project/mini_project_documentation.pdf) — Full 15-page project report with 8 live app screenshots
- [`../mini_project/requirements.txt`](../mini_project/requirements.txt) — Python dependencies (`streamlit`, `pandas`, `groq`)
- [`../mini_project/.env.example`](../mini_project/.env.example) & [`../mini_project/.gitignore`](../mini_project/.gitignore) — Secret hygiene templates
