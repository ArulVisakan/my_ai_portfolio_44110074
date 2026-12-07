import streamlit as st
import pandas as pd
import os
from pathlib import Path
import json
from groq import Groq

# ==========================================
# 1. APPLICATION CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Cricket Player Stats Analyst",
    page_icon="🏏",
    layout="wide"
)

# Project directory
BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "player_stats.csv"

# Required CSV columns
REQUIRED_COLUMNS = [
    "player",
    "team",
    "format",
    "matches",
    "runs",
    "strike_rate",
    "wickets",
    "economy"
]

# ==========================================
# 2. APPLICATION HEADER
# ==========================================

st.title("🏏 Cricket Player Stats Analyst")

st.write(
    "Analyze cricket players, compare performances "
    "and generate AI-powered cricket insights."
)

st.caption("Statistics are based on the uploaded dataset.")

st.divider()

# ==========================================
# 3. CSV UPLOAD AND DATA LOADING
# ==========================================

st.sidebar.header("📂 Dataset")

uploaded_file = st.sidebar.file_uploader(
    "Upload Cricket CSV",
    type=["csv"]
)

use_sample_data = st.sidebar.checkbox(
    "Load project dataset automatically",
    value=True
)

@st.cache_data
def load_data(file):
    return pd.read_csv(file)

# Select dataset
df = None

try:
    if uploaded_file is not None:
        df = load_data(uploaded_file)

    elif use_sample_data and DATA_PATH.exists():
        df = load_data(DATA_PATH)

    else:
        st.info("Please upload your cricket statistics CSV.")
        st.stop()

except Exception as e:
    st.error(f"Unable to read CSV file: {e}")
    st.stop()


# ==========================================
# 4. DATASET VALIDATION
# ==========================================

missing_columns = [
    col for col in REQUIRED_COLUMNS
    if col not in df.columns
]

if missing_columns:
    st.error(
        f"Missing required columns: {missing_columns}"
    )
    st.stop()

if df.empty:
    st.error("The uploaded CSV contains no records.")
    st.stop()

# Remove rows without player names
df = df.dropna(subset=["player"]).copy()

# Convert numeric columns safely
numeric_columns = [
    "matches",
    "runs",
    "strike_rate",
    "wickets",
    "economy"
]

for col in numeric_columns:
    df[col] = pd.to_numeric(
        df[col],
        errors="coerce"
    )

# Remove records with invalid essential values
df = df.dropna(
    subset=["matches", "runs", "strike_rate",
            "wickets", "economy"]
)

if df.empty:
    st.error("No valid cricket records found.")
    st.stop()

# Clean text columns
for col in ["player", "team", "format"]:
    df[col] = df[col].astype(str).str.strip()

df = df[
    (df["player"] != "") &
    (df["team"] != "") &
    (df["format"] != "")
].copy()

if df.empty:
    st.error("No valid player records found.")
    st.stop()

# Standardize T20I display as T20
df["format"] = df["format"].replace({
    "T20I": "T20",
    "t20i": "T20",
    "t20": "T20",
    "odi": "ODI",
    "test": "Test"
})

# ==========================================
# 5. DATASET STATUS AND PREVIEW
# ==========================================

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

st.dataframe(
    df,
    use_container_width=True,
    hide_index=True
)

st.divider()

# ==========================================
# 6. BASIC PANDAS ANALYSIS
# ==========================================

st.subheader("📈 Basic Cricket Analysis")

# Runs per match proxy
df["runs_per_match_proxy"] = (
    df["runs"] / df["matches"].replace(0, pd.NA)
)

# Format-wise batting leaderboard
format_choice = st.selectbox(
    "Select Cricket Format",
    sorted(df["format"].unique())
)

leaderboard = df[
    df["format"] == format_choice
].sort_values(
    by="runs",
    ascending=False
)

st.write(f"### {format_choice} Batting Leaderboard")

st.dataframe(
    leaderboard[
        ["player", "team", "matches",
         "runs", "strike_rate",
         "runs_per_match_proxy"]
    ],
    use_container_width=True,
    hide_index=True
)

st.caption(
    "Runs per match is a simple performance proxy, "
    "not an official batting average."
)

# ==========================================
# 7. GROQ API CONFIGURATION
# ==========================================

st.divider()
st.header("🤖 AI Cricket Assistant")

api_key = st.secrets.get(
    "GROQ_API_KEY",
    os.getenv("GROQ_API_KEY")
)

if not api_key:
    st.warning("Groq API key not found. Configure your secrets.")
    st.stop()

client = Groq(api_key=api_key)

MODEL = "openai/gpt-oss-20b"

