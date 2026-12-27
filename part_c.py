# part_c.py

import os
import json
import numpy as np
import pandas as pd
import scipy.stats as stats

def run_part_c():
    os.makedirs("outputs", exist_ok=True)

    # Load cleaned tickets dataset
    df_tickets = pd.read_csv("data/clean/tickets.csv")
    # Ensure resolution_hours is numeric
    df_tickets["resolution_hours"] = pd.to_numeric(df_tickets["resolution_hours"], errors="coerce")

    # Extract closed tickets (where resolution_hours is present and not null/nan)
    df_closed = df_tickets[df_tickets["resolution_hours"].notna()].copy()
    res_hours = df_closed["resolution_hours"].values

    # =========================================================================
    # 1. Descriptive Statistics & Outliers
    # =========================================================================
    n = len(res_hours)
    mean_val = np.mean(res_hours)
    median_val = np.median(res_hours)
    std_sample = np.std(res_hours, ddof=1)
    std_population = np.std(res_hours, ddof=0)
    skew_val = df_closed["resolution_hours"].skew()
    q1 = np.percentile(res_hours, 25)
    q3 = np.percentile(res_hours, 75)

    descriptives = [
        ("n", n),
        ("mean", mean_val),
        ("median", median_val),
        ("std_sample", std_sample),
        ("std_population", std_population),
        ("skew", skew_val),
        ("q1", q1),
        ("q3", q3)
    ]

    with open("outputs/descriptives.csv", "w", encoding="utf-8") as f:
        f.write("metric,value\n")
        for m, v in descriptives:
            f.write(f"{m},{v:.2f}\n")

    # Outlier Detection
    iqr = q3 - q1
    outliers_rows = []
    # IQR rule
    for k in [1.0, 1.5, 3.0]:
        upper_fence = q3 + k * iqr
        count = np.sum(res_hours > upper_fence)
        outliers_rows.append(("iqr", k, count))

    # Z-score rule (using population standard deviation)
    z_scores = (res_hours - mean_val) / std_population
    z_count = np.sum(np.abs(z_scores) > 3)
    outliers_rows.append(("zscore", 3.0, z_count))

    with open("outputs/outliers.csv", "w", encoding="utf-8") as f:
        f.write("method,parameter,count\n")
        for method, param, count in outliers_rows:
            f.write(f"{method},{param:.1f},{count}\n")

    # =========================================================================
    # 2. Sampling and CLT
    # =========================================================================
    pop_mean = mean_val
    pop_city_shares = df_closed["city"].value_counts(normalize=True).to_dict()

    def compute_tvd(sample_df):
        sample_shares = sample_df["city"].value_counts(normalize=True).to_dict()
        all_cities = set(pop_city_shares.keys()) | set(sample_shares.keys())
        tvd = 0.5 * sum(abs(sample_shares.get(c, 0.0) - pop_city_shares.get(c, 0.0)) for c in all_cities)
        return tvd

    # SRS
    srs_df = df_closed.sample(400, random_state=7)
    srs_mean_err = abs(srs_df["resolution_hours"].mean() - pop_mean)
    srs_tvd = compute_tvd(srs_df)

    # Stratified
    stratified_df = df_closed.groupby("city", group_keys=False).sample(frac=400/len(df_closed), random_state=7)
    strat_mean_err = abs(stratified_df["resolution_hours"].mean() - pop_mean)
    strat_tvd = compute_tvd(stratified_df)

    # Convenience (first 400 rows after sorting by city, then ticket_id)
    convenience_df = df_closed.sort_values(by=["city", "ticket_id"]).iloc[:400]
    conv_mean_err = abs(convenience_df["resolution_hours"].mean() - pop_mean)
    conv_tvd = compute_tvd(convenience_df)

    sampling_results = [
        ("srs", len(srs_df), srs_mean_err, srs_tvd),
        ("stratified", len(stratified_df), strat_mean_err, strat_tvd),
        ("convenience", len(convenience_df), conv_mean_err, conv_tvd)
    ]

    with open("outputs/sampling.csv", "w", encoding="utf-8") as f:
        f.write("method,n,mean_error,city_tvd\n")
        for method, sn, merr, tvd in sampling_results:
            f.write(f"{method},{sn},{merr:.2f},{tvd:.4f}\n")

    # Central Limit Theorem Simulation
    rng = np.random.default_rng(42)
    sample_means = []
    for _ in range(500):
        s_vals = rng.choice(res_hours, size=50, replace=True)
        sample_means.append(np.mean(s_vals))

    empirical_sd_of_means = np.std(sample_means, ddof=1)
    theoretical_se = std_population / np.sqrt(50)
    ratio = empirical_sd_of_means / theoretical_se
    skew_of_means = pd.Series(sample_means).skew()
    skew_of_population = skew_val

    clt_json = {
        "empirical_sd_of_means": round(float(empirical_sd_of_means),2),
        "theoretical_se": round(float(theoretical_se),2),
        "ratio": round(float(ratio),2),
        "skew_of_means": round(float(skew_of_means),2),
        "skew_of_population": round(float(skew_of_population),2)
    }

    with open("outputs/clt.json", "w", encoding="utf-8") as f:
        json.dump(clt_json, f, indent=4)

    # =========================================================================
    # 3. Hypothesis Testing
    # =========================================================================
    hypothesis_results = []

    # --- T1: One-sample test ---
    t1_stat = (mean_val - 24) / (std_sample / np.sqrt(n))
    t1_df = n - 1
    t1_p = 2 * (1 - stats.t.cdf(abs(t1_stat), t1_df))
    t1_decision = "reject_H0" if t1_p < 0.05 else "fail_to_reject_H0"
    hypothesis_results.append(("T1", "H0 mean resolution time is 24 hours", t1_stat, t1_df, t1_p, t1_decision))

    # --- T2: Two-sample test ---
    df_closed["created_dt"] = pd.to_datetime(df_closed["created_at"])
    df_closed["weekday"] = df_closed["created_dt"].dt.dayofweek < 5 # 0-4 are Monday to Friday

    wd_res = df_closed[df_closed["weekday"]]["resolution_hours"].values
    we_res = df_closed[~df_closed["weekday"]]["resolution_hours"].values

    n1, n2 = len(wd_res), len(we_res)
    s1_sq, s2_sq = np.var(wd_res, ddof=1), np.var(we_res, ddof=1)
    t2_stat = (np.mean(wd_res) - np.mean(we_res)) / np.sqrt(s1_sq/n1 + s2_sq/n2)
    t2_df = n1 + n2 - 2
    t2_p = 2 * (1 - stats.t.cdf(abs(t2_stat), t2_df))
    t2_decision = "reject_H0" if t2_p < 0.05 else "fail_to_reject_H0"
    hypothesis_results.append(("T2", "H0 equal mean resolution time weekdays vs weekends", t2_stat, t2_df, t2_p, t2_decision))

    # --- T3: Paired test ---
    df_agents = pd.read_csv("data/agents.csv")
    diffs = df_agents["hours_before"] - df_agents["hours_after"]
    n3 = len(diffs)
    t3_mean = np.mean(diffs)
    t3_std = np.std(diffs, ddof=1)
    t3_stat = t3_mean / (t3_std / np.sqrt(n3))
    t3_df = n3 - 1
    t3_p = 2 * (1 - stats.t.cdf(abs(t3_stat), t3_df))
    t3_decision = "reject_H0" if t3_p < 0.05 else "fail_to_reject_H0"
    hypothesis_results.append(("T3", "H0 mean difference hours_before - hours_after is 0", t3_stat, t3_df, t3_p, t3_decision))

    # --- T4: One-way ANOVA ---
    metros = ["Bengaluru", "Delhi", "Hyderabad", "Mumbai"]
    metro_groups = [df_closed[df_closed["city"] == city]["resolution_hours"].values for city in metros]
    t4_stat, t4_p = stats.f_oneway(*metro_groups)
    t4_df = len(metros) - 1
    t4_decision = "reject_H0" if t4_p < 0.05 else "fail_to_reject_H0"
    hypothesis_results.append(("T4", "H0 equal mean resolution time in four metros", t4_stat, t4_df, t4_p, t4_decision))

    # --- T5: Chi-square test of independence ---
    df_metro_closed = df_closed[df_closed["city"].isin(metros)].copy()
    contingency = pd.crosstab(df_metro_closed["city"], df_metro_closed["channel"])
    t5_stat, t5_p, t5_df, expected = stats.chi2_contingency(contingency)
    t5_decision = "reject_H0" if t5_p < 0.05 else "fail_to_reject_H0"
    hypothesis_results.append(("T5", "H0 channel mix independent of metro city", t5_stat, t5_df, t5_p, t5_decision))

    # Save Hypothesis Tests
    with open("outputs/hypothesis_tests.csv", "w", encoding="utf-8") as f:
        f.write("test_id,description,statistic,df,p_value,decision\n")
        for tid, desc, stat, hdf, pval, dec in hypothesis_results:
            f.write(f"{tid},{desc},{stat:.2f},{hdf},{pval:.2e},{dec}\n")

    # =========================================================================
    # 4. Confidence Intervals
    # =========================================================================
    ci_rows = []
    for city in metros:
        city_vals = df_closed[df_closed["city"] == city]["resolution_hours"].values
        cn = len(city_vals)
        cmean = np.mean(city_vals)
        cstd = np.std(city_vals, ddof=1)
        # 95% interval using t-distribution critical value
        t_crit = stats.t.ppf(0.975, cn - 1)
        margin = t_crit * (cstd / np.sqrt(cn))
        ci_rows.append((city, cn, cmean, cmean - margin, cmean + margin))

    with open("outputs/confidence_intervals.csv", "w", encoding="utf-8") as f:
        f.write("city,n,mean,ci_low,ci_high\n")
        for city, cn, cmean, clow, chigh in ci_rows:
            f.write(f"{city},{cn},{cmean:.2f},{clow:.2f},{chigh:.2f}\n")

    # =========================================================================
    # 5. Error Rates Simulation Studies
    # =========================================================================
    simulation_scenarios = [
        (24, 40),
        (28, 40),
        (24, 160),
        (28, 160)
    ]

    error_results = []
    for true_mean, sample_size in simulation_scenarios:
        # Shift population to have mean equal to true_mean
        shifted_pop = res_hours - mean_val + true_mean

        # Re-initialize deterministic generator for reproducibility
        rng_sim = np.random.default_rng(11)

        rejections = 0
        t_crit = stats.t.ppf(0.975, sample_size - 1)

        for _ in range(2000):
            sample = rng_sim.choice(shifted_pop, size=sample_size, replace=True)
            s_mean = np.mean(sample)
            s_std = np.std(sample, ddof=1)
            t_stat = (s_mean - 24) / (s_std / np.sqrt(sample_size))
            if abs(t_stat) > t_crit:
                rejections += 1

        rejection_rate = rejections / 2000.0
        error_results.append((true_mean, sample_size, rejection_rate))

    with open("outputs/error_rates.csv", "w", encoding="utf-8") as f:
        f.write("true_mean,sample_size,rejection_rate\n")
        for tm, ss, rr in error_results:
            f.write(f"{tm},{ss},{rr:.4f}\n")

    print("Part C calculations successfully saved to outputs!")

if __name__ == "__main__":
    run_part_c()
