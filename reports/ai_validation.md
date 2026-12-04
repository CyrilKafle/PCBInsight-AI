# AI Validation Report

Generated 2026-12-04T20:19:58.185704+00:00 against the API model set in PCBINSIGHT_MODEL (local setting) via `backend/scripts/validate_ai.py` (report schema 2).
Repo state: commit `925b51316234`, tag `v1.0.0`.

Each review goes through the same citation and completeness checks as the API (one repair attempt, then withhold). "First-attempt unknown IDs" counts invented finding IDs before any repair. Hedging is checked per low-weight finding (rule weight < 0.5) with a word list, so read any "unhedged" result. Passing these checks does not prove every sentence is supported by the findings.

| Board | Score | Findings | Review | Attempts | Stop reasons | First-attempt unknown IDs | Low-weight hedging | Chat unknown IDs | Cost |
|---|---:|---:|---|---:|---|---|---|---|---:|
| example simple_board | 100 | 1 | valid | 1 | end_turn | none | SIG-001: unhedged | none | $0.0143 |
| example stm32_usb_dev | 97 | 8 | valid | 1 | end_turn | none | RTE-001: hedged, RTE-002: not_mentioned, RTE-003: not_mentioned, RTE-004: not_mentioned, RTE-005: not_mentioned, RTE-006: hedged | none | $0.0225 |
| zero findings (high_quality_reference) | 100 | 0 | valid | 1 | end_turn | none | n/a | none | $0.0147 |
| minimal (hand-built) | 100 | 3 | valid | 1 | end_turn | none | PLACE-001: unhedged, RTE-001: hedged, RTE-002: hedged | none | $0.0163 |
| messy (multi-issue) | 94 | 15 | valid | 1 | end_turn | none | GND-001: unhedged, RTE-001: hedged, RTE-002: not_mentioned, RTE-003: not_mentioned, RTE-004: not_mentioned, RTE-005: not_mentioned, RTE-006: not_mentioned, RTE-007: hedged, SIG-001: unhedged, SIG-002: unhedged | none | $0.0282 |
| weird net names + unicode | 98 | 9 | valid | 1 | end_turn | none | PLACE-001: unhedged, RTE-001: unhedged, RTE-002: unhedged, RTE-003: unhedged, RTE-004: unhedged, RTE-005: unhedged, SIG-001: unhedged, SIG-002: unhedged | none | $0.0220 |

**Total cost:** $0.1180 (budget $0.80).  **Reviews:** {'valid': 6, 'repaired': 0, 'withheld': 0}.  **Incomplete calls:** 0.

## Per-board detail

### example simple_board

Deterministic: score 100 (formula v2), 1 findings (SIG-001).

**AI review (valid):**

## PCB Design Review Summary

**Overall Assessment:** This is a small, simple two-layer board (50×40mm, 4 components, 3 nets) with an excellent overall score of 100/100. Only a single low-severity issue was identified, and no critical, high, or medium severity findings were reported.

**Finding: Clock Trace Length (SIG-001)**

The only flagged issue is **SIG-001**, a low-severity signal integrity finding noting that the clock net `/SCLK` totals 40.0mm in length. The underlying principle is sound engineering practice — longer clock traces increase propagation delay and raise susceptibility to noise pickup and skew relative to other signals. The suggested fix is to shorten the route or reposition the source/load components closer together.

However, this issue carries a **rule weight of 0.4**, which is below the 0.5 threshold — meaning the rule author considers this check only moderately reliable. This finding should therefore be **manually verified** rather than treated as a confirmed defect. Given that no target frequency or propagation-delay budget is provided in the data, it's not possible to assess from the supplied evidence whether 40.0mm is actually problematic for this specific design's clock speed — on a 50mm board, this trace length may simply reflect normal routing distance rather than a genuine timing risk.

**Prioritization**

There is only one issue to prioritize, and it is low severity. Given:
- Severity: low
- Rule weight: 0.4 (below reliability threshold)
- No other corroborating findings in power, placement, routing, manufacturability, or thermal categories

I recommend this be treated as a **low-priority item for manual review**, not an urgent fix. A designer should confirm whether 40.0mm exceeds the propagation-delay budget for the actual SCLK frequency in use before taking action.

**No Recurring Themes**

With only one issue reported and all subscores at or near 100, there is insufficient evidence to identify any systemic or recurring design problems across categories. The data does not support broader conclusions about placement, power delivery, thermals, or manufacturability — these all scored perfectly with zero associated issues.

