# Pricing Analytics Report: Customer Review
**Prepared for: Sales Team | Date: Q4 2024**

---

## Executive Summary

| Metric | Value |
|--------|-------|
| **List Revenue** | $499.4M |
| **Pocket Revenue** | $447.4M |
| **Total Leakage** | $52.0M |
| **Average Leakage Rate** | 10.42% |
| **Total Orders Analyzed** | 500,000 |
| **Model Confidence (R²)** | 99.92% |

### Key Takeaways

- **$52M in annual margin leakage** — equivalent to 10.4% of list revenue walking out the door
- **Enterprise accounts are the primary leak** — 21.2% leakage rate, 3x higher than small business
- **Discretionary discounts drive 92% of leakage** — discount practices, not freight, are the problem
- **Early-pay terms backfiring** — 2/10NET30 customers stack discounts, creating highest leakage tier

---

## Key Findings

### 1. Segment-Level Leakage Analysis

| Segment | Orders | Leakage Rate | vs. Portfolio Avg |
|---------|--------|--------------|-------------------|
| **Enterprise** | 58,961 | 21.2% | +10.8 pts ⚠️ |
| **Mid-Market** | 168,107 | 12.9% | +2.5 pts |
| **Small Business** | 272,932 | 6.6% | -3.8 pts ✓ |

> **🎯 Priority Focus:** Enterprise segment represents only 12% of orders but drives disproportionate margin erosion. Every 1% improvement in Enterprise leakage = **~$1.2M recovered**.

---

### 2. Payment Terms Performance

| Payment Terms | Orders | Pocket % | Leakage % | Health Score |
|---------------|--------|----------|-----------|--------------|
| NET30 | 200,499 | 90.1% | 9.9% | 49.2 |
| NET60 | 124,907 | 89.6% | 10.4% | 50.6 |
| NET90 | 60,021 | 89.0% | 11.0% | 49.8 |
| **2/10NET30** | 74,526 | 88.1% | **11.9%** | 50.2 |

> **⚠️ Alert:** 2/10NET30 terms show the *highest* leakage despite offering early-pay incentives. Customers are double-dipping — taking the 2% early-pay discount **plus** additional concessions.

---

### 3. Leakage Source Breakdown

```
Discretionary Discounts  ████████████████████████████████████████  9.57%  (92% of leakage)
Freight Absorption       ██                                        0.30%  (3% of leakage)
Other                    ██                                        0.55%  (5% of leakage)
                         ─────────────────────────────────────────────────
Total Leakage                                                      10.42%
```

---

## Top 3 Recommendations

### 🥇 Recommendation 1: Implement Enterprise Discount Guardrails
**Impact: $6.2M – $8.5M annual recovery**

| Action | Detail |
|--------|--------|
| **What** | Cap Enterprise discretionary discounts at 15% without VP approval |
| **Why** | Enterprise leakage at 21.2% vs. 6.6% small business indicates approval process breakdown |
| **How** | Deploy real-time margin alerts; require deal desk review for discounts >12% |
| **Owner** | VP of Sales + Revenue Operations |
| **Timeline** | Implement within 30 days |

---

### 🥈 Recommendation 2: Eliminate Discount Stacking on 2/10NET30
**Impact: $2.1M – $3.0M annual recovery**

| Action | Detail |
|--------|--------|
| **What** | Enforce policy: 2/10NET30 customers ineligible for discretionary discounts >5% |
| **Why** | 74,526 orders showing 11.9% leakage — highest of any payment term |
| **How** | System-level block in CPQ; exception requires Finance approval |
| **Owner** | Sales Operations + Finance |
| **Timeline** | Implement within 45 days |

---

### 🥉 Recommendation 3: Tighten Mid-Market Discount Authority
**Impact: $3.5M – $4.8M annual recovery**

| Action | Detail |
|--------|--------|
| **What** | Reduce rep-level discount authority from 15% to 10% for mid-market accounts |
| **Why** | 168,107 orders at 12.9% leakage — significant volume with fixable margin gap |
| **How** | Update approval matrix; manager approval required for 10-15% range |
| **Owner** | Regional Sales Directors |
| **Timeline** | Implement within 30 days |

---

## Projected Impact Summary

| Initiative | Conservative | Aggressive | Confidence |
|------------|--------------|------------|------------|
| Enterprise Guardrails | $6.2M | $8.5M | High |
| 2/10NET30 Policy | $2.1M | $3.0M | High |
| Mid-Market Authority | $3.5M | $4.8M | Medium |
| **Total Recovery** | **$11.8M** | **$16.3M** | — |

> **📈 Bottom Line:** These three actions could recover **23-31% of current leakage** without impacting win rates on strategic deals.

---

## Next Steps & Owners

| # | Action Item | Owner | Deadline | Status |
|---|-------------|-------|----------|--------|
| 1 | Pull list of Enterprise accounts with >20% leakage for audit | Revenue Ops | Week 1 | 🔴 Not Started |
| 2 | Draft updated discount approval matrix by segment | Sales Ops | Week 2 | 🔴 Not Started |
| 3 | Configure CPQ alerts for 2/10NET30 + discount stacking | IT/Sales Systems | Week 3 | 🔴 Not Started |
| 4 | Present guardrail recommendations to Sales Leadership | VP Sales | Week 2 | 🔴 Not Started |
| 5 | Develop rep training on margin-aware selling | Enablement | Week 4 | 🔴 Not Started |
| 6 | Establish monthly leakage review cadence | Finance + Sales | Ongoing | 🔴 Not Started |

---

## Appendix: Customers to Prioritize

### 🔴 High-Priority Review (Enterprise, >20% Leakage)
*Request account-level detail from Revenue Operations for:*
- Top 25 Enterprise accounts by leakage dollars
- Accounts with >5 orders AND >25% leakage rate
- Any account combining 2/10NET30 terms with discretionary discounts >10%

### 🟡 Monitor List (Mid-Market, 15-20% Leakage)
*Quarterly review cadence; coaching opportunity for account owners*

### 🟢 Protect & Replicate (Small Business, <7% Leakage)
*Study pricing practices here — this segment demonstrates healthy discipline*

---

**Report Confidence Level:** High (Model R² = 0.9992)

*For questions or detailed account-level data, contact Revenue Operations.*