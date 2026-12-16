-- Run once after loading data. Removes the duplicate transaction rows found in raw data.
USE finsight;

CREATE OR REPLACE VIEW v_transactions_clean AS
SELECT transaction_id, customer_id, account_id, merchant_id, payment_method_id, transaction_ts, amount, status
FROM (
    SELECT t.*,
           ROW_NUMBER() OVER (PARTITION BY customer_id, merchant_id, transaction_ts, amount
                              ORDER BY transaction_id) AS rn
    FROM transactions t
) x
WHERE rn = 1;

-- check: raw vs clean row counts
SELECT (SELECT COUNT(*) FROM transactions) AS raw_rows,
       (SELECT COUNT(*) FROM v_transactions_clean) AS clean_rows;
