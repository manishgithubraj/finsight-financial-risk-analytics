# FinSight data model

All data is **synthetic**. Currency: INR. Period: 1 Jan to 31 Dec 2025. As-of date for balances: 31 Dec 2025.

```mermaid
erDiagram
    customers ||--|| accounts : "has"
    customers ||--o{ transactions : "makes"
    accounts ||--o{ transactions : "funds"
    merchants ||--o{ transactions : "receives"
    payment_methods ||--o{ transactions : "used in"
    transactions ||--|| transaction_details : "described by"
    accounts ||--o{ repayments : "billed by"
```

## Tables

| Table | Business purpose | Grain (one row =) | PK | Foreign keys |
|---|---|---|---|---|
| customers | Who our customers are: demographics, income | one customer | customer_id | none |
| accounts | The credit/wallet product each customer holds: limit and balance | one account (1 per customer) | account_id | customer_id -> customers |
| payment_methods | Lookup of how people pay | one method | payment_method_id | none |
| merchants | Where money is spent, with category | one merchant | merchant_id | none |
| transactions | The core fact: every payment attempt | one payment attempt | transaction_id | customer_id, account_id, merchant_id, payment_method_id |
| transaction_details | Channel/device/international flag/failure reason | one transaction (1:1) | transaction_id | transaction_id -> transactions |
| repayments | Monthly credit statements and how they were settled | one credit account per monthly due date | repayment_id | account_id -> accounts |

## Columns

**customers**: customer_id INT, full_name VARCHAR, email VARCHAR (nullable), age TINYINT, city, state, employment_type, annual_income INT, income_band, signup_date DATE.

**accounts**: account_id INT, customer_id INT, account_type (CREDIT/WALLET), credit_limit DECIMAL(12,2) (null for wallet), outstanding_balance DECIMAL(12,2) (null for wallet; **snapshot** at 31 Dec 2025), open_date, status.

**transactions**: transaction_id INT, customer_id, account_id, merchant_id, payment_method_id, transaction_ts DATETIME, amount DECIMAL(12,2), status (SUCCESS/FAILED/PENDING).

**transaction_details**: transaction_id, channel (APP/WEB/POS/QR), device_type, is_international (0/1), failure_reason (only when FAILED).

**repayments**: repayment_id, account_id, due_date, due_amount, paid_amount, paid_date (null when MISSED), status (ON_TIME/LATE/PARTIAL/MISSED).

## Problems found in the originally proposed model, and decisions made

1. **transaction_details as a 1:1 table is debatable.** It could simply be columns on transactions. I kept it separate to hold wide, rarely-queried attributes (channel, device, failure reason) and to demonstrate a 1:1 join. Say this honestly in interviews: both designs are valid; the split keeps the hot table narrow.
2. **No place for a repayment schedule.** Repayments need a table keyed on account + due date, so the grain is "one statement per month per credit account". That is what `repayments` is.
3. **Customer vs account.** In reality one customer can hold several accounts. Here it is 1:1 for simplicity, but the schema (customer_id FK on accounts) already allows 1:many.
4. **Balance is a snapshot, not a ledger.** `outstanding_balance` is a point-in-time value and does not reconcile with transaction history. A real lender would derive balance from a ledger. This is a documented limitation.
5. **Derived values are not stored.** Utilization, on-time rate, risk score are calculated in queries so they never go stale.
6. **Intentional data-quality defects** (for the cleaning step): 150 duplicate transactions, inconsistent city spelling (`BENGALURU`, ` Mumbai `), 50 missing emails.
