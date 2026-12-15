
-- CRM LIFECYCLE ETL ANALYTICS
-- Reference date: 2026-11-16
-- Database: output/crm_warehouse.db

-- 1. Number of leads per lifecycle stage
SELECT
    lifecycle_stage,
    COUNT(*) AS lead_count
FROM lifecycle_routing
GROUP BY lifecycle_stage
ORDER BY lead_count DESC;


-- 2. Workload per team and priority
SELECT
    assigned_team,
    priority,
    COUNT(*) AS lead_count
FROM lifecycle_routing
GROUP BY assigned_team, priority
ORDER BY
    assigned_team,
    CASE priority
        WHEN 'High' THEN 1
        WHEN 'Medium' THEN 2
        WHEN 'Low' THEN 3
    END;


-- 3. Customer lifetime value for customers in the
--    90-day renewal window (2026-11-16 to 2027-02-14)
WITH renewal_customers AS (
    SELECT DISTINCT lead_id
    FROM orders
    WHERE date(contract_end_date)
        BETWEEN date('2026-11-16')
        AND date('2026-11-16', '+90 days')
),
customer_value AS (
    SELECT
        lead_id,
        SUM(amount) AS lifetime_value
    FROM orders
    GROUP BY lead_id
)
SELECT
    r.lead_id,
    l.company,
    ROUND(cv.lifetime_value, 2) AS lifetime_value
FROM renewal_customers r
JOIN customer_value cv
    ON r.lead_id = cv.lead_id
JOIN leads l
    ON r.lead_id = l.lead_id
ORDER BY lifetime_value DESC;


-- 4. Best source based on SQL-or-better leads
--    SQL-or-better = Qualified, Sales Qualified,
--    Proposal, and Negotiation lifecycle stages.
WITH source_stats AS (
    SELECT
        l.source,
        COUNT(*) AS total_leads,
        SUM(
            CASE
                WHEN r.lifecycle_stage IN (
                    'Qualified',
                    'Sales Qualified',
                    'Proposal',
                    'Negotiation'
                )
                THEN 1
                ELSE 0
            END
        ) AS sql_or_better_leads
    FROM leads l
    JOIN lifecycle_routing r
        ON l.lead_id = r.lead_id
    GROUP BY l.source
)
SELECT
    source,
    total_leads,
    sql_or_better_leads,
    ROUND(
        100.0 * sql_or_better_leads / total_leads,
        2
    ) AS conversion_percentage
FROM source_stats
ORDER BY conversion_percentage DESC;


-- 5. High-severity open-ticket customers ranked by lifetime value
WITH ticket_summary AS (
    SELECT
        lead_id,
        COUNT(*) AS high_severity_ticket_count
    FROM tickets
    WHERE severity = 'High'
      AND status IN ('Open', 'Pending', 'Escalated')
    GROUP BY lead_id
),
customer_value AS (
    SELECT
        lead_id,
        SUM(amount) AS lifetime_value
    FROM orders
    GROUP BY lead_id
)
SELECT
    l.lead_id,
    l.company,
    ts.high_severity_ticket_count,
    ROUND(COALESCE(cv.lifetime_value, 0), 2) AS lifetime_value
FROM ticket_summary ts
JOIN leads l
    ON ts.lead_id = l.lead_id
LEFT JOIN customer_value cv
    ON ts.lead_id = cv.lead_id
WHERE EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.lead_id = l.lead_id
)
ORDER BY lifetime_value DESC;
