-- FinSight business queries (MySQL 8). ALL DATA IS SYNTHETIC.
-- LEARNING TIP: read the business question + hint in sql/PRACTICE_QUESTIONS.md,
-- write your own query first, then compare with the solution here.
USE finsight;

-- ============================================================================
-- Q1: Total transaction value and volume   [Basic]  concepts: COUNT, SUM, WHERE
-- BUSINESS QUESTION: How much money did the platform process in 2025, and how many payments succeeded?
-- LOGIC: Keep only SUCCESS rows (failed/pending money never moved), then count rows and add up amounts.
-- ============================================================================
SELECT COUNT(*) AS successful_txns,
       ROUND(SUM(amount), 2) AS total_value,
       ROUND(AVG(amount), 2) AS avg_ticket_size
FROM v_transactions_clean
WHERE status = 'SUCCESS';

-- ============================================================================
-- Q2: Monthly transaction trend   [Basic]  concepts: GROUP BY, DATE_FORMAT
-- BUSINESS QUESTION: Is the business growing month over month?
-- LOGIC: Turn each timestamp into a year-month label, then group and aggregate.
-- ============================================================================
SELECT DATE_FORMAT(transaction_ts, '%Y-%m') AS month,
       COUNT(*) AS txns,
       ROUND(SUM(amount), 2) AS total_value
FROM v_transactions_clean
WHERE status = 'SUCCESS'
GROUP BY DATE_FORMAT(transaction_ts, '%Y-%m')
ORDER BY month;

-- ============================================================================
-- Q3: Success vs failed rate by month   [Basic]  concepts: CASE inside aggregate
-- BUSINESS QUESTION: Is our payment success rate stable, or are failures rising?
-- LOGIC: Count every attempt, count the successes with a CASE, divide. Pending is excluded from the denominator because its outcome is unknown.
-- ============================================================================
SELECT DATE_FORMAT(transaction_ts, '%Y-%m') AS month,
       COUNT(*) AS decided_txns,
       SUM(CASE WHEN status = 'FAILED' THEN 1 ELSE 0 END) AS failed,
       ROUND(100 * SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) / COUNT(*), 2) AS success_rate_pct
FROM v_transactions_clean
WHERE status IN ('SUCCESS', 'FAILED')
GROUP BY DATE_FORMAT(transaction_ts, '%Y-%m')
ORDER BY month;

-- ============================================================================
-- Q4: Why do payments fail?   [Basic]  concepts: JOIN, GROUP BY, percentage of total
-- BUSINESS QUESTION: What are the main failure reasons, and which can we fix?
-- LOGIC: Join transactions to details, keep FAILED rows, count per reason and show each as a share of all failures (a window SUM gives the grand total).
-- ============================================================================
SELECT d.failure_reason,
       COUNT(*) AS failures,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_failures
FROM v_transactions_clean t
JOIN transaction_details d ON d.transaction_id = t.transaction_id
WHERE t.status = 'FAILED'
GROUP BY d.failure_reason
ORDER BY failures DESC;

-- ============================================================================
-- Q5: Top 10 merchants by revenue   [Basic]  concepts: JOIN, ORDER BY, LIMIT
-- BUSINESS QUESTION: Which merchants bring the most payment volume?
-- LOGIC: Join to merchants, sum successful amounts per merchant, sort high to low, keep 10.
-- ============================================================================
SELECT m.merchant_id, m.merchant_name, m.category,
       COUNT(*) AS txns,
       ROUND(SUM(t.amount), 2) AS revenue
FROM v_transactions_clean t
JOIN merchants m ON m.merchant_id = t.merchant_id
WHERE t.status = 'SUCCESS'
GROUP BY m.merchant_id, m.merchant_name, m.category
ORDER BY revenue DESC
LIMIT 10;

-- ============================================================================
-- Q6: Category performance and share   [Basic]  concepts: JOIN, window SUM for share
-- BUSINESS QUESTION: Which spending categories matter most, and how concentrated are we?
-- LOGIC: Aggregate by category, then divide each category's value by the grand total using a window function.
-- ============================================================================
SELECT m.category,
       COUNT(*) AS txns,
       ROUND(SUM(t.amount), 2) AS total_value,
       ROUND(AVG(t.amount), 2) AS avg_ticket,
       ROUND(100 * SUM(t.amount) / SUM(SUM(t.amount)) OVER (), 2) AS pct_of_value
