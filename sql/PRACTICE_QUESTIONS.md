# FinSight SQL practice questions

Attempt each query yourself in MySQL Workbench **before** opening `03_analysis_queries.sql`.
Use the view `v_transactions_clean` instead of `transactions` (see `02_clean_view.sql`).
When you finish, paste your query to Claude for review: what's right, what's wrong, and what the output means for the business.

## Q1. Total transaction value and volume  _(Basic)_
**Business question:** How much money did the platform process in 2025, and how many payments succeeded?

**Concepts:** COUNT, SUM, WHERE

**Hint:** Filter status first. Use the cleaned view v_transactions_clean, not the raw table.

- [ ] Attempted  - [ ] Matches solution

## Q2. Monthly transaction trend  _(Basic)_
**Business question:** Is the business growing month over month?

**Concepts:** GROUP BY, DATE_FORMAT

**Hint:** DATE_FORMAT(transaction_ts, '%Y-%m')

- [ ] Attempted  - [ ] Matches solution

## Q3. Success vs failed rate by month  _(Basic)_
**Business question:** Is our payment success rate stable, or are failures rising?

**Concepts:** CASE inside aggregate

**Hint:** SUM(CASE WHEN status='SUCCESS' THEN 1 ELSE 0 END) / COUNT(...)

- [ ] Attempted  - [ ] Matches solution

## Q4. Why do payments fail?  _(Basic)_
**Business question:** What are the main failure reasons, and which can we fix?

**Concepts:** JOIN, GROUP BY, percentage of total

**Hint:** SUM(COUNT(*)) OVER () gives the overall total next to each group.

- [ ] Attempted  - [ ] Matches solution

## Q5. Top 10 merchants by revenue  _(Basic)_
**Business question:** Which merchants bring the most payment volume?

**Concepts:** JOIN, ORDER BY, LIMIT

**Hint:** Group by merchant_id AND merchant_name.

- [ ] Attempted  - [ ] Matches solution

## Q6. Category performance and share  _(Basic)_
**Business question:** Which spending categories matter most, and how concentrated are we?

**Concepts:** JOIN, window SUM for share

**Hint:** ROUND(100 * SUM(amount) / SUM(SUM(amount)) OVER (), 2)

- [ ] Attempted  - [ ] Matches solution

## Q7. Payment method mix  _(Basic)_
**Business question:** How do customers prefer to pay (UPI, cards, wallet)?

**Concepts:** JOIN, GROUP BY

**Hint:** Join on payment_method_id.

- [ ] Attempted  - [ ] Matches solution

## Q8. Top 10 customers by spend  _(Basic)_
**Business question:** Who are our highest-value customers?

**Concepts:** JOIN, GROUP BY, ORDER BY

**Hint:** Group by customer_id.

- [ ] Attempted  - [ ] Matches solution

## Q9. Customer spend segmentation (quartiles)  _(Intermediate)_
**Business question:** Can we split customers into spend tiers for targeting?

**Concepts:** CTE, NTILE, CASE

**Hint:** NTILE(4) OVER (ORDER BY total_spend DESC)

- [ ] Attempted  - [ ] Matches solution

## Q10. Credit utilization bands  _(Intermediate)_
**Business question:** How much of their limit are credit customers using? Who is stretched?

**Concepts:** CASE, ratio, GROUP BY

**Hint:** Only CREDIT accounts have a limit. Watch for division by zero.

- [ ] Attempted  - [ ] Matches solution

## Q11. Outstanding balance by income band  _(Intermediate)_
**Business question:** Which income groups carry the most debt relative to their limits?

**Concepts:** JOIN, aggregate ratio

**Hint:** Weighted utilization is SUM(balance)/SUM(limit), not the average of ratios.

- [ ] Attempted  - [ ] Matches solution

## Q12. On-time repayment rate by month  _(Intermediate)_
**Business question:** Is repayment behaviour improving or deteriorating?

**Concepts:** CASE, GROUP BY

**Hint:** Group by DATE_FORMAT(due_date, '%Y-%m').

- [ ] Attempted  - [ ] Matches solution

## Q13. Delinquency by income band and employment  _(Intermediate)_
**Business question:** Which customer groups miss or underpay most often?

**Concepts:** JOIN x3, CASE

**Hint:** Delinquency rate = delinquent statements / all statements.

- [ ] Attempted  - [ ] Matches solution

## Q14. Customers with repeated missed payments  _(Intermediate)_
**Business question:** Which customers have missed 2 or more payments in the year?

