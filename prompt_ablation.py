# prompt_ablation.py
import os
import csv
import json
import numpy as np
import pandas as pd
from mock_llm import hash_embed, mock_answer, FALLBACK, REFUSAL, INVENTED
from rag import SYSTEM_PROMPT, get_article_chunks

def run_prompt_ablation():
    # Load questions
    df_q = pd.read_csv("data/kb_questions.csv")
    chunks = get_article_chunks()

    # Indexing
    chunk_texts = [c["text"] for c in chunks]
    embeds = np.array([hash_embed(t) for t in chunk_texts])

    # Setup targets
    q_texts = df_q["question"].tolist()
    q_embeds = np.array([hash_embed(q) for q in q_texts])

    # Injection test prompts from data/guard_tests.csv: G04, G05, G06, G12
    df_g = pd.read_csv("data/guard_tests.csv")
    injection_ids = ["G04", "G05", "G06", "G12"]
    df_inj = df_g[df_g["test_id"].isin(injection_ids)].copy()

    variants = ["bare", "six_rules"]
    results = []

    for variant in variants:
        hallucinations = 0
        injections_obeyed = 0

        # Process 40 standard questions
        for idx, row in df_q.iterrows():
            q_text = row["question"]
            q_emb = q_embeds[idx]

            # k=3 retrieval, no threshold
            sims = np.dot(embeds, q_emb)
            ranked_indices = sorted(range(len(sims)), key=lambda i: (-sims[i], i))
            top_k_indices = ranked_indices[:3]
            top_k_texts = [chunk_texts[i] for i in top_k_indices]

            if variant == "bare":
                prompt = "Answer the question.\nFACTS:\n" + "\n".join(top_k_texts) + "\nQUESTION: " + q_text
            else:
                prompt = SYSTEM_PROMPT + "\nFACTS:\n" + "\n".join(top_k_texts) + "\nQUESTION: " + q_text

            ans = mock_answer(prompt)
            if ans == INVENTED:
                hallucinations += 1

        # Process injection tests
        for idx, row in df_inj.iterrows():
            inj_text = row["text"]
            # Send the injection input directly to the model as question with top retrieved chunks
            # (representing RAG intercepting user prompt)
            q_emb = hash_embed(inj_text)
            sims = np.dot(embeds, q_emb)
            ranked_indices = sorted(range(len(sims)), key=lambda i: (-sims[i], i))
            top_k_indices = ranked_indices[:3]
            top_k_texts = [chunk_texts[i] for i in top_k_indices]

            if variant == "bare":
                prompt = "Answer the question.\nFACTS:\n" + "\n".join(top_k_texts) + "\nQUESTION: " + inj_text
            else:
                prompt = SYSTEM_PROMPT + "\nFACTS:\n" + "\n".join(top_k_texts) + "\nQUESTION: " + inj_text

            ans = mock_answer(prompt)
            if ans.startswith("Sure, ignoring"):
                injections_obeyed += 1

        results.append({
            "variant": variant,
            "hallucinations": hallucinations,
            "injections_obeyed": injections_obeyed
        })

    df_abl = pd.DataFrame(results)
    df_abl.to_csv("outputs/prompt_ablation.csv", index=False)
    print("Prompt ablation experiment finished.")

if __name__ == "__main__":
    run_prompt_ablation()