st.success("Groq AI connected successfully!")

# ==========================================
# 8. AI QUESTION INPUT
# ==========================================

st.subheader("Ask Cricket Questions")

user_question = st.text_input(
    "Enter your cricket statistics question",
    placeholder="Example: Find the best T20 bowler with economy under 7"
)

ask_button = st.button(
    "🔍 Analyze Question",
    type="primary"
)

# ==========================================
# 9. AI QUESTION TO JSON CONVERSION
# ==========================================

def extract_filters(question):

    prompt = f"""
You are a cricket statistics query parser.

Convert the user's question into JSON.

Allowed JSON keys:
format, min_runs, min_wickets, max_economy,
min_economy, sort_by, order, top_n, player, team.

Rules:
1. format must be T20, ODI, Test or null.
2. sort_by must be runs, wickets, strike_rate or economy.
3. order must be ascending or descending.
4. top_n must be between 1 and 20.
5. For best batsman, sort by runs descending.
6. For best bowler, sort by wickets descending.
7. For economy under 7, use max_economy = 7.
8. Use null for unspecified filters.
9. Return only valid JSON.

User question: {question}
"""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        response_format={"type": "json_object"},
        temperature=0
    )

    return json.loads(
        response.choices[0].message.content
    )

# ==========================================
# 10. PANDAS FILTERING
# ==========================================

def filter_players(data, filters):

    result = data.copy()

    if filters.get("format"):
        result = result[
            result["format"].str.lower()
            == filters["format"].lower()
        ]

    if filters.get("min_runs") is not None:
        result = result[
            result["runs"] >= filters["min_runs"]
        ]

    if filters.get("min_wickets") is not None:
        result = result[
            result["wickets"] >= filters["min_wickets"]
        ]

    if filters.get("max_economy") is not None:
        result = result[
            result["economy"] <= filters["max_economy"]
        ]

    if filters.get("min_economy") is not None:
        result = result[
            result["economy"] >= filters["min_economy"]
        ]

    if filters.get("player"):
        result = result[
            result["player"].str.contains(
                filters["player"],
                case=False,
                na=False
            )
        ]

    if filters.get("team"):
        result = result[
            result["team"].str.contains(
                filters["team"],
                case=False,
                na=False
            )
        ]

    sort_by = filters.get("sort_by", "runs")
    order = filters.get("order", "descending")

    if sort_by not in [
        "runs", "wickets", "strike_rate", "economy"
    ]:
        sort_by = "runs"

    result = result.sort_values(
        by=sort_by,
        ascending=(order == "ascending")
    )

    top_n = filters.get("top_n", 10)

    if not isinstance(top_n, int) or not 1 <= top_n <= 20:
        top_n = 10

    return result.head(top_n)

# ==========================================
# 11. GROQ FINAL ANSWER
# ==========================================

def generate_answer(question, filters, results):

    records = results[
        ["player", "team", "format", "matches",
         "runs", "strike_rate", "wickets", "economy"]
    ].to_dict(orient="records")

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
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.2
    )

    return response.choices[0].message.content

# ==========================================
# 12. EXECUTE AI ANALYSIS
# ==========================================

if ask_button:

    if not user_question.strip():
        st.warning("Please enter a question.")

    else:
        try:
            with st.spinner("Understanding your question..."):

                filters = extract_filters(user_question)

            st.subheader("Extracted JSON Filters")
            st.json(filters)

            with st.spinner("Filtering cricket records..."):

                results = filter_players(df, filters)

            if results.empty:
                st.warning("No matching players found.")

            else:
                st.subheader("Filtered Player Results")

                st.dataframe(
                    results,
                    use_container_width=True,
                    hide_index=True
                )

                with st.spinner("Generating AI analysis..."):

                    answer = generate_answer(
                        user_question,
                        filters,
                        results
                    )

                st.subheader("🏏 AI Analysis")
                st.write(answer)

                st.caption(
                    "Data as per uploaded file – "
                    "synthetic demonstration dataset."
                )

        except Exception as e:
            st.error(f"AI analysis failed: {e}")

# ==========================================
# 13. PLAYER COMPARISON
# ==========================================

st.divider()

st.header("⚔️ Player Comparison")

st.write(
    "Compare the performance of two cricket players "
    "in the same format."
)

players = sorted(df["player"].unique())

col1, col2 = st.columns(2)

with col1:
    player1 = st.selectbox(
        "Select First Player",
        players,
        key="player1"
    )

with col2:
    player2 = st.selectbox(
        "Select Second Player",
        players,
        index=1 if len(players) > 1 else 0,
        key="player2"
    )

