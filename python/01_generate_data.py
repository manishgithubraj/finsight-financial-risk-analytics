"""
FinSight - Synthetic data generator.
ALL DATA IS SYNTHETIC. No real customer exists in these files.

Run from the project root:   python python/01_generate_data.py
Output: CSV files in data/raw/
"""
import numpy as np
import pandas as pd
from pathlib import Path

SEED = 42
rng = np.random.default_rng(SEED)

N_CUSTOMERS = 10_000
N_TXN = 120_000
N_MERCHANTS = 300
N_ANOMALIES = 600            # injected unusual transactions (kept in a separate ground-truth file)
N_DUPLICATES = 150           # deliberately duplicated transaction rows (to be removed in Silver layer)
START, END = pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31 23:59:59")
AS_OF = pd.Timestamp("2025-12-31")

OUT = Path(__file__).resolve().parents[1] / "data" / "raw"
OUT.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- customers
cities = {
    "Bengaluru": "Karnataka", "Mumbai": "Maharashtra", "Delhi": "Delhi", "Hyderabad": "Telangana",
    "Chennai": "Tamil Nadu", "Pune": "Maharashtra", "Kolkata": "West Bengal", "Ahmedabad": "Gujarat",
    "Jaipur": "Rajasthan", "Lucknow": "Uttar Pradesh", "Kochi": "Kerala", "Indore": "Madhya Pradesh",
}
city_names = list(cities)
city_p = np.array([14, 14, 13, 10, 9, 9, 7, 6, 5, 4, 5, 4], dtype=float); city_p /= city_p.sum()

first = ["Aarav","Vivaan","Aditya","Arjun","Rohan","Karan","Rahul","Amit","Sanjay","Vikram","Ananya","Diya","Isha","Kavya",
         "Meera","Neha","Priya","Riya","Sneha","Pooja","Suresh","Ramesh","Deepak","Manoj","Lakshmi","Sunita","Anjali","Nikhil"]
last = ["Sharma","Verma","Iyer","Reddy","Nair","Patel","Singh","Gupta","Das","Mehta","Kulkarni","Joshi","Rao","Khan","Bose","Menon"]

cust_id = np.arange(1, N_CUSTOMERS + 1)
age = np.clip(rng.normal(36, 10, N_CUSTOMERS), 21, 68).astype(int)
emp = rng.choice(["Salaried", "Self-Employed", "Business Owner", "Student", "Retired"], N_CUSTOMERS,
                 p=[0.60, 0.20, 0.10, 0.05, 0.05])
income = np.exp(rng.normal(13.35, 0.62, N_CUSTOMERS))
income = np.where(emp == "Student", income * 0.35, income)
income = np.clip(np.round(income, -3), 120_000, 6_000_000)
income_band = pd.cut(income, [0, 400_000, 800_000, 1_500_000, np.inf],
                     labels=["Low", "Lower-Middle", "Upper-Middle", "High"]).astype(str)

# hidden risk profile: drives repayment, utilisation and failure behaviour. NOT written to customers.csv
p_high = np.where(income < 400_000, 0.16, np.where(income < 800_000, 0.10, 0.05))
u = rng.random(N_CUSTOMERS)
risk_profile = np.where(u < p_high, "high", np.where(u < p_high + 0.25, "medium", "low"))

signup = pd.Timestamp("2022-01-01") + pd.to_timedelta(rng.integers(0, 1065, N_CUSTOMERS), unit="D")  # up to 2024-11-30
city = rng.choice(city_names, N_CUSTOMERS, p=city_p)
customers = pd.DataFrame({
    "customer_id": cust_id,
    "full_name": [f"{rng.choice(first)} {rng.choice(last)}" for _ in range(N_CUSTOMERS)],
    "email": [f"user{i}@example-finsight.test" for i in cust_id],
    "age": age,
    "city": city,
    "state": [cities[c] for c in city],
    "employment_type": emp,
    "annual_income": income.astype(int),
    "income_band": income_band,
    "signup_date": signup.date,
})
# --- deliberate data-quality problems (cleaned later in Silver layer) ---
idx = rng.choice(N_CUSTOMERS, 200, replace=False)
customers.loc[idx[:100], "city"] = customers.loc[idx[:100], "city"].str.upper()           # BENGALURU vs Bengaluru
customers.loc[idx[100:150], "city"] = " " + customers.loc[idx[100:150], "city"] + " "     # stray whitespace
customers.loc[idx[150:], "email"] = None                                                  # missing emails