FROM v_transactions_clean t
JOIN merchants m ON m.merchant_id = t.merchant_id
WHERE t.status = 'SUCCESS'
GROUP BY m.category
ORDER BY total_value DESC;

-- ============================================================================
-- Q7: Payment method mix   [Basic]  concepts: JOIN, GROUP BY
-- BUSINESS QUESTION: How do customers prefer to pay (UPI, cards, wallet)?
-- LOGIC: Join to payment_methods, count and sum successful transactions per method.
-- ============================================================================
SELECT p.method_name,
       COUNT(*) AS txns,
       ROUND(SUM(t.amount), 2) AS total_value,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_txns
FROM v_transactions_clean t
JOIN payment_methods p ON p.payment_method_id = t.payment_method_id
WHERE t.status = 'SUCCESS'
GROUP BY p.method_name
ORDER BY txns DESC;

-- ============================================================================
-- Q8: Top 10 customers by spend   [Basic]  concepts: JOIN, GROUP BY, ORDER BY
-- BUSINESS QUESTION: Who are our highest-value customers?
-- LOGIC: Sum successful spend per customer, join for name and income band, sort, keep 10.
-- ============================================================================
SELECT c.customer_id, c.full_name, c.income_band,
       COUNT(*) AS txns,
       ROUND(SUM(t.amount), 2) AS total_spend
FROM v_transactions_clean t
JOIN customers c ON c.customer_id = t.customer_id
WHERE t.status = 'SUCCESS'
GROUP BY c.customer_id, c.full_name, c.income_band
ORDER BY total_spend DESC
LIMIT 10;

-- ============================================================================
-- Q9: Customer spend segmentation (quartiles)   [Intermediate]  concepts: CTE, NTILE, CASE
-- BUSINESS QUESTION: Can we split customers into spend tiers for targeting?
-- LOGIC: First compute spend per customer in a CTE. Then NTILE(4) cuts them into four equal groups; label them.
-- ============================================================================
WITH spend AS (
    SELECT customer_id, SUM(amount) AS total_spend
    FROM v_transactions_clean
    WHERE status = 'SUCCESS'
    GROUP BY customer_id
), tiered AS (
    SELECT customer_id, total_spend,
           NTILE(4) OVER (ORDER BY total_spend DESC) AS quartile
    FROM spend
)
SELECT CASE quartile WHEN 1 THEN 'Platinum' WHEN 2 THEN 'Gold' WHEN 3 THEN 'Silver' ELSE 'Bronze' END AS segment,
       COUNT(*) AS customers,
       ROUND(AVG(total_spend), 2) AS avg_spend,
       ROUND(SUM(total_spend), 2) AS segment_spend
FROM tiered
GROUP BY quartile
ORDER BY quartile;

-- ============================================================================
-- Q10: Credit utilization bands   [Intermediate]  concepts: CASE, ratio, GROUP BY
-- BUSINESS QUESTION: How much of their limit are credit customers using? Who is stretched?
-- LOGIC: Utilization = outstanding balance / credit limit. Bucket into bands and count accounts and balances per band.
-- ============================================================================
SELECT CASE WHEN outstanding_balance / credit_limit < 0.30 THEN '1. Under 30%'
            WHEN outstanding_balance / credit_limit < 0.60 THEN '2. 30-60%'
            WHEN outstanding_balance / credit_limit < 0.80 THEN '3. 60-80%'
            ELSE '4. 80%+' END AS utilization_band,
       COUNT(*) AS accounts,
       ROUND(SUM(outstanding_balance), 2) AS total_outstanding
FROM accounts
WHERE account_type = 'CREDIT' AND credit_limit > 0
GROUP BY 1
ORDER BY 1;

