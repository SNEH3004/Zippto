"""Reproducible Zippto Night Owl analysis. Run: python analyze_zippto.py"""
from pathlib import Path
import json
import secrets
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).parent
DATA = ROOT / "dataset"
OUT = ROOT / "analysis"
OUT.mkdir(exist_ok=True)

raw = pd.read_csv(DATA / "orders.csv")
stores = pd.read_csv(DATA / "stores.csv")
assign = pd.read_csv(DATA / "experiment_assignment.csv")
costs = json.loads((DATA / "cost_sheet.json").read_text())
rider_cost = pd.read_csv(DATA / "cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]

# Raw timestamp strings ending in Z carry an explicit UTC stamp; naive strings are IST.
raw_utc_count = int(raw.created_at.str.endswith("Z", na=False).sum())
explicit_utc = raw.created_at.str.endswith("Z", na=False)
parsed_naive = pd.to_datetime(raw.created_at.str.replace(r"Z$", "", regex=True), format="mixed")
parsed_naive.loc[explicit_utc] = parsed_naive.loc[explicit_utc] + pd.Timedelta(hours=5, minutes=30)
raw["ts"] = parsed_naive.dt.tz_localize("Asia/Kolkata")
raw["city"] = (raw.city.str.strip().str.lower().replace({
    "bombay": "mumbai", "blr": "bengaluru", "bangalore": "bengaluru",
    "gurgaon": "gurugram", "hyd": "hyderabad",
}).str.title().replace({"Bengaluru": "Bengaluru", "Gurugram": "Gurugram", "Hyderabad": "Hyderabad", "Mumbai": "Mumbai"}))

# Cross-system copies are deduplicated by order_id; all repeated IDs agree on the
# customer, store, status, money, and delivery fields (city/timestamp/source vary).
duplicate_rows = int(raw.duplicated("order_id", keep="first").sum())
dedup = raw.drop_duplicates("order_id", keep="first").copy()
dedup["base_order_id"] = dedup.order_id.str.replace(r"-R$", "", regex=True)
dedup["is_refund"] = dedup.status.eq("REFUNDED")
orders = dedup[(dedup.status == "DELIVERED") & ~dedup.is_test].copy()
refunds = dedup[dedup.is_refund & ~dedup.is_test].copy()

orders["night"] = orders.ts.dt.hour.lt(4)
orders["since_launch"] = orders.ts.ge(pd.Timestamp("2026-09-28", tz="Asia/Kolkata"))
orders["order_date"] = orders.ts.dt.date
orders["hour"] = orders.ts.dt.hour
orders = orders.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left", validate="many_to_one")
orders["rider_cost"] = orders.hour.map(rider_cost)

# Refunds are negative GMV rows whose ID is the source order ID plus -R.
refund_by_order = refunds.assign(base_order_id=refunds.order_id.str.replace(r"-R$", "", regex=True)).groupby("base_order_id").gmv.sum()
orders["refund_gmv"] = orders.order_id.map(refund_by_order).fillna(0.0)
orders["net_revenue"] = (orders.gmv + orders.refund_gmv - orders.discount) * costs["gross_margin_on_goods"] + orders.delivery_fee
orders["variable_margin"] = orders.net_revenue - orders.rider_cost - costs["packaging_cost_per_order"]

since = orders[orders.since_launch].copy()
since["band"] = np.where(since.night, "night", "day")
all_days = pd.date_range("2026-09-28", orders.ts.max().date(), freq="D", tz="Asia/Kolkata")
night_days = all_days[all_days.hour == 0].date
# Keep all enabled store-nights in the fixed-cost pool, including nights with no orders. Allocate
# each city's full cost pool across that city's night orders for per-order city comparisons.
night_store_days = pd.MultiIndex.from_product([stores.loc[stores.night_enabled, "store_id"], night_days], names=["store_id", "date"]).to_frame(index=False)
night_store_days["city"] = night_store_days.store_id.map(stores.set_index("store_id").city)
night_counts = since[since.night].groupby(["store_id", "order_date"]).size().rename("n").reset_index().rename(columns={"order_date": "date"})
night_store_days = night_store_days.merge(night_counts, on=["store_id", "date"], how="left").fillna({"n": 0})
night_store_days["fixed_cost"] = costs["night_store_cost_per_store_per_night_inr"]
city_fixed = night_store_days.groupby("city").fixed_cost.sum()
city_empty_fixed = night_store_days.loc[night_store_days.n.eq(0)].groupby("city").fixed_cost.sum()
city_night_orders = since[since.night & since.night_enabled].groupby("city").size()
empty_cost_per_order = (city_empty_fixed / city_night_orders).fillna(0)
store_night_cost_per_order = (night_store_days.loc[night_store_days.n.gt(0)]
    .assign(cost_per_order=lambda d: d.fixed_cost/d.n).set_index(["store_id","date"]).cost_per_order)
since["night_store_cost"] = 0.0
mask = since.night & since.night_enabled
since.loc[mask, "night_store_cost"] = [store_night_cost_per_order.get((s,d),0.0) + empty_cost_per_order.get(c,0.0)
    for s,d,c in zip(since.loc[mask,"store_id"],since.loc[mask,"order_date"],since.loc[mask,"city"])]
since["contribution"] = since.variable_margin - since.night_store_cost

def summary(df):
    return {"orders": int(len(df)), "gmv": float(df.gmv.sum()), "discount": float(df.discount.sum()),
            "refund_gmv": float(-df.refund_gmv.sum()), "net_revenue": float(df.net_revenue.sum()),
            "rider_cost": float(df.rider_cost.sum()), "packaging_cost": float(len(df)*costs["packaging_cost_per_order"]),
            "night_store_cost": float(df.night_store_cost.sum()), "contribution": float(df.contribution.sum()),
            "contribution_per_order": float(df.contribution.mean()) if len(df) else None}

city = since.assign(net_gmv=since.gmv + since.refund_gmv).groupby("city").net_gmv.sum().sort_values(ascending=False)
band = {}
for key, df in since.groupby("band"):
    band[key] = summary(df)
    band[key].update({"aov_gmv": float(df.gmv.mean()), "on_time_pct": float((df.delivered_minutes <= df.promised_minutes).mean()*100),
                      "refund_rate_pct": float(-df.refund_gmv.sum()/df.gmv.sum()*100)})

night_customers = since[since.night].groupby("customer_id").size()
night_repeat = float((night_customers >= 2).mean()*100)

# Experiment: assigned users are the denominator, including users with zero post-launch orders.
since = since.merge(assign[["customer_id", "experiment_group"]], on="customer_id", how="left", validate="many_to_one")
since["week"] = ((since.ts.dt.normalize()-pd.Timestamp("2026-09-28",tz="Asia/Kolkata")).dt.days//7)+1
since[["order_id","customer_id","store_id","city","ts","order_date","hour","band","week","gmv","discount","delivery_fee","refund_gmv","net_revenue","rider_cost","night_store_cost","contribution","delivered_minutes","promised_minutes","experiment_group"]].to_csv(OUT/"clean_since_launch.csv",index=False)
# Public dashboard data uses fresh opaque keys so original order/customer IDs never leave the workspace.
customer_tokens = {v: "user-" + secrets.token_hex(6) for v in since.customer_id.dropna().unique()}
order_tokens = {v: "order-" + secrets.token_hex(6) for v in since.order_id.dropna().unique()}
public = since.assign(customer_ref=since.customer_id.map(customer_tokens), order_ref=since.order_id.map(order_tokens))
public[["order_ref","customer_ref","city","ts","hour","band","week","gmv","discount","delivery_fee","refund_gmv","rider_cost","night_store_cost","contribution","delivered_minutes","promised_minutes","experiment_group"]].to_csv(OUT/"public_dashboard.csv.gz",index=False,compression="gzip")
public.to_csv(ROOT/"public_dashboard.csv.gz",index=False,compression="gzip")
night_n = since[since.night].groupby("customer_id").size().rename("night_orders")
base = assign.set_index(["customer_id", "experiment_group"]).join(night_n).fillna({"night_orders": 0}).reset_index()
exp = {}
for group, frame in base.groupby("experiment_group"):
    vals = frame.night_orders.astype(float)
    exp[group] = {"assigned_users": int(len(vals)), "night_orders": int(vals.sum()), "orders_per_user": float(vals.mean()),
                  "conversion_pct": float((vals > 0).mean()*100), "sd_per_user": float(vals.std(ddof=1))}
free, control = exp["free_delivery"], exp["control"]
lift = (free["orders_per_user"] / control["orders_per_user"] - 1)*100
# Welch interval for difference in user-level means, plus two-sided Welch test.
a = base.loc[base.experiment_group.eq("free_delivery"), "night_orders"].astype(float)
b = base.loc[base.experiment_group.eq("control"), "night_orders"].astype(float)
se = np.sqrt(a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b))
dfree = (a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b))**2 / ((a.var(ddof=1)/len(a))**2/(len(a)-1) + (b.var(ddof=1)/len(b))**2/(len(b)-1))
crit = stats.t.ppf(.975, dfree)
tt = stats.ttest_ind(a, b, equal_var=False)
exp["lift_pct"] = float(lift)
exp["difference_orders_per_user"] = float(a.mean()-b.mean())
exp["difference_95ci"] = [float(a.mean()-b.mean()-crit*se), float(a.mean()-b.mean()+crit*se)]
exp["welch_p"] = float(tt.pvalue)
exp_order_metrics = {}
for group, frame in since[since.night].groupby("experiment_group"):
    exp_order_metrics[group] = {"aov_gmv":float(frame.gmv.mean()), "mean_contribution_per_order_inr":float(frame.contribution.mean()),
                                "refund_rate_pct":float(-frame.refund_gmv.sum()/frame.gmv.sum()*100)}