# ---------------------------------------------------------------- accounts
is_credit = rng.random(N_CUSTOMERS) < 0.80
limit = np.clip(np.round(income * rng.uniform(0.20, 0.50, N_CUSTOMERS), -3), 20_000, 1_500_000)
util_alpha = {"low": (2, 8), "medium": (4, 5), "high": (7, 2.2)}
util = np.array([rng.beta(*util_alpha[r]) for r in risk_profile])
balance = np.where(is_credit, np.round(limit * util, 2), np.nan)
accounts = pd.DataFrame({
    "account_id": cust_id,
    "customer_id": cust_id,
    "account_type": np.where(is_credit, "CREDIT", "WALLET"),
    "credit_limit": np.where(is_credit, limit, np.nan),
    "outstanding_balance": balance,
    "open_date": (signup + pd.to_timedelta(rng.integers(0, 30, N_CUSTOMERS), unit="D")).date,
    "status": rng.choice(["ACTIVE", "SUSPENDED", "CLOSED"], N_CUSTOMERS, p=[0.95, 0.03, 0.02]),
})

# ---------------------------------------------------------------- payment methods
payment_methods = pd.DataFrame({
    "payment_method_id": [1, 2, 3, 4, 5],
    "method_name": ["UPI", "Credit Card", "Debit Card", "Net Banking", "Wallet"],
    "is_credit_based": [0, 1, 0, 0, 0],
})

# ---------------------------------------------------------------- merchants
cat_params = {   # category: (median amount INR, sigma, share of merchants)
    "Groceries": (900, 0.7, 0.14), "Food Delivery": (450, 0.55, 0.12), "Fuel": (1800, 0.5, 0.08),
    "Travel": (6500, 0.9, 0.10), "Shopping": (2200, 0.9, 0.16), "Entertainment": (600, 0.7, 0.08),
    "Utilities": (1700, 0.6, 0.09), "Healthcare": (1500, 0.9, 0.07), "Education": (7000, 0.8, 0.05),
    "Electronics": (12000, 0.9, 0.11),
}
cats = list(cat_params)
cat_p = np.array([cat_params[c][2] for c in cats]); cat_p /= cat_p.sum()
m_cat = rng.choice(cats, N_MERCHANTS, p=cat_p)
m_city = rng.choice(city_names, N_MERCHANTS, p=city_p)
merchants = pd.DataFrame({
    "merchant_id": np.arange(1, N_MERCHANTS + 1),
    "merchant_name": [f"{c.split()[0]} Hub {i:03d}" for i, c in enumerate(m_cat, 1)],
    "category": m_cat,
    "city": m_city,
})
m_pop = rng.pareto(1.6, N_MERCHANTS) + 1          # a few merchants are very popular
m_pop /= m_pop.sum()

# ---------------------------------------------------------------- transactions
# customer activity: richer + random heavy users transact more
w = np.exp(rng.normal(0, 0.8, N_CUSTOMERS)) * (income / income.mean()) ** 0.4
w /= w.sum()
t_cust = rng.choice(cust_id, N_TXN, p=w)

month_w = np.array([0.075, 0.07, 0.075, 0.078, 0.08, 0.078, 0.08, 0.082, 0.085, 0.095, 0.10, 0.102]); month_w /= month_w.sum()
t_month = rng.choice(np.arange(1, 13), N_TXN, p=month_w)
days_in = pd.Series(pd.to_datetime([f"2025-{m:02d}-01" for m in range(1, 13)])).dt.days_in_month.values
t_day = (rng.random(N_TXN) * days_in[t_month - 1]).astype(int) + 1
hour_w = np.array([1,0.5,0.3,0.3,0.5,1,2,4,6,7,7,8,9,8,7,7,8,9,10,10,9,6,4,2], dtype=float); hour_w /= hour_w.sum()
t_hour = rng.choice(24, N_TXN, p=hour_w)
t_ts = (pd.to_datetime({"year": 2025, "month": t_month, "day": t_day})
        + pd.to_timedelta(t_hour, unit="h") + pd.to_timedelta(rng.integers(0, 3600, N_TXN), unit="s"))

