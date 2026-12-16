# %% [markdown]
# # FinSight - Python EDA, Risk Score and Anomaly Detection
# **All data is synthetic.** Run from the project root, or open `03_eda_risk_anomaly.ipynb` in VS Code / Jupyter.
#
# Sections: 1 Load & inspect - 2 Clean - 3 EDA - 4 Repayment behaviour - 5 Customer table -
# 6 Rule-based risk score - 7 Isolation Forest - 8 Export Power BI tables

# %%
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score

ROOT = Path.cwd()
if not (ROOT / "data").exists():          # when run from notebooks/ folder
    ROOT = ROOT.parent
RAW, OUT, DOCS = ROOT / "data/raw", ROOT / "data/processed", ROOT / "docs"
PBI = OUT / "powerbi"; PBI.mkdir(parents=True, exist_ok=True); DOCS.mkdir(exist_ok=True)
AS_OF = pd.Timestamp("2025-12-31")
sns.set_theme(style="whitegrid")
pd.set_option("display.width", 160); pd.set_option("display.max_columns", 30)

# %% [markdown]
# ## 1. Load and inspect
# First step of any analysis: know what you have - sizes, types, missing values.

# %%
cust = pd.read_csv(RAW / "customers.csv", parse_dates=["signup_date"])
acct = pd.read_csv(RAW / "accounts.csv", parse_dates=["open_date"])
txn = pd.read_csv(RAW / "transactions.csv", parse_dates=["transaction_ts"])
det = pd.read_csv(RAW / "transaction_details.csv")
mer = pd.read_csv(RAW / "merchants.csv")
pm = pd.read_csv(RAW / "payment_methods.csv")
rep = pd.read_csv(RAW / "repayments.csv", parse_dates=["due_date", "paid_date"])

for name, df in [("customers", cust), ("accounts", acct), ("transactions", txn), ("repayments", rep)]:
    print(f"{name}: {df.shape}")
print("\nMissing values (only columns that have any):")
for name, df in [("customers", cust), ("accounts", acct), ("transactions", txn), ("repayments", rep)]:
    m = df.isna().sum(); m = m[m > 0]
    if len(m): print(f"  {name}: {m.to_dict()}")
print("\nNote: accounts.credit_limit/outstanding_balance are missing for WALLET accounts (by design, not an error);")
print("repayments.paid_date is missing for MISSED statements (by design).")

# %% [markdown]
# ## 2. Clean
# - Remove duplicate transactions (same customer, merchant, timestamp, amount, loaded twice)
# - Standardise city text (case and stray spaces)

# %%
n0 = len(txn)
dupe_mask = txn.duplicated(subset=["customer_id", "merchant_id", "transaction_ts", "amount"], keep="first")
txn_clean = txn[~dupe_mask].copy()
print(f"duplicate rows removed: {dupe_mask.sum()}  ({n0:,} -> {len(txn_clean):,})")
det_clean = det[det["transaction_id"].isin(txn_clean["transaction_id"])]

print("distinct city values before:", cust["city"].nunique())
cust["city"] = cust["city"].str.strip().str.title()
print("distinct city values after :", cust["city"].nunique())

# %% [markdown]
# ## 3. Exploratory analysis of transactions

# %%
t = (txn_clean.merge(mer[["merchant_id", "category"]], on="merchant_id")
              .merge(pm, on="payment_method_id").merge(det_clean, on="transaction_id"))
t["month"] = t["transaction_ts"].dt.to_period("M").astype(str)
t["hour"] = t["transaction_ts"].dt.hour
ok = t[t["status"] == "SUCCESS"]

print("Status mix (%):\n", (t["status"].value_counts(normalize=True) * 100).round(2).to_string())
print("\nAmount summary (successful):\n", ok["amount"].describe().round(2).to_string())
print("\nValue by category:\n", ok.groupby("category")["amount"].agg(["count", "sum", "mean"]).round(0).sort_values("sum", ascending=False).to_string())