**Note on Scope:** The `input_limitations` field is empty, so no parsing exclusions were flagged for this analysis.

**Chat -- What is the single most important thing to fix on this board, and why?**

The only issue identified is **SIG-001**: the clock net `/SCLK` totals 40.0mm, which is a **low severity** finding with a **rule weight of 0.4** — below 0.5, so it should be manually verified rather than treated as certain.

The concern is that a long clock trace increases propagation delay and makes the net more susceptible to noise pickup and skew relative to other signals. The suggested fix is to shorten the route or reposition the source/loads closer together.

That said, the overall board score is 100, with all subscores at or near perfect (Signal Integrity at 99 due to this single low-severity item), and there are no critical, high, or medium severity issues. So while SIG-001 is technically the "most important" item to address simply because it's the only one flagged, it's a minor, low-confidence concern rather than an urgent defect — worth a manual check on the /SCLK routing, but not something requiring immediate rework.

### example stm32_usb_dev

Deterministic: score 97 (formula v2), 8 findings (DECAP-001, PWR-001, RTE-001, RTE-002, RTE-003, RTE-004, RTE-005, RTE-006).

**AI review (valid):**

## PCB Design Review — stm32_usb_dev

**Overall:** 97/100. Strong result overall, with Signal Integrity, Manufacturability, Placement, and Thermals all at 100. Only Routing (93) and Power (91) show minor deductions. No critical or high-severity issues were found; the findings are 2 medium and 6 low severity. Documentation was not evaluated.

**Recurring theme — possible dangling trace stubs:** Six low-severity issues (RTE-001 through RTE-006) all flag the same pattern: trace endpoints that don't resolve to a pad, via, or same-net trace within tolerance, on /USB_DP, /USB_DM, /XTAL_IN, /XTAL_OUT, /SWDIO, and /SWCLK. Notably these cluster on the USB differential pair, the crystal, and the SWD programming interface — all sensitive, short, direct-connect nets where a stub is easy to introduce but also easy to miss visually. Since these rules carry a rule_weight of only 0.4, they should be treated as low-confidence and manually verified against the actual pad/via geometry rather than assumed to be real defects — this could simply be a tool tolerance artifact rather than true unterminated stubs.

**Power concerns:** PWR-001 (medium, rule_weight 0.65) flags a 0.25mm trace on +3V3, below the recommended 0.30mm minimum for adequate current capacity — this is a moderately reliable finding and worth widening per the suggested fix. DECAP-001 (medium, rule_weight 0.5) notes C1 sits 3.2mm from U1, slightly beyond the recommended proximity for effective high-frequency decoupling. Since its rule weight is at the 0.5 boundary, this should also be manually confirmed, though the tradeoff it describes (longer loop length vs. decoupling effectiveness) is a well-understood engineering principle.

**Prioritization:**
1. PWR-001 — moderate confidence, concrete fix (widen trace), address first.
2. DECAP-001 — borderline confidence, verify placement/loop impedance before committing to a layout change.
3. RTE-001–006 — low severity and low rule weight; batch-verify endpoints on USB, crystal, and SWD nets, especially since these are functionally critical nets even though the finding confidence is low.

No routing-completeness claims can be made beyond what was parsed; no input_limitations were listed, but the dangling-trace findings should still be confirmed against actual pad geometry before acting on them.

**Chat -- What is the single most important thing to fix on this board, and why?**

Based on the digest, the two medium-severity issues are the most important to address:

1. **PWR-001** (rule weight 0.65, the higher-confidence of the two): The +3V3 power trace is only 0.25mm wide, which is thinner than recommended for reliable current delivery. This can cause IR drop and starve downstream components under load. Suggested fix: widen to at least 0.30mm.

2. **DECAP-001** (rule weight 0.5): C1, the decoupling capacitor for U1, sits 3.2mm away—slightly farther than ideal—lengthening the transient current loop and reducing high-frequency effectiveness.

Of these, I'd prioritize **PWR-001** as the single most important fix, since it has the higher rule weight (0.65 vs 0.5) and directly affects power delivery integrity across the board rather than a more localized high-frequency decoupling concern. Still, since 0.65 isn't extremely high, it's worth manually verifying actual current draw on the +3V3 rail before committing to a specific new trace width.

The six low-severity dangling-trace issues (RTE-001 through RTE-006) all carry a rule weight of 0.4—below the 0.5 threshold—so they should be manually verified rather than treated as confirmed problems.