t_merch = rng.choice(merchants["merchant_id"].values, N_TXN, p=m_pop)
t_cat = merchants.set_index("merchant_id").loc[t_merch, "category"].values
med = np.array([cat_params[c][0] for c in t_cat]); sig = np.array([cat_params[c][1] for c in t_cat])
amount = np.round(med * np.exp(rng.normal(0, 1, N_TXN) * sig) * (income[t_cust - 1] / 700_000) ** 0.25, 2)
amount = np.clip(amount, 10, None)

acct_is_credit = is_credit[t_cust - 1]
pm_p_credit = [0.40, 0.25, 0.15, 0.10, 0.10]
pm_p_wallet = [0.50, 0.00, 0.28, 0.12, 0.10]
t_pm = np.where(
    acct_is_credit,
    rng.choice([1, 2, 3, 4, 5], N_TXN, p=pm_p_credit),
    rng.choice([1, 2, 3, 4, 5], N_TXN, p=pm_p_wallet),
)

prof = risk_profile[t_cust - 1]
fail_p = np.where(prof == "high", 0.09, np.where(prof == "medium", 0.055, 0.035))
r = rng.random(N_TXN)
status = np.where(r < fail_p, "FAILED", "SUCCESS")
recent = t_ts >= pd.Timestamp("2025-12-27")
pend = recent & (rng.random(N_TXN) < 0.5) & (status == "SUCCESS")
status = np.where(pend, "PENDING", status)

channel = rng.choice(["APP", "WEB", "POS", "QR"], N_TXN, p=[0.45, 0.2, 0.2, 0.15])
device = np.where(channel == "POS", "POS Terminal",
          np.where(channel == "WEB", "Web Browser", rng.choice(["Android", "iOS"], N_TXN, p=[0.72, 0.28])))
is_intl = (rng.random(N_TXN) < 0.012).astype(int)
fail_reason = np.where(status == "FAILED",
                       rng.choice(["Insufficient funds", "Bank decline", "Network error", "Incorrect PIN", "Suspected fraud"],
                                  N_TXN, p=[0.35, 0.25, 0.2, 0.15, 0.05]), None)

txn = pd.DataFrame({
    "customer_id": t_cust, "account_id": t_cust, "merchant_id": t_merch, "payment_method_id": t_pm,
    "transaction_ts": t_ts, "amount": amount, "status": status,
    "channel": channel, "device_type": device, "is_international": is_intl, "failure_reason": fail_reason,
})
txn["is_injected_anomaly"] = 0

# --- inject unusual transactions (very large amounts, 1-4am, often international) ---
a_idx = rng.choice(N_TXN, N_ANOMALIES, replace=False)
txn.loc[a_idx, "amount"] = np.round(txn.loc[a_idx, "amount"] * rng.uniform(8, 20, N_ANOMALIES), 2)
new_ts = (txn.loc[a_idx, "transaction_ts"].dt.normalize()
          + pd.to_timedelta(rng.integers(1, 5, N_ANOMALIES), unit="h") + pd.to_timedelta(rng.integers(0, 3600, N_ANOMALIES), unit="s"))
txn.loc[a_idx, "transaction_ts"] = new_ts
txn.loc[a_idx, "is_international"] = (rng.random(N_ANOMALIES) < 0.6).astype(int)
txn.loc[a_idx, "is_injected_anomaly"] = 1

txn = txn.sort_values("transaction_ts").reset_index(drop=True)
txn.insert(0, "transaction_id", np.arange(1, len(txn) + 1))

# --- duplicate rows (new transaction_id, everything else identical) ---
dup = txn.sample(N_DUPLICATES, random_state=SEED).copy()
dup["transaction_id"] = np.arange(len(txn) + 1, len(txn) + 1 + N_DUPLICATES)
txn = pd.concat([txn, dup], ignore_index=True)

