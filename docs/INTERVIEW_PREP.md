# FinSight interview preparation

## 1. The 2-minute pitch (learn the structure, then say it in your own words)
"FinSight is an end-to-end analytics project for a fictional fintech that offers digital payments and credit. Because real financial data is confidential, I generated a realistic synthetic dataset: 10,000 customers, about 120,000 transactions, and 96,000 monthly repayment records, with deliberately messy data to practise cleaning.

I designed a relational schema in MySQL, wrote 27 business queries including window functions, did EDA and built an explainable rule-based risk score in Python, tried Isolation Forest for unusual transactions, rebuilt the cleaning and aggregation as a Bronze-Silver-Gold pipeline in PySpark on Databricks, and delivered a three-page Power BI dashboard.

One thing I'm careful about: the data is synthetic, so I treat findings as demonstrating method, not real insight, and I don't claim the risk score predicts defaults."

## 2. The 5-minute walkthrough order
Business problem > data model (why each table, grain) > data quality issues found > 3 favourite queries > risk score rules > anomaly detection and its limits > dashboard pages > limitations and next steps.

## 3. Practice questions (answer out loud, then check the notes)

### Business and data
1. **Why synthetic data? How do you stop it misleading people?** Confidential in real life. State it everywhere; frame findings as method demos; keep ground-truth files separate.
2. **What business problem does this solve?** Understand usage, spot repayment trouble early, prioritise collections/risk review, find suspicious payments.
3. **What's the grain of transactions? of repayments?** One payment attempt; one credit account per monthly due date.

### Modelling
4. **Why is transaction_details separate?** 1:1 split to keep the main fact table narrow. Admit it is a judgement call.
5. **Why does accounts have a nullable credit_limit?** Wallet accounts have no credit.
6. **Why isn't utilization a column?** Derived values go stale; compute on demand.
7. **What are the limitations of storing outstanding_balance?** Snapshot; doesn't reconcile with transactions; a real lender uses a ledger.
8. **Primary vs foreign key; what stops orphan rows?** FK constraints; I verified referential integrity.

### SQL
9. **RANK vs DENSE_RANK vs ROW_NUMBER?** Ties: RANK skips numbers, DENSE_RANK doesn't, ROW_NUMBER never ties. Use Q17/Q18.
10. **When do you use a CTE vs a subquery?** CTE for readability and reuse; subquery for a one-off value.
11. **WHERE vs HAVING?** Before vs after grouping (Q14).
12. **Explain the 7-day moving average.** Frame `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` (Q20).
13. **How would you find duplicates?** Group on business keys, HAVING COUNT(*) > 1 (Q25).
14. **Why did the city ranking return 104 rows instead of ~36 at first?** Dirty text variants. Fixed with UPPER(TRIM()). A real bug I hit; good story.
15. **Why exclude pending from success rate?** Outcome unknown; including it would understate success.

### Cleaning and ETL
16. **What data-quality problems did you find and how did you fix them?** 150 duplicates, city casing/spaces, 50 missing emails; ROW_NUMBER de-dup, trim/initcap, flag missing.
17. **Explain Bronze/Silver/Gold.** Raw as-is; cleaned and typed; business aggregates. Reconcile counts between layers (120,150 -> 120,000).
18. **Why read everything as strings in Bronze?** Preserve source exactly; typing is a Silver decision.
19. **Why PySpark when 120k rows fits in pandas?** Honest answer: it doesn't need Spark at this size; I used it to learn the pattern that scales. Say that.

### Risk and ML
20. **How does your risk score work?** Five rule groups worth up to 90 points: utilization, missed payments, late/partial, recent problems, failed-payment rate. Tiers Low <25, Medium 25-44, High >=45.
21. **Why those thresholds?** Business judgement for illustration; I'd calibrate against real loss data.
22. **Rule-based vs anomaly detection vs supervised model?** Rules: humans define signs. Anomaly: unsupervised "unusual". Supervised: learns from labelled outcomes; I don't have those, so I don't build one.
23. **Can your model predict default?** No. No real default labels. My AUC of 0.988 against the generator's hidden profile is circular.
24. **How does Isolation Forest work?** Randomly splits features; unusual points get isolated in fewer splits, so higher anomaly score.
25. **How did you evaluate it?** Against injected anomalies: 505 of 600 found. Caveat: injected ones are extreme; real fraud is subtler.
26. **What would you do with false positives?** Treat flags as a review queue, tune contamination to reviewer capacity.

### Power BI
27. **Why a star schema?** Simple filter flow, fast DAX.
28. **CALCULATE and filter context?** CALCULATE changes the filter context in which a measure is evaluated (Success Rate measure).
29. **Measure vs calculated column?** Measures compute at query time and respond to filters; columns are stored per row.

### Closing
30. **What are the limitations?** Synthetic data; snapshot balances; rule thresholds arbitrary; no real default labels; single year; no ledger.
31. **What would you do next?** Real labelled outcomes and a validated supervised model, cohort/vintage analysis, ledger-based balances, scheduled pipeline.

## 4. Mock interviewer follow-ups (ask yourself)
- "Your on-time rate is 78%. Is that good?" (Compared to what? benchmark, trend, segment.)
- "Which finding would you act on first?" (High utilization plus repeated misses: the watchlist, Q23.)
- "What could make this analysis wrong?" (Generator assumptions, duplicates, definition of delinquency.)

Send me your answers to any of these and I'll act as the interviewer and critique them.