-- ============================================================================
-- Q11: Outstanding balance by income band   [Intermediate]  concepts: JOIN, aggregate ratio
-- BUSINESS QUESTION: Which income groups carry the most debt relative to their limits?
-- LOGIC: Join accounts to customers, aggregate balances and limits per income band, compute weighted utilization (sum balance / sum limit).
-- ============================================================================
SELECT c.income_band,
       COUNT(*) AS credit_accounts,
       ROUND(SUM(a.outstanding_balance), 2) AS total_outstanding,
       ROUND(100 * SUM(a.outstanding_balance) / SUM(a.credit_limit), 2) AS weighted_utilization_pct
FROM accounts a
JOIN customers c ON c.customer_id = a.customer_id
WHERE a.account_type = 'CREDIT'
GROUP BY c.income_band
ORDER BY total_outstanding DESC;

-- ============================================================================
-- Q12: On-time repayment rate by month   [Intermediate]  concepts: CASE, GROUP BY
-- BUSINESS QUESTION: Is repayment behaviour improving or deteriorating?
-- LOGIC: For every due month, count statements and the share paid ON_TIME.
-- ============================================================================
SELECT DATE_FORMAT(due_date, '%Y-%m') AS due_month,
       COUNT(*) AS statements,
       ROUND(100 * SUM(CASE WHEN status = 'ON_TIME' THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct,
       ROUND(100 * SUM(CASE WHEN status = 'LATE' THEN 1 ELSE 0 END) / COUNT(*), 2) AS late_pct,
       ROUND(100 * SUM(CASE WHEN status = 'PARTIAL' THEN 1 ELSE 0 END) / COUNT(*), 2) AS partial_pct,
       ROUND(100 * SUM(CASE WHEN status = 'MISSED' THEN 1 ELSE 0 END) / COUNT(*), 2) AS missed_pct
FROM repayments
GROUP BY DATE_FORMAT(due_date, '%Y-%m')
ORDER BY due_month;

-- ============================================================================
-- Q13: Delinquency by income band and employment   [Intermediate]  concepts: JOIN x3, CASE
-- BUSINESS QUESTION: Which customer groups miss or underpay most often?
-- LOGIC: Join repayments to accounts and customers, define 'delinquent' as MISSED or PARTIAL, compute the rate per group.
-- ============================================================================
SELECT c.income_band, c.employment_type,
       COUNT(*) AS statements,
       ROUND(100 * SUM(CASE WHEN r.status IN ('MISSED','PARTIAL') THEN 1 ELSE 0 END) / COUNT(*), 2) AS delinquency_rate_pct
FROM repayments r
JOIN accounts a  ON a.account_id = r.account_id
JOIN customers c ON c.customer_id = a.customer_id
GROUP BY c.income_band, c.employment_type
HAVING COUNT(*) >= 500
ORDER BY delinquency_rate_pct DESC
LIMIT 10;

-- ============================================================================
-- Q14: Customers with repeated missed payments   [Intermediate]  concepts: HAVING, subquery
-- BUSINESS QUESTION: Which customers have missed 2 or more payments in the year?
-- LOGIC: Count MISSED statements per account, keep those with 2+, then show customer details and balance.
-- ============================================================================
SELECT c.customer_id, c.full_name, a.outstanding_balance,
       m.missed_count
FROM (SELECT account_id, COUNT(*) AS missed_count
      FROM repayments
      WHERE status = 'MISSED'
      GROUP BY account_id
      HAVING COUNT(*) >= 2) m
JOIN accounts a  ON a.account_id = m.account_id
JOIN customers c ON c.customer_id = a.customer_id
ORDER BY m.missed_count DESC, a.outstanding_balance DESC
LIMIT 20;

-- ============================================================================
-- Q15: Accounts currently overdue (December statement)   [Intermediate]  concepts: JOIN, WHERE on dates
-- BUSINESS QUESTION: Which accounts have an unresolved problem with their latest (Dec 2025) statement, and how much is unpaid?
-- LOGIC: Take the December statements that were MISSED or PARTIAL, compute due minus paid as the shortfall.
-- ============================================================================
SELECT r.account_id, c.full_name, r.status,
       r.due_amount, r.paid_amount,
       ROUND(r.due_amount - r.paid_amount, 2) AS shortfall
FROM repayments r
JOIN accounts a  ON a.account_id = r.account_id
JOIN customers c ON c.customer_id = a.customer_id
WHERE r.due_date = '2025-12-15'
  AND r.status IN ('MISSED', 'PARTIAL')
ORDER BY shortfall DESC
LIMIT 20;

-- ============================================================================
-- Q16: Repeat customer analysis   [Intermediate]  concepts: CTE, COUNT DISTINCT
-- BUSINESS QUESTION: How many customers use us regularly versus occasionally?
-- LOGIC: Count the distinct active months per customer, then bucket and count customers.
-- ============================================================================
WITH active_months AS (
    SELECT customer_id,
           COUNT(DISTINCT DATE_FORMAT(transaction_ts, '%Y-%m')) AS months_active
    FROM v_transactions_clean
    WHERE status = 'SUCCESS'
    GROUP BY customer_id
)
SELECT CASE WHEN months_active >= 10 THEN 'Loyal (10-12 months)'
            WHEN months_active >= 6  THEN 'Regular (6-9 months)'
            WHEN months_active >= 2  THEN 'Occasional (2-5 months)'
            ELSE 'One-off (1 month)' END AS customer_type,
       COUNT(*) AS customers
FROM active_months
GROUP BY 1
ORDER BY MIN(months_active) DESC;

-- ============================================================================
-- Q17: Top 3 customers per city (RANK vs DENSE_RANK)   [Advanced]  concepts: CTE, RANK, DENSE_RANK, PARTITION BY
-- BUSINESS QUESTION: Who are the top spenders in each city, for regional campaigns?
-- LOGIC: Compute spend per customer, then rank within each city. PARTITION BY restarts the ranking for each city.
-- ============================================================================
WITH spend AS (
    SELECT UPPER(TRIM(c.city)) AS city, c.customer_id, c.full_name, SUM(t.amount) AS total_spend
    FROM v_transactions_clean t
    JOIN customers c ON c.customer_id = t.customer_id
    WHERE t.status = 'SUCCESS' AND c.city IS NOT NULL
    GROUP BY UPPER(TRIM(c.city)), c.customer_id, c.full_name
), ranked AS (
    SELECT *,
           RANK()       OVER (PARTITION BY city ORDER BY total_spend DESC) AS rnk,
           DENSE_RANK() OVER (PARTITION BY city ORDER BY total_spend DESC) AS dense_rnk
    FROM spend
)
SELECT city, rnk, dense_rnk, customer_id, full_name, ROUND(total_spend, 2) AS total_spend
FROM ranked
WHERE rnk <= 3
ORDER BY city, rnk;

-- ============================================================================
-- Q18: Latest transaction per customer   [Advanced]  concepts: ROW_NUMBER
-- BUSINESS QUESTION: What was each customer's most recent successful transaction (for re-engagement)?
-- LOGIC: Number each customer's transactions newest first with ROW_NUMBER, keep number 1.
-- ============================================================================
WITH numbered AS (
    SELECT customer_id, transaction_id, transaction_ts, amount,
           ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY transaction_ts DESC) AS rn
    FROM v_transactions_clean
    WHERE status = 'SUCCESS'
)
SELECT customer_id, transaction_id, transaction_ts, amount
FROM numbered
WHERE rn = 1
ORDER BY transaction_ts ASC
LIMIT 20;

-- ============================================================================
-- Q19: Cumulative monthly spend (running total)   [Advanced]  concepts: SUM OVER, CTE
-- BUSINESS QUESTION: How fast are we accumulating payment volume through the year?
-- LOGIC: Get monthly totals in a CTE, then SUM() OVER (ORDER BY month) adds them up row by row.
-- ============================================================================
WITH monthly AS (
    SELECT DATE_FORMAT(transaction_ts, '%Y-%m') AS month, SUM(amount) AS value
    FROM v_transactions_clean
    WHERE status = 'SUCCESS'
    GROUP BY DATE_FORMAT(transaction_ts, '%Y-%m')
)
SELECT month,
       ROUND(value, 2) AS monthly_value,
       ROUND(SUM(value) OVER (ORDER BY month), 2) AS cumulative_value
FROM monthly
ORDER BY month;

-- ============================================================================
-- Q20: 7-day moving average of daily spend   [Advanced]  concepts: Moving average, ROWS BETWEEN
-- BUSINESS QUESTION: What is the underlying daily trend once day-to-day noise is smoothed out?
-- LOGIC: Compute daily totals, then average the current day and the 6 before it using a window frame.
-- ============================================================================
WITH daily AS (
    SELECT DATE(transaction_ts) AS day, SUM(amount) AS daily_value
    FROM v_transactions_clean
    WHERE status = 'SUCCESS'
    GROUP BY DATE(transaction_ts)
)
SELECT day,
       ROUND(daily_value, 2) AS daily_value,
       ROUND(AVG(daily_value) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS moving_avg_7d
FROM daily
ORDER BY day;

-- ============================================================================
-- Q21: Month-over-month growth (LAG)   [Advanced]  concepts: LAG
-- BUSINESS QUESTION: By what percentage does monthly volume grow or fall versus the previous month?
-- LOGIC: LAG(value) fetches the previous row's value; growth = (this - previous) / previous.
-- ============================================================================
WITH monthly AS (
    SELECT DATE_FORMAT(transaction_ts, '%Y-%m') AS month, SUM(amount) AS value
    FROM v_transactions_clean
    WHERE status = 'SUCCESS'
    GROUP BY DATE_FORMAT(transaction_ts, '%Y-%m')
)
SELECT month,
       ROUND(value, 2) AS value,
       ROUND(LAG(value) OVER (ORDER BY month), 2) AS prev_month_value,
       ROUND(100 * (value - LAG(value) OVER (ORDER BY month)) / LAG(value) OVER (ORDER BY month), 2) AS mom_growth_pct
FROM monthly
ORDER BY month;

-- ============================================================================
-- Q22: Gap between a customer's consecutive transactions (LEAD)   [Advanced]  concepts: LEAD, DATEDIFF
-- BUSINESS QUESTION: How many days pass between purchases for a typical customer? (Churn early-warning)
-- LOGIC: LEAD gives the next transaction time per customer; the difference in days is the gap. Average the gaps per customer.
-- ============================================================================
WITH gaps AS (
    SELECT customer_id,
           DATEDIFF(LEAD(transaction_ts) OVER (PARTITION BY customer_id ORDER BY transaction_ts), transaction_ts) AS days_to_next
    FROM v_transactions_clean
    WHERE status = 'SUCCESS'
)
SELECT COUNT(DISTINCT customer_id) AS customers_with_gaps,
       ROUND(AVG(days_to_next), 2) AS avg_gap_days,
       MAX(days_to_next) AS longest_gap_days
FROM gaps
WHERE days_to_next IS NOT NULL;

-- ============================================================================
-- Q23: High-risk watchlist (multi-condition CTE)   [Advanced]  concepts: Multiple CTEs, JOIN
-- BUSINESS QUESTION: Which credit customers are both highly utilised AND showing repayment trouble?
-- LOGIC: CTE 1: utilization per account. CTE 2: count of late/partial/missed statements. Join them and keep accounts above 80% utilization with 4+ problem statements.
-- ============================================================================
WITH util AS (
    SELECT account_id, customer_id, outstanding_balance / credit_limit AS utilization
    FROM accounts
    WHERE account_type = 'CREDIT' AND credit_limit > 0
), problems AS (
    SELECT account_id, COUNT(*) AS problem_statements
    FROM repayments
    WHERE status <> 'ON_TIME'
    GROUP BY account_id
)
SELECT u.customer_id, ROUND(u.utilization, 3) AS utilization, p.problem_statements
FROM util u
JOIN problems p ON p.account_id = u.account_id
WHERE u.utilization >= 0.80 AND p.problem_statements >= 4
ORDER BY p.problem_statements DESC, u.utilization DESC
LIMIT 20;

-- ============================================================================
-- Q24: Customers spending above average (subquery)   [Intermediate]  concepts: Scalar subquery
-- BUSINESS QUESTION: How many customers spend more than the average customer?
-- LOGIC: A subquery computes the average of per-customer spend; the outer query keeps customers above it.
-- ============================================================================
SELECT COUNT(*) AS customers_above_avg
FROM (SELECT customer_id, SUM(amount) AS total_spend
      FROM v_transactions_clean
      WHERE status = 'SUCCESS'
      GROUP BY customer_id) s
WHERE s.total_spend > (SELECT AVG(total_spend)
                       FROM (SELECT SUM(amount) AS total_spend
                             FROM v_transactions_clean
                             WHERE status = 'SUCCESS'
                             GROUP BY customer_id) x);

-- ============================================================================
-- Q25: Data quality: duplicate transactions   [Intermediate]  concepts: GROUP BY ... HAVING, data quality
-- BUSINESS QUESTION: Does our raw transactions table contain duplicates that inflate revenue?
-- LOGIC: Two rows with the same customer, merchant, timestamp and amount are almost certainly the same payment loaded twice. Group by those fields and look for count > 1.
-- ============================================================================
SELECT COUNT(*) AS duplicate_groups,
       SUM(cnt - 1) AS extra_rows
FROM (SELECT customer_id, merchant_id, transaction_ts, amount, COUNT(*) AS cnt
      FROM transactions
      GROUP BY customer_id, merchant_id, transaction_ts, amount
      HAVING COUNT(*) > 1) d;

-- ============================================================================
-- Q26: Unusual transactions (rule-based flags)   [Advanced]  concepts: CTE, AVG per customer, CASE flags
-- BUSINESS QUESTION: Which successful payments look unusual: far above the customer's norm, at night, or international?
-- LOGIC: Compute each customer's average amount, join back, and flag payments over 8x the norm, made 1-4am, and international. Keep rows that trip at least two flags.
-- ============================================================================
WITH cust_avg AS (
    SELECT customer_id, AVG(amount) AS avg_amount
    FROM v_transactions_clean
    WHERE status = 'SUCCESS'
    GROUP BY customer_id
)
SELECT t.transaction_id, t.customer_id, t.transaction_ts, t.amount,
       ROUND(t.amount / ca.avg_amount, 1) AS times_customer_avg,
       d.is_international,
       (CASE WHEN t.amount > 8 * ca.avg_amount THEN 1 ELSE 0 END
        + CASE WHEN HOUR(t.transaction_ts) BETWEEN 1 AND 4 THEN 1 ELSE 0 END
        + d.is_international) AS flags
FROM v_transactions_clean t
JOIN cust_avg ca ON ca.customer_id = t.customer_id
JOIN transaction_details d ON d.transaction_id = t.transaction_id
WHERE t.status = 'SUCCESS'
  AND (CASE WHEN t.amount > 8 * ca.avg_amount THEN 1 ELSE 0 END
       + CASE WHEN HOUR(t.transaction_ts) BETWEEN 1 AND 4 THEN 1 ELSE 0 END
       + d.is_international) >= 2
ORDER BY times_customer_avg DESC
LIMIT 20;

-- ============================================================================
-- Q27: Spend vs income: who spends beyond their means?   [Advanced]  concepts: JOIN, ratio, RANK
-- BUSINESS QUESTION: Which customers spend a very high share of their annual income through us?
-- LOGIC: Divide yearly spend by annual income, rank by that ratio and show the top.
-- ============================================================================
WITH spend AS (
    SELECT customer_id, SUM(amount) AS total_spend
    FROM v_transactions_clean
    WHERE status = 'SUCCESS'
    GROUP BY customer_id
)
SELECT c.customer_id, c.income_band, c.annual_income,
       ROUND(s.total_spend, 2) AS total_spend,
       ROUND(100 * s.total_spend / c.annual_income, 2) AS spend_pct_of_income,
       RANK() OVER (ORDER BY s.total_spend / c.annual_income DESC) AS spend_ratio_rank
FROM spend s
JOIN customers c ON c.customer_id = s.customer_id
ORDER BY spend_ratio_rank
LIMIT 15;