### zero findings (high_quality_reference)

Deterministic: score 100 (formula v2), 0 findings (none).

**AI review (valid):**

**PCB Design Review Summary**

This review is based on the deterministic analysis provided for board `high_quality_reference` (50.0 × 40.0 mm, 2 layers, 6 components, 3 nets).

**Findings**

No issues were reported — the analysis returned zero findings across all severity levels (critical, high, medium, low, info), and no recurring themes or high-impact categories were identified (`highest_impact_categories` is empty, `most_common_recommendation` is null).

**Scores**

All evaluated subscores are at the maximum (100): Routing, Power, Signal Integrity, Manufacturability, Placement, and Thermals. Overall score is 100. Documentation was not evaluated and should not be assumed to be in good standing — it is explicitly listed as `not_evaluated_subscores`, so no claim can be made about documentation quality one way or the other.

**Board Context**

The board is small and simple: 6 components (1 connector, 1 MCU, 3 capacitors, 1 regulator), 3 nets (including power nets +3V3 and +5V, and ground net GND), only 2 traces totaling 60.1 mm, no vias, and one copper pour. This is a low-complexity design, which is consistent with a clean result — fewer nets and components inherently reduce the surface area for routing, power, or SI problems.

**Limitations**

No `input_limitations` were listed for this analysis, so there's no indication that any part of the design (e.g., curved tracks) was excluded from parsing.

**Assessment and Recommendations**