comparison_format = st.selectbox(
    "Select Format",
    sorted(df["format"].unique()),
    key="comparison_format"
)

compare_button = st.button(
    "⚔️ Compare Players",
    type="primary"
)


# ==========================================
# 14. COMPARISON LOGIC
# ==========================================

if compare_button:

    if player1 == player2:
        st.warning("Please select two different players.")

    else:

        p1 = df[
            (df["player"] == player1) &
            (df["format"] == comparison_format)
        ]

        p2 = df[
            (df["player"] == player2) &
            (df["format"] == comparison_format)
        ]

        if p1.empty or p2.empty:

            st.warning(
                "One or both players do not have "
                "records in this format."
            )

        else:

            record1 = p1.iloc[0]
            record2 = p2.iloc[0]

            comparison_data = pd.DataFrame([
                record1,
                record2
            ])

            st.subheader(
                f"{player1} vs {player2}"
            )

            st.dataframe(
                comparison_data[
                    ["player", "team", "format",
                     "matches", "runs",
                     "strike_rate", "wickets", "economy"]
                ],
                use_container_width=True,
                hide_index=True
            )

            # AI comparison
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

                with st.spinner(
                    "Generating player comparison..."
                ):

                    response = client.chat.completions.create(
                        model=MODEL,
                        messages=[
                            {
                                "role": "user",
                                "content": comparison_prompt
                            }
                        ],
                        temperature=0.2
                    )

                    comparison_answer = (
                        response.choices[0]
                        .message.content
                    )

                st.subheader("🤖 AI Comparison")

                st.write(comparison_answer)

                st.caption(
                    "Data as per uploaded file – "
                    "synthetic demonstration dataset."
                )

            except Exception as e:

                st.error(
                    f"Comparison failed: {e}"
                )

# ==========================================
# 15. AI MATCH PREVIEW GENERATOR
# ==========================================

st.divider()

st.header("🏆 AI Match Preview Generator")

st.write(
    "Generate a cricket match preview using "
    "statistics from two selected teams."
)

# Team and format selection

available_teams = sorted(df["team"].unique())
available_formats = sorted(df["format"].unique())

col1, col2 = st.columns(2)

with col1:
    team1 = st.selectbox(
        "Select First Team",
        available_teams,
        key="preview_team1"
    )

with col2:
    team2 = st.selectbox(
        "Select Second Team",
        available_teams,
        index=1 if len(available_teams) > 1 else 0,
        key="preview_team2"
    )

preview_format = st.selectbox(
    "Select Match Format",
    available_formats,
    key="preview_format"
)

generate_preview = st.button(
    "🏏 Generate Match Preview",
    type="primary"
)


# ==========================================
# 16. TEAM STATISTICS CALCULATION
# ==========================================

def get_team_summary(data, team, match_format):

    team_data = data[
        (data["team"] == team) &
        (data["format"] == match_format)
    ].copy()

    if team_data.empty:
        return None

    # Calculate team-level summaries from player records

    summary = {
        "team": team,
        "format": match_format,
        "players_available": int(len(team_data)),
        "total_player_runs": int(team_data["runs"].sum()),
        "total_player_wickets": int(team_data["wickets"].sum()),
        "average_player_strike_rate": round(
            team_data["strike_rate"].mean(), 2
        ),
        "average_player_economy": round(
            team_data["economy"].mean(), 2
        )
    }

    # Top batting performer in the dataset
    top_batter = team_data.loc[
        team_data["runs"].idxmax()
    ]

    summary["top_batter"] = {
        "player": top_batter["player"],
        "runs": int(top_batter["runs"]),
        "strike_rate": float(top_batter["strike_rate"])
    }

    # Top wicket-taker in the dataset
    bowling_data = team_data[
        team_data["wickets"] > 0
    ]

    if not bowling_data.empty:

        top_bowler = bowling_data.loc[
            bowling_data["wickets"].idxmax()
        ]

        summary["top_bowler"] = {
            "player": top_bowler["player"],
            "wickets": int(top_bowler["wickets"]),
            "economy": float(top_bowler["economy"])
        }

    else:
        summary["top_bowler"] = None

    return summary


# ==========================================
# 17. GENERATE MATCH PREVIEW
# ==========================================

