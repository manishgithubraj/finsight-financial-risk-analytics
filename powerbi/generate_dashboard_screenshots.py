from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "powerbi"
OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

transactions = pd.read_csv(DATA / "fact_transactions.csv", parse_dates=["transaction_ts", "date"])
repayments = pd.read_csv(DATA / "fact_repayments.csv", parse_dates=["due_date"])
customers = pd.read_csv(DATA / "dim_customer.csv")
merchants = pd.read_csv(DATA / "dim_merchant.csv")
payment_methods = pd.read_csv(DATA / "dim_payment_method.csv")
risk = pd.read_csv(DATA / "customer_risk.csv")
metrics = pd.read_csv(DATA / "customer_metrics.csv")
dim_date = pd.read_csv(DATA / "dim_date.csv")

success = transactions[transactions["status"] == "SUCCESS"].copy()
merchant_names = merchants.set_index("merchant_id")
payment_names = payment_methods.set_index("payment_method_id")
customer_names = customers.set_index("customer_id")

NAVY = "#10243E"
BLUE = "#2F75B5"
CYAN = "#45A9C8"
TEAL = "#20A39E"
GREEN = "#4CAF78"
AMBER = "#F2B84B"
RED = "#D96C75"
INK = "#1F2A44"
MUTED = "#6B7280"
GRID = "#E6EAF0"
WHITE = "#FFFFFF"
BG = "#F4F7FB"


def add_header(fig, title, page, subtitle=""):
    fig.patch.set_facecolor(BG)
    fig.text(0.04, 0.965, title, fontsize=20, fontweight="bold", color=NAVY, va="top")
    fig.text(0.04, 0.935, subtitle, fontsize=8.5, color=MUTED, va="top")
    fig.text(0.94, 0.965, f"{page} / 3", fontsize=9, color=MUTED, va="top", ha="right")


def card(ax, label, value, accent=BLUE, note=""):
    ax.set_facecolor(WHITE)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.axvline(0.02, ymax=0.82, lw=5, color=accent)
    ax.text(0.10, 0.70, label.upper(), fontsize=8.5, color=MUTED, weight="bold", va="center")
    ax.text(0.10, 0.38, value, fontsize=17, color=INK, weight="bold", va="center")
    if note:
        ax.text(0.10, 0.14, note, fontsize=7.5, color=MUTED, va="center")


