# Google Merchant Center Policy Audit — {{store_name}}

| | |
|---|---|
| Store | {{store_url}} |
| Platform / theme | {{platform}} / {{theme}} |
| Target country · language · currency | {{country}} · {{language}} · {{currency}} |
| Audited | {{started_at}} → {{finished_at}} |
| Pages found / audited | {{pages_found}} / {{pages_audited}} (orphans: {{orphans}}) |
| Checks verified / not checked | {{verified}} / {{not_checked}} — coverage {{coverage}}% |
| Checkout walk · mobile render | {{checkout_walk}} · {{mobile_render}} |
| Merchant Center context | {{gmc_context}} |
| Google policy pages re-read | {{policies_rechecked}} |

> Standard: strict manual-reviewer standard. Every PASS below was seen on the live site during this audit; anything not seen is listed as NOT CHECKED.

---

## SECTION A — Overall Approval Score

**{{score}} / 100**  ·  coverage {{coverage}}%

- Raw score before caps: {{raw_score}}
- Caps applied: {{caps}}
- Open findings: 🔴 {{n_critical}} · 🟠 {{n_high}} · 🟡 {{n_medium}} · 🟢 {{n_low}}

| Area | Pass | Fail | Warn | Not checked |
|---|---|---|---|---|
{{area_scorecard_rows}}

## SECTION B — Likelihood of Merchant Center Approval

**{{approval_band}} ({{approval_pct}})**

Driven by:
1. {{approval_driver_1}}
2. {{approval_driver_2}}
3. {{approval_driver_3}}

## SECTION C — Likelihood of Suspension

**{{suspension_band}} ({{suspension_pct}})** — most likely under: *{{suspension_policy}}*

Driven by:
1. {{suspension_driver_1}}
2. {{suspension_driver_2}}
3. {{suspension_driver_3}}

## SECTION D — Top 20 Critical Problems

| # | Sev | ID | Problem | Where | Policy | Fix in one line |
|---|---|---|---|---|---|---|
{{top20_rows}}

## SECTION E — Quick Wins (under 30 minutes, no developer)

{{quick_wins}}

## SECTION F — Advanced Improvements

{{advanced}}

## SECTION G — Final Verdict

**Would I approve this website as a Google Merchant Center reviewer? {{verdict}}**

{{verdict_reasoning}}

---

## Full findings

Each finding: severity · where (URLs + evidence) · why Google may reject it · policy · exact recommendation · step-by-step fix.

{{findings_by_area}}

### {{id}} {{title}}
- **Severity:** {{severity_icon}} {{severity}} ({{result}})
- **Where:** {{urls}}
- **Evidence:** {{evidence}}
- **Why Google may reject it:** {{why}}
- **Policy:** {{policy}} — {{policy_url}}
- **Exact recommendation:** {{recommendation}}
- **Step-by-step fix:**
  1. {{step_1}}
  2. {{step_2}}

---

## Not checked (and why)

{{not_checked_list}}

## Dropshipping risk classification

{{dropshipping_classification}} — signals: {{dropshipping_signals}}

## Recovery plan (only if the account is suspended or warned)

{{recovery_plan}}
