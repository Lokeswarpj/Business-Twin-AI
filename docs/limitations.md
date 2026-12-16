# Known Limitations & Honest Disclosures

1. **Synthetic Data Only:** All 60 merchants, 290,005 sales rows, inventory lots, expenses, and loan terms are deterministically synthesized (`seed=20261215`). Real-world merchant variance, unrecorded credit (`udhaar`), and cash leakage are only approximated.
2. **ML Interval Calibration on Kirana Spikes:** In chronological holdout (`hgb-demand-v1.0`), 1-step WAPE is 23.95% vs 34.24% seasonal-naive, but on recursive 30-day kirana horizons during Diwali spikes ML WAPE (47.45%) trails seasonal-naive (39.80%) and 80% PI coverage is below nominal (54.5% one-step kirana). Production requires conformal calibration and category-tuned models.
3. **Partial Payment Feeds:** QR/UPI transactions alone cannot reveal cash sales, stock levels, or net profitability. The prototype requires manual or CSV stock/expense inputs and warns when data are partial.
4. **No Causal Lending Claims:** Simulations test merchant-entered demand/cost assumptions; borrowing cash does not automatically generate higher customer demand.
5. **Local Prototype Security Boundaries:** Loopback HTTP (`COOKIE_SECURE=false` in dev), SQLite WAL file storage (only sensitive text payloads use external-key AES-256-GCM, not full-DB SQLCipher), and offline voice is disabled (`text fallback active`) to avoid vendor speech APIs.
6. **No Regulatory Approval or Live Lending:** Not RBI-approved, not an LSP/NBFC, and not affiliated with Paytm. Mock KFS and handoff receipts make zero external calls.
