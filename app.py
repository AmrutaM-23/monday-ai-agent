import requests
import pandas as pd
import os
from dotenv import load_dotenv

# ==================================================
# LOAD ENVIRONMENT VARIABLES
# ==================================================
load_dotenv()

API_TOKEN = os.getenv("MONDAY_API_TOKEN")
API_URL = "https://api.monday.com/v2"

HEADERS = {
    "Authorization": API_TOKEN,
    "Content-Type": "application/json"
}

# ==================================================
# COLUMN MAPPING (CSV/Board ID -> Friendly Names)
# ==================================================
COLUMN_MAP = {
    "deal_name": "item_name",
    "sector": "color_mm0f1y3a",
    "close_date": "date_mm0fcbhw"
}


# ==================================================
# STEP 5: FETCH DATA FROM MONDAY.COM
# ==================================================
def fetch_board_data(board_id):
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
        json={"query": query, "variables": {"board_id": board_id}},
        headers=HEADERS
    )

    response.raise_for_status()
    result = response.json()

    if "errors" in result:
        raise Exception(f"Monday API error: {result['errors']}")

    items = (
        result.get("data", {}).
              get("boards", [{}])[0].
              get("items_page", {}).
              get("items", [])
    )

    if not items:
        print(f"⚠️ No items found in board {board_id}")
        return pd.DataFrame()

    rows = []
    for item in items:
        row = {"deal_name": item["name"]}  # use friendly name
        for col in item["column_values"]:
            row[col["id"]] = col["text"]
        rows.append(row)

    return pd.DataFrame(rows)

# ==================================================
# STEP 6: DATA RESILIENCE & CLEANING
# ==================================================
def clean_deals_data(df):
    issues = []

    if df.empty:
        return df, ["No data available in board"]

    # Rename columns using COLUMN_MAP
    for friendly_name, col_id in COLUMN_MAP.items():
        if col_id in df.columns:
            df.rename(columns={col_id: friendly_name}, inplace=True)
        else:
            issues.append(f"Column '{col_id}' missing in board")

    # Revenue
    if "revenue" in df.columns:
        df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce").fillna(0)

    # Close date
    if "close_date" in df.columns:
        df["close_date"] = pd.to_datetime(df["close_date"], errors="coerce")
        df = df.dropna(subset=["close_date"])

    # Sector
    if "sector" in df.columns:
        df["sector"] = df["sector"].astype(str).str.strip().str.title()

    return df, issues

# ==================================================
# STEP 7: SIMPLE AI AGENT LOGIC
# ==================================================
def answer_business_question(question, deals_df):
    question = question.lower()

    if deals_df.empty:
        return "No deal data available."

    available_columns = set(deals_df.columns)

    if "pipeline" in question:
        if "revenue" not in available_columns:
            return "Pipeline value not available (revenue column missing)."
        total = deals_df["revenue"].sum()
        return f"Total pipeline value is ₹{total:,.0f}"

    if "how many" in question or "count" in question:
        return f"Total number of deals is {len(deals_df)}"

    if "sector" in question and "sector" in available_columns:
        sectors = deals_df["sector"].dropna().unique()
        return "Available sectors: " + ", ".join(sectors)

    return "I’m still learning. Try asking about pipeline, count, or sectors."


# ==================================================
# MAIN EXECUTION
# ==================================================
if __name__ == "__main__":

    # 🔁 REPLACE THESE WITH YOUR ACTUAL BOARD IDs
    DEALS_BOARD_ID = 5026563835
    WORK_ORDERS_BOARD_ID = 5026563865

    print("📥 Fetching Deals board data...")
    deals_df = fetch_board_data(DEALS_BOARD_ID)

    print("🧹 Cleaning Deals data...")
    clean_deals_df, issues = clean_deals_data(deals_df)

    print("\n✅ CLEANED DEALS DATA (Preview):")
    print(clean_deals_df.head())

    print("\n⚠️ DATA ISSUES:")
    if issues:
        for issue in issues:
            print("-", issue)
    else:
        print("No issues found")

    # ---------------- AI AGENT ----------------
    print("\n🤖 AI AGENT READY")
    user_question = input("Ask a business question: ")

    answer = answer_business_question(user_question, clean_deals_df)

    print("\n💡 AGENT RESPONSE:")
    print(answer)