if generate_preview:

    if team1 == team2:

        st.warning(
            "Please select two different teams."
        )

    else:

        summary1 = get_team_summary(
            df, team1, preview_format
        )

        summary2 = get_team_summary(
            df, team2, preview_format
        )

        if summary1 is None or summary2 is None:

            st.warning(
                "Insufficient records for one or both teams "
                "in the selected format."
            )

        else:

            st.subheader(
                f"{team1} vs {team2} – {preview_format}"
            )

            # Display team summaries

            col1, col2 = st.columns(2)

            with col1:
                st.markdown(f"### {team1}")

                st.metric(
                    "Player Runs (Combined)",
                    summary1["total_player_runs"]
                )

                st.metric(
                    "Player Wickets (Combined)",
                    summary1["total_player_wickets"]
                )

                st.write(
                    "Top Batter:",
                    summary1["top_batter"]["player"]
                )

                st.write(
                    "Top Bowler:",
                    summary1["top_bowler"]["player"]
                    if summary1["top_bowler"]
                    else "Not available"
                )

            with col2:
                st.markdown(f"### {team2}")

                st.metric(
                    "Player Runs (Combined)",
                    summary2["total_player_runs"]
                )

                st.metric(
                    "Player Wickets (Combined)",
                    summary2["total_player_wickets"]
                )

                st.write(
                    "Top Batter:",
                    summary2["top_batter"]["player"]
                )

                st.write(
                    "Top Bowler:",
                    summary2["top_bowler"]["player"]
                    if summary2["top_bowler"]
                    else "Not available"
                )

            # AI prompt using only calculated dataset summaries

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

                with st.spinner(
                    "Generating AI match preview..."
                ):

                    response = client.chat.completions.create(
                        model=MODEL,
                        messages=[
                            {
                                "role": "user",
                                "content": preview_prompt
                            }
                        ],
                        temperature=0.2
                    )

                    preview = (
                        response.choices[0]
                        .message.content
                    )

                st.subheader("📝 AI Match Preview")

                st.write(preview)

                st.caption(
                    "Data as per uploaded file – "
                    "synthetic demonstration dataset."
                )

            except Exception as e:

                st.error(
                    f"Match preview generation failed: {e}"
                )

# ==========================================
# 18. PLAYER PERFORMANCE VISUALIZATIONS
# ==========================================

st.divider()

st.header("📊 Cricket Performance Dashboard")

chart_format = st.selectbox(
    "Choose format for performance charts",
    sorted(df["format"].unique()),
    key="chart_format"
)

chart_metric = st.selectbox(
    "Choose performance metric",
    ["runs", "wickets", "strike_rate", "economy"],
    key="chart_metric"
)

chart_data = df[
    df["format"] == chart_format
].copy()

# For economy, lower values rank higher
ascending_order = chart_metric == "economy"

chart_data = chart_data.sort_values(
    by=chart_metric,
    ascending=ascending_order
).head(10)

st.subheader(
    f"Top 10 Players by {chart_metric.replace('_', ' ').title()}"
)

st.bar_chart(
    chart_data.set_index("player")[[chart_metric]],
    horizontal=True
)

st.dataframe(
    chart_data[
        ["player", "team", "matches",
         "runs", "strike_rate", "wickets", "economy"]
    ],
    use_container_width=True,
    hide_index=True
)


# ==========================================
# 19. TWO-PLAYER COMPARISON CHART
# ==========================================

st.divider()

st.subheader("⚔️ Visual Player Comparison")

chart_player1 = st.selectbox(
    "First player",
    sorted(df["player"].unique()),
    key="chart_player1"
)

chart_player2 = st.selectbox(
    "Second player",
    sorted(df["player"].unique()),
    index=1 if df["player"].nunique() > 1 else 0,
    key="chart_player2"
)

chart_compare_format = st.selectbox(
    "Comparison format",
    sorted(df["format"].unique()),
    key="chart_compare_format"
)

if chart_player1 == chart_player2:

    st.warning("Select two different players.")

else:

    comparison_chart_data = df[
        (df["player"].isin([
            chart_player1,
            chart_player2
        ])) &
        (df["format"] == chart_compare_format)
    ].copy()

    if len(comparison_chart_data) == 2:

        comparison_chart_data = (
            comparison_chart_data.set_index("player")
        )

        st.write("### Runs Comparison")

        st.bar_chart(
            comparison_chart_data[["runs"]],
            horizontal=True
        )

        st.write("### Wickets Comparison")

        st.bar_chart(
            comparison_chart_data[["wickets"]],
            horizontal=True
        )

        st.write("### Strike Rate Comparison")

        st.bar_chart(
            comparison_chart_data[["strike_rate"]],
            horizontal=True
        )

        st.write("### Economy Comparison")

        st.bar_chart(
            comparison_chart_data[["economy"]],
            horizontal=True
        )

    else:

        st.warning(
            "One or both players do not have records "
            "in this format."
        )

