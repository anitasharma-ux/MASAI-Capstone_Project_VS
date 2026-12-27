# app.py
import json
import numpy as np
import streamlit as st
from mock_llm import hash_embed, mock_answer, FALLBACK, REFUSAL
from guards import guard
from rag import SYSTEM_PROMPT, get_article_chunks, get_window_chunks

st.set_page_config(page_title="Airtel Care Desk", layout="centered")

# --- Cached KB Store Initialization ---
@st.cache_resource
def load_chunk_store():
    with open("outputs/rag_choice.json", "r", encoding="utf-8") as f:
        rag_choice = json.load(f)

    if rag_choice["strategy"] == "article":
        chunks = get_article_chunks()
    elif rag_choice["strategy"] == "window":
        chunks = get_window_chunks()
    else:
        raise ValueError(f"Unknown RAG strategy: {rag_choice['strategy']}")

    texts = [c["text"] for c in chunks]
    embeddings = np.array([hash_embed(t) for t in texts])
    return chunks, embeddings, rag_choice

chunks, embeddings, rag_choice = load_chunk_store()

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
        # 2. Retrieve using the configuration selected by rag.py.
        q_emb = hash_embed(question_input)
        sims = np.dot(embeddings, q_emb)

        # Rank matching chunks (with stable sort tie-breaking)
        ranked_indices = sorted(range(len(sims)), key=lambda i: (-sims[i], i))
        top_idx = ranked_indices[0]
        top_sim = sims[top_idx]

        threshold = float(rag_choice["threshold"])
        k = int(rag_choice["k"])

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