# charts.py
import matplotlib  # type: ignore
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np

def chart_city_bar(tickets_df):
    # Ensure resolution_hours is numeric
    df = tickets_df.copy()
    df["resolution_hours"] = pd.to_numeric(df["resolution_hours"], errors="coerce")

    # Filter for the four metro cities
    metros = ["Delhi", "Mumbai", "Bengaluru", "Hyderabad"]
    df_metros = df[df["city"].isin(metros) & df["resolution_hours"].notna()]

    # Compute mean
    mean_res = df_metros.groupby("city")["resolution_hours"].mean().reindex(metros)

    fig, ax = plt.subplots(figsize=(6, 4))
    mean_res.plot(kind="bar", ax=ax, color="skyblue")
    ax.set_title("Figure 1: Mean Resolution Hours across 4 Metro Cities")
    ax.set_xlabel("City")
    ax.set_ylabel("Mean Resolution Hours")
    ax.set_ylim(bottom=0)
    if ax.get_legend() is not None:
        ax.get_legend().remove()
    return fig

def chart_resolution_hist(tickets_df):
    df = tickets_df.copy()
    df["resolution_hours"] = pd.to_numeric(df["resolution_hours"], errors="coerce")
    df_clean = df[df["resolution_hours"].notna()]

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.hist(df_clean["resolution_hours"], bins=15, color="salmon", edgecolor="black")
    ax.set_title("Figure 2: Distribution of 3568 Ticket Resolution Hours")
    ax.set_xlabel("Resolution Hours")
    ax.set_ylabel("Frequency")
    return fig

def chart_corr_heatmap(features_df):
    # Select only numeric columns
    numeric_df = features_df.select_dtypes(include=[np.number])
    corr = numeric_df.corr()

    fig, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", ax=ax)
    ax.set_title("Figure 3: Correlation Heatmap of 12 Subscriber Features")
    return fig