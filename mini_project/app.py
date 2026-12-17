from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pandas as pd
import streamlit as st
from groq import Groq

# ==========================================
# 1. APPLICATION CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "player_stats.csv"
MODEL = "openai/gpt-oss-20b"

REQUIRED_COLUMNS = [
    "player",
    "team",
    "format",
    "matches",
    "runs",
    "strike_rate",
    "wickets",
    "economy",
]

NUMERIC_COLUMNS = [
    "matches",
    "runs",
    "strike_rate",
    "wickets",
    "economy",
]

FORMAT_MAP = {
    "t20i": "T20",
    "t20": "T20",
    "odi": "ODI",
    "test": "Test",
}

ALLOWED_SORT_COLUMNS = ["runs", "wickets", "strike_rate", "economy"]


def get_groq_api_key() -> str:
    """Read GROQ_API_KEY safely from st.secrets or environment variables."""
    api_key = ""
    try:
        api_key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        api_key = ""

    if not api_key:
        api_key = os.getenv("GROQ_API_KEY", "")

    return str(api_key).strip()


# ==========================================
# 2. DATASET VALIDATION & CLEANING
# ==========================================

def standardize_format(value: object) -> str | None:
    """Normalize format strings (e.g. T20I -> T20, odi -> ODI)."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    return FORMAT_MAP.get(text.lower(), text)


def validate_cricket_dataframe(raw_df: pd.DataFrame) -> tuple[bool, str, pd.DataFrame]:
    """Validate uploaded CSV DataFrame columns, types, and non-empty records."""
    if raw_df is None or raw_df.empty:
        return False, "The uploaded CSV contains no records.", pd.DataFrame()

    df = raw_df.copy()
    df.columns = [str(col).strip() for col in df.columns]

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        return False, f"Missing required columns: {missing_columns}", pd.DataFrame()

    df = df.dropna(subset=["player"]).copy()

    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=NUMERIC_COLUMNS).copy()
    if df.empty:
        return False, "No valid cricket records found.", pd.DataFrame()

    for col in ["player", "team", "format"]:
        df[col] = df[col].astype(str).str.strip()

    df = df[
        (df["player"] != "")
        & (df["team"] != "")
        & (df["format"] != "")
    ].copy()

    if df.empty:
        return False, "No valid player records found.", pd.DataFrame()

    df["format"] = df["format"].apply(lambda val: standardize_format(val) or val)
    return True, "", df


# ==========================================
# 3. JSON PARSING & AMBIGUITY GUARDRAILS
# ==========================================

def parse_llm_json(raw_text: str) -> dict:
    """Parse JSON safely, stripping optional markdown code fences."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError("Empty response from AI model.")

    cleaned = raw_text.strip()
    fence_match = re.match(
        r"^```(?:json)?\s*(.*?)\s*```$",
        cleaned,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if fence_match:
        cleaned = fence_match.group(1).strip()

    if not cleaned.startswith("{"):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]

    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Expected a JSON object from AI query parser.")
    return parsed


