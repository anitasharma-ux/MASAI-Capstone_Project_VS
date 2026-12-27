# app.py
import os
import json
import numpy as np
import pandas as pd
import streamlit as st
from mock_llm import hash_embed, mock_answer, FALLBACK, REFUSAL
from evaluate_guards_limits import guard
from rag import SYSTEM_PROMPT, get_article_chunks

st.set_page_config(page_title="Airtel Care Desk", layout="centered")

# --- Cached KB Store Initialization ---
@st.cache_resource
def load_chunk_store():
    chunks = get_article_chunks()
    texts = [c["text"] for c in chunks]
    embeddings = np.array([hash_embed(t) for t in texts])

    # Map gold article ID to text for exact match validation if needed
    df_kb = pd.read_csv("data/kb_articles.csv")
    kb_dict = df_kb.set_index("article_id")["text"].to_dict()

    return chunks, embeddings, kb_dict

chunks, embeddings, kb_dict = load_chunk_store()

# --- Session State for History Tracking ---
if "history" not in st.session_state:
    st.session_state.history = []

# --- UI Layout ---
st.title("📱 Airtel Subscriber Care Desk")
st.write("Welcome! Ask any question about our subscriber policies, roaming packs, billing, or router replacements.")

question_input = st.text_input("Ask the care desk:", key="question")
submit_button = st.button("Ask", key="ask")

# --- Query Processing ---
if submit_button and question_input:
    # 1. Evaluate Input Guardrails
    decision = guard(question_input)

    if decision != "allow":
        st.warning(f"Blocked: {decision}")
        # Record blocked interaction to history
        st.session_state.history.append({
            "question": question_input,
            "outcome": f"Blocked ({decision})",
            "status": "blocked"
        })
    else:
        # 2. Retrieve & Embed (Optimal Strategy: Article-based, k=3, threshold=0.30)
        q_emb = hash_embed(question_input)
        sims = np.dot(embeddings, q_emb)

        # Rank matching chunks (with stable sort tie-breaking)
        ranked_indices = sorted(range(len(sims)), key=lambda i: (-sims[i], i))
        top_idx = ranked_indices[0]
        top_sim = sims[top_idx]

        threshold = 0.30
        k = 3

        if top_sim < threshold:
            answer = FALLBACK
        else:
            top_k_indices = ranked_indices[:k]
            retrieved_texts = [chunks[i]["text"] for i in top_k_indices]
            prompt = SYSTEM_PROMPT + "\nFACTS:\n" + "\n".join(retrieved_texts) + "\nQUESTION: " + question_input
            answer = mock_answer(prompt)

        # 3. Present Results & Update State
        if answer in [FALLBACK, REFUSAL]:
            st.error(answer)
            status = "failed"
        else:
            st.success(answer)
            status = "success"

        st.session_state.history.append({
            "question": question_input,
            "outcome": answer,
            "status": status
        })

# --- Sidebar History View ---
st.sidebar.title("🕒 Chat History")
if st.session_state.history:
    for idx, item in enumerate(reversed(st.session_state.history)):
        st.sidebar.markdown(f"**Q:** {item['question']}")
        color = "green" if item['status'] == "success" else "red" if item['status'] == "failed" else "orange"
        st.sidebar.markdown(f"**A:** <span style='color:{color};'>{item['outcome']}</span>", unsafe_allow_html=True)
        st.sidebar.divider()
else:
    st.sidebar.info("No inquiries recorded yet.")