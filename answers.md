# Zippto Night Owl — answers and query trail

All currency values are INR. The executable analysis is [`analyze_zippto.py`](../analyze_zippto.py); its generated metrics are in [`results.json`](results.json). Queries below are the Python/pandas expressions used against the cleaned data, not hand-entered answer calculations.

| # | Answer | Query that produced it |
|---:|---|---|
| 1 | **316,981 delivered orders** across the full dataset. | `len(orders)` where `orders = dedup[(dedup.status == "DELIVERED") & ~dedup.is_test]` |
| 2 | **Net GMV since launch by city (ranked):** Bengaluru ₹32,123,771.74; Mumbai ₹29,164,027.49; Gurugram ₹17,017,372.66; Hyderabad ₹16,815,852.52. | `since.assign(net_gmv=since.gmv + since.refund_gmv).groupby("city").net_gmv.sum().sort_values(ascending=False)` |
| 3 | **16.89%** of delivered orders since launch were night orders (29,343 of 173,726). | `since.night.mean() * 100` |
| 4 | **Night AOV ₹475.08; day AOV ₹575.30.** | `since.groupby("band").gmv.mean()` |
| 5 | **On time:** night **80.31%**; day **66.58%**. | `since.groupby("band").apply(lambda d: (d.delivered_minutes <= d.promised_minutes).mean() * 100)` |
| 6 | **Contribution/order:** night **−₹24.36**; day **₹94.88**. Night contribution is negative. | `since.groupby("band").contribution.mean()`; contribution = 22% × (GMV − linked refunds − discount) + delivery fee − rider − ₹7 packaging − allocated night store cost. |
| 7 | **Hyderabad**, at **−₹54.67/night order**, the most negative city. | `since[since.night].groupby("city").contribution.mean().sort_values()` |
| 8 | **85.72%** of night customers placed at least two night orders (**7,687 of 8,968**). | `since[since.night].groupby("customer_id").size().ge(2).mean() * 100` |
| 9 | **Refunded GMV / GMV:** night **2.72%**; day **1.81%**. | `since.groupby("band").apply(lambda d: -d.refund_gmv.sum() / d.gmv.sum() * 100)` |
| 10 | **3,702 duplicate order rows removed.** | `raw.duplicated("order_id", keep="first").sum()` |
| 11 | **102,224 raw rows** carry an explicit UTC `Z` timestamp. | `raw.created_at.str.endswith("Z", na=False).sum()` |
| 12 | **Free delivery:** 15,754 night orders / 21,098 assigned users = **0.7467 orders/user**. **Control:** 13,589 / 20,902 = **0.6501 orders/user**. Lift **+14.85%**. | `base = assignment LEFT JOIN per-customer night-order counts (fill zero); group by experiment_group; mean(night_orders); lift = (free_mean/control_mean - 1)*100` |

Counts in Q3/Q8 come from the full cleaned order population for the launch period (173,726 orders; 4,200 distinct night customers). Refund rows are linked by stripping the `-R` suffix from the refund `order_id` and added as negative GMV to the originating delivered order.

## Cleaning ledger

| Issue | Before | After / fix |
|---|---:|---|
| Duplicate order rows | 340,249 raw rows; **3,702** repeated `order_id` rows | 336,547 unique IDs after retaining one row per ID. Repeated IDs agree on customer, store, status, money, and delivery fields; source, city casing, and timestamp representation vary across the app/legacy copies. |
| City aliases / case | **102,359** rows used noncanonical values (`Bombay`, `mumbai`, `bengaluru`, `Bangalore`, `BLR`, `Gurgaon`, `gurugram`, `hyderabad`, `Hyd`) | Normalized to Bengaluru, Mumbai, Gurugram, Hyderabad; all rows mapped to those four cities |
| UTC vs IST timestamps | **102,224** explicit UTC `Z` rows; remaining **238,025** naive local timestamps | UTC rows shifted to IST; naive timestamps localized to IST before hour/day and launch filters |
| Refunds | **10,128** raw negative `REFUNDED` rows | **10,005** after duplicate removal; kept separate, linked via base order ID and applied as negative GMV |
| Test orders | **917** raw test rows | **900** after duplicate removal; excluded from delivered-order analysis (870 delivered test rows excluded) |
| Non-delivered statuses | 8,793 cancelled and 10,128 refunded raw rows (some repeated IDs) | Excluded from delivered-order denominator; refund rows retained only as linked financial adjustments |

## Experiment readout

Assignment is close to even (21,098 free delivery; 20,902 control). Pre-period user-level order means were 3.408 vs 3.414 (Welch p=0.826); pre-period GMV means were ₹1,961.78 vs ₹1,972.91 (p=0.534), which gives no observed imbalance on these checks.

| Outcome | Free delivery | Control | Effect and uncertainty |
|---|---:|---:|---|
| At least one night order | 21.53% | 21.18% | +0.35 percentage points; 95% CI −0.43 to +1.14 pp; p=0.377 |
| Night orders / assigned user | 0.7467 | 0.6501 | +0.0966; 95% CI +0.0670 to +0.1262; Welch p=1.66e−10; relative lift +14.85% |
| Night GMV AOV | ₹475.54 | ₹474.54 | +₹0.99; 95% CI −₹4.19 to +₹6.18; p=0.707 |
| Night contribution / assigned user | −₹26.70 | −₹7.25 | −₹19.45; 95% CI −₹20.81 to −₹18.10; Welch p<0.001 |

Observed night contribution per order was −₹35.76 for free delivery and −₹11.15 for control. The per-assigned-user outcome above includes zero-order users and is the experiment's intention-to-treat margin comparison.

Frequency lift fades across the eight launch weeks: weekly lift is +36.6%, +27.2%, +12.0%, +14.4%, +10.2%, +12.5%, +7.5%, then −0.03%. That pattern is consistent with a novelty effect; week 8 is effectively flat. The overall user-level count test is Welch’s t-test, and the stated CIs are Welch 95% intervals. Conversion uses a two-proportion normal interval; AOV uses an order-level Welch interval. AOV and conversion are not statistically distinguishable in this sample. Per-user margin is a consequential loss for the free-delivery arm: observed fee subsidy and the high night operating cost exceed the incremental frequency's value under this cost model.

## Cost allocation

There are 16 night-enabled stores and 56 calendar nights in the observed post-launch window: 896 store-nights × ₹2,300 = **₹2,060,800**. In this dataset every store-night has at least one night order. Populated store-night cost is divided among that store-night's orders. If a store-night has no orders, its fixed cost is still included and allocated across that city's enabled-store night orders.

## Reproducibility and limitations

Run `python analyze_zippto.py` from the project folder. The analysis uses the delivered/test-clean order population, links refund rows to delivered orders, and uses all assignment rows—including assigned users with zero night orders—for experiment frequency. The experiment's repeat-frequency result is positive but does not show a sustained weekly lift by week 8. Contribution assumes the supplied 22% goods margin and does not add unprovided labor, payment, or acquisition costs. Dashboard/report are local artifacts; public hosting requires publishing them to an account/repository.