def welch_effect(x, y):
    x=np.asarray(x,dtype=float); y=np.asarray(y,dtype=float)
    v1=x.var(ddof=1)/len(x); v2=y.var(ddof=1)/len(y); se=np.sqrt(v1+v2)
    d=(v1+v2)**2/(v1*v1/(len(x)-1)+v2*v2/(len(y)-1))
    tcrit=stats.t.ppf(.975,d)
    return {"difference":float(x.mean()-y.mean()),"ci95":[float(x.mean()-y.mean()-tcrit*se),float(x.mean()-y.mean()+tcrit*se)],"p_welch":float(stats.ttest_ind(x,y,equal_var=False).pvalue)}

# User-level contribution is the experiment margin outcome; users with no night orders are zero.
user_contribution=since[since.night].groupby("customer_id").contribution.sum()
base_margin=assign.set_index(["customer_id","experiment_group"]).join(user_contribution.rename("contribution")).fillna({"contribution":0}).reset_index()
free_margin=base_margin.loc[base_margin.experiment_group.eq("free_delivery"),"contribution"]
control_margin=base_margin.loc[base_margin.experiment_group.eq("control"),"contribution"]
margin_effect=welch_effect(free_margin,control_margin)
free_aov=since.loc[(since.night)&(since.experiment_group.eq("free_delivery")),"gmv"]
control_aov=since.loc[(since.night)&(since.experiment_group.eq("control")),"gmv"]
aov_effect=welch_effect(free_aov,control_aov)
p1=free["conversion_pct"]/100; p0=control["conversion_pct"]/100
conv_diff=p1-p0; conv_se=np.sqrt(p1*(1-p1)/free["assigned_users"]+p0*(1-p0)/control["assigned_users"])
conversion={"difference_percentage_points":float(conv_diff*100),"ci95_percentage_points":[float((conv_diff-1.96*conv_se)*100),float((conv_diff+1.96*conv_se)*100)],
            "p_two_sided":float(2*stats.norm.sf(abs(conv_diff/conv_se)))}