def coerce_number(value: object) -> float | None:
    """Convert numeric values or numeric strings safely, rejecting booleans."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return float(stripped)
        except ValueError:
            return None
    return None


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


def detect_ambiguous_question(question: str) -> str | None:
    """Detect overly broad or underspecified queries before hitting the LLM."""
    text = re.sub(r"[^a-z0-9\s]", " ", question.lower()).strip()
    tokens = set(text.split())
    if not tokens:
        return "Please enter a cricket statistics question."

    has_format = bool(tokens & {"t20", "t20i", "t20s", "odi", "odis", "test", "tests"})
    has_metric = bool(
        tokens
        & {
            "run",
            "runs",
            "scorer",
            "scorers",
            "batsman",
            "batsmen",
            "batter",
            "batters",
            "batting",
            "wicket",
            "wickets",
            "bowler",
            "bowlers",
            "bowling",
            "economy",
            "strike",
        }
    )
    has_numeric = bool(re.search(r"\d", text))

    broad_phrases = ("tell me about cricket", "what is cricket", "about cricket")
    if any(phrase in text for phrase in broad_phrases) and not has_metric and not has_format:
        return (
            "Your question is too broad for this dataset tool. "
            "Please ask about player statistics in the uploaded CSV "
            "(for example, specify a format such as T20, ODI, or Test and a metric "
            "such as runs, wickets, strike rate, or economy)."
        )

    if ("best player" in text or "top player" in text) and not has_format and not has_metric:
        return (
            "Please clarify which cricket format (T20, ODI, or Test) and "
            "performance metric (runs, wickets, strike_rate, or economy) you want to evaluate."
        )

    if ("best bowler" in text or "best batsman" in text or "best batter" in text) and not has_format and not has_numeric:
        return (
            "Please specify a cricket format (T20, ODI, or Test) so I can rank "
            "players accurately from the dataset."
        )

    return None


def normalize_filters(filters: dict) -> dict:
    """Sanitize extracted JSON filters for safe Pandas execution."""
    raw_format = filters.get("format")
    norm_format = standardize_format(raw_format)
    if norm_format not in {"T20", "ODI", "Test"}:
        norm_format = None

    sort_by = filters.get("sort_by")
    if sort_by not in ALLOWED_SORT_COLUMNS:
        sort_by = "runs"

    order = filters.get("order")
    if order not in {"ascending", "descending"}:
        order = "descending"

    player = filters.get("player")
    player_str = str(player).strip() if isinstance(player, str) and player.strip() else None

    team = filters.get("team")
    team_str = str(team).strip() if isinstance(team, str) and team.strip() else None

    return {
        "format": norm_format,
        "min_runs": coerce_number(filters.get("min_runs")),
        "min_wickets": coerce_number(filters.get("min_wickets")),
        "max_economy": coerce_number(filters.get("max_economy")),
        "min_economy": coerce_number(filters.get("min_economy")),
        "sort_by": sort_by,
        "order": order,
        "top_n": coerce_top_n(filters.get("top_n"), default=10),
        "player": player_str,
        "team": team_str,
        "needs_clarification": bool(filters.get("needs_clarification", False)),
        "clarification_message": (
            str(filters.get("clarification_message")).strip()
            if filters.get("clarification_message")
            else None
        ),
    }


# ==========================================
# 4. AI QUESTION TO JSON & PANDAS FILTERING
# ==========================================

def extract_filters(client: Groq, question: str) -> dict:
    """Use Groq to convert a natural-language cricket query into JSON filters."""
    prompt = f"""
You are a cricket statistics query parser.

Convert the user's question into JSON.

Allowed JSON keys:
format, min_runs, min_wickets, max_economy,
min_economy, sort_by, order, top_n, player, team,
needs_clarification, clarification_message.

Rules:
1. format must be T20, ODI, Test or null (convert T20I to T20).
2. sort_by must be runs, wickets, strike_rate or economy.
3. order must be ascending or descending.
4. top_n must be an integer between 1 and 20.
5. For best batsman, sort by runs descending.
6. For best bowler, sort by wickets descending.
7. For economy under 7, use max_economy = 7.
8. Identify format, metric, sorting order, and numerical constraints separately. Do not assume unsupported criteria; use null for unspecified filters.
9. If the question is too broad or ambiguous (e.g., missing both format and performance metric, or unrelated to dataset statistics), set needs_clarification to true and provide a brief clarification_message; otherwise set needs_clarification to false and clarification_message to null.
10. Return only raw valid JSON without markdown code fences.

