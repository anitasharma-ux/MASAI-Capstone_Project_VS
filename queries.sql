-- name: q01_filter
SELECT subscriber_id, name, city, monthly_charges_inr
FROM subscribers
WHERE city IN ('Delhi', 'Pune')
  AND monthly_charges_inr BETWEEN 600 AND 900
  AND name LIKE 'A%'
ORDER BY monthly_charges_inr DESC, subscriber_id ASC
LIMIT 10 OFFSET 5;

-- name: q02_plan_summary
SELECT
    p.plan_id,
    COUNT(s.subscriber_id) AS subscribers,
    AVG(s.monthly_charges_inr) AS avg_charges_inr,
    AVG(s.churned) * 100.0 AS churn_rate_pct
FROM plans p
INNER JOIN subscribers s ON p.plan_id = s.plan_id
GROUP BY p.plan_id
ORDER BY p.plan_id ASC;

-- name: q03_plan_leftjoin
SELECT
    p.plan_id,
    p.plan_name,
    COUNT(s.subscriber_id) AS subscribers
FROM plans p
LEFT JOIN subscribers s ON p.plan_id = s.plan_id
GROUP BY p.plan_id, p.plan_name
ORDER BY p.plan_id ASC;

-- name: q04_idle_agents
SELECT a.agent_id, a.agent_name
FROM agents a
LEFT JOIN tickets t ON a.agent_id = t.agent_id
WHERE t.ticket_id IS NULL
ORDER BY a.agent_id ASC;

-- name: q05_set_operations
WITH
billing_subs AS (
    SELECT DISTINCT subscriber_id FROM tickets WHERE category = 'billing'
),
router_subs AS (
    SELECT DISTINCT subscriber_id FROM tickets WHERE category = 'router'
)
SELECT
    (SELECT COUNT(*) FROM (
        SELECT subscriber_id FROM billing_subs
        UNION ALL
        SELECT subscriber_id FROM router_subs
    )) AS n_union_all,
    (SELECT COUNT(*) FROM (
        SELECT subscriber_id FROM billing_subs
        UNION
        SELECT subscriber_id FROM router_subs
    )) AS n_union,
    (SELECT COUNT(*) FROM (
        SELECT subscriber_id FROM billing_subs
        INTERSECT
        SELECT subscriber_id FROM router_subs
    )) AS n_intersect,
    (SELECT COUNT(*) FROM (
        SELECT subscriber_id FROM billing_subs
        EXCEPT
        SELECT subscriber_id FROM router_subs
    )) AS n_billing_only;

-- name: q06_slow_billing_subscribers
WITH
sub_billing_stats AS (
    SELECT
        subscriber_id,
        COUNT(ticket_id) AS n_tickets,
        AVG(resolution_hours) AS avg_hours
    FROM tickets
    WHERE category = 'billing' AND resolution_hours IS NOT NULL
    GROUP BY subscriber_id
),
overall_billing_avg AS (
    SELECT AVG(resolution_hours) AS overall_avg
    FROM tickets
    WHERE category = 'billing' AND resolution_hours IS NOT NULL
)
SELECT
    s.subscriber_id,
    s.n_tickets,
    s.avg_hours
FROM sub_billing_stats s
CROSS JOIN overall_billing_avg o
WHERE s.avg_hours > o.overall_avg
ORDER BY s.avg_hours DESC, s.subscriber_id ASC
LIMIT 5;

-- name: q07_top_per_city
WITH ranked AS (
    SELECT
        city,
        subscriber_id,
        monthly_charges_inr,
        ROW_NUMBER() OVER (PARTITION BY city ORDER BY monthly_charges_inr DESC, subscriber_id ASC) AS row_num,
        RANK() OVER (PARTITION BY city ORDER BY monthly_charges_inr DESC) AS rnk,
        DENSE_RANK() OVER (PARTITION BY city ORDER BY monthly_charges_inr DESC) AS dense_rnk,
        AVG(monthly_charges_inr) OVER (PARTITION BY city) AS city_avg_charges_inr
    FROM subscribers
)
SELECT
    city,
    subscriber_id,
    monthly_charges_inr,
    row_num,
    rnk,
    dense_rnk,
    city_avg_charges_inr
