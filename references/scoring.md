# Scoring, likelihoods and verdict

`scripts/build_report.py` implements exactly this. If you score by hand, follow it step by step so two audits of the same site give the same number.

## 1. Severity definitions

| Severity | Meaning | Typical examples |
|---|---|---|
| 🔴 **Critical** | On its own, likely to cause suspension or rejection at review. Egregious misrepresentation or a missing core requirement. | No return policy; no contact info; fake address; hidden shipping origin with "fast delivery"; fake trust seals; counterfeit/brand look-alikes; price on page ≠ feed on many products; store password-protected; placeholder text in policies; checkout broken. |
| 🟠 **High** | Likely to cause "Website needs improvement", product disapprovals or a misrepresentation warning, especially combined with others. | Incomplete return policy (no fees/refund time); no phone; generic About; inflated compare-at prices; fake urgency; broken footer links; missing Product structured data; currency mismatch. |
| 🟡 **Medium** | Weakens trust or performance; reviewer notices it; rarely decisive alone. | Thin descriptions; duplicate descriptions; empty collections; meta issues; minor policy gaps; slow pages. |
| 🟢 **Low** | Polish and best practice. | Alt text, favicon, copyright year, social links, FAQ missing. |

## 2. Score (0–100)

Start at 100 and subtract per **finding** (one finding = one root cause, however many URLs):

| Result | Critical | High | Medium | Low |
|---|---|---|---|---|
| FAIL | −15 | −7 | −3 | −1 |
| WARN | −7 | −3 | −1 | −0.5 |

Floor at 0. Then apply the **caps** (the lowest applicable cap wins):

| Condition (open, i.e. FAIL) | Score cap |
|---|---|
| Site down, parked, password-protected or blocking Google (WQ-06, AX-09, ST-05 critical) | 10 |
| No return/refund policy (PO-01) or no contact information at all (BT-02 and BT-03 and BT-04 all FAIL) | 39 |
| Any open Critical finding in the Misrepresentation family (policy code P2/P2a/P15/P19, or ID in BT-04, BT-05, DR-01, DR-08, PP-03, PP-10, PP-15, TS-07, LP-10, AX-01, AX-03, AX-10) | 49 |
| Any other open Critical | 64 |
| 3 or more open High | 79 |

## 3. Coverage
`coverage = verified checks / (verified + NOT_CHECKED)` where verified = PASS + FAIL + WARN.
- Report it next to the score.
- Coverage < 80% → the verdict can't be better than **UNCERTAIN**.
- Coverage < 50% → say the audit is incomplete and list what must be checked.

## 4. Likelihoods and verdict

**Approval likelihood** (if the owner applied / requested review today):

| Score | Open Criticals | Band | Approx. |
|---|---|---|---|
| ≥ 85 | 0 | High | 75–90% |
| 70–84 | 0 | Medium-High | 55–75% |
| 50–69 | 0 | Medium | 35–55% |
| any | 1 | Low | 15–35% |
| any | ≥ 2, or score < 50 | Very low | < 15% |

**Suspension likelihood** (if products are live or the account is approved):

| Condition | Band | Approx. |
|---|---|---|
| Any open Critical in the Misrepresentation family | Very high | > 70% |
| Other open Critical, or ≥ 3 open High | High | 45–70% |
| 1–2 open High | Medium | 20–45% |
| Only Medium/Low | Low | < 20% |

Name the policy the suspension would most likely come under (the policy of the most severe open finding: usually *Misrepresentation* or *Website needs improvement*).

**Final verdict** — the reviewer's answer to "Would you approve this website?":

| Verdict | Rule |
|---|---|
| **YES** | Score ≥ 90, 0 Critical, ≤ 1 High, coverage ≥ 90% |
| **LIKELY YES** | Score ≥ 80, 0 Critical, ≤ 3 High, coverage ≥ 80% |
| **UNCERTAIN** | Score 60–79 with 0 Critical, or coverage < 80% (whatever the score) |
| **LIKELY NO** | 1 Critical, or score 40–59 |
| **NO** | ≥ 2 Critical, any Misrepresentation-family Critical, or score < 40 |

When two rules apply, the stricter verdict wins. Then write the reasoning in the reviewer's voice: what they would see first, what makes them doubt the business, and what would change their answer.

## 5. Top 20, quick wins, advanced
- **Top 20**: open findings sorted by severity (Critical → Low), then FAIL before WARN, then by number of affected pages, then by policy family (Misrepresentation first). Take 20 (fewer if there are fewer).
- **Quick wins**: findings marked `effort: quick` (under 30 minutes, no developer: write/link a policy, add contact details to the footer, remove a timer app, fix a menu link), sorted by severity.
- **Advanced improvements**: `effort: advanced` (theme code, structured data, image clean-up across the catalogue, rewriting descriptions, business changes like a returns address), sorted by severity.