User question: {question}
"""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )

    parsed = parse_llm_json(response.choices[0].message.content)
    return normalize_filters(parsed)


def filter_players(data: pd.DataFrame, filters: dict) -> pd.DataFrame:
    """Filter and sort cricket records deterministically using Pandas."""
    norm = normalize_filters(filters)
    result = data.copy()

    if norm["format"]:
        result = result[
            result["format"].str.lower() == norm["format"].lower()
        ]

    if norm["min_runs"] is not None:
        result = result[result["runs"] >= norm["min_runs"]]

    if norm["min_wickets"] is not None:
        result = result[result["wickets"] >= norm["min_wickets"]]

    if norm["max_economy"] is not None:
        result = result[result["economy"] <= norm["max_economy"]]

    if norm["min_economy"] is not None:
        result = result[result["economy"] >= norm["min_economy"]]

    if norm["player"]:
        result = result[
            result["player"].str.contains(
                norm["player"],
                case=False,
                na=False,
                regex=False,
            )
        ]

    if norm["team"]:
        result = result[
            result["team"].str.contains(
                norm["team"],
                case=False,
                na=False,
                regex=False,
            )
        ]

    result = result.sort_values(
        by=norm["sort_by"],
        ascending=(norm["order"] == "ascending"),
    )

    return result.head(norm["top_n"])


def generate_answer(client: Groq, question: str, filters: dict, results: pd.DataFrame) -> str:
    """Generate a grounded AI explanation strictly from filtered CSV records."""
    records = results[REQUIRED_COLUMNS].to_dict(orient="records")

    prompt = f"""
You are a cricket statistics analyst.

Answer the user's question using ONLY the
provided CSV records.

User question:
{question}

Applied filters:
{json.dumps(filters)}

Verified CSV records:
{json.dumps(records)}

Rules:
1. Never invent statistics.
2. Never use cricket statistics from memory.
3. Mention only players in the supplied records.
4. Clearly explain the comparison.
5. If the records are insufficient, say so.
6. State that statistics are from the uploaded dataset.
"""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )

    return response.choices[0].message.content


# ==========================================
# 5. TEAM STATISTICS CALCULATION
# ==========================================

def get_team_summary(data: pd.DataFrame, team: str, match_format: str) -> dict | None:
    """Calculate deterministic team summary metrics for a given format."""
    team_data = data[
        (data["team"] == team) & (data["format"] == match_format)
    ].copy()

    if team_data.empty:
        return None

    summary = {
        "team": team,
        "format": match_format,
        "players_available": int(len(team_data)),
        "total_player_runs": int(team_data["runs"].sum()),
        "total_player_wickets": int(team_data["wickets"].sum()),
        "average_player_strike_rate": round(float(team_data["strike_rate"].mean()), 2),
        "average_player_economy": round(float(team_data["economy"].mean()), 2),
    }

    top_batter = team_data.loc[team_data["runs"].idxmax()]
    summary["top_batter"] = {
        "player": top_batter["player"],
        "runs": int(top_batter["runs"]),
        "strike_rate": float(top_batter["strike_rate"]),
    }

    bowling_data = team_data[team_data["wickets"] > 0]
    if not bowling_data.empty:
        top_bowler = bowling_data.loc[bowling_data["wickets"].idxmax()]
        summary["top_bowler"] = {
            "player": top_bowler["player"],
            "wickets": int(top_bowler["wickets"]),
            "economy": float(top_bowler["economy"]),
        }
    else:
        summary["top_bowler"] = None

    return summary


# ==========================================
# 6. STREAMLIT USER INTERFACE
# ==========================================

@st.cache_data
def load_data(file) -> pd.DataFrame:
    """Load CSV data into a Pandas DataFrame."""
    return pd.read_csv(file)


def main() -> None:
    st.set_page_config(
        page_title="Cricket Player Stats Analyst",
        page_icon="🏏",
        layout="wide",
    )

    st.title("🏏 Cricket Player Stats Analyst")
    st.write(
        "Analyze cricket players, compare performances "
        "and generate AI-powered cricket insights."
    )
    st.caption("Statistics are based on the uploaded dataset.")
    st.divider()

    # CSV Upload and Data Loading
    st.sidebar.header("📂 Dataset")
    uploaded_file = st.sidebar.file_uploader("Upload Cricket CSV", type=["csv"])
    use_sample_data = st.sidebar.checkbox("Load project dataset automatically", value=True)

    raw_df = None
    try:
        if uploaded_file is not None:
            raw_df = load_data(uploaded_file)
        elif use_sample_data and DATA_PATH.exists():
            raw_df = load_data(DATA_PATH)
        else:
            st.info("Please upload your cricket statistics CSV.")
            st.stop()
    except Exception as exc:
        st.error(f"Unable to read CSV file: {exc}")
        st.stop()

    is_valid, err_msg, df = validate_cricket_dataframe(raw_df)
    if not is_valid:
        st.error(err_msg)
        st.stop()

    # Dataset Status and Preview
    st.success("Cricket dataset loaded successfully!")
    if uploaded_file is None:
        st.caption("Data source: Local project CSV")

    st.subheader("📊 Dataset Overview")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Records", len(df))
    with col2:
        st.metric("Total Players", df["player"].nunique())
    with col3:
        st.metric("Formats Available", df["format"].nunique())

    st.subheader("Cricket Player Records")
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.divider()

    # Basic Pandas Analysis
    st.subheader("📈 Basic Cricket Analysis")
    df["runs_per_match_proxy"] = df["runs"] / df["matches"].replace(0, pd.NA)

    format_choice = st.selectbox("Select Cricket Format", sorted(df["format"].unique()))
    leaderboard = df[df["format"] == format_choice].sort_values(by="runs", ascending=False)

    st.write(f"### {format_choice} Batting Leaderboard")
    st.dataframe(
        leaderboard[
            ["player", "team", "matches", "runs", "strike_rate", "runs_per_match_proxy"]
        ],
        use_container_width=True,
        hide_index=True,
    )
    st.caption(
        "Runs per match is a simple performance proxy, "
        "not an official batting average."
    )

    # Groq API Configuration
    st.divider()
    st.header("🤖 AI Cricket Assistant")

    api_key = get_groq_api_key()
    if not api_key:
        st.warning("Groq API key not found. Configure your secrets.")
        st.stop()

    client = Groq(api_key=api_key)
    st.success("Groq AI connected successfully!")

    # AI Question Input
    st.subheader("Ask Cricket Questions")
    user_question = st.text_input(
        "Enter your cricket statistics question",
        placeholder="Example: Find the best T20 bowler with economy under 7",
    )
    ask_button = st.button("🔍 Analyze Question", type="primary")

    if ask_button:
        if not user_question.strip():
            st.warning("Please enter a question.")
        else:
            clarification = detect_ambiguous_question(user_question)
            if clarification:
                st.info(clarification)
            else:
                try:
                    with st.spinner("Understanding your question..."):
                        filters = extract_filters(client, user_question)

                    if filters.get("needs_clarification"):
                        st.info(
                            filters.get("clarification_message")
                            or "Please specify a cricket format (T20, ODI, or Test) and metric."
                        )
                    else:
                        display_filters = {
                            k: v
                            for k, v in filters.items()
                            if k not in {"needs_clarification", "clarification_message"}
                        }
                        st.subheader("Extracted JSON Filters")
                        st.json(display_filters)

                        with st.spinner("Filtering cricket records..."):
                            results = filter_players(df, filters)

                        if results.empty:
                            st.warning("No matching players found.")
                        else:
                            st.subheader("Filtered Player Results")
                            st.dataframe(results, use_container_width=True, hide_index=True)

                            with st.spinner("Generating AI analysis..."):
                                answer = generate_answer(client, user_question, display_filters, results)

                            st.subheader("🏏 AI Analysis")
                            st.write(answer)
                            st.caption("Data as per uploaded file – synthetic demonstration dataset.")
                except Exception as exc:
                    st.error(f"AI analysis failed: {exc}")

    # Player Comparison
    st.divider()
    st.header("⚔️ Player Comparison")
    st.write("Compare the performance of two cricket players in the same format.")

    players = sorted(df["player"].unique())
    col1, col2 = st.columns(2)
    with col1:
        player1 = st.selectbox("Select First Player", players, key="player1")
    with col2:
        player2 = st.selectbox(
            "Select Second Player",
            players,
            index=1 if len(players) > 1 else 0,
            key="player2",
        )

    comparison_format = st.selectbox(
        "Select Format",
        sorted(df["format"].unique()),
        key="comparison_format",
    )
    compare_button = st.button("⚔️ Compare Players", type="primary")

    if compare_button:
        if player1 == player2:
            st.warning("Please select two different players.")
        else:
            p1 = df[(df["player"] == player1) & (df["format"] == comparison_format)]
            p2 = df[(df["player"] == player2) & (df["format"] == comparison_format)]

            if p1.empty or p2.empty:
                st.warning("One or both players do not have records in this format.")
            else:
                record1 = p1.iloc[0]
                record2 = p2.iloc[0]
                comparison_data = pd.DataFrame([record1, record2])

                st.subheader(f"{player1} vs {player2}")
                st.dataframe(
                    comparison_data[REQUIRED_COLUMNS],
                    use_container_width=True,
                    hide_index=True,
                )

                comparison_prompt = f"""