FROM ranked
WHERE row_num <= 3
ORDER BY city ASC, row_num ASC;

-- name: q08_usage_trend
WITH monthly_pivot AS (
    SELECT
        subscriber_id,
        SUM(CASE WHEN month = '2026-09' THEN data_gb ELSE 0 END) AS usage_sep_gb,
        SUM(CASE WHEN month = '2026-10' THEN data_gb ELSE 0 END) AS usage_oct_gb
    FROM monthly_usage
    GROUP BY subscriber_id
),
moving_avg_cte AS (
    SELECT
        subscriber_id,
        month,
        data_gb,
        AVG(data_gb) OVER (
            PARTITION BY subscriber_id
            ORDER BY month ASC
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS usage_3m_avg_gb
    FROM monthly_usage
)
SELECT
    p.subscriber_id,
    p.usage_oct_gb,
    p.usage_sep_gb,
    ROUND(((p.usage_oct_gb - p.usage_sep_gb) / NULLIF(p.usage_sep_gb, 0.0)) * 100.0, 2) AS usage_change_pct,
    ROUND(m.usage_3m_avg_gb, 2) AS usage_3m_avg_gb
FROM monthly_pivot p
INNER JOIN moving_avg_cte m ON p.subscriber_id = m.subscriber_id AND m.month = '2026-10'
ORDER BY p.subscriber_id ASC;

-- name: q09_features
WITH
ticket_agg AS (
    SELECT
        subscriber_id,
        COUNT(ticket_id) AS tickets_90d,
        AVG(resolution_hours) AS avg_resolution_hours
    FROM tickets
    GROUP BY subscriber_id
),
high_priority_agg AS (
    SELECT
        subscriber_id,
        COUNT(ticket_id) AS high_priority_tickets
    FROM tickets
    WHERE priority = 'High'
    GROUP BY subscriber_id
),
usage_trend AS (
    -- Same logic as q08 for trend features
    SELECT
        p.subscriber_id,
        ROUND(((p.usage_oct_gb - p.usage_sep_gb) / NULLIF(p.usage_sep_gb, 0.0)) * 100.0, 2) AS usage_change_pct,
        ROUND(m.usage_3m_avg_gb, 2) AS usage_3m_avg_gb
    FROM (
        SELECT
            subscriber_id,
            SUM(CASE WHEN month = '2026-09' THEN data_gb ELSE 0 END) AS usage_sep_gb,
            SUM(CASE WHEN month = '2026-10' THEN data_gb ELSE 0 END) AS usage_oct_gb
        FROM monthly_usage
        GROUP BY subscriber_id
    ) p
    INNER JOIN (
        SELECT
            subscriber_id,
            month,
            AVG(data_gb) OVER (
                PARTITION BY subscriber_id
                ORDER BY month ASC
                ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
            ) AS usage_3m_avg_gb
        FROM monthly_usage
    ) m ON p.subscriber_id = m.subscriber_id AND m.month = '2026-10'
)
SELECT
    s.subscriber_id,
    p.line,
    s.contract,
    s.tenure_months,
    s.monthly_charges_inr,
    s.support_calls_30d,
    s.autopay,
    t.tickets_90d,
    ROUND(t.avg_resolution_hours, 2) AS avg_resolution_hours,
    h.high_priority_tickets,
    u.usage_change_pct,
    u.usage_3m_avg_gb,
    s.cancellation_reason,
    s.retention_offer_declined,
    s.churned
FROM subscribers s
INNER JOIN plans p ON s.plan_id = p.plan_id
LEFT JOIN ticket_agg t ON s.subscriber_id = t.subscriber_id
LEFT JOIN high_priority_agg h ON s.subscriber_id = h.subscriber_id
LEFT JOIN usage_trend u ON s.subscriber_id = u.subscriber_id
ORDER BY s.subscriber_id ASC;