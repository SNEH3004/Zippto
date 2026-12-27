"""Local Streamlit dashboard. Start with: streamlit run dashboard.py"""
from pathlib import Path
import json

import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent
DATA = ROOT / "public_dashboard.csv.gz"
RESULTS = ROOT / "results.json"

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")
st.title("Zippto Night Owl")
st.caption("Post-launch delivered orders · cleaned cities and IST timestamps · INR")

if not DATA.exists() or not RESULTS.exists():
    st.error("Run `python analyze_zippto.py` from the project folder to build the cleaned data and metrics.")
    st.stop()

@st.cache_data
def load_data():
    frame = pd.read_csv(DATA, parse_dates=["ts"])
    with RESULTS.open(encoding="utf-8") as file:
        metrics = json.load(file)
    return frame, metrics

df, results = load_data()

with st.sidebar:
    st.header("Filters")
    cities = st.multiselect("City", sorted(df.city.unique()), default=sorted(df.city.unique()))
    bands = st.multiselect("Hour band", ["night", "day"], default=["night", "day"])
    weeks = st.multiselect("Week since launch", sorted(df.week.unique()), default=sorted(df.week.unique()))
    groups = st.multiselect("Experiment group", sorted(df.experiment_group.dropna().unique()), default=sorted(df.experiment_group.dropna().unique()))

f = df[df.city.isin(cities) & df.band.isin(bands) & df.week.isin(weeks) & df.experiment_group.isin(groups)].copy()
if f.empty:
    st.warning("No orders match these filters.")
    st.stop()

orders = len(f)
gmv = f.gmv.sum()
repeat_orders = f.loc[f.band.eq("night")].groupby("customer_ref").size()
repeat_rate = (repeat_orders.ge(2).mean() * 100) if len(repeat_orders) else None
on_time = f.delivered_minutes.le(f.promised_minutes).mean() * 100

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Delivered orders", f"{orders:,}")
c2.metric("GMV", f"₹{gmv:,.0f}")
c3.metric("AOV", f"₹{gmv / orders:,.2f}")
c4.metric("Contribution / order", f"₹{f.contribution.mean():,.2f}")
c5.metric("On time", f"{on_time:.1f}%")
st.metric("Night repeat rate", f"{repeat_rate:.1f}%" if repeat_rate is not None else "—")

weekly = f.groupby(["week", "band"], as_index=False).agg(
    orders=("order_ref", "count"), gmv=("gmv", "sum"), contribution=("contribution", "sum"),
    contribution_per_order=("contribution", "mean"),
)
left, right = st.columns(2)
with left:
    st.subheader("Weekly delivered orders")
    st.bar_chart(weekly.pivot(index="week", columns="band", values="orders").fillna(0))
with right:
    st.subheader("Weekly contribution per order")
    st.line_chart(weekly.pivot(index="week", columns="band", values="contribution_per_order"))

st.subheader("City and hour band")
city = f.groupby(["city", "band"], as_index=False).agg(
    orders=("order_ref", "count"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
    contribution=("contribution", "sum"), contribution_per_order=("contribution", "mean"),
    on_time_pct=("delivered_minutes", lambda values: values.le(f.loc[values.index, "promised_minutes"]).mean() * 100),
)
st.dataframe(city, use_container_width=True, hide_index=True)

st.subheader("Experiment readout")
experiment_rows = []
for group, values in results["experiment"].items():
    if group in ("free_delivery", "control"):
        experiment_rows.append({
            "Group": group,
            "Assigned users": values["assigned_users"],
            "Night orders": values["night_orders"],
            "Night orders / user": values["orders_per_user"],
            "Night conversion %": values["conversion_pct"],
            "Night AOV": results["experiment_order_metrics"][group]["aov_gmv"],
            "Night contribution / order": results["experiment_order_metrics"][group]["mean_contribution_per_order_inr"],
        })
st.dataframe(pd.DataFrame(experiment_rows), use_container_width=True, hide_index=True)
st.caption(f"Frequency lift: {results['experiment']['lift_pct']:.2f}% · Difference 95% CI: {results['experiment']['difference_95ci'][0]:.3f} to {results['experiment']['difference_95ci'][1]:.3f} night orders per assigned user.")

st.subheader("Order drill-down")
st.caption(f"Showing up to 500 of {orders:,} filtered orders, newest first.")
detail_columns = ["ts", "order_ref", "customer_ref", "city", "band", "week", "experiment_group", "gmv", "discount", "refund_gmv", "delivery_fee", "rider_cost", "night_store_cost", "contribution", "delivered_minutes", "promised_minutes"]
st.dataframe(f.sort_values("ts", ascending=False)[detail_columns].head(500), use_container_width=True, hide_index=True)
