"""Streamlit page that talks to the FastAPI service.

Start the API first:  uvicorn api.main:app
Then:                 streamlit run app.py
"""

import os

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Data Analyst Agent", layout="wide")
st.title("Data Analyst Agent")
st.write("Ask a question about the Olist Brazilian e-commerce database (about 100k orders, "
         "2016 to 2018). The agent searches the documentation, writes read-only SQL, fixes "
         "its own mistakes and asks you when a question is unclear.")

EXAMPLES = [
    "Which 5 product categories brought in the most revenue? Use English names.",
    "What share of delivered orders arrived late?",
    "Which state has the most customers?",
    "What is the average review score by payment type?",
    "What were our sales last month?",
]
choice = st.selectbox("Try an example", [""] + EXAMPLES)
question = st.text_input("Your question", value=choice)

if st.button("Ask", type="primary") and question:
    with st.spinner("The agent is working..."):
        try:
            resp = requests.post(f"{API_URL}/ask", json={"question": question}, timeout=180)
            resp.raise_for_status()
            result = resp.json()
        except requests.RequestException as e:
            st.error(f"Could not reach the API at {API_URL}: {e}")
            st.stop()

    if result["status"] == "answer":
        st.success(result["answer"])
    elif result["status"] == "clarification":
        st.info("The agent needs more detail: " + result["answer"])
    else:
        st.error(result["answer"])

    if result["rows"]:
        st.dataframe(pd.DataFrame(result["rows"], columns=result["columns"]), hide_index=True)
    if result["sql"]:
        st.code(result["sql"], language="sql")

    st.subheader("What the agent did")
    for s in result["steps"]:
        label = f"Step {s['step']}: {s['action']}"
        with st.expander(label, expanded=False):
            if s.get("input"):
                st.code(s["input"], language="sql" if s["action"] == "run_sql" else None)
            st.write(s.get("detail"))
    st.caption(f"{len(result['steps'])} steps, {result['sql_errors']} SQL errors corrected, "
               f"{result['seconds']} s")
