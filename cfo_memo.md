# CFO memo — night delivery decision

**Decision:** Keep night delivery available in a controlled footprint, but stop broad free-delivery subsidies. Night ordering shows a repeat habit, but the present economics do not support scaling the current offer. Run targeted operational tests in Bengaluru first; review Hyderabad and Gurugram separately before adding capacity or subsidy.

**Evidence**

1. Since launch, night delivery accounts for 29,343 of 173,726 orders (16.9%). Among 8,968 customers with a night order, 85.7% ordered at night at least twice. The service is being reused.
2. Night contribution is **−₹24.36/order**, compared with **+₹94.88** for day. Night AOV is lower (₹475 vs ₹575), night refund rate is higher (2.72% vs 1.81%), and the ₹2.061m enabled-store cost pool is the largest night cost. Bengaluru is closest to break-even at −₹4.69/order; Hyderabad is worst at −₹54.67.
3. Free delivery increased night frequency by 14.85% (0.747 vs 0.650 night orders per assigned user; 95% CI for difference +0.067 to +0.126), but it did not clearly increase conversion (+0.35 pp; CI −0.43 to +1.14) or AOV (+₹0.99; CI −₹4.19 to +₹6.18). The free-delivery arm's night contribution per assigned user was ₹19.45 lower (95% CI −₹20.81 to −₹18.10). Weekly frequency lift declined to zero by week 8.

**Risks and next step:** Night repeat can reflect persistent demand without profitable incrementality. The group comparison is randomized and pre-period order/GMV checks look balanced, but this readout covers eight weeks and the weekly trend is noisy. Cost allocation pools store-night overhead by city and assumes the supplied cost sheet is complete; no labor, payment, or acquisition costs were provided. Test a narrower fee offer or time/city-specific operational changes, measure incremental profit per assigned user, and avoid using AOV or frequency alone as a scale decision.

**AI judgment:** AI helped draft the timestamp and refund-link cleaning logic and summarize the experiment. The first margin pass omitted the negative refund rows from goods revenue; I caught this by tracing the brief's refund rule to the `-R` order IDs and corrected the calculation to reduce goods revenue by linked refunds before finalizing. I verified raw/clean row counts and recomputed the aggregate cost pool from 896 enabled-store-nights × ₹2,300.
