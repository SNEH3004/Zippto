st.caption("Delivered, deduplicated, non-test orders since 28 Sep 2026. Currency: INR.")
path = Path(__file__).parent / "analysis" / "clean_since_launch.csv"
df = pd.read_csv(path, parse_dates=["ts", "order_date"])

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
margin = f.contribution.sum()
repeat = (f[f.band.eq("night")].groupby("customer_id").size().ge(2).mean()*100) if f.band.eq("night").any() else float("nan")
ontime = (f.delivered_minutes.le(f.promised_minutes).mean()*100)
c1,c2,c3,c4,c5 = st.columns(5)
c1.metric("Delivered orders", f"{orders:,}")
c2.metric("GMV", f"₹{gmv:,.0f}")
c3.metric("AOV", f"₹{gmv/orders:,.2f}")
c4.metric("Contribution / order", f"₹{margin/orders:,.2f}")
c5.metric("On time", f"{ontime:.1f}%")
st.metric("Night repeat rate within filtered night customers", f"{repeat:.1f}%" if pd.notna(repeat) else "—")

st.subheader("Weekly orders, GMV and contribution")
weekly = f.groupby(["week","band"],as_index=False).agg(orders=("order_id","count"),gmv=("gmv","sum"),contribution=("contribution","sum"))
st.dataframe(weekly, use_container_width=True, hide_index=True)
st.subheader("City × hour band")
city = f.groupby(["city","band"],as_index=False).agg(orders=("order_id","count"),gmv=("gmv","sum"),aov=("gmv","mean"),margin=("contribution","sum"),margin_per_order=("contribution","mean"),on_time_pct=("delivered_minutes",lambda x: x.le(f.loc[x.index,"promised_minutes"]).mean()*100))
st.dataframe(city, use_container_width=True, hide_index=True)
st.subheader("Order drill-down")
st.dataframe(f.sort_values("ts",ascending=False), use_container_width=True, hide_index=True