def style_ax(ax, title):
    ax.set_facecolor(WHITE)
    ax.set_title(title, loc="left", fontsize=10.5, fontweight="bold", color=NAVY, pad=10)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.tick_params(colors=MUTED, labelsize=8)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def save(fig, name):
    fig.savefig(OUT / name, dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


# Page 1: Executive Overview
fig = plt.figure(figsize=(16, 9))
add_header(fig, "FinSight  |  Executive Overview", 1, "Synthetic fintech portfolio  •  FY 2025")
gs = GridSpec(3, 12, figure=fig, left=0.04, right=0.96, top=0.89, bottom=0.055,
              hspace=0.34, wspace=0.75)

total_value = success["amount"].sum()
txn_volume = len(success)
active_customers = success["customer_id"].nunique()
success_rate = len(success) / transactions["status"].isin(["SUCCESS", "FAILED"]).sum()
avg_ticket = total_value / txn_volume

card_specs = [
    ("Total value", f"INR {total_value/1e6:.1f}M", BLUE, "Across 12 months"),
    ("Transactions", f"{txn_volume:,}", CYAN, "Successful payments"),
    ("Active customers", f"{active_customers:,}", TEAL, "Customers with success"),
    ("Success rate", f"{success_rate:.2%}", GREEN, "Decided transactions"),
    ("Average ticket", f"INR {avg_ticket:,.0f}", AMBER, "Per successful txn"),
]
for i, (label, value, color, note) in enumerate(card_specs):
    ax = fig.add_subplot(gs[0, i*12//5:(i+1)*12//5])
    card(ax, label, value, color, note)

monthly = success.groupby(success["date"].dt.to_period("M")).agg(
    value=("amount", "sum"), volume=("transaction_id", "count"))
monthly.index = monthly.index.astype(str)
ax1 = fig.add_subplot(gs[1:, 0:7])
style_ax(ax1, "Monthly transaction value and volume")
x = range(len(monthly))
bars = ax1.bar(x, monthly["value"] / 1e6, color=BLUE, alpha=0.82, width=0.68)
ax1.set_xticks(list(x))
ax1.set_xticklabels([m[-2:] for m in monthly.index], rotation=0)
ax1.set_ylabel("INR millions", fontsize=8)
ax1_twin = ax1.twinx()
ax1_twin.plot(x, monthly["volume"], color=AMBER, linewidth=2.5, marker="o", markersize=4)
ax1_twin.set_ylabel("Transactions", fontsize=8)
ax1_twin.tick_params(colors=MUTED, labelsize=8)
ax1_twin.spines["top"].set_visible(False)
ax1_twin.spines["right"].set_color(GRID)
ax1_twin.grid(False)

category = success.merge(merchants[["merchant_id", "category"]], on="merchant_id", how="left")
category_value = category.groupby("category")["amount"].sum().sort_values().tail(8)
ax2 = fig.add_subplot(gs[1, 7:12])
style_ax(ax2, "Top categories by successful value")
ax2.barh(category_value.index, category_value.values / 1e6, color=CYAN)
ax2.set_xlabel("INR millions", fontsize=8)

method_volume = success.merge(payment_methods[["payment_method_id", "method_name"]], on="payment_method_id")
method_volume = method_volume.groupby("method_name")["transaction_id"].count().sort_values(ascending=False)
ax3 = fig.add_subplot(gs[2, 7:12])
style_ax(ax3, "Transaction mix by payment method")
colors = [BLUE, TEAL, AMBER, CYAN, "#8A98C8"]
ax3.pie(method_volume.values, labels=method_volume.index, autopct="%1.0f%%", startangle=90,
        colors=colors, textprops={"fontsize": 7.5, "color": INK},
        wedgeprops={"width": 0.42, "edgecolor": WHITE})
ax3.set_ylabel("")
save(fig, "executive_overview.png")

# Page 2: Customer and Credit
fig = plt.figure(figsize=(16, 9))
add_header(fig, "FinSight  |  Customer & Credit Analytics", 2,
           "Portfolio quality, repayment behaviour and customer segments")
gs = GridSpec(3, 12, figure=fig, left=0.04, right=0.96, top=0.89, bottom=0.055,
              hspace=0.34, wspace=0.70)

outstanding = risk["outstanding_balance"].sum()
credit_util = outstanding / risk["credit_limit"].sum()
on_time = (repayments["status"] == "ON_TIME").mean()
avg_spend = success["amount"].sum() / active_customers

card_specs = [
    ("Avg spend / customer", f"INR {avg_spend:,.0f}", BLUE, "Successful portfolio"),
    ("Outstanding balance", f"INR {outstanding/1e6:.1f}M", CYAN, "Credit accounts"),
    ("Credit utilization", f"{credit_util:.2%}", AMBER, "Portfolio weighted"),
    ("On-time repayments", f"{on_time:.2%}", GREEN, "All due records"),
]
for i, (label, value, color, note) in enumerate(card_specs):
    ax = fig.add_subplot(gs[0, i*12//4:(i+1)*12//4])
    card(ax, label, value, color, note)

spend_counts = customers.groupby("spend_tier")["customer_id"].nunique().reindex(
    ["Bronze", "Silver", "Gold", "Platinum"])
ax1 = fig.add_subplot(gs[1, 0:4])
style_ax(ax1, "Customer segmentation")
ax1.bar(spend_counts.index, spend_counts.values, color=[GRID, CYAN, BLUE, NAVY])

income_util = risk.merge(customers[["customer_id", "income_band"]], on="customer_id", how="left")
income_util = income_util.groupby("income_band").agg(
    balance=("outstanding_balance", "sum"), limit=("credit_limit", "sum"))
income_util["util"] = income_util["balance"] / income_util["limit"]
income_order = ["Low", "Middle", "Upper-Middle", "High"]
income_util = income_util.reindex([x for x in income_order if x in income_util.index])
ax2 = fig.add_subplot(gs[1, 4:8])
style_ax(ax2, "Credit utilization by income band")
ax2.bar(income_util.index, income_util["util"] * 100, color=TEAL)
ax2.set_ylabel("Utilization %", fontsize=8)

status_month = repayments.assign(month=repayments["due_date"].dt.to_period("M").astype(str))
status_month = status_month.groupby(["month", "status"]).size().unstack(fill_value=0)
status_month = status_month.reindex(sorted(status_month.index))
ax3 = fig.add_subplot(gs[1, 8:12])
style_ax(ax3, "Repayment status distribution")
bottom = pd.Series(0, index=status_month.index)
for status, color in [("ON_TIME", GREEN), ("PARTIAL", AMBER), ("MISSED", RED), ("LATE", BLUE)]:
    if status in status_month:
        vals = status_month[status]
        pct = vals / status_month.sum(axis=1) * 100
        ax3.bar(range(len(pct)), pct, bottom=bottom, label=status, color=color)
        bottom += pct
ax3.set_xticks(range(len(status_month)))
ax3.set_xticklabels([m[-2:] for m in status_month.index], fontsize=7)
ax3.set_ylabel("% of repayments", fontsize=8)
ax3.legend(frameon=False, fontsize=7, loc="upper right")

delinquency = repayments.copy()
delinquency["month"] = delinquency["due_date"].dt.to_period("M").astype(str)
delinquency["bad"] = delinquency["status"].isin(["MISSED", "PARTIAL"])
delinquency_month = delinquency.groupby("month")["bad"].mean() * 100
ax4 = fig.add_subplot(gs[2, 0:7])
style_ax(ax4, "Delinquency trend")
ax4.plot(range(len(delinquency_month)), delinquency_month.values, color=RED, linewidth=2.5, marker="o")
ax4.set_xticks(range(len(delinquency_month)))
ax4.set_xticklabels([m[-2:] for m in delinquency_month.index])
ax4.set_ylabel("% missed or partial", fontsize=8)

top_customers = risk.nlargest(10, "outstanding_balance").merge(
    customers[["customer_id", "full_name", "income_band"]], on="customer_id", how="left")
ax5 = fig.add_subplot(gs[2, 7:12])
style_ax(ax5, "Top 10 customers by outstanding balance")
ax5.axis("off")
table_data = [
    [row.full_name[:16], f"INR {row.outstanding_balance/1000:.0f}K", row.income_band]
    for row in top_customers.itertuples()
]
table = ax5.table(cellText=table_data, colLabels=["Customer", "Balance", "Band"],
                  loc="upper left", cellLoc="left", colWidths=[0.52, 0.27, 0.21])
table.auto_set_font_size(False)
table.set_fontsize(7.5)
for (r, c), cell in table.get_celld().items():
    cell.set_edgecolor(GRID)
    if r == 0:
        cell.set_text_props(weight="bold", color=WHITE)
        cell.set_facecolor(NAVY)
    elif r % 2:
        cell.set_facecolor("#F8FAFC")
save(fig, "customer_risk.png")

# Page 3: Risk and Transaction Analysis
fig = plt.figure(figsize=(16, 9))
add_header(fig, "FinSight  |  Transaction Risk Analysis", 3,
           "Risk concentration, anomaly monitoring and December delinquency")
gs = GridSpec(3, 12, figure=fig, left=0.04, right=0.96, top=0.89, bottom=0.055,
              hspace=0.34, wspace=0.70)

high_risk = (risk["risk_tier"] == "High").sum()
avg_risk = risk["risk_score"].mean()
flagged = int(transactions["is_flagged"].sum())
december_missed = repayments[
    (repayments["due_date"] == "2025-12-15") &
    repayments["status"].isin(["MISSED", "PARTIAL"])
]["account_id"].nunique()

card_specs = [
    ("High-risk customers", f"{high_risk:,}", RED, "Risk tier = High"),
    ("Average risk score", f"{avg_risk:.1f}", AMBER, "Out of 100"),
    ("Flagged transactions", f"{flagged:,}", CYAN, "Anomaly review"),
    ("Delinquent accounts", f"{december_missed:,}", BLUE, "December due date"),
]
for i, (label, value, color, note) in enumerate(card_specs):
    ax = fig.add_subplot(gs[0, i*12//4:(i+1)*12//4])
    card(ax, label, value, color, note)

risk_counts = risk["risk_tier"].value_counts().reindex(["Low", "Medium", "High"])
ax1 = fig.add_subplot(gs[1, 0:4])
style_ax(ax1, "Customer risk distribution")
ax1.bar(risk_counts.index, risk_counts.values, color=[GREEN, AMBER, RED])

risk_segment = risk.merge(customers[["customer_id", "income_band"]], on="customer_id", how="left")
risk_segment = pd.crosstab(risk_segment["income_band"], risk_segment["risk_tier"])
risk_segment = risk_segment.reindex([x for x in income_order if x in risk_segment.index])
ax2 = fig.add_subplot(gs[1, 4:8])
style_ax(ax2, "Risk tier by income band")
bottom = pd.Series(0, index=risk_segment.index)
for tier, color in [("Low", GREEN), ("Medium", AMBER), ("High", RED)]:
    if tier in risk_segment:
        ax2.bar(risk_segment.index, risk_segment[tier], bottom=bottom, label=tier, color=color)
        bottom += risk_segment[tier]
ax2.legend(frameon=False, fontsize=7)

flagged_txns = transactions[transactions["is_flagged"] == 1].copy()
flagged_txns["hour"] = flagged_txns["transaction_ts"].dt.hour
ax3 = fig.add_subplot(gs[1, 8:12])
style_ax(ax3, "Flagged transactions by hour and amount")
ax3.scatter(flagged_txns["hour"], flagged_txns["amount"]/1000,
            s=18 + flagged_txns["anomaly_score"]*35,
            c=flagged_txns["anomaly_score"], cmap="YlOrRd", alpha=0.72)
ax3.set_xlabel("Hour of day", fontsize=8)
ax3.set_ylabel("Amount (INR thousands)", fontsize=8)

top_flagged = flagged_txns.nlargest(10, "anomaly_score").merge(
    customers[["customer_id", "full_name"]], on="customer_id", how="left")
ax4 = fig.add_subplot(gs[2, 0:7])
style_ax(ax4, "Top anomalous transactions")
ax4.axis("off")
table_data = [
    [int(row.transaction_id), row.full_name[:18], f"{row.hour:02d}:00",
     f"INR {row.amount:,.0f}", f"{row.anomaly_score:.2f}"]
    for row in top_flagged.itertuples()
]
table = ax4.table(cellText=table_data,
                  colLabels=["Txn ID", "Customer", "Hour", "Amount", "Score"],
                  loc="upper left", cellLoc="left",
                  colWidths=[0.11, 0.38, 0.12, 0.24, 0.15])
table.auto_set_font_size(False)
table.set_fontsize(7.5)
for (r, c), cell in table.get_celld().items():
    cell.set_edgecolor(GRID)
    if r == 0:
        cell.set_text_props(weight="bold", color=WHITE)
        cell.set_facecolor(NAVY)
    elif r % 2:
        cell.set_facecolor("#F8FAFC")

december = repayments[
    (repayments["due_date"] == "2025-12-15") &
    repayments["status"].isin(["MISSED", "PARTIAL"])
].nlargest(10, "shortfall").merge(
    customers[["customer_id", "full_name"]], on="customer_id", how="left")
ax5 = fig.add_subplot(gs[2, 7:12])
style_ax(ax5, "Largest December shortfalls")
ax5.axis("off")
table_data = [
    [row.full_name[:16], row.status, f"INR {row.shortfall:,.0f}"]
    for row in december.itertuples()
]
table = ax5.table(cellText=table_data, colLabels=["Customer", "Status", "Shortfall"],
                  loc="upper left", cellLoc="left", colWidths=[0.54, 0.19, 0.27])
table.auto_set_font_size(False)
table.set_fontsize(7.5)
for (r, c), cell in table.get_celld().items():
    cell.set_edgecolor(GRID)
    if r == 0:
        cell.set_text_props(weight="bold", color=WHITE)
        cell.set_facecolor(NAVY)
    elif r % 2:
        cell.set_facecolor("#F8FAFC")
save(fig, "transaction_analysis.png")
