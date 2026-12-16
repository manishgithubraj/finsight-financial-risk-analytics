# Databricks notebook source
# MAGIC %md
# MAGIC # FinSight - Medallion Architecture (Bronze -> Silver -> Gold) with PySpark
# MAGIC **All data is synthetic.**
# MAGIC
# MAGIC **What is Databricks?** A cloud platform that runs Apache Spark - an engine that processes data in parallel across many machines.
# MAGIC **What is PySpark?** The Python API for Spark. A *DataFrame* looks like a pandas table, but operations are **lazy**: Spark builds a plan and only runs it when you ask for a result (`show()`, `count()`, `write`).
# MAGIC
# MAGIC **What is the Medallion architecture?** Three layers of progressively cleaner data:
# MAGIC | Layer | Contents | Rule |
# MAGIC |---|---|---|
# MAGIC | Bronze | Raw data exactly as received + load metadata | Never fix anything here |
# MAGIC | Silver | Cleaned, de-duplicated, typed, validated | One trusted version of each entity |
# MAGIC | Gold | Aggregated, business-ready tables | What Power BI reads |
# MAGIC
# MAGIC **Setup (Databricks Free Edition):** 1) Catalog > your catalog (usually `workspace`) > `default` > Create > Volume named `finsight_raw`.
# MAGIC 2) Upload the 7 CSVs from `data/raw/` (customers, accounts, transactions, transaction_details, merchants, payment_methods, repayments) into that Volume.
# MAGIC 3) Import this file as a notebook and run cell by cell.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 0. Configuration

# COMMAND ----------

import os
from pyspark.sql import SparkSession, functions as F, Window
from pyspark.sql.types import *

try:
    spark                                    # exists automatically on Databricks
    ON_DATABRICKS = "DATABRICKS_RUNTIME_VERSION" in os.environ
except NameError:                            # running locally for testing
    spark = SparkSession.builder.master("local[2]").appName("finsight").config("spark.sql.shuffle.partitions", "4").getOrCreate()
    ON_DATABRICKS = False

if ON_DATABRICKS:
    RAW_PATH = "/Volumes/workspace/default/finsight_raw"      # change if your catalog/volume differ
    SCHEMA = "workspace.finsight"
    FMT = "delta"
else:
    RAW_PATH = os.environ.get("FINSIGHT_RAW", "data/raw")
    SCHEMA = "finsight"
    FMT = "parquet"
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
print("raw:", RAW_PATH, "| schema:", SCHEMA, "| format:", FMT)

