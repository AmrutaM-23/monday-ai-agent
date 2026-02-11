import streamlit as st
import pandas as pd
import requests
import json
from openai import OpenAI

# =====================================
# STREAMLIT SECRETS (CORRECT WAY)
# =====================================
API_TOKEN = st.secrets["MONDAY_API_TOKEN"]
OPENAI_KEY = st.secrets["OPENAI_API_KEY"]

client = OpenAI(api_key=OPENAI_KEY)

API_URL = "https://api.monday.com/v2"

HEADERS = {
    "Authorization": API_TOKEN,
    "Content-Type": "application/json"
}

st.write("✅ Monday token loaded")

# =====================================
# COLUMN MAP (BUSINESS NAME → MONDAY COLUMN ID)
# 👉 YOU MUST VERIFY THESE IDs MATCH YOUR BOARD
# =====================================
COLUMN_MAP = {
    "revenue": "masked_deal_value",   # example column ID
    "sector": "sector_service",       # example column ID
}

# =====================================
# FETCH DATA FROM MONDAY
# =====================================
def fetch_board_data(board_id):
    query = """
    query ($board_id: ID!) {
      boards(ids: [$board_id]) {
        items_page(limit: 200) {
          items {
            name
            column_values {
              id
              text
            }
          }
        }
      }
    }
    """

    response = requests.post(
        API_URL,
        json={"query": query, "variables": {"board_id": int(board_id)}},
        headers=HEADERS
    )

    data = response.json()
    st.write("RAW API RESPONSE:", data)

    if "errors" in data:
        st.error(data["errors"])
        return pd.DataFrame()

    items = (
        data.get("data", {})
            .get("boards", [{}])[0]
            .get("items_page", {})
            .get("items", [])
    )

    rows = []
    for item in items:
        row = {"deal_name": item["name"]}
        for col in item["column_values"]:
            row[col["id"]] = col["text"]
        rows.append(row)

    return pd.DataFrame(rows)

# =====================================
# CLEAN DATA
# =====================================
def clean_deals_data(df):
    issues = []

    for business_col, col_id in COLUMN_MAP.items():
        if col_id in df.columns:
            df.rename(columns={col_id: business_col}, inplace=True)
        else:
            issues.append(f"Missing column: {business_col}")

    if "revenue" in df.columns:
        df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce").fillna(0)

    if "sector" in df.columns:
        df["sector"] = df["sector"].astype(str).str.title()

    return df, issues

# =====================================
# LLM INTENT PARSING
# =====================================
def understand_question(question):
    prompt = f"""
You are a business analyst AI.

Extract intent and sector.

Question: "{question}"

Return JSON ONLY:
{{
  "intent": "pipeline | count",
  "sector": "Energy | Mining | Powerline | null"
}}
"""

    res = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0
    )

    return json.loads(res.choices[0].message.content)

def answer_question(question, df):
    parsed = understand_question(question)
    intent = parsed.get("intent")
    sector = parsed.get("sector")

    if sector and "sector" in df.columns:
        df = df[df["sector"].str.lower() == sector.lower()]

    if intent == "pipeline" and "revenue" in df.columns:
        return f"💰 Pipeline Value: ₹{df['revenue'].sum():,.0f}"

    if intent == "count":
        return f"📊 Total Deals: {len(df)}"

    return "I couldn’t answer that with the available data."

# =====================================
# STREAMLIT UI
# =====================================
st.title("🤖 AI Business Intelligence Agent")

board_id = st.text_input("Enter Deals Board ID")

if st.button("Load Data"):
    df = fetch_board_data(board_id)

    if not df.empty:
        clean_df, issues = clean_deals_data(df)
        st.session_state["data"] = clean_df
        st.success("✅ Data Loaded")

        if issues:
            st.warning("⚠️ Data Issues")
            for i in issues:
                st.write("-", i)

question = st.text_input("Ask a business question")

if st.button("Ask AI") and "data" in st.session_state:
    answer = answer_question(question, st.session_state["data"])
    st.write(answer)