# %%
fig, ax = plt.subplots(1, 3, figsize=(17, 4.2))
m = ok.groupby("month")["amount"].sum() / 1e6
ax[0].bar(m.index.str[5:], m.values, color="#2a6f97"); ax[0].set_title("Monthly successful value (INR million)"); ax[0].set_xlabel("month")
ok.groupby("hour")["amount"].count().plot(kind="bar", ax=ax[1], color="#61a5c2"); ax[1].set_title("Transactions by hour of day")
sns.histplot(np.log10(ok["amount"]), bins=60, ax=ax[2], color="#468faf"); ax[2].set_title("Amount distribution (log10 INR)")
plt.tight_layout(); plt.savefig(DOCS / "eda_overview.png", dpi=130); plt.close()

# Outlier analysis: IQR rule per category (heavy right tail is normal for spend data)
def iqr_outliers(s):
    q1, q3 = s.quantile([.25, .75]); return (s > q3 + 1.5 * (q3 - q1)).mean()
print("\nShare of 'IQR outliers' per category (right tail):")
print((ok.groupby("category")["amount"].apply(iqr_outliers) * 100).round(2).to_string())
print("\nTakeaway: spend is right-skewed, so many IQR outliers are ordinary big purchases. "
      "That is why we use customer-relative signals (section 7) instead of one global cut-off.")

# %% [markdown]
# ## 4. Repayment behaviour (per credit account)

# %%
rep["problem"] = rep["status"].ne("ON_TIME")
last3 = rep[rep["due_date"] >= "2025-10-01"]
r = rep.groupby("account_id").agg(
    statements=("status", "size"),
    on_time=("status", lambda s: (s == "ON_TIME").sum()),
    late=("status", lambda s: (s == "LATE").sum()),
    partial=("status", lambda s: (s == "PARTIAL").sum()),
    missed=("status", lambda s: (s == "MISSED").sum()),
)
r["on_time_rate"] = r["on_time"] / r["statements"]
l3 = last3.groupby("account_id").agg(recent_missed=("status", lambda s: (s == "MISSED").sum()),
                                      recent_problem=("problem", "sum"))
r = r.join(l3, how="left").fillna({"recent_missed": 0, "recent_problem": 0})
print("Overall statement mix (%):\n", (rep["status"].value_counts(normalize=True) * 100).round(2).to_string())
print("\nAccounts by number of missed payments:\n", r["missed"].value_counts().sort_index().to_string())

# %% [markdown]
# ## 5. One row per customer (analytical base table)

# %%
spend = ok.groupby("customer_id").agg(total_spend=("amount", "sum"), txn_count=("amount", "size"),
                                      avg_ticket=("amount", "mean"), active_months=("month", "nunique"))
fail = t[t["status"].isin(["SUCCESS", "FAILED"])].groupby("customer_id")["status"].apply(lambda s: (s == "FAILED").mean()).rename("failed_rate")
cb = (cust.merge(acct.drop(columns=["customer_id"]).rename(columns={"account_id": "account_id"}), left_on="customer_id", right_on="account_id", how="left")
          .merge(spend, on="customer_id", how="left").merge(fail, on="customer_id", how="left")
          .merge(r, on="account_id", how="left"))
cb["utilization"] = cb["outstanding_balance"] / cb["credit_limit"]
cb[["total_spend", "txn_count"]] = cb[["total_spend", "txn_count"]].fillna(0)
cb["spend_tier"] = pd.qcut(cb["total_spend"].rank(method="first"), 4, labels=["Bronze", "Silver", "Gold", "Platinum"]).astype(str)
cb["is_credit"] = cb["account_type"].eq("CREDIT")
print(cb.groupby("income_band")[["total_spend", "utilization", "on_time_rate", "failed_rate"]].mean().round(3).to_string())

# %% [markdown]
# ## 6. Rule-based risk score (explainable)
# **What it is:** points added for clearly defined warning signs. Every point can be traced to a rule - ideal for
# explaining to a risk committee or an interviewer.
#
# | Rule | Points |
# |---|---|
# | Utilization >= 90% / >= 75% / >= 50% | 25 / 18 / 8 |
# | Missed payments in year: >=3 / 2 / 1 | 25 / 18 / 8 |
# | Late + partial payments: >=4 / 2-3 / 1 | 15 / 8 / 3 |
# | Problem statement in last 3 months: any MISSED / any other | 15 / 7 |
# | Failed-payment rate >= 8% / >= 5% | 10 / 5 |
#
# Maximum 90. Tiers: **Low < 25, Medium 25-44, High >= 45** (thresholds are a business choice - tune them).
# Wallet-only customers have no credit exposure, so they are not scored (tier = "No Credit").