transactions = txn[["transaction_id", "customer_id", "account_id", "merchant_id", "payment_method_id",
                    "transaction_ts", "amount", "status"]]
transaction_details = txn[["transaction_id", "channel", "device_type", "is_international", "failure_reason"]]
ground_truth = txn[["transaction_id", "is_injected_anomaly"]]

# ---------------------------------------------------------------- repayments (monthly statements, credit accounts only)
cred = accounts[accounts["account_type"] == "CREDIT"].copy()
cred["profile"] = risk_profile[cred["customer_id"].values - 1]
status_p = {"low": [0.90, 0.07, 0.025, 0.005], "medium": [0.65, 0.20, 0.10, 0.05], "high": [0.35, 0.25, 0.20, 0.20]}
labels = np.array(["ON_TIME", "LATE", "PARTIAL", "MISSED"])
rows = []
for m in range(1, 13):
    due_date = pd.Timestamp(2025, m, 15)
    for prof_name in ["low", "medium", "high"]:
        sub = cred[cred["profile"] == prof_name]
        n = len(sub)
        st = rng.choice(labels, n, p=status_p[prof_name])
        mon_util = np.clip(sub["outstanding_balance"].values / sub["credit_limit"].values * rng.uniform(0.7, 1.2, n), 0.02, 1)
        due_amt = np.maximum(500, np.round(sub["credit_limit"].values * mon_util * 0.35, 2))
        paid = np.where(st == "MISSED", 0.0,
               np.where(st == "PARTIAL", np.round(due_amt * rng.uniform(0.2, 0.8, n), 2), due_amt))
        late_days = rng.integers(1, 17, n)
        late_days = np.minimum(late_days, max(1, (AS_OF - due_date).days)) if m == 12 else late_days
        offset = np.where(st == "LATE", late_days,
                 np.where(st == "PARTIAL", rng.integers(-3, 6, n),
                 np.where(st == "ON_TIME", rng.integers(-6, 1, n), 0)))
        paid_date = pd.Series(due_date + pd.to_timedelta(offset, unit="D"))
        paid_date[st == "MISSED"] = pd.NaT
        rows.append(pd.DataFrame({"account_id": sub["account_id"].values, "due_date": due_date.date(),
                                  "due_amount": due_amt, "paid_amount": paid,
                                  "paid_date": paid_date.dt.date.values, "status": st}))
repayments = pd.concat(rows, ignore_index=True).sort_values(["due_date", "account_id"]).reset_index(drop=True)
repayments.insert(0, "repayment_id", np.arange(1, len(repayments) + 1))

# hidden risk profile kept only for evaluating the risk score later (a real company would not have this)
risk_truth = pd.DataFrame({"customer_id": cust_id, "hidden_risk_profile": risk_profile})

# ---------------------------------------------------------------- write
customers.to_csv(OUT / "customers.csv", index=False)
accounts.to_csv(OUT / "accounts.csv", index=False)
payment_methods.to_csv(OUT / "payment_methods.csv", index=False)
merchants.to_csv(OUT / "merchants.csv", index=False)
transactions.to_csv(OUT / "transactions.csv", index=False)
transaction_details.to_csv(OUT / "transaction_details.csv", index=False)
repayments.to_csv(OUT / "repayments.csv", index=False)
ground_truth.to_csv(OUT / "_ground_truth_anomalies.csv", index=False)
risk_truth.to_csv(OUT / "_ground_truth_risk_profile.csv", index=False)

for name, df in [("customers", customers), ("accounts", accounts), ("payment_methods", payment_methods),
                 ("merchants", merchants), ("transactions", transactions),
                 ("transaction_details", transaction_details), ("repayments", repayments)]:
    print(f"{name:22s} {len(df):>8,} rows")
print("\nstatus mix:\n", transactions["status"].value_counts(normalize=True).round(4).to_string())
print("\nrepayment mix:\n", repayments["status"].value_counts(normalize=True).round(4).to_string())
print("\nData written to", OUT)
