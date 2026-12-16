# Power BI dashboard guide

> I could not run Power BI from my side, so the steps and DAX below are **written but not tested in Power BI Desktop**.
> After each measure, compare the number to the "expected value" column. If it differs, send me a screenshot.

## 1. Load the data
Power BI Desktop > **Get data > Text/CSV** and load all 8 files from `data/processed/powerbi/`:
`fact_transactions, fact_repayments, dim_customer, dim_merchant, dim_payment_method, dim_date, customer_risk, customer_metrics`.
Click **Transform Data** and check types: `fact_transactions[transaction_ts]` = Date/Time, `[date]` and `dim_date[date]` = Date, `fact_repayments[due_date]` = Date,
amounts = Fixed decimal / Decimal, all `*_id` = Whole number. Then **Close & Apply**.
Right-click `dim_date` > **Mark as date table** > column `date`.

## 2. Data model (Model view): star schema
Create these relationships (many-to-one, single direction, from the "many" side to the "one" side):

| From (many) | To (one) |
|---|---|
| fact_transactions[customer_id] | dim_customer[customer_id] |
| fact_transactions[merchant_id] | dim_merchant[merchant_id] |
| fact_transactions[payment_method_id] | dim_payment_method[payment_method_id] |
| fact_transactions[date] | dim_date[date] |
| fact_repayments[customer_id] | dim_customer[customer_id] |
| fact_repayments[due_date] | dim_date[date] |
| customer_risk[customer_id] | dim_customer[customer_id] (one-to-one is fine) |
| customer_metrics[customer_id] | dim_customer[customer_id] (one-to-one is fine) |

Why a star schema: filters flow from small descriptive tables (dimensions) to big event tables (facts), which keeps DAX simple and fast.

## 3. DAX measures
Create a table called `_Measures` (Home > Enter data, empty) and add these as measures.

```DAX
Total Value = CALCULATE(SUM(fact_transactions[amount]), fact_transactions[status] = "SUCCESS")

Transaction Volume = CALCULATE(COUNTROWS(fact_transactions), fact_transactions[status] = "SUCCESS")

Active Customers = CALCULATE(DISTINCTCOUNT(fact_transactions[customer_id]), fact_transactions[status] = "SUCCESS")

Success Rate =
DIVIDE(
    CALCULATE(COUNTROWS(fact_transactions), fact_transactions[status] = "SUCCESS"),
    CALCULATE(COUNTROWS(fact_transactions), fact_transactions[status] IN {"SUCCESS", "FAILED"})
)

Avg Ticket = DIVIDE([Total Value], [Transaction Volume])

Avg Spend per Customer = DIVIDE([Total Value], [Active Customers])

Value Prev Month = CALCULATE([Total Value], DATEADD(dim_date[date], -1, MONTH))

MoM Growth % = DIVIDE([Total Value] - [Value Prev Month], [Value Prev Month])

Outstanding Balance = SUM(customer_risk[outstanding_balance])

Credit Utilization % = DIVIDE(SUM(customer_risk[outstanding_balance]), SUM(customer_risk[credit_limit]))

On-Time Rate = DIVIDE(CALCULATE(COUNTROWS(fact_repayments), fact_repayments[status] = "ON_TIME"), COUNTROWS(fact_repayments))

Delinquency Rate = DIVIDE(CALCULATE(COUNTROWS(fact_repayments), fact_repayments[status] IN {"MISSED", "PARTIAL"}), COUNTROWS(fact_repayments))

High-Risk Customers = CALCULATE(COUNTROWS(customer_risk), customer_risk[risk_tier] = "High")

Avg Risk Score = AVERAGE(customer_risk[risk_score])

Flagged Transactions = SUM(fact_transactions[is_flagged])

Delinquent Accounts (Dec) =
CALCULATE(
    DISTINCTCOUNT(fact_repayments[account_id]),
    fact_repayments[due_date] = DATE(2025, 12, 15),
    fact_repayments[status] IN {"MISSED", "PARTIAL"}
)
```

### Expected values (no filters applied), from my run of the data
| Measure | Expected |
|---|---|
| Transaction Volume | 113,774 |
| Total Value | 468,341,083.09 |
| Avg Ticket | 4,116.42 |
| Success Rate | 95.54% |
| Active Customers | 9,763 |
| On-Time Rate | 78.46% |
| Credit Utilization % | 30.39% |
| Outstanding Balance | 645,064,181.94 |
| High-Risk Customers | 880 |
| Flagged Transactions | 600 |
| Delinquent Accounts (Dec) | 733 |

Note: `Success Rate` here uses decided transactions only (pending excluded), the same definition as SQL Q3.

## 4. Pages and visuals

### Page 1 - Executive Overview
- **Cards (5):** Total Value, Transaction Volume, Active Customers, Success Rate, Avg Ticket
- **Line + clustered column:** X = `dim_date[year_month]`, columns = Total Value, line = Transaction Volume
- **Bar chart:** Axis = `dim_merchant[category]`, Values = Total Value (sort descending)
- **Donut:** Legend = `dim_payment_method[method_name]`, Values = Transaction Volume
- **Slicers:** `dim_date[month_name]`, `dim_customer[city]`, `dim_customer[income_band]`

### Page 2 - Customer and Credit Analytics
- **Cards:** Avg Spend per Customer, Outstanding Balance, Credit Utilization %, On-Time Rate
- **Column chart:** Axis = `customer_metrics[spend_tier]`, Values = Active Customers (customer segmentation)
- **Clustered bar:** Axis = `dim_customer[income_band]`, Values = Credit Utilization %
- **100% stacked column:** Axis = `dim_date[year_month]` (from fact_repayments' relationship), Legend = `fact_repayments[status]`, Values = count of repayment_id (repayment behaviour)
- **Line chart:** Axis = `dim_date[year_month]`, Values = Delinquency Rate (delinquency trend)
- **Table:** top 20 customers by `Outstanding Balance`
- **Slicers:** income_band, employment_type

### Page 3 - Risk and Anomaly Analysis
- **Cards:** High-Risk Customers, Avg Risk Score, Flagged Transactions, Delinquent Accounts (Dec)
- **Column chart:** Axis = `customer_risk[risk_tier]`, Values = count of customer_id (risk distribution)
- **Clustered column:** Axis = `dim_customer[income_band]` or `[spend_tier]`, Legend = `risk_tier`, Values = count (risk by segment)
- **Scatter:** X = hour of day (add a column `Hour = HOUR(fact_transactions[transaction_ts])`), Y = `amount`, filtered to `is_flagged = 1`
- **Table:** flagged transactions sorted by `anomaly_score` descending
- **Table:** delinquent accounts (Dec statements, shortfall column from `fact_repayments`)

## 5. Dashboard hygiene (what interviewers notice)
- Put a text box on each page: "Synthetic data. Not real customers."
- Use consistent number formats (K / M, percentages with 1 decimal).
- Every visual should answer one business question; delete decoration.
- Check that a slicer change updates all visuals on a page.