You are a cricket statistics analyst.

Compare these two players using ONLY the
statistics provided below.

Player 1:
{record1.to_dict()}

Player 2:
{record2.to_dict()}

Rules:
1. Use only the supplied statistics.
2. Compare batting and bowling performance.
3. Mention statistical advantages.
4. Do not invent any statistics.
5. Do not use external cricket knowledge.
6. Clearly state that the data is from the uploaded file.

Provide a structured comparison and conclusion.
"""
                try:
                    with st.spinner("Generating player comparison..."):
                        response = client.chat.completions.create(
                            model=MODEL,
                            messages=[{"role": "user", "content": comparison_prompt}],
                            temperature=0.2,
                        )
                        comparison_answer = response.choices[0].message.content

                    st.subheader("🤖 AI Comparison")
                    st.write(comparison_answer)
                    st.caption("Data as per uploaded file – synthetic demonstration dataset.")
                except Exception as exc:
                    st.error(f"Comparison failed: {exc}")

    # AI Match Preview Generator
    st.divider()
    st.header("🏆 AI Match Preview Generator")
    st.write("Generate a cricket match preview using statistics from two selected teams.")

    available_teams = sorted(df["team"].unique())
    available_formats = sorted(df["format"].unique())

    col1, col2 = st.columns(2)
    with col1:
        team1 = st.selectbox("Select First Team", available_teams, key="preview_team1")
    with col2:
        team2 = st.selectbox(
            "Select Second Team",
            available_teams,
            index=1 if len(available_teams) > 1 else 0,
            key="preview_team2",
        )

    preview_format = st.selectbox("Select Match Format", available_formats, key="preview_format")
    generate_preview = st.button("🏏 Generate Match Preview", type="primary")

    if generate_preview:
        if team1 == team2:
            st.warning("Please select two different teams.")
        else:
            summary1 = get_team_summary(df, team1, preview_format)
            summary2 = get_team_summary(df, team2, preview_format)

            if summary1 is None or summary2 is None:
                st.warning("Insufficient records for one or both teams in the selected format.")
            else:
                st.subheader(f"{team1} vs {team2} – {preview_format}")
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"### {team1}")
                    st.metric("Player Runs (Combined)", summary1["total_player_runs"])
                    st.metric("Player Wickets (Combined)", summary1["total_player_wickets"])
                    st.write("Top Batter:", summary1["top_batter"]["player"])
                    st.write(
                        "Top Bowler:",
                        summary1["top_bowler"]["player"]
                        if summary1["top_bowler"]
                        else "Not available",
                    )

                with col2:
                    st.markdown(f"### {team2}")
                    st.metric("Player Runs (Combined)", summary2["total_player_runs"])
                    st.metric("Player Wickets (Combined)", summary2["total_player_wickets"])
                    st.write("Top Batter:", summary2["top_batter"]["player"])
                    st.write(
                        "Top Bowler:",
                        summary2["top_bowler"]["player"]
                        if summary2["top_bowler"]
                        else "Not available",
                    )

                preview_prompt = f"""