def save(df, name):
    df.write.format(FMT).mode("overwrite").saveAsTable(f"{SCHEMA}.{name}")
    print(f"saved {SCHEMA}.{name}: {spark.table(f'{SCHEMA}.{name}').count():,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. BRONZE - ingest raw data as-is
# MAGIC We read every column as **string** (`inferSchema=False`) so nothing is silently changed, then add audit columns:
# MAGIC `_ingested_at` (when) and `_source_file` (from where). Basic checks: row counts and empty-file detection.

# COMMAND ----------

TABLES = ["customers", "accounts", "payment_methods", "merchants", "transactions", "transaction_details", "repayments"]
bronze_counts = {}
for t in TABLES:
    df = (spark.read.option("header", True).option("inferSchema", False).csv(f"{RAW_PATH}/{t}.csv")
          .withColumn("_ingested_at", F.current_timestamp())
          .withColumn("_source_file", F.lit(f"{t}.csv")))
    n = df.count()
    assert n > 0, f"{t} is empty!"
    bronze_counts[t] = n
    save(df, f"bronze_{t}")
print(bronze_counts)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. SILVER - clean, type, de-duplicate, validate
# MAGIC Steps per table: **cast types** (strings -> proper types), **standardise** text, **handle missing**, **remove duplicates**, **validate** (drop rows that break business rules, but *count* them so nothing disappears silently).

# COMMAND ----------

b = lambda name: spark.table(f"{SCHEMA}.bronze_{name}")

# ---- customers: cast types, trim/standardise city, fill missing email with a marker
cust = (b("customers")
        .select(F.col("customer_id").cast("int"), "full_name",
                F.col("email"),
                F.col("age").cast("int"),
                F.initcap(F.trim(F.col("city"))).alias("city"),      # ' BENGALURU ' -> 'Bengaluru'
                "state", "employment_type",
                F.col("annual_income").cast("int"), "income_band",
                F.to_date("signup_date").alias("signup_date"))
        .withColumn("email_missing", F.col("email").isNull())
        .dropDuplicates(["customer_id"]))
cust = cust.filter((F.col("age").between(18, 100)) & (F.col("annual_income") > 0))
save(cust, "silver_customers")

# ---- accounts
acct = (b("accounts")
        .select(F.col("account_id").cast("int"), F.col("customer_id").cast("int"), "account_type",
                F.col("credit_limit").cast("decimal(12,2)"), F.col("outstanding_balance").cast("decimal(12,2)"),
                F.to_date("open_date").alias("open_date"), "status")
        .dropDuplicates(["account_id"])
        .filter(F.col("account_type").isin("CREDIT", "WALLET")))
save(acct, "silver_accounts")

# ---- merchants / payment methods
save(b("merchants").select(F.col("merchant_id").cast("int"), "merchant_name", F.initcap(F.trim("category")).alias("category"), F.initcap(F.trim("city")).alias("city")).dropDuplicates(["merchant_id"]), "silver_merchants")
save(b("payment_methods").select(F.col("payment_method_id").cast("int"), "method_name", F.col("is_credit_based").cast("int").alias("is_credit_based")), "silver_payment_methods")

# ---- transactions: cast, then remove business duplicates (same customer+merchant+timestamp+amount)
tx = (b("transactions")
      .select(F.col("transaction_id").cast("int"), F.col("customer_id").cast("int"), F.col("account_id").cast("int"),
              F.col("merchant_id").cast("int"), F.col("payment_method_id").cast("int"),
              F.to_timestamp("transaction_ts").alias("transaction_ts"),
              F.col("amount").cast("decimal(12,2)"), F.upper(F.trim("status")).alias("status")))
rows_before = tx.count()
w = Window.partitionBy("customer_id", "merchant_id", "transaction_ts", "amount").orderBy("transaction_id")
tx = tx.withColumn("rn", F.row_number().over(w)).filter("rn = 1").drop("rn")
print(f"duplicate transactions removed: {rows_before - tx.count()}")

# validation: amount must be > 0, status must be known, foreign keys must exist
valid_cust = cust.select("customer_id"); valid_merch = spark.table(f"{SCHEMA}.silver_merchants").select("merchant_id")
tx_valid = (tx.filter((F.col("amount") > 0) & F.col("status").isin("SUCCESS", "FAILED", "PENDING"))
              .join(valid_cust, "customer_id", "left_semi").join(valid_merch, "merchant_id", "left_semi"))
print(f"rows rejected by validation: {tx.count() - tx_valid.count()}")
save(tx_valid, "silver_transactions")

det = (b("transaction_details")
       .select(F.col("transaction_id").cast("int"), "channel", "device_type",
               F.col("is_international").cast("int").alias("is_international"), "failure_reason")
       .dropDuplicates(["transaction_id"])
       .join(tx_valid.select("transaction_id"), "transaction_id", "left_semi"))
save(det, "silver_transaction_details")

rep = (b("repayments")
       .select(F.col("repayment_id").cast("int"), F.col("account_id").cast("int"),
               F.to_date("due_date").alias("due_date"),
               F.col("due_amount").cast("decimal(12,2)"), F.col("paid_amount").cast("decimal(12,2)"),
               F.to_date("paid_date").alias("paid_date"), F.upper("status").alias("status"))
       .dropDuplicates(["repayment_id"])
       .filter(F.col("status").isin("ON_TIME", "LATE", "PARTIAL", "MISSED")))
save(rep, "silver_repayments")

# COMMAND ----------

# MAGIC %md
# MAGIC ### Silver data-quality report
# MAGIC Compare Bronze vs Silver row counts. Every difference must be explained (here: 150 duplicate transactions).

# COMMAND ----------

for t, s in [("customers", "customers"), ("accounts", "accounts"), ("transactions", "transactions"), ("repayments", "repayments")]:
    nb, ns = spark.table(f"{SCHEMA}.bronze_{t}").count(), spark.table(f"{SCHEMA}.silver_{s}").count()
    print(f"{t:14s} bronze={nb:>8,} silver={ns:>8,} removed={nb - ns}")
print("distinct cities in silver:", spark.table(f"{SCHEMA}.silver_customers").select("city").distinct().count())

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. GOLD - business-ready tables for Power BI
# MAGIC Aggregations (`groupBy().agg()`), joins, and KPIs.

# COMMAND ----------

s = lambda name: spark.table(f"{SCHEMA}.silver_{name}")
txn, mer, accts, repay, custs = s("transactions"), s("merchants"), s("accounts"), s("repayments"), s("customers")

# ---- gold_monthly_kpis: platform-level KPIs per month
monthly = (txn.withColumn("month", F.date_format("transaction_ts", "yyyy-MM"))
           .groupBy("month").agg(
               F.count("*").alias("total_txns"),
               F.sum(F.when(F.col("status") == "SUCCESS", 1).otherwise(0)).alias("successful_txns"),
               F.sum(F.when(F.col("status") == "FAILED", 1).otherwise(0)).alias("failed_txns"),
               F.round(F.sum(F.when(F.col("status") == "SUCCESS", F.col("amount")).otherwise(0)), 2).alias("successful_value"),
               F.countDistinct(F.when(F.col("status") == "SUCCESS", F.col("customer_id"))).alias("active_customers"))
           .withColumn("success_rate_pct", F.round(100 * F.col("successful_txns") / (F.col("successful_txns") + F.col("failed_txns")), 2))
           .orderBy("month"))
save(monthly, "gold_monthly_kpis")

# ---- gold_category_performance
cat = (txn.filter("status = 'SUCCESS'").join(mer, "merchant_id")
       .groupBy("category").agg(F.count("*").alias("txns"), F.round(F.sum("amount"), 2).alias("total_value"),
                                F.round(F.avg("amount"), 2).alias("avg_ticket")))
save(cat, "gold_category_performance")

# ---- gold_repayment_monthly
rm = (repay.withColumn("due_month", F.date_format("due_date", "yyyy-MM")).groupBy("due_month").agg(
        F.count("*").alias("statements"),
        *[F.round(100 * F.avg(F.when(F.col("status") == st, 1).otherwise(0)), 2).alias(f"{st.lower()}_pct")
          for st in ["ON_TIME", "LATE", "PARTIAL", "MISSED"]]).orderBy("due_month"))
save(rm, "gold_repayment_monthly")

# ---- gold_customer_metrics: one row per customer (spend + credit + repayment)
spend = (txn.filter("status = 'SUCCESS'").groupBy("customer_id")
         .agg(F.round(F.sum("amount"), 2).alias("total_spend"), F.count("*").alias("txn_count"),
              F.countDistinct(F.date_format("transaction_ts", "yyyy-MM")).alias("active_months")))
fails = (txn.filter("status IN ('SUCCESS','FAILED')").groupBy("customer_id")
         .agg(F.round(F.avg(F.when(F.col("status") == "FAILED", 1).otherwise(0)), 4).alias("failed_rate")))
rp = (repay.groupBy("account_id").agg(
        F.sum(F.when(F.col("status") == "ON_TIME", 1).otherwise(0)).alias("on_time"),
        F.sum(F.when(F.col("status") == "LATE", 1).otherwise(0)).alias("late"),
        F.sum(F.when(F.col("status") == "PARTIAL", 1).otherwise(0)).alias("partial"),
        F.sum(F.when(F.col("status") == "MISSED", 1).otherwise(0)).alias("missed"),
        F.count("*").alias("statements")))
gold_cust = (custs.select("customer_id", "city", "income_band", "employment_type", "annual_income")
             .join(accts.select(F.col("account_id"), "customer_id", "account_type", "credit_limit", "outstanding_balance"), "customer_id", "left")
             .join(spend, "customer_id", "left").join(fails, "customer_id", "left").join(rp, "account_id", "left")
             .withColumn("utilization", F.round(F.col("outstanding_balance") / F.col("credit_limit"), 4))
             .withColumn("on_time_rate", F.round(F.col("on_time") / F.col("statements"), 4))
             .fillna({"total_spend": 0, "txn_count": 0}))
# explainable risk score - same rules as the Python notebook
u, ms = F.col("utilization"), F.col("missed")
lp, rec = F.col("late") + F.col("partial"), F.col("failed_rate")
gold_cust = gold_cust.withColumn("risk_score_partial",
    F.when(u >= .90, 25).when(u >= .75, 18).when(u >= .50, 8).otherwise(0)
    + F.when(ms >= 3, 25).when(ms == 2, 18).when(ms == 1, 8).otherwise(0)
    + F.when(lp >= 4, 15).when(lp >= 2, 8).when(lp == 1, 3).otherwise(0)
    + F.when(rec >= .08, 10).when(rec >= .05, 5).otherwise(0))
save(gold_cust, "gold_customer_metrics")

# COMMAND ----------

# MAGIC %md
# MAGIC Note: `risk_score_partial` omits the "recent 3 months" rule used in the Python notebook, so the two scores differ slightly. In an interview, say this openly - it shows you understand the difference and don't over-claim.
# MAGIC
# MAGIC ## 4. Check the Gold output

# COMMAND ----------

spark.table(f"{SCHEMA}.gold_monthly_kpis").show(12, truncate=False)
spark.table(f"{SCHEMA}.gold_category_performance").orderBy(F.desc("total_value")).show(truncate=False)
spark.table(f"{SCHEMA}.gold_repayment_monthly").show(12, truncate=False)
spark.table(f"{SCHEMA}.gold_customer_metrics").orderBy(F.desc("risk_score_partial")).show(10, truncate=False)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Export Gold for Power BI
# MAGIC Free Edition: open each Gold table in **Catalog Explorer** and download a CSV sample, or use `display(df)` then the download icon. (Power BI Desktop cannot connect directly to Free Edition, so CSV export is the simple route.)