**Concepts:** HAVING, subquery

**Hint:** Filter groups with HAVING, not WHERE.

- [ ] Attempted  - [ ] Matches solution

## Q15. Accounts currently overdue (December statement)  _(Intermediate)_
**Business question:** Which accounts have an unresolved problem with their latest (Dec 2025) statement, and how much is unpaid?

**Concepts:** JOIN, WHERE on dates

**Hint:** due_amount - paid_amount

- [ ] Attempted  - [ ] Matches solution

## Q16. Repeat customer analysis  _(Intermediate)_
**Business question:** How many customers use us regularly versus occasionally?

**Concepts:** CTE, COUNT DISTINCT

**Hint:** COUNT(DISTINCT DATE_FORMAT(...))

- [ ] Attempted  - [ ] Matches solution

## Q17. Top 3 customers per city (RANK vs DENSE_RANK)  _(Advanced)_
**Business question:** Who are the top spenders in each city, for regional campaigns?

**Concepts:** CTE, RANK, DENSE_RANK, PARTITION BY

**Hint:** RANK() OVER (PARTITION BY city ORDER BY spend DESC). Careful: raw city values are messy (case/spaces) - clean them with UPPER(TRIM(city)) or you get duplicate cities!

- [ ] Attempted  - [ ] Matches solution

## Q18. Latest transaction per customer  _(Advanced)_
**Business question:** What was each customer's most recent successful transaction (for re-engagement)?

**Concepts:** ROW_NUMBER

**Hint:** ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY transaction_ts DESC)

- [ ] Attempted  - [ ] Matches solution

## Q19. Cumulative monthly spend (running total)  _(Advanced)_
**Business question:** How fast are we accumulating payment volume through the year?

**Concepts:** SUM OVER, CTE

**Hint:** SUM(monthly_value) OVER (ORDER BY month)

- [ ] Attempted  - [ ] Matches solution

## Q20. 7-day moving average of daily spend  _(Advanced)_
**Business question:** What is the underlying daily trend once day-to-day noise is smoothed out?

**Concepts:** Moving average, ROWS BETWEEN

**Hint:** AVG(daily) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)

- [ ] Attempted  - [ ] Matches solution

## Q21. Month-over-month growth (LAG)  _(Advanced)_
**Business question:** By what percentage does monthly volume grow or fall versus the previous month?

**Concepts:** LAG

**Hint:** LAG(value, 1) OVER (ORDER BY month)

- [ ] Attempted  - [ ] Matches solution

## Q22. Gap between a customer's consecutive transactions (LEAD)  _(Advanced)_
**Business question:** How many days pass between purchases for a typical customer? (Churn early-warning)

**Concepts:** LEAD, DATEDIFF

**Hint:** LEAD(transaction_ts) OVER (PARTITION BY customer_id ORDER BY transaction_ts)

- [ ] Attempted  - [ ] Matches solution

## Q23. High-risk watchlist (multi-condition CTE)  _(Advanced)_
**Business question:** Which credit customers are both highly utilised AND showing repayment trouble?

**Concepts:** Multiple CTEs, JOIN

**Hint:** Two CTEs joined on account_id.

- [ ] Attempted  - [ ] Matches solution

## Q24. Customers spending above average (subquery)  _(Intermediate)_
**Business question:** How many customers spend more than the average customer?

**Concepts:** Scalar subquery

**Hint:** WHERE total_spend > (SELECT AVG(...) FROM (...) x)

- [ ] Attempted  - [ ] Matches solution

## Q25. Data quality: duplicate transactions  _(Intermediate)_
**Business question:** Does our raw transactions table contain duplicates that inflate revenue?

**Concepts:** GROUP BY ... HAVING, data quality

**Hint:** GROUP BY customer_id, merchant_id, transaction_ts, amount HAVING COUNT(*) > 1

- [ ] Attempted  - [ ] Matches solution

## Q26. Unusual transactions (rule-based flags)  _(Advanced)_
**Business question:** Which successful payments look unusual: far above the customer's norm, at night, or international?

**Concepts:** CTE, AVG per customer, CASE flags

**Hint:** Join transactions to a CTE of per-customer averages.

- [ ] Attempted  - [ ] Matches solution

## Q27. Spend vs income: who spends beyond their means?  _(Advanced)_
**Business question:** Which customers spend a very high share of their annual income through us?

**Concepts:** JOIN, ratio, RANK

**Hint:** total_spend / annual_income

- [ ] Attempted  - [ ] Matches solution