You are a professional cricket match preview analyst.

Generate a match preview for:

Team 1:
{json.dumps(summary1)}

Team 2:
{json.dumps(summary2)}

Rules:
1. Use ONLY the supplied statistics.
2. Maximum 150 words.
3. Discuss batting and bowling strengths.
4. Mention the leading batter and bowler for each team.
5. Compare the available statistical indicators.
6. Do not invent player statistics.
7. Do not predict the winner as a certainty.
8. If data is limited, clearly mention the limitation.
9. Do not introduce external cricket knowledge.
10. Clearly state that this preview uses uploaded dataset statistics.

Write a clear and professional match preview.
"""
                try:
                    with st.spinner("Generating AI match preview..."):
                        response = client.chat.completions.create(
                            model=MODEL,
                            messages=[{"role": "user", "content": preview_prompt}],
                            temperature=0.2,
                        )
                        preview = response.choices[0].message.content

                    st.subheader("📝 AI Match Preview")
                    st.write(preview)
                    st.caption("Data as per uploaded file – synthetic demonstration dataset.")
                except Exception as exc:
                    st.error(f"Match preview generation failed: {exc}")

    # Player Performance Visualizations
    st.divider()
    st.header("📊 Cricket Performance Dashboard")

    chart_format = st.selectbox(
        "Choose format for performance charts",
        sorted(df["format"].unique()),
        key="chart_format",
    )
    chart_metric = st.selectbox(
        "Choose performance metric",
        ["runs", "wickets", "strike_rate", "economy"],
        key="chart_metric",
    )

    chart_data = df[df["format"] == chart_format].copy()
    ascending_order = chart_metric == "economy"
    chart_data = chart_data.sort_values(by=chart_metric, ascending=ascending_order).head(10)

    st.subheader(f"Top 10 Players by {chart_metric.replace('_', ' ').title()}")
    st.bar_chart(chart_data.set_index("player")[[chart_metric]], horizontal=True)
    st.dataframe(
        chart_data[["player", "team", "matches", "runs", "strike_rate", "wickets", "economy"]],
        use_container_width=True,
        hide_index=True,
    )

    # Two-Player Comparison Chart
    st.divider()
    st.subheader("⚔️ Visual Player Comparison")

    chart_player1 = st.selectbox("First player", sorted(df["player"].unique()), key="chart_player1")
    chart_player2 = st.selectbox(
        "Second player",
        sorted(df["player"].unique()),
        index=1 if df["player"].nunique() > 1 else 0,
        key="chart_player2",
    )
    chart_compare_format = st.selectbox(
        "Comparison format",
        sorted(df["format"].unique()),
        key="chart_compare_format",
    )

    if chart_player1 == chart_player2:
        st.warning("Select two different players.")
    else:
        comparison_chart_data = df[
            df["player"].isin([chart_player1, chart_player2])
            & (df["format"] == chart_compare_format)
        ].copy()

        if len(comparison_chart_data) == 2:
            comparison_chart_data = comparison_chart_data.set_index("player")

            st.write("### Runs Comparison")
            st.bar_chart(comparison_chart_data[["runs"]], horizontal=True)

            st.write("### Wickets Comparison")
            st.bar_chart(comparison_chart_data[["wickets"]], horizontal=True)

            st.write("### Strike Rate Comparison")
            st.bar_chart(comparison_chart_data[["strike_rate"]], horizontal=True)

            st.write("### Economy Comparison")
            st.bar_chart(comparison_chart_data[["economy"]], horizontal=True)
        else:
            st.warning("One or both players do not have records in this format.")


if __name__ == "__main__":
    main()
