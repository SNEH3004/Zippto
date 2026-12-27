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
(OUT/"results.json").write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
