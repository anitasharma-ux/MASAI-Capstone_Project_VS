# Airtel Customer Care Analytics Capstone Project

## Table of Contents

- [Overview](#overview)
- [Project Objectives](#project-objectives)
- [Technologies Used](#technologies-used)
- [Installation](#installation)
- [Usage](#usage)
- [Repository Structure](#repository-structure)
- [Expected Output Files](#expected-output-files)
- [Methodology](#methodology)
  - [Part A: Data Ingestion and Cleaning](#part-a-data-ingestion-and-cleaning)
  - [Part B: Database Design and SQL Analytics](#part-b-database-design-and-sql-analytics)
  - [Part C: Statistical Analysis](#part-c-statistical-analysis)
  - [Part D: Customer Churn Prediction](#part-d-customer-churn-prediction)
  - [Part E: Contract-Driven RAG System](#part-e-contract-driven-rag-system)
- [Results and Discussion](#results-and-discussion)
  - [A-1](#a-1)
  - [A-2 Trade-Off](#a-2-trade-off)
  - [B-1 Trade-Off](#b-1-trade-off)
  - [B-2](#b-2)
  - [C-1](#c-1)
  - [C-2 Trade-Off](#c-2-trade-off)
  - [C-3](#c-3)
  - [C-4 Trade-Off](#c-4-trade-off)
  - [D-1](#d-1)
  - [D-2 Trade-Off](#d-2-trade-off)
  - [D-3 Trade-Off](#d-3-trade-off)
  - [D-4 Trade-Off](#d-4-trade-off)
  - [D-5](#d-5)
  - [E-1 Trade-Off](#e-1-trade-off)
  - [E-2 Trade-Off](#e-2-trade-off)
  - [E-3](#e-3)
  - [E-4 Trade-Off](#e-4-trade-off)
- [Trade-Off Ledger](#trade-off-ledger)
- [Key Business Recommendations](#key-business-recommendations)
- [Limitations](#limitations)
- [Conclusion](#conclusion)

---

# Overview

This project presents an end-to-end analytics solution for a telecommunications customer-care environment. The solution integrates data engineering, SQL analytics, statistical analysis, machine learning, and a contract-driven Retrieval-Augmented Generation (RAG) system.

The primary objective is to identify customers at risk of churn, generate actionable business insights, and support data-driven decision-making.

---

# Project Objectives

- Build an end-to-end analytics pipeline.
- Improve data quality through validation and cleaning.
- Perform statistical analysis of customer-care operations.
- Develop a customer churn prediction model.
- Implement a contract-driven Retrieval-Augmented Generation (RAG) system.
- Generate actionable business recommendations.

---

# Technologies Used

- Python
- Pandas
- NumPy
- SciPy
- DuckDB
- SQL
- Scikit-Learn
- Matplotlib
- Seaborn
- Streamlit
- Pytest

---

# Installation

## Clone the Repository

```bash
git clone https://github.com/<username>/airtel-care-analytics-capstone.git
cd airtel-care-analytics-capstone
```

## Create a Virtual Environment

### Windows

```bash
python -m venv venv
venv\Scripts\activate
```

### Linux/macOS

```bash
python -m venv venv
source venv/bin/activate
```

## Install Dependencies

```bash
pip install -r requirements.txt
```

## Configure Environment Variables

```env
CARE_API_TOKEN=your_api_token
```

---

# Usage

## Part A

```bash
python part_a_ingest.py
python schema_check.py
python part_a_clean.py
```

## Part B

```bash
python build_db.py
python run_queries.py
python part_b_reconcile.py
```

## Part C

```bash
python part_c_stats.py
python charts.py
```

## Part D

```bash
python part_d_model.py
```

## Part E

```bash
python part_e_extract.py
python part_e_queue.py
streamlit run app.py
```

## Run Tests

```bash
pytest
```

---

# Repository Structure

```text
repo/
├── README.md
├── requirements.txt
├── data/
├── outputs/
├── tests/
│
├── part_a_ingest.py
├── schema_check.py
├── part_a_clean.py
│
├── schema.sql
├── build_db.py
├── queries.sql
├── part_b_reconcile.py
│
├── part_c_stats.py
├── charts.py
│
├── part_d_model.py
│
├── contract.py
├── rag.py
├── guards.py
├── part_e_extract.py
├── part_e_queue.py
└── app.py
```

---

# Expected Output Files

## Part A

```text
subscribers.csv
tickets.csv
monthly_usage.csv
audit_report.csv
validation_report.csv
```

## Part B

```text
care.db
q01.csv - q10.csv
reconciliation_report.csv
```

## Part C

```text
t1_results.csv
t2_results.csv
t3_results.csv
t4_results.csv
t5_results.csv
city_bar_chart.png
resolution_histogram.png
correlation_heatmap.png
```

## Part D

```text
model_comparison.csv
threshold_table.csv
roc_curve.png
confusion_matrix.png
feature_importance.png
```

## Part E

```text
retrieval_eval.csv
queue_retry_experiment.csv
priority_queue_results.csv
guardrail_results.csv
```

---

# Methodology

## Part A: Data Ingestion and Cleaning

- API data ingestion
- Schema validation
- Duplicate removal
- Missing-value treatment
- Data-quality auditing

## Part B: Database Design and SQL Analytics

- Relational schema design
- Constraint implementation
- SQL analytics
- Reconciliation testing

## Part C: Statistical Analysis

- Hypothesis testing
- Visual analytics
- Operational performance evaluation

## Part D: Customer Churn Prediction

- Feature engineering
- Leakage detection
- Model development
- Threshold optimisation

## Part E: Contract-Driven RAG System

- Retrieval pipeline
- Validation contracts
- Guardrails
- Streamlit user interface

---

# Results and Discussion
# Section-A

# A-1

## Question 

**Name the three audit findings that would distort a churn model the most if left alone, and say why, citing values from audit_report.csv.**

## Answer

The three audit findings most likely to distort a churn prediction model are contract inconsistencies, missing tenure values, and missing monthly charge values. The audit identified 13 distinct raw contract representations, 90 missing tenure values, and 60 missing monthly charge values.
Contract type is one of the strongest behavioural indicators of customer retention because subscribers on long-term contracts generally exhibit lower churn rates than those on month-to-month plans. Inconsistent contract labels would therefore prevent the model from learning accurate relationships between commitment length and churn behaviour.
Similarly, tenure is a well-established predictor of customer loyalty. Missing tenure values reduce the model's ability to distinguish between new and long-standing customers, thereby weakening predictive performance.
Monthly charges directly affect customer price sensitivity and perceived value. Missing pricing information obscures an important driver of churn and may bias model estimates if not addressed appropriately.

# A-2. Trade-Off

## Question

**Using the three MAE values, state which imputation you used for monthly_charges_inr, what a wrong choice would have cost in rupees per subscriber, and one situation in which the choice you rejected would be better.**

## Answer

The plan-specific median strategy was selected for imputing missing monthly charges because it produced the lowest mean absolute error (MAE) of approximately INR 50.25. In comparison, the global mean and global median approaches produced substantially higher errors of approximately INR 194.38 and INR 187.15 respectively.
Selecting the global mean instead of the plan-specific median would therefore increase estimation error by roughly INR 144 per subscriber, while selecting the global median would increase error by approximately INR 137 per subscriber.
Although the plan-specific median produced superior results in this dataset, a global imputation method may be preferable when plan information is unavailable, unreliable, or extremely sparse, making segment-level estimates statistically unstable.

# Section-B

# B-1. Trade-Off

## Question

**For q07 and q08, say which engine (SQLite, pandas, DuckDB) you would use for a nightly job on 100 million rows and why, citing your measured seconds honestly. Then state, from q05, the numbers that differ between UNION and UNION ALL (1,501 versus 1,261) and when each is the right one.**

## Answer

For a nightly analytical workload containing approximately one hundred million records, DuckDB would be the preferred engine. While SQLite performs well for lightweight database workloads and pandas is effective for exploratory analysis, neither is optimised for large-scale analytical processing.
DuckDB combines columnar storage, vectorised execution, and efficient analytical query performance while maintaining a lightweight deployment model. These characteristics make it more suitable for large-scale aggregation, ranking, and window-function workloads such as q07 and q08.
The set-operation results demonstrate the distinction between UNION and UNION ALL. The UNION ALL result contains 1,501 records, whereas UNION contains 1,261 records. The difference of 240 records corresponds to subscribers appearing in both source sets.
UNION ALL should be used when duplicate observations are meaningful and must be preserved. UNION should be used when unique entities are required and duplicates should be removed.


# B-2

## Question

**For each of the five failed inserts, say in one line what real mistake the constraint prevented and what would have happened downstream without it.**

## Answer

- fk_unknown_plan: Prevented a subscriber from being assigned to a non-existent plan; without this constraint, reporting and billing calculations would reference invalid products.
- pk_duplicate: Prevented duplication of a subscriber identifier; without it, subscriber counts and churn rates could be overstated.
- unique_phone: Prevented multiple subscribers from sharing the same phone number; without it, customer identification would become ambiguous.
- not_null_name: Prevented insertion of incomplete subscriber records; without it, customer-service and reporting processes would contain missing information.
- fk_unknown_subscriber: Prevented a ticket from referencing a subscriber that does not exist; without it, ticket analytics would contain orphaned records and invalid relationships.

# SECTION-C

# C-1

## Question

**For each of T1 to T5, write H0, H1, why this test and not another, and the decision in one plain sentence a care manager would understand.**

## Answer

T1: One-Sample t-Test

- H0: Mean ticket resolution time equals 24 hours.
- H1: Mean ticket resolution time does not equal 24 hours.
- Reason: A one-sample t-test is appropriate because a single sample mean is being compared against a known benchmark.
- Decision: Reject H0.
Care Manager Interpretation: The average ticket resolution time differs significantly from the 24-hour service target.

T2: Two-Sample Test

- H0: Weekday and weekend tickets have the same average resolution time.
- H1: Weekday and weekend tickets have different average resolution times.
- Reason: An independent two-sample test is appropriate because two separate groups are being compared.
- Decision: Fail to reject H0.
Care Manager Interpretation: Service performance appears consistent between weekdays and weekends.

T3: Paired t-Test

- H0: Agent training produced no change in average resolution time.
- H1: Agent training changed average resolution time.
- Reason: A paired test is appropriate because each agent is measured both before and after training.
- Decision: Reject H0.
Care Manager Interpretation: Agent training resulted in a statistically significant improvement in performance.

T4: ANOVA

- H0: All four metro cities have the same average resolution time.
- H1: At least one city differs from the others.
- Reason: ANOVA is appropriate because more than two groups are being compared simultaneously.
- Decision: Reject H0.
Care Manager Interpretation: Resolution performance varies significantly between cities.

T5: Chi-Square Test

- H0: Ticket channel selection is independent of city.
- H1: Ticket channel selection depends on city.
- Reason: A chi-square test is appropriate because two categorical variables are being analysed.
- Decision: Reject H0.
Care Manager Interpretation: Customers in different cities show different channel preferences when contacting support.

# C-2. Trade-Off

## Question

**From error_rates.csv: what is the Type I error rate you measured at each sample size, what is the power (1 − Type II error rate) at a true mean of 28 hours, and what would it cost, in extra tickets to review, to move from 40 to 160 tickets per study?**

## Answer

The measured Type I error rate remained close to the nominal 5% level for both sample sizes. For samples of 40 tickets, the rejection rate when the true mean was 24 hours was approximately 6.9%. For samples of 160 tickets, the corresponding rejection rate was approximately 5.6%.
At a true mean of 28 hours, statistical power increased substantially with larger sample sizes. Power was approximately 26% for samples of 40 tickets and approximately 89% for samples of 160 tickets.
The cost of achieving this higher power is increased data collection and review effort. Moving from 40 to 160 tickets requires reviewing 120 additional tickets per study, representing four times the original sample size.

# C-3

## Question

**For each of the three charts write the audience, the one-sentence message with its number, and why the chart type fits that message.**

## Answer

City Bar Chart
Audience: Operations Managers
Message: Hyderabad recorded the highest average resolution time among the four metro cities.
Why This Chart: Bar charts provide a clear comparison of average values across categories and make cross-city performance differences immediately visible.

Resolution Histogram
Audience: Service Operations and Analytics Teams
Message: Resolution times are right-skewed, with a small number of tickets requiring substantially longer resolution times than the majority.
Why This Chart: Histograms effectively communicate the shape, spread, and skewness of a distribution.

Correlation Heatmap
Audience: Data Scientists and Business Analysts
Message: Several customer and service variables exhibit measurable relationships with churn-related behaviour.
Why This Chart: Heatmaps provide a concise visual summary of relationships among multiple variables simultaneously.


# C-4. Trade-Off

## Question

**Using outliers.csv, say which rule you would use to send slow tickets for manual review, how many tickets that sends, and what a stricter and a looser rule would cost or miss.**

## Answer

The 1.5× IQR rule would be selected for operational review because it provides a balanced compromise between sensitivity and workload. This approach identifies 160 tickets for manual investigation.
A stricter threshold such as the 1.0× IQR rule would flag 254 tickets, increasing review workload substantially and creating a higher probability of false positives.
A looser threshold such as the 3.0× IQR rule would flag only 34 tickets, reducing review effort but increasing the likelihood that genuinely problematic cases would remain undetected.
The 1.5× IQR rule therefore provides the most practical balance between operational cost and anomaly detection.

# SECTION-D

# D-1

## Question

**Which columns are leaks and why (what they record, and when, relative to the moment of prediction)? What single check in production would catch a similar column early?**

## Answer

The columns retention_offer_declined and cancellation_reason are sources of data leakage.
Both variables are recorded as part of the customer cancellation process and therefore become available only after the churn event has effectively occurred. Because the objective of the model is to predict churn before it happens, incorporating these variables would provide information that would not be available in production at prediction time.
A practical safeguard against future leakage is to require verification that every feature is available prior to the prediction timestamp. Any variable created after the target event should automatically be excluded from model development.

# D-2. Trade-Off

## Question

**Using model_comparison.csv, which model would you ship, which two did you reject and for what measured reason, and what does your pick cost?**

## Answer

Logistic Regression would be deployed because it achieved the strongest cross-validated ROC-AUC performance (approximately 0.878) while maintaining stable training accuracy and strong generalisation.
Decision Tree (Entropy) and Random Forest with 100 trees were rejected because both exhibited evidence of overfitting. Their training accuracy approached 100%, while cross-validation performance remained substantially lower, indicating that model complexity was capturing noise rather than generalisable patterns.
The primary cost of selecting Logistic Regression is reduced flexibility in modelling highly complex nonlinear relationships. However, this limitation is offset by improved interpretability, stability, and a lower risk of overfitting.


---

## D-3 Trade-Off

### Question
**Using the metrics table, would you deploy the plain Logistic Regression model or the class-weighted version? Justify your decision using the measured values and explain the business consequence of the metric you prioritised.**

### Answer
The class-weighted Logistic Regression model would be selected for deployment because it substantially improves recall for churn prediction.

Although the standard Logistic Regression model achieved higher overall accuracy, the class-weighted model identified a significantly larger proportion of customers who were actually at risk of churn. In customer-retention applications, recall is often the most important metric because failing to identify a likely churner may result in the permanent loss of customer revenue.

The principal trade-off is a reduction in overall accuracy and an increase in false-positive predictions. However, from a business perspective, contacting some customers who are unlikely to churn is generally less costly than failing to intervene with customers who ultimately leave.

Therefore, the class-weighted Logistic Regression model provides the most appropriate balance between predictive performance and business value.

---

# D-4. Trade-Off

## Question

**Using threshold_table.csv, identify the threshold that maximises business value. Explain why it differs from the threshold that maximises F1 score and describe how the recommendation would change if retention costs doubled.**

## Answer

The threshold that maximised business value was approximately 0.30.

This threshold differs from the threshold that maximises F1 score because business value incorporates financial considerations that are not reflected by purely statistical metrics. While F1 score balances precision and recall, business value considers both the cost of retention interventions and the revenue preserved through successful customer retention.

A lower threshold allows more customers to be targeted, increasing the opportunity to prevent churn. Although this may reduce precision, it can still generate greater financial benefit if the value of retained customers exceeds the cost of outreach efforts.

If retention costs were to double, the optimal threshold would likely increase. Under higher intervention costs, retention efforts should be concentrated on customers with the highest estimated probability of churn in order to maintain economic efficiency.

---

# D-5

## Question

**Using your final Logistic Regression model, identify two business actions supported by the coefficients and explain what those coefficients do not prove.**

## Answer

The first recommendation is to increase customer adoption of automatic payment methods. Customers enrolled in autopay programmes exhibited lower predicted churn risk, suggesting that encouraging automatic payments may contribute to improved retention outcomes.

The second recommendation is to prioritise customers with high recent support-call volumes for proactive retention initiatives. Frequent support interactions may indicate dissatisfaction or unresolved service issues that increase the likelihood of churn.

However, it is important to recognise that model coefficients demonstrate statistical association rather than causation. The model identifies variables that are correlated with churn behaviour, but it does not establish that these variables directly cause customers to leave. Additional experimental or longitudinal analysis would be required to establish causal relationships.

---

# E-1. Trade-Off

## Question

**Using queue_retry_experiment.csv, choose the maximum number of repair attempts you would allow in production. Justify the choice using the measured results and explain the effect of prompt cleaning.**

## Answer

A maximum of two repair attempts would be implemented in production.

The experimental results indicate that a second retry substantially improves validation success rates while significantly reducing the number of rejected cases. However, additional repair attempts provide minimal incremental benefit while increasing processing time and computational overhead.

Prompt cleaning also contributed positively to system performance by reducing prompt complexity and removing unnecessary content. This resulted in shorter inputs, improved validation outcomes, and more efficient processing.

Consequently, two repair attempts represent the most effective balance between reliability and operational efficiency.

---

# E-2. Trade-Off

## Question

**Using retrieval_eval.csv, identify the retrieval configuration you would deploy and explain why. Discuss one limitation of the embedding approach.**

## Answer

The preferred configuration uses article-level retrieval with a retrieval depth of three documents and a similarity threshold of 0.30.

This configuration achieved the strongest balance between response accuracy and knowledge coverage. Lower similarity thresholds introduced a greater risk of retrieving irrelevant context, while higher thresholds increased the likelihood of rejecting valid questions.

The selected configuration maximised useful responses while minimising incorrect answers, making it the most appropriate choice for deployment.

One limitation of the embedding strategy is that hash-based embeddings rely heavily on lexical similarity rather than deep semantic understanding. As a result, the system may fail to recognise conceptually similar information when different terminology is used.

---

# E-3

## Question

**Describe how each guard protects the system and explain the evidence that guardrails improved reliability.**

## Answer

Several guardrails were implemented to improve system robustness and reliability.

The empty-input guard prevents accidental submission of blank requests. The maximum-length guard protects the system from excessively large prompts that may degrade performance. The blocked-keyword guard reduces the risk of prompt-injection attacks, while the repeated-character guard filters malformed or spam-like inputs.

An additional safeguard treats customer-supplied content as data rather than executable instructions, preventing external text from manipulating system behaviour.

Evaluation results demonstrated that these controls substantially improved reliability by reducing hallucinations, limiting prompt-injection success, and ensuring more consistent output quality across a wide range of input scenarios.

---

# E-4. Trade-Off

## Question

**Compare the urgency-only queue with the churn-risk queue. Which would you recommend and under what circumstances would the alternative be preferable?**

## Answer

The churn-risk prioritisation strategy is the recommended approach because it focuses organisational resources on customers who are both likely to churn and capable of generating significant future value.

By incorporating churn probability into the prioritisation process, retention teams can engage high-risk customers earlier and improve the expected return on retention activities. This results in more efficient allocation of business resources and stronger customer-retention outcomes.

However, the urgency-only queue may be preferable in situations where service-level agreements, regulatory requirements, or customer-support policies require all urgent cases to be handled strictly according to urgency regardless of churn risk.

Therefore, the churn-risk queue is preferable when maximising retention value is the primary objective, while the urgency-only approach is more appropriate when operational fairness or service compliance is the dominant concern.

# le refusals |
| E-4 | Risk-aware queue | Better retention focus | Potential queue delays |

---

# Key Business Recommendations

1. Increase adoption of automatic payment methods.
2. Prioritise customers with frequent support interactions.
3. Monitor operational performance at the city level.
4. Continue investment in employee training programmes.
5. Deploy churn prediction as an early-warning retention system.
6. Maintain guardrails and validation controls for AI-enabled applications.

---

# Limitations

- Model performance depends on historical data quality.
- Correlation does not imply causation.
- Retrieval quality depends on embedding effectiveness.
- Results may vary across different populations and environments.

---

# Conclusion

This project demonstrated the application of the complete data analytics lifecycle within a telecommunications customer-care environment. The work encompassed data ingestion, data quality assessment, relational database design, statistical analysis, predictive modelling, and the development of a contract-driven Retrieval-Augmented Generation (RAG) system.

The project highlights the importance of data quality, statistical reasoning, model governance, and responsible AI practices in delivering meaningful business outcomes. By integrating data engineering, analytics, machine learning, and retrieval-augmented generation, the solution provides actionable insights that support customer retention, operational efficiency, and data-driven decision-making.