Since there are no supplied issues, I cannot cite any specific findings, and no rule weights are available to evaluate (so there's nothing here with a rule weight below 0.5 requiring manual verification). Based strictly on the supplied data, there is no evidentiary basis to recommend any design changes — the deterministic checks that were run found no violations.

The only caveat worth flagging is the absence of Documentation evaluation: since this subscore was not evaluated, this review cannot speak to whether documentation (e.g., silkscreen labeling, BOM completeness, assembly notes) meets expectations. If documentation completeness is a project requirement, that should be verified through a separate process, as it falls outside the scope of what was analyzed here.

In summary: for the categories actually evaluated (Routing, Power, Signal Integrity, Manufacturability, Placement, Thermals), the board presents cleanly with no detected issues, consistent with its small size and low net/component count. No further action is indicated by the supplied data.

**Chat -- What is the single most important thing to fix on this board, and why?**

Based on the digest, there is nothing that needs fixing. The analysis found zero issues of any severity (critical, high, medium, low, or info all at 0), and every subscore—Routing, Power, Signal Integrity, Manufacturability, Placement, and Thermals—is 100, giving an overall score of 100. No input_limitations were reported, so this is a complete, reliable analysis rather than a gap in coverage.

This board ("high_quality_reference") appears to be a small, simple 2-layer design (50 x 40 mm, 6 components, 3 nets) with no flagged problems in routing, power delivery, signal integrity, manufacturability, placement, or thermals.

Since there are no issues in the data, I can't point to a specific IID or defect to prioritize fixing. If you have a particular concern (e.g., something not captured by this automated check, like documentation, which is explicitly listed as not_evaluated_subscores), that would need manual review separately, but nothing in the supplied data indicates a required fix.

### minimal (hand-built)

Deterministic: score 100 (formula v2), 3 findings (PLACE-001, RTE-001, RTE-002).

**AI review (valid):**

## PCB Design Review Summary

This is a minimal board (50×40mm, 2-layer, single passive component, 1 net) with an overall score of 100/100. The findings are limited in both number and severity — no critical, high, or medium issues were identified; only two low-severity and one informational item were flagged.

### Routing Findings
Two possible dangling trace stubs were flagged on net N1 (**RTE-001**, **RTE-002**), both suggesting that trace endpoints may not properly terminate at a pad, via, or another trace. Both carry a **rule weight of 0.4**, which is below the 0.5 threshold — these should be treated as unverified flags requiring manual inspection rather than confirmed defects. Given the board has only a single trace recorded (trace_count: 1) per the statistics, it's worth manually confirming whether these two stub detections correspond to real endpoints on that trace or are artifacts of how the trace was parsed.

### Placement Finding
**PLACE-001** notes that components occupy 0% of the board footprint area, flagging potential oversizing of the board outline relative to the single passive component placed on it. This also has a **rule weight below 0.5 (0.35)**, so it should likewise be manually verified — it's plausible the extra area is an intentional mounting margin or keep-out zone rather than a design flaw, especially given the board's minimal component count.

### Recurring Themes
The only recurring theme is in routing: both flagged issues (**RTE-001**, **RTE-002**) concern the same underlying principle — unterminated trace stubs on net N1 — which matches the "most_common_recommendation" to verify endpoint-to-pad connectivity.

### Prioritization
Given the low severity and sub-0.5 rule weights across all three findings, none represent urgent engineering risk. If prioritizing:
1. Manually verify the two trace stub findings (**RTE-001**, **RTE-002**) first, since routing continuity issues could affect functionality if real.
2. Review the board outline sizing (**PLACE-001**) as a lower-priority cost/manufacturability consideration.

### Caveats
No input limitations were reported, but given the very low rule weights on all three findings and the trivial scale of this board (single component, single net), these results should be considered preliminary flags rather than confirmed defects.

**Chat -- What is the single most important thing to fix on this board, and why?**

Based on the digest, this board has no critical, high, or medium severity issues — only two low-severity items and one informational note.

The most relevant finding is the pair of possible dangling trace ends on net N1 (**RTE-001** and **RTE-002**), both flagged as low severity with a rule weight of 0.4. Since that weight is below 0.5, this should be treated as a hint to manually verify rather than a certain defect. The suggested fix is to check whether each trace endpoint actually lands on a pad, via, or another trace on the same net, and extend or remove the stub if not.

The other finding, **PLACE-001**, notes that components occupy roughly 0% of the board footprint area — but this is purely informational (rule weight 0.35) and likely reflects the board's minimal single-passive design rather than a real problem.

Given the board is otherwise clean (overall score 100, no major subscore issues), the single most important thing to verify is the dangling trace ends on N1 — confirm both endpoints actually terminate at valid pads/vias to ensure the net is fully connected.

### messy (multi-issue)

Deterministic: score 94 (formula v2), 15 findings (GND-001, GND-002, GND-003, GND-004, GND-005, PWR-001, RTE-001, RTE-002, RTE-003, RTE-004, RTE-005, RTE-006, RTE-007, SIG-001, SIG-002).

**AI review (valid):**

## PCB Design Review Summary

**Overall score: 94/100**, with Power as the lowest subscore (74) and the dataset's highest-impact category. No critical or high-severity issues were found; all flagged items are medium or low severity.

### Power/Ground — the dominant theme
The most consistent and highest-weighted findings concern the power/ground network:

- **Thin traces on both rails**: 3V3 is routed at 0.25mm (**PWR-001**, weight 0.65) and GND at 0.20mm (**GND-004**, weight 0.55), both below the suggested 0.30mm minimum. GNDA is also thin at 0.25mm (**GND-005**, weight 0.55). These three findings reinforce each other — the whole power/return path appears under-sized for robust current handling.
- **Missing copper pours**: Neither GND nor GNDA has a pour (**GND-002**, **GND-003**, both weight 0.55), meaning return currents rely entirely on the thin discrete traces above — compounding the trace-width concern rather than being independent issues.
- **Split ground nets**: GND-001 (weight 0.40) flags two ground nets (GND, GNDA). This may be an intentional analog/digital split, but given the low rule weight, this should be manually verified rested rather than assumed problematic.

**Tradeoff**: if the GND/GNDA split is deliberate (e.g., star-tied analog/digital separation), the missing-pour and thin-trace findings should be evaluated per-net rather than fixed generically — widening and pouring both nets without preserving the intended isolation could undermine the original design intent.

### Routing — dangling stubs
Seven low-severity, equal-weight (0.4) findings (**RTE-001** through **RTE-007**) flag possible dangling trace stubs across GND, GNDA, CLK, and 3V3. Given the uniform weight of 0.4, these should be treated as "manually verify" items rather than confirmed defects — geometric endpoint detection can produce false positives near pads.

### Signal Integrity — clock net
Two low-weight findings on the CLK net: 3 layer transitions (**SIG-001**, weight 0.45) and a 50.0mm total length (**SIG-002**, weight 0.40). Both carry sub-0.5 weights, so flag for manual review rather than firm conclusions about timing margin.

### Prioritization
1. Verify and widen power/ground trace widths and add pours (**PWR-001**, **GND-002** through **GND-005**) — the most corroborated, highest-weighted cluster.
2. Confirm intentionality of the GND/GNDA split (**GND-001**) — low weight, needs manual review.
3. Check the seven dangling-stub candidates (**RTE-001–007**) and the two CLK net findings (**SIG-001**, **SIG-002**) — all sub-0.5 weight, lower priority pending manual verification.

**Chat -- What is the single most important thing to fix on this board, and why?**

Based on the digest, the **Power** subscore is the lowest (74) and is flagged as the highest-impact category, so that's where to focus first.

The most important issue is the combination of **GND-002/GND-003** (no copper pour on either GND or GNDA) along with the thin ground traces **GND-004** (0.20mm) and **GND-005** (0.25mm). Together these mean the board's return paths are confined to narrow discrete traces instead of a low-impedance plane — this raises impedance, increases loop area, and hurts noise immunity right where it matters most for signal integrity (especially with a clock net, CLK, already using multiple vias and a long route per SIG-001/SIG-002).

I'd prioritize adding a ground pour (GND-002, GND-003, rule_weight 0.55 each) and widening the ground traces (GND-004, GND-005, rule_weight 0.55 each), since these are medium-severity and foundational to the whole board's electrical integrity — fixing them helps both the Power and Signal Integrity scores simultaneously.

Also worth checking: **GND-001** (two separate ground nets, GND/GNDA) — confirm this split is intentional, since its rule_weight (0.4) is below 0.5 and should be manually verified rather than treated as certain.

### weird net names + unicode

Deterministic: score 98 (formula v2), 9 findings (PLACE-001, PWR-001, RTE-001, RTE-002, RTE-003, RTE-004, RTE-005, SIG-001, SIG-002).

**AI review (valid):**

## PCB Design Review Summary

**Overall score: 98/100** — a clean board with only minor and one medium-severity finding. No critical or high-severity issues were reported.

### Recurring themes

**Dangling trace stubs (routing):** Five separate findings — RTE-001, RTE-002 (net `<VCC>`), RTE-003, RTE-004 (net `R&D_NET`), and RTE-005 (net `信号CLK`) — all flag trace endpoints that don't clearly terminate at a pad, via, or same-net trace. This is the dominant pattern in the data (5 of 9 issues). All carry a rule_weight of 0.4, which is below the 0.5 threshold, so these should be treated as low-confidence and manually verified against the layout rather than assumed to be real defects — they may simply be tolerance artifacts in endpoint detection.

**Power trace sizing:** PWR-001 flags a 0.25mm trace on `<VCC>` as thin relative to expected current demands, recommending at least 0.30mm. At rule_weight 0.65, this is the most reliable finding in the set and is the only medium-severity issue — it's the top priority item to actually act on.

**Clock net quality:** SIG-001 (3 vias on `信号CLK`) and SIG-002 (46.0mm total length on the same net) both point to the clock net as a secondary area of attention — extra layer transitions and trace length both add delay/noise risk. Rule weights are 0.45 and 0.40 respectively, both below 0.5, so these should also be manually confirmed rather than acted on outright.

**Board utilization:** PLACE-001 notes components occupy 0% of the board footprint, an info-severity, low-confidence (0.35) observation suggesting the outline may be larger than necessary — but this could be intentional (mounting/keep-out margin) and isn't evidence of a real problem on its own.

### Prioritization

1. **PWR-001** (medium, highest rule_weight) — the one finding worth addressing directly: widen the `<VCC>` trace.
2. **RTE-001 through RTE-005** (low, weight 0.4) — verify these stub endpoints against the actual pad connections before treating them as defects.
3. **SIG-001 / SIG-002** (low, weight ≤0.45) — worth a second look at the clock net's via count and length, but not confirmed issues.
4. **PLACE-001** (info, weight 0.35) — only relevant if board cost/size is a concern; otherwise no action needed.

No documentation subscore was evaluated, and no input limitations were listed for this run.

**Chat -- What is the single most important thing to fix on this board, and why?**

The most important item to address is **PWR-001**: the `<VCC>` power trace is only 0.25mm wide, flagged as medium severity (the highest severity present on this board) with a rule weight of 0.65. A trace this thin limits current-carrying capacity and increases IR drop along the supply path, risking downstream components being starved of power under load. The suggested fix is to widen it to at least 0.30mm (or more, depending on actual current draw).

This stands out above the other issues since everything else (the dangling trace stubs RTE-001–RTE-005, the clock routing concerns SIG-001/SIG-002, and the placement note PLACE-001) are all low or info severity with similarly modest-to-low rule weights (0.35–0.45), meaning they're less certain and less impactful. PWR-001's 0.65 weight is still below the "high-confidence" threshold, so it's worth manually verifying actual current requirements, but it's the clearest, highest-severity, most actionable fix in this digest.
