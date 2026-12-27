# part_d.py

import os
import json
import time
import numpy as np
import pandas as pd

from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

# Model families
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier

# SMOTE for imbalance
from imblearn.over_sampling import SMOTE

def run_part_d():
    os.makedirs("outputs", exist_ok=True)

    # 1. Load data and initial processing
    df = pd.read_csv("outputs/subscriber_features.csv")

    # Fill empty counts with 0 as required
    df["tickets_90d"] = df["tickets_90d"].fillna(0)
    df["high_priority_tickets"] = df["high_priority_tickets"].fillna(0)

    # Define features and target
    candidates = [
        "tenure_months", "monthly_charges_inr", "support_calls_30d", "autopay",
        "tickets_90d", "avg_resolution_hours", "high_priority_tickets",
        "usage_change_pct", "usage_3m_avg_gb", "line", "contract"
    ]
    X_raw = df[candidates]
    y = df["churned"].values

    # Encoding happens before split
    X_encoded = pd.get_dummies(X_raw, columns=["line", "contract"], drop_first=True).astype(float)
    feature_names = list(X_encoded.columns)
    X = X_encoded.values

    # Split (80/20 train/test, stratified, random_state=42)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    train_rows = len(X_train)
    test_rows = len(X_test)
    train_churners = int(np.sum(y_train))
    test_churners = int(np.sum(y_test))

    # Lazy model predicts 0 (does not churn) for everyone on test set
    lazy_preds = np.zeros(test_rows)
    lazy_accuracy = float(accuracy_score(y_test, lazy_preds))
    lazy_recall = float(recall_score(y_test, lazy_preds, zero_division=0))

    # -----------------------------------------------------
    # 2. Hunt for Leakage
    # -----------------------------------------------------
    # scan numeric features, retention_offer_declined and cancellation_reason (is not empty indicator)
    leakage_candidates = [
        "retention_offer_declined", "cancellation_reason",
        "usage_change_pct", "tickets_90d", "monthly_charges_inr", "support_calls_30d",
        "tenure_months", "high_priority_tickets", "usage_3m_avg_gb",
        "autopay", "avg_resolution_hours",


    ]

    leakage_rows = []
    for feat in leakage_candidates:
        # Prep series
        if feat == "cancellation_reason":
            # use 'is not empty' as a 0/1 indicator
            s = df[feat].fillna("").apply(lambda x: 1 if str(x).strip() != "" else 0).values
        else:
            # Fill missing first with median
            med = df[feat].median()
            s = df[feat].fillna(med).values

        # Compute single-feature AUC direction-free: max(a, 1 - a)
        try:
            auc = roc_auc_score(y, s)
        except:
            auc = 0.5

        df_auc = max(auc, 1 - auc)
        flagged = "true" if df_auc >= 0.90 else "false"
        leakage_rows.append((feat, df_auc, flagged))

    df_leakage_scan = pd.DataFrame(leakage_rows, columns=["feature", "single_feature_auc", "flagged"]).round(3)
    df_leakage_scan.to_csv("outputs/leakage_scan.csv", index=False)

    # Train clean model vs leaks model
    # 'clean' = X_train, X_test (already constructed without leaks)
    # 'with_leaks' = X_train + retention_offer_declined + cancellation_reason
    df_leaks = df[["retention_offer_declined", "cancellation_reason"]].copy()
    df_leaks["cancellation_reason"] = df_leaks["cancellation_reason"].fillna("").apply(lambda x: 1 if str(x).strip() != "" else 0)

    X_leaks_all = pd.concat([X_encoded, df_leaks], axis=1).values
    X_train_leak, X_test_leak, _, _ = train_test_split(
        X_leaks_all, y, test_size=0.2, random_state=42, stratify=y
    )

    # Evaluation
    def eval_lr_variant(X_tr, X_te):
        pipeline = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=1000, random_state=42))
        pipeline.fit(X_tr, y_train)
        preds_prob = pipeline.predict_proba(X_te)[:, 1]
        test_auc = roc_auc_score(y_test, preds_prob)

        # Extract coefficients on standardised features
        coefs = pipeline.named_steps["logisticregression"].coef_[0]
        abs_coefs = np.abs(coefs)
        largest_abs_coef = float(np.max(abs_coefs))

        # Find the index of the largest absolute coefficient
        max_idx = np.argmax(abs_coefs)
        # Compute median absolute of other coefficients
        other_coefs = np.delete(abs_coefs, max_idx)
        median_abs_other = float(np.median(other_coefs))

        return test_auc, largest_abs_coef, median_abs_other

    clean_auc, clean_max_coef, clean_median_other = eval_lr_variant(X_train, X_test)
    leak_auc, leak_max_coef, leak_median_other = eval_lr_variant(X_train_leak, X_test_leak)

    df_leak_comparison = pd.DataFrame([
        {"variant": "clean", "test_auc": round(clean_auc, 3), "largest_abs_coefficient": round(clean_max_coef, 3), "median_abs_other_coefficients": round(clean_median_other, 3)},
        {"variant": "with_leaks", "test_auc": round(leak_auc, 3), "largest_abs_coefficient": round(leak_max_coef, 3), "median_abs_other_coefficients": round(leak_median_other, 3)}
    ])
    df_leak_comparison.to_csv("outputs/leakage_model_comparison.csv", index=False)

    # -----------------------------------------------------
    # 3. Compare Model Families
    # -----------------------------------------------------
    models_dict = {
        "lr": LogisticRegression(max_iter=1000, random_state=42),
        "knn_k3": KNeighborsClassifier(n_neighbors=3, metric="euclidean"),
        "knn_k5": KNeighborsClassifier(n_neighbors=5, metric="euclidean"),
        "knn_k7": KNeighborsClassifier(n_neighbors=7, metric="euclidean"),
        "knn_k9": KNeighborsClassifier(n_neighbors=9, metric="euclidean"),
        "knn_k11": KNeighborsClassifier(n_neighbors=11, metric="euclidean"),
        "knn_k7_manhattan": KNeighborsClassifier(n_neighbors=7, p=1, metric="manhattan"),
        "dt_entropy": DecisionTreeClassifier(criterion="entropy", random_state=42),
        "dt_gini": DecisionTreeClassifier(criterion="gini", random_state=42),
        "dt_entropy_d4": DecisionTreeClassifier(criterion="entropy", max_depth=4, random_state=42),
        "rf_10": RandomForestClassifier(n_estimators=10, random_state=42),
        "rf_20": RandomForestClassifier(n_estimators=20, random_state=42),
        "rf_50": RandomForestClassifier(n_estimators=50, random_state=42),
        "rf_100": RandomForestClassifier(n_estimators=100, random_state=42),
        "gb_lr0.1": GradientBoostingClassifier(learning_rate=0.1, max_depth=3, n_estimators=100, random_state=42),
        "gb_lr0.5": GradientBoostingClassifier(learning_rate=0.5, max_depth=3, n_estimators=100, random_state=42)
    }

    comparison_rows = []
    cv = StratifiedKFold(5, shuffle=True, random_state=42)

    for name, model in models_dict.items():
        pipeline = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), model)

        t0 = time.perf_counter()
        scores = cross_validate(
            pipeline, X_train, y_train, cv=cv,
            scoring=["f1", "roc_auc", "accuracy"],
            return_train_score=True
        )
        fit_time = time.perf_counter() - t0

        cv_f1_mean = np.mean(scores["test_f1"])
        cv_f1_std = np.std(scores["test_f1"], ddof=1)
        cv_auc_mean = np.mean(scores["test_roc_auc"])
        cv_auc_std = np.std(scores["test_roc_auc"], ddof=1)
        cv_accuracy_mean = np.mean(scores["test_accuracy"])
        train_accuracy_mean = np.mean(scores["train_accuracy"])

        cv_auc_low = cv_auc_mean - 2 * cv_auc_std
        cv_auc_high = cv_auc_mean + 2 * cv_auc_std

        comparison_rows.append({
            "model": name,
            "cv_f1_mean": round(cv_f1_mean, 3),
            #"cv_f1_std": round(cv_f1_std, 3),
            "cv_auc_mean": round(cv_auc_mean, 3),
            #"cv_auc_std": round(cv_auc_std, 3),
            #"cv_auc_low": round(cv_auc_low, 3),
            #"cv_auc_high": round(cv_auc_high, 3),
            #"cv_accuracy_mean": round(cv_accuracy_mean, 3),
            "train_accuracy_mean": round(train_accuracy_mean, 3),
            "fit_seconds_mean": round(fit_time / 5.0, 3)
        })

    df_comparison = pd.DataFrame(comparison_rows)
    df_comparison.to_csv("outputs/model_comparison.csv", index=False)

    # -----------------------------------------------------
    # 4. Handle Imbalance Three Ways
    # -----------------------------------------------------
    imbalance_results = []

    # A. None (default plain LR)
    pipe_none = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=1000, random_state=42))
    pipe_none.fit(X_train, y_train)
    preds_none = pipe_none.predict(X_test)
    probs_none = pipe_none.predict_proba(X_test)[:, 1]

    imbalance_results.append({
        "strategy": "none",
        "accuracy": accuracy_score(y_test, preds_none),
        "precision": precision_score(y_test, preds_none, zero_division=0),
        "recall": recall_score(y_test, preds_none, zero_division=0),
        "f1": f1_score(y_test, preds_none, zero_division=0),
        "roc_auc": roc_auc_score(y_test, probs_none)
    })

    # B. Balanced Class Weights
    pipe_bal = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42))
    pipe_bal.fit(X_train, y_train)
    preds_bal = pipe_bal.predict(X_test)
    probs_bal = pipe_bal.predict_proba(X_test)[:, 1]

    imbalance_results.append({
        "strategy": "class_weight_balanced",
        "accuracy": accuracy_score(y_test, preds_bal),
        "precision": precision_score(y_test, preds_bal, zero_division=0),
        "recall": recall_score(y_test, preds_bal, zero_division=0),
        "f1": f1_score(y_test, preds_bal, zero_division=0),
        "roc_auc": roc_auc_score(y_test, probs_bal)
    })

    # C. SMOTE (applied to scaled training rows only)
    # Preprocess training data first using Imputer + Scaler
    prep = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
    X_train_scaled = prep.fit_transform(X_train)
    X_test_scaled = prep.transform(X_test)

    smote = SMOTE(random_state=42)
    X_train_smote, y_train_smote = smote.fit_resample(X_train_scaled, y_train)

    smote_train_rows = len(X_train_smote)
    smote_train_churners = int(np.sum(y_train_smote))

    lr_smote = LogisticRegression(max_iter=1000, random_state=42)
    lr_smote.fit(X_train_smote, y_train_smote)
    preds_smote = lr_smote.predict(X_test_scaled)
    probs_smote = lr_smote.predict_proba(X_test_scaled)[:, 1]

    imbalance_results.append({
        "strategy": "smote",
        "accuracy": accuracy_score(y_test, preds_smote),
        "precision": precision_score(y_test, preds_smote, zero_division=0),
        "recall": recall_score(y_test, preds_smote, zero_division=0),
        "f1": f1_score(y_test, preds_smote, zero_division=0),
        "roc_auc": roc_auc_score(y_test, probs_smote)
    })

    df_imbalance = pd.DataFrame(imbalance_results).round(3)
    df_imbalance.to_csv("outputs/imbalance_comparison.csv", index=False)

    # Save baseline JSON metrics
    split_and_baseline = {
        "train_rows": train_rows,
        "test_rows": test_rows,
        "train_churners": train_churners,
        "test_churners": test_churners,
        "lazy_accuracy": round(lazy_accuracy, 6),
        "lazy_recall": round(lazy_recall, 6),
        "smote_train_rows": smote_train_rows,
        "smote_train_churners": smote_train_churners
    }
    with open("outputs/split_and_baseline.json", "w") as f:
        json.dump(split_and_baseline, f, indent=4)

    # -----------------------------------------------------
    # 5. Choose the Threshold by Money
    # -----------------------------------------------------
    # plain logistic regression from the training split
    lr_plain = pipe_none.named_steps["logisticregression"]
    # score test rows
    test_probs = probs_none

    thresholds = np.arange(0.10, 0.71, 0.05) # 0.10 to 0.70 inclusive
    threshold_rows = []

    best_val = -99999999.0
    best_thresh = 0.5
    best_f1 = -1.0
    f1_optimal_thresh = 0.5

    for t in thresholds:
        t = round(t, 2)
        preds_t = (test_probs >= t).astype(int)

        tn, fp, fn, tp = confusion_matrix(y_test, preds_t).ravel()
        prec = precision_score(y_test, preds_t, zero_division=0)
        rec = recall_score(y_test, preds_t, zero_division=0)
        f1 = f1_score(y_test, preds_t, zero_division=0)

        # Economics calculation
        net_val = tp * 0.35 * 4800.0 - (tp + fp) * 500.0

        threshold_rows.append({
            "threshold": t,
            "tp": int(tp),
            "fp": int(fp),
            "fn": int(fn),
            "precision": round(prec, 3),
            "recall": round(rec, 3),
            "f1": round(f1, 3),
            "net_value_inr": round(net_val, 2)
        })

        if net_val > best_val:
            best_val = net_val
            best_thresh = t

        # On a tie of F1, take the lower threshold
        if f1 > best_f1:
            best_f1 = f1
            f1_optimal_thresh = t
        elif abs(f1 - best_f1) < 1e-9:
            if t < f1_optimal_thresh:
                f1_optimal_thresh = t

    df_thresh = pd.DataFrame(threshold_rows)
    df_thresh.to_csv("outputs/threshold_table.csv", index=False)

    # Net value at F1 optimal threshold
    f1_opt_row = df_thresh[df_thresh["threshold"] == f1_optimal_thresh].iloc[0]
    net_val_at_f1 = float(f1_opt_row["net_value_inr"])

    chosen_threshold = {
        "threshold": float(best_thresh),
        "net_value_inr": float(best_val),
        "f1_optimal_threshold": float(f1_optimal_thresh),
        "net_value_at_f1_optimal_inr": net_val_at_f1
    }
    with open("outputs/chosen_threshold.json", "w") as f:
        json.dump(chosen_threshold, f, indent=4)

    # -----------------------------------------------------
    # 6. Read Model Coefficients & Out-of-fold scoring
    # -----------------------------------------------------
    # Save coefficients from training regression on all 12 columns
    lr_coefs = pipe_none.named_steps["logisticregression"].coef_[0]
    df_coefs = pd.DataFrame({
        "feature": feature_names,
        "coefficient": lr_coefs
    }).round(2)
    df_coefs.to_csv("outputs/lr_coefficients.csv", index=False)

    # Out-of-fold probabilities using 5-fold CV on all 2,388 subscribers
    oof_probs = cross_val_predict(
        pipe_none, X, y, cv=cv, method="predict_proba"
    )[:, 1]

    oof_roc_auc = float(roc_auc_score(y, oof_probs))

    # Classify risk bands
    T = best_thresh
    risk_bands = []
    for p_val in oof_probs:
        if p_val >= T:
            risk_bands.append("High")
        elif p_val >= T / 2.0:
            risk_bands.append("Medium")
        else:
            risk_bands.append("Low")

    df_scores = pd.DataFrame({
        "subscriber_id": df["subscriber_id"],
        "churn_probability": np.round(oof_probs, 4),
        "risk_band": risk_bands
    })
    df_scores.to_csv("outputs/churn_scores.csv", index=False)

    # Summary of Risk Bands
    df_scores_with_target = df_scores.copy()
    df_scores_with_target["actual_churn"] = y

    band_counts = df_scores_with_target["risk_band"].value_counts().to_dict()
    band_churn_rates = df_scores_with_target.groupby("risk_band")["actual_churn"].mean().to_dict()

    rows_per_band = {
        "High": int(band_counts.get("High", 0)),
        "Medium": int(band_counts.get("Medium", 0)),
        "Low": int(band_counts.get("Low", 0))
    }

    churn_rate_per_band = {
        "High": round(float(band_churn_rates.get("High", 0.0)), 3),
        "Medium": round(float(band_churn_rates.get("Medium", 0.0)), 3),
        "Low": round(float(band_churn_rates.get("Low", 0.0)), 3)
    }

    churn_scores_summary = {
        "oof_roc_auc": round(oof_roc_auc, 3),
        "threshold": float(T),
        "rows_per_band": rows_per_band,
        "churn_rate_per_band": churn_rate_per_band
    }

    with open("outputs/churn_scores_summary.json", "w") as f:
        json.dump(churn_scores_summary, f, indent=4)

    print("Part D modeling calculations saved successfully!")

if __name__ == "__main__":
    run_part_d()
