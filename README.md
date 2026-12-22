# Equity Derivatives Trade Support

**Milen Yadav · Personal project**

Investigate trade capture, corporate actions and lifecycle exceptions across 300 synthetic transactions. The opening portfolio contains 279 matched records and 21 exceptions, 15 initially critical.

## [Launch the interactive workstation ↗](https://milenyprojects.github.io/Equity-Derivatives-Trade-Support/)

[![Two-for-one stock split example showing the change in units and strike](preview.png)](https://milenyprojects.github.io/Equity-Derivatives-Trade-Support/)

### Reading the comparison

| Column | Meaning |
|---|---|
| Execution record | Original terms as traded |
| Expected current | Terms derived from the execution and simulated event notice |
| Internal record | Current booking in the simulated internal system |
| Counterparty record | Simulated current confirmation, shown from the desk perspective |

EQ-001 starts with 1,000 units at $180. A 2-for-1 split changes the contractual terms to 2,000 at $90. The execution stays unchanged. Compare the internal and counterparty records against the adjusted terms. The event check illustrates how modelled value is preserved while share Delta changes. A position Delta gap of at least 1,000 shares triggers a demo alert. Other scenarios can have preset priorities.

### Try the corporate actions queue

Choose **Corporate actions**, then **EQ-001 → Investigate**. Read the simulated notice and compare the original terms with the expected and booked positions. Select **Missed adjustment**, propose the correction, simulate approval, apply and recheck. Open **Before / after** to verify the result.

| Case | Control |
|---|---|
| EQ-001 · Stock split | Check 1,000 units at $180 become 2,000 at $90 |
| EQ-002 · Ordinary dividend | Investigate a $4,000 shortfall in the equity swap reset |
| EQ-003 · Merger | Reconcile 1,000 replacement shares and $16,000 cash |
| EQ-004 · Spin-off | Check the additional 500-share deliverable |
| EQ-005 · Rights issue | Verify the election, 1,000 shares and $12,000 subscription |
| EQ-006 · Special dividend | Validate a contract-specific $5 strike adjustment |

### Desk controls

- **EQ-007 and EQ-020** — Compare the impact of a strike or direction error on position MTM, Delta, Gamma, Vega and Theta.
- **EQ-016** — Identify a wrong-book allocation even when firm-wide valuation agrees.
- **EQ-017, EQ-018 and EQ-010** — Trace how a delayed AMD receipt affects two onward deliveries. Current inventory covers only 100 of 700 required shares.
- **Calendar and deadlines** — Review event dates and the exercise election in EQ-019. Advance the simulated clock in 15-minute steps.
- **STP and breaks** — 265 of 300 records entered via the synthetic automatic route and passed the initial checks. This is a first-pass proxy, independent of subsequent resolutions.

European vanilla option approximations use six months to expiry, 25% volatility, a 4% continuous rate and 1.5% dividend yield. The scenario spot also serves as the model input. Theta is daily and Vega per volatility point. The model excludes early exercise and discrete dividends. Scenario inputs are displayed separately from confirmation terms. The browser uses Python-generated risk snapshots.

### Other controls

Explore a strike error, barrier knock-out, cash exercise, physical assignment, unpaid premium, duplicate risk record, novation, missing confirmation and collateral shortfall. Use **+15 min** to test deadline escalation. Export the investigation history as JSON before reloading.

Eight exceptions have sufficient simulated evidence for correction. Thirteen remain open for further review. The web app runs locally in the browser with no external connections. All events, contract terms, trades and approvals are fictional. Option payoffs are expiry scenarios before premiums. Actual adjustments depend on the governing terms and notices.

<details><summary>Run locally or launch the desktop workstation</summary>

Open index.html directly. For Python 3.9+ with no extra packages, keep the files together and run from this directory.

```bash
python ATLAS_Equity_V4.py --test
python ATLAS_Equity_V4.py --build
python ATLAS_Equity_V4.py
```

The first command checks the examples. The second regenerates the data embedded in index.html. The final command opens the standalone Tkinter desktop application. Only the optional build command needs index.html. JavaScript handles the interactive workflow.

</details>