# %%
c = cb[cb["is_credit"]].copy()
u = c["utilization"]
c["pts_util"] = np.select([u >= .90, u >= .75, u >= .50], [25, 18, 8], 0)
c["pts_missed"] = np.select([c["missed"] >= 3, c["missed"] == 2, c["missed"] == 1], [25, 18, 8], 0)
lp = c["late"] + c["partial"]
c["pts_latepartial"] = np.select([lp >= 4, lp >= 2, lp == 1], [15, 8, 3], 0)
c["pts_recent"] = np.select([c["recent_missed"] > 0, c["recent_problem"] > 0], [15, 7], 0)
fr = c["failed_rate"].fillna(0)
c["pts_failrate"] = np.select([fr >= .08, fr >= .05], [10, 5], 0)
pts = ["pts_util", "pts_missed", "pts_latepartial", "pts_recent", "pts_failrate"]
c["risk_score"] = c[pts].sum(axis=1)
c["risk_tier"] = pd.cut(c["risk_score"], [-1, 24, 44, 1000], labels=["Low", "Medium", "High"]).astype(str)

print("Risk tier distribution (credit customers):\n", c["risk_tier"].value_counts().reindex(["Low", "Medium", "High"]).to_string())
print("\nAverage points per rule (which rule drives the score):\n", c[pts].mean().round(2).to_string())

# sanity check against the hidden generator profile (synthetic-only; a real company would NOT have this)
truth = pd.read_csv(RAW / "_ground_truth_risk_profile.csv")
c = c.merge(truth, on="customer_id")
print("\nMean score by hidden profile (sanity check):\n", c.groupby("hidden_risk_profile")["risk_score"].mean().round(1).to_string())
auc = roc_auc_score((c["hidden_risk_profile"] == "high").astype(int), c["risk_score"])
print(f"AUC of score vs hidden 'high' profile: {auc:.3f}")
print("CAUTION: the profile *generated* the behaviour the score reads, so this check is circular. "
      "It shows the rules respond to risky behaviour. It is NOT evidence of predicting real defaults.")

fig, ax = plt.subplots(1, 2, figsize=(12, 4))
sns.histplot(c["risk_score"], bins=30, ax=ax[0], color="#c1666b"); ax[0].set_title("Risk score distribution")
c["risk_tier"].value_counts().reindex(["Low", "Medium", "High"]).plot(kind="bar", ax=ax[1], color=["#6a994e", "#f2a541", "#bc4749"]); ax[1].set_title("Customers by risk tier")
plt.tight_layout(); plt.savefig(DOCS / "risk_score.png", dpi=130); plt.close()

# %% [markdown]
# ## 7. Anomaly detection with Isolation Forest
# **Idea:** build features that describe "how unusual is this payment *for this customer*", then let Isolation Forest
# isolate the points that are easiest to separate from the crowd. It is **unsupervised** - it needs no labels.
#
# Because we injected anomalies ourselves, we can *check* how well it finds them. Real data would not have such labels.

# %%
f = t.copy()
f["cust_avg"] = f.groupby("customer_id")["amount"].transform("mean")
f["cat_median"] = f.groupby("category")["amount"].transform("median")
f["amount_log"] = np.log1p(f["amount"])
f["ratio_cust"] = f["amount"] / f["cust_avg"]
f["ratio_cat"] = f["amount"] / f["cat_median"]
f["night"] = f["hour"].between(1, 4).astype(int)
feats = ["amount_log", "ratio_cust", "ratio_cat", "hour", "is_international", "night"]
iso = IsolationForest(n_estimators=200, contamination=0.005, random_state=42, n_jobs=-1)
iso.fit(f[feats])
f["anomaly_score"] = -iso.score_samples(f[feats])          # higher = more unusual
f["is_flagged"] = (iso.predict(f[feats]) == -1).astype(int)
print("flagged:", int(f["is_flagged"].sum()), "of", len(f))

gt = pd.read_csv(RAW / "_ground_truth_anomalies.csv")
f = f.merge(gt, on="transaction_id", how="left")
tp = int(((f["is_flagged"] == 1) & (f["is_injected_anomaly"] == 1)).sum())
inj = int(f["is_injected_anomaly"].sum())
print(f"injected anomalies present: {inj} | flagged correctly: {tp} | precision {tp / f['is_flagged'].sum():.2%} | recall {tp / inj:.2%}")
print("CAUTION: our injected anomalies are deliberately extreme (8-20x amount, 1-4am). Real fraud is subtler, so "
      "real-world precision/recall would be lower. Flags are leads for human review, not verdicts.")

fig, ax = plt.subplots(figsize=(8, 5))
s = f.sample(20000, random_state=1)
ax.scatter(s["hour"], np.log10(s["amount"]), s=3, c="#9aa5b1", label="normal sample")
fl = f[f["is_flagged"] == 1]
ax.scatter(fl["hour"], np.log10(fl["amount"]), s=8, c="#bc4749", label="flagged")
ax.set_xlabel("hour of day"); ax.set_ylabel("log10(amount)"); ax.legend(); ax.set_title("Isolation Forest flags")
plt.tight_layout(); plt.savefig(DOCS / "anomalies.png", dpi=130); plt.close()

# %% [markdown]
# ### Three kinds of "risk model" - do not confuse them
# | | Rule-based score | Anomaly detection | Supervised credit-risk model |
# |---|---|---|---|
# | Learns from | Nothing; humans write rules | Unlabelled data patterns | Historical **labelled** outcomes (e.g. defaulted yes/no) |
# | Answers | "Does this match our warning signs?" | "Is this unusual?" | "How likely is default?" |
# | Explainable | Fully | Partly | Depends on model |
# | In this project | Yes (section 6) | Yes (section 7) | **No** - we have no real default labels, so we do not claim default prediction |

# %% [markdown]
# ## 8. Export Power BI tables (star-schema style)

# %%
dim_cust = cb[["customer_id", "full_name", "age", "city", "state", "employment_type", "annual_income", "income_band", "signup_date", "spend_tier", "account_type"]]
dim_cust.to_csv(PBI / "dim_customer.csv", index=False)
mer.to_csv(PBI / "dim_merchant.csv", index=False)
pm.to_csv(PBI / "dim_payment_method.csv", index=False)
dates = pd.DataFrame({"date": pd.date_range("2025-01-01", "2025-12-31")})
dates["year"], dates["month_num"] = dates["date"].dt.year, dates["date"].dt.month
dates["month_name"] = dates["date"].dt.strftime("%b"); dates["year_month"] = dates["date"].dt.strftime("%Y-%m")
dates["weekday"] = dates["date"].dt.day_name(); dates.to_csv(PBI / "dim_date.csv", index=False)

fact_txn = f[["transaction_id", "customer_id", "merchant_id", "payment_method_id", "transaction_ts", "amount", "status",
              "channel", "is_international", "failure_reason", "anomaly_score", "is_flagged"]].copy()
fact_txn["date"] = fact_txn["transaction_ts"].dt.normalize()
fact_txn.to_csv(PBI / "fact_transactions.csv", index=False)

fact_rep = rep.merge(acct[["account_id", "customer_id"]], on="account_id")
fact_rep["shortfall"] = (fact_rep["due_amount"] - fact_rep["paid_amount"]).round(2)
fact_rep.drop(columns=["problem"]).to_csv(PBI / "fact_repayments.csv", index=False)

risk_out = c[["customer_id", "account_id", "credit_limit", "outstanding_balance", "utilization", "missed", "late", "partial",
              "on_time_rate", "failed_rate", "risk_score", "risk_tier"] + pts].copy()
risk_out.to_csv(PBI / "customer_risk.csv", index=False)
cb[["customer_id", "total_spend", "txn_count", "avg_ticket", "active_months", "spend_tier"]].to_csv(PBI / "customer_metrics.csv", index=False)
print("written to", PBI)
print({p.name: len(pd.read_csv(p)) for p in sorted(PBI.glob("*.csv"))})
