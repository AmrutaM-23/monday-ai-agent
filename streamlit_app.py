import streamlit as st
import pandas as pd
import os
import requests
import json
from dotenv import load_dotenv
from openai import OpenAI

# =====================================
# LOAD ENV
# =====================================
load_dotenv()

API_TOKEN = os.getenv("MONDAY_API_TOKEN")
OPENAI_KEY = os.getenv("OPENAI_API_KEY")

client = OpenAI(api_key=OPENAI_KEY)

API_URL = "https://api.monday.com/v2"
HEADERS = {
    "Authorization": API_TOKEN,
    "Content-Type": "application/json"
}

COLUMN_MAP = {
    "deal_name": "Deal Name",
    "owner": "Owner code",
    "client_code": "Client Code",
    "deal_status": "Deal Status",
    "close_date": "Close Date (A)",
    "closure_prob": "Closure Probability",
    "revenue": "Masked Deal value",
    "tentative_date": "Tentative Close Date",
    "deal_stage": "Deal Stage",
    "product": "Product deal",
    "sector": "Sector/service",
    "created_date": "Created Date"
}

# =====================================
# FETCH DATA
# =====================================
def fetch_board_data(board_id):
    if not board_id:
        st.error("❌ Please enter a valid Board ID")
        return pd.DataFrame()

    query = """
    query ($board_id: ID!) {
      boards (ids: [$board_id]) {
        items_page(limit: 500) {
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

    result = response.json()

    # ✅ HANDLE API ERRORS
    if "errors" in result:
        st.error(f"❌ Monday API error: {result['errors'][0]['message']}")
        return pd.DataFrame()

    boards = result.get("data", {}).get("boards", [])

    if not boards:
        st.error("❌ No boards found. Check Board ID or permissions.")
        return pd.DataFrame()

    items = boards[0].get("items_page", {}).get("items", [])

    if not items:
        st.warning("⚠️ Board has no items.")
        return pd.DataFrame()

    rows = []
    for item in items:
        row = {"item_name": item["name"]}
        for col in item["column_values"]:
            row[col["id"]] = col["text"]
        rows.append(row)

    return pd.DataFrame(rows)


# =====================================
# CLEAN DATA
# =====================================
def clean_deals_data(df):
    issues = []

    for key, col in COLUMN_MAP.items():
        if col in df.columns:
            df.rename(columns={col: key}, inplace=True)

    if "revenue" in df.columns:
        df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce").fillna(0)

    if "sector" in df.columns:
        df["sector"] = df["sector"].astype(str).str.title()

    return df, issues

# =====================================
# LLM LOGIC
# =====================================
def understand_question(question):
    prompt = f"""
Extract intent and sector from this business question.

Question: "{question}"

Return JSON only.
Keys:
- intent (pipeline / count)
- sector (or null)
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

    if sector:
        df = df[df["sector"].str.lower() == sector.lower()]

    if intent == "pipeline":
        return f"💰 Pipeline Value: ₹{df['revenue'].sum():,.0f}"

    if intent == "count":
        return f"📊 Total Deals: {len(df)}"

    return "Sorry, I couldn't understand that."

# =====================================
# STREAMLIT UI
# =====================================
st.title("🤖 AI Business Intelligence Agent")

DEALS_BOARD_ID = st.text_input("Enter Deals Board ID")

if st.button("Load Data"):
    deals_df = fetch_board_data(DEALS_BOARD_ID)

    if not deals_df.empty:
        clean_df, _ = clean_deals_data(deals_df)
        st.session_state["data"] = clean_df
        st.success("✅ Data Loaded Successfully")


question = st.text_input("Ask a business question")

if st.button("Ask AI") and "data" in st.session_state:
    answer = answer_question(question, st.session_state["data"])
    st.write(answer)