# Other experiment diagnostics: pre-period randomisation balance and week-by-week novelty.
pre = orders[orders.ts.lt(pd.Timestamp("2026-09-28", tz="Asia/Kolkata"))].groupby("customer_id").agg(pre_orders=("order_id", "size"), pre_gmv=("gmv", "sum"))
prebase = assign.set_index(["customer_id", "experiment_group"]).join(pre).fillna(0).reset_index()
balance = {}
for metric in ["pre_orders", "pre_gmv"]:
    x=prebase.loc[prebase.experiment_group.eq("free_delivery"),metric].astype(float); y=prebase.loc[prebase.experiment_group.eq("control"),metric].astype(float)
    test=stats.ttest_ind(x,y,equal_var=False)
    balance[metric]={"free_mean":float(x.mean()),"control_mean":float(y.mean()),"welch_p":float(test.pvalue)}
wk = since[since.night].assign(week=lambda x: ((x.ts.dt.normalize()-pd.Timestamp("2026-09-28",tz="Asia/Kolkata")).dt.days//7)+1).groupby(["week","experiment_group"]).size().unstack(fill_value=0)
users_by_group=assign.experiment_group.value_counts()
weekly=[]
for week,row in wk.iterrows():
    free_rate=row.get("free_delivery",0)/users_by_group.get("free_delivery",1)
    control_rate=row.get("control",0)/users_by_group.get("control",1)
    weekly.append({"week":int(week),"free_orders_per_assigned_user":float(free_rate),"control_orders_per_assigned_user":float(control_rate),"lift_pct":float((free_rate/control_rate-1)*100) if control_rate else None})

result={"quality":{"raw_rows":len(raw),"raw_utc_stamped_rows":raw_utc_count,"duplicate_order_rows_removed":duplicate_rows,
                    "unique_order_ids_after_dedup":int(dedup.order_id.nunique()),"test_rows_after_dedup":int(dedup.is_test.sum()),
                    "test_rows_removed_from_delivered_population":int(((dedup.status=="DELIVERED") & dedup.is_test).sum()),
                    "status_rows_after_dedup":dedup.status.value_counts().to_dict(),"delivered_clean_orders":len(orders),
                    "refund_rows_after_dedup":len(refunds),"normalized_city_counts":raw.city.value_counts().to_dict()},
        "city_net_gmv_inr":{k:float(v) for k,v in city.items()},"bands":band,
        "night_share_pct":float(since.night.mean()*100),"night_repeat_rate_pct":night_repeat,
        "most_negative_night_city":(since[since.night].groupby("city").contribution.mean().sort_values().index[0]),
        "night_city_contribution_per_order":{k:float(v) for k,v in since[since.night].groupby("city").contribution.mean().sort_values().items()},
        "experiment":exp,"experiment_preperiod_balance":balance,"weekly_experiment":weekly,
        "experiment_order_metrics":exp_order_metrics,
        "experiment_effects":{"conversion":conversion,"night_aov_gmv":aov_effect,"night_contribution_per_assigned_user_inr":margin_effect},
        "experiment_margin_per_assigned_user_inr":{"free_delivery":float(free_margin.mean()),"control":float(control_margin.mean())},
        "night_enabled_store_nights":int(len(night_store_days)),"night_store_nights_without_orders":int((night_store_days.n==0).sum()),
        "night_fixed_store_cost_total_inr":float(night_store_days.fixed_cost.sum()),
        "night_store_cost_allocated_to_orders_inr":float(city_fixed.sum()),
        "night_store_cost_allocation_method":"Populated store-night costs divided by that store-night's orders; any empty store-night cost is allocated across the city's enabled-store night orders."}
results_json = json.dumps(result,indent=2)
(OUT/"results.json").write_text(results_json)
(ROOT/"results.json").write_text(results_json)
print(json.dumps(result,indent=2))
