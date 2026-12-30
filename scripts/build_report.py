#!/usr/bin/env python3
"""Merge findings, score them and write the audit report (Sections A to G).

Usage:
    python3 scripts/build_report.py findings.auto.json [findings.feed.json] [manual.json ...]
        [--crawl crawl.json] [--checklist references/audit-checklist.md]
        [--out-dir report/] [--meta meta.json]

Files are merged in order; a later file's finding replaces an earlier one
with the same id (so the auditor's manual findings override automated
ones). Every check ID in the checklist that no file reports is added as
NOT_CHECKED ("not recorded"), so coverage is honest.

Writes to --out-dir: audit-report.md, findings.json (merged), findings.csv,
and page-inventory.csv when --crawl is given. Scoring follows
references/scoring.md exactly.
Python 3.8+, no dependencies.
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from collections import Counter, OrderedDict, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
RANK = {"PASS": 0, "NOT_CHECKED": 1, "WARN": 2, "FAIL": 3}
SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
ICON = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}
EMOJI_SEV = {"🔴": "critical", "🟠": "high", "🟡": "medium", "🟢": "low"}
PENALTY = {"FAIL": {"critical": 15, "high": 7, "medium": 3, "low": 1},
           "WARN": {"critical": 7, "high": 3, "medium": 1, "low": 0.5}}
MISREP_IDS = {"BT-04", "BT-05", "DR-01", "DR-08", "PP-03", "PP-10", "PP-15", "TS-07", "LP-10", "AX-01", "AX-03", "AX-10"}
MISREP_URLS = ("6150127", "16608300", "6149993", "6150118")
AREAS = OrderedDict([("BT", "A. Business trust"), ("PO", "B. Policies"), ("PP", "C. Product pages"), ("LP", "D. Landing page"),
                     ("TS", "E. Trust signals"), ("WQ", "F. Website quality"), ("DR", "G. Dropshipping risk"),
                     ("ST", "H. SEO & technical"), ("FT", "I. Footer"), ("AX", "J. Additional checks")])


def load_checklist(path):
    """Parse ID, title and default severity from the markdown tables."""
    cat = OrderedDict()
    if not os.path.exists(path):
        return cat
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\|\s*([A-Z]{2}-\d{2}[a-z]?)\s*\|\s*([^|]+?)\s*\|\s*(🔴|🟠|🟡|🟢)", line)
        if m:
            cat[m.group(1)] = {"title": m.group(2).strip(), "severity": EMOJI_SEV[m.group(3)]}
    return cat


def misrep(f):
    return f.get("id", "")[:5] in MISREP_IDS or any(u in (f.get("policy_url") or "") for u in MISREP_URLS) \
        or "misrepresentation" in (f.get("policy") or "").lower() and f.get("severity") == "critical"


def score(findings):
    open_ = [f for f in findings if f["result"] in ("FAIL", "WARN")]
    raw = 100.0
    for f in open_:
        raw -= PENALTY[f["result"]].get(f.get("severity", "low"), 0)
    raw = max(0.0, raw)
    fails = [f for f in findings if f["result"] == "FAIL"]
    ids = {f["id"] for f in fails}
    caps = []
    if ids & {"WQ-06", "AX-09"} or any(f["id"] == "ST-05" and f.get("severity") == "critical" for f in fails):
        caps.append((10, "site down, password-protected or blocking Google"))
    if "PO-01" in ids or {"BT-02", "BT-03", "BT-04"} <= ids:
        caps.append((39, "no return policy or no contact information"))
    crit = [f for f in fails if f.get("severity") == "critical"]
    if any(misrep(f) for f in crit):
        caps.append((49, "open Critical in the Misrepresentation family"))
    elif crit:
        caps.append((64, "open Critical finding"))
    if len([f for f in fails if f.get("severity") == "high"]) >= 3:
        caps.append((79, "3 or more open High findings"))
    final = raw
    for c, _ in caps:
        final = min(final, c)
    return round(raw), round(final), caps


def bands(final, findings, coverage):
    fails = [f for f in findings if f["result"] == "FAIL"]
    crit = [f for f in fails if f.get("severity") == "critical"]
    high = [f for f in fails if f.get("severity") == "high"]
    mis_crit = [f for f in crit if misrep(f)]
    if len(crit) >= 2 or final < 50:
        ap = ("Very low", "< 15%")
    elif len(crit) == 1:
        ap = ("Low", "15–35%")
    elif final >= 85:
        ap = ("High", "75–90%")
    elif final >= 70:
        ap = ("Medium-High", "55–75%")
    else:
        ap = ("Medium", "35–55%")
    if mis_crit:
        sp = ("Very high", "> 70%")
    elif crit or len(high) >= 3:
        sp = ("High", "45–70%")
    elif high:
        sp = ("Medium", "20–45%")
    else:
        sp = ("Low", "< 20%")
    v = []
    if len(crit) >= 2 or mis_crit or final < 40:
        v.append(4)
    if len(crit) == 1 or 40 <= final < 60:
        v.append(3)
    if coverage < 80 or (60 <= final < 80 and not crit):
        v.append(2)
    if final >= 80 and not crit and len(high) <= 3 and coverage >= 80:
        v.append(1)
    if final >= 90 and not crit and len(high) <= 1 and coverage >= 90:
        v.append(0)
    names = ["YES", "LIKELY YES", "UNCERTAIN", "LIKELY NO", "NO"]
    verdict = names[max(v)] if v else "UNCERTAIN"
    return ap, sp, verdict


def sort_key(f):
    return (SEV_ORDER.get(f.get("severity"), 4), 0 if f["result"] == "FAIL" else 1, -len(f.get("urls") or []), 0 if misrep(f) else 1, f["id"])


def one_line(s, n=110):
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--crawl")
    ap.add_argument("--checklist", default=os.path.join(HERE, "..", "references", "audit-checklist.md"))
    ap.add_argument("--out-dir", default="report")
    ap.add_argument("--meta", help="JSON with extra header fields (country, language, currency, checkout_walk, mobile_render, gmc_context …)")
    ap.add_argument("--journal", help="worklog.jsonl of the audit (default: next to the first findings file)")
    a = ap.parse_args()
    import validate_audit as va
    test_mode = all(va.is_test_file(f) for f in a.files)
    if not test_mode:
        errs = va.run_gates(a.files, a.crawl, a.meta, a.journal, a.checklist)
        if errs:
            for e in errs:
                print("FAIL " + e)
            sys.exit("Report NOT written: the audit failed %d hard gate(s) (scripts/validate_audit.py). "
                     "Do the missing work; never edit the journal or invent evidence." % len(errs))
    os.makedirs(a.out_dir, exist_ok=True)
    meta, merged = {}, OrderedDict()
    for path in a.files:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        meta.update({k: v for k, v in (d.get("audit") or {}).items() if v not in (None, "")})
        for x in d.get("findings", []):
            old = merged.get(x["id"])
            # automated results for the same check: keep the worse one and both evidences;
            # anything else (the auditor's manual result) replaces what was there
            if old and str(x.get("source", "")).startswith("auto") and str(old.get("source", "")).startswith("auto"):
                worse, other = (x, old) if RANK[x["result"]] >= RANK[old["result"]] else (old, x)
                worse = dict(worse)
                worse["evidence"] = f"{worse.get('evidence', '')} | also: {other.get('evidence', '')}"[:1500]
                worse["urls"] = sorted(set((worse.get("urls") or []) + (other.get("urls") or [])))[:25]
                merged[x["id"]] = worse
            else:
                merged[x["id"]] = x
    if a.meta:
        with open(a.meta, encoding="utf-8") as f:
            meta.update(json.load(f))
    cat = load_checklist(a.checklist)
    for cid, c in cat.items():
        if cid not in merged:
            merged[cid] = {"id": cid, "area": AREAS.get(cid[:2], cid[:2])[3:], "title": c["title"], "result": "NOT_CHECKED",
                           "severity": c["severity"], "evidence": "Not recorded: no automated or manual result for this check.",
                           "urls": [], "source": "none"}
    findings = list(merged.values())
    for f in findings:
        f.setdefault("severity", cat.get(f["id"], {}).get("severity", "medium"))
        f.setdefault("urls", [])
        f.setdefault("title", cat.get(f["id"], {}).get("title", f["id"]))
        f.setdefault("area", AREAS.get(f["id"][:2], f["id"][:2])[3:])
    verified = [f for f in findings if f["result"] in ("PASS", "FAIL", "WARN")]
    nc = [f for f in findings if f["result"] == "NOT_CHECKED"]
    coverage = round(100 * len(verified) / max(1, len(verified) + len(nc)))
    raw, final, caps = score(findings)
    (apb, app), (spb, spp), verdict = bands(final, findings, coverage)
    open_ = sorted([f for f in findings if f["result"] in ("FAIL", "WARN")], key=sort_key)
    counts = Counter(f["severity"] for f in open_)
    top = open_[:20]
    quick = [f for f in open_ if f.get("effort", "quick") == "quick"]
    adv = [f for f in open_ if f.get("effort") == "advanced"]
    fam = next((f for f in open_ if f["result"] == "FAIL"), None)
    if any(f["result"] == "FAIL" and f.get("severity") == "critical" and misrep(f) for f in open_):
        fam = next(f for f in open_ if f["result"] == "FAIL" and f.get("severity") == "critical" and misrep(f))
    sus_policy = ("Misrepresentation" if fam and misrep(fam) else (fam.get("policy") or "Website needs improvement").split(">")[0].split(";")[0].strip()) if fam else "none expected"

    L = []
    w = L.append
    w(f"# Google Merchant Center Policy Audit — {meta.get('store_url', '')}\n")
    w("| | |\n|---|---|")
    w(f"| Store | {meta.get('store_url', '')} |")
    w(f"| Platform / theme | {meta.get('platform', 'unknown')} / {meta.get('theme') or 'unknown'} |")
    w(f"| Target country · language · currency | {meta.get('target_country') or meta.get('country') or 'not set'} · {meta.get('language') or 'not set'} · {meta.get('currency') or 'not set'} |")
    w(f"| Crawled | {meta.get('crawled_at', '')} · report built {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} |")
    w(f"| Pages found / audited | {meta.get('pages_found', '?')} / {meta.get('pages_audited', '?')} (orphans: {len(meta.get('orphans') or [])}) |")
    w(f"| Checks verified / not checked | {len(verified)} / {len(nc)} — coverage {coverage}% |")
    w(f"| Checkout walk · mobile render | {meta.get('checkout_walk', 'not done')} · {meta.get('mobile_render', 'not done')} |")
    w(f"| Merchant Center context | {meta.get('gmc_context', 'not provided')} |\n")
    w("> Strict manual-reviewer standard. A PASS means the requirement was seen on the live site during this audit. Anything not seen is NOT CHECKED, never assumed fine.\n")
    w("---\n\n## SECTION A — Overall Approval Score\n")
    w(f"**{final} / 100** · coverage {coverage}%\n")
    w(f"- Raw score before caps: {raw}")
    w(f"- Caps applied: {'; '.join(f'{c} ({why})' for c, why in caps) if caps else 'none'}")
    w(f"- Open findings: 🔴 {counts.get('critical', 0)} · 🟠 {counts.get('high', 0)} · 🟡 {counts.get('medium', 0)} · 🟢 {counts.get('low', 0)}\n")
    w("| Area | Pass | Fail | Warn | Not checked |\n|---|---|---|---|---|")
    by_area = defaultdict(Counter)
    for f in findings:
        by_area[f["id"][:2]][f["result"]] += 1
    for k, name in AREAS.items():
        c = by_area.get(k, Counter())
        w(f"| {name} | {c['PASS']} | {c['FAIL']} | {c['WARN']} | {c['NOT_CHECKED']} |")
    drivers = [f"{ICON[f['severity']]} {f['id']} {one_line(f['title'], 90)}" for f in open_[:3]] or ["No open findings."]
    w(f"\n## SECTION B — Likelihood of Merchant Center Approval\n\n**{apb} ({app})**\n")
    for i, d in enumerate(drivers, 1):
        w(f"{i}. {d}")
    sus = [f for f in open_ if f["result"] == "FAIL"][:3] or open_[:3]
    w(f"\n## SECTION C — Likelihood of Suspension\n\n**{spb} ({spp})** — most likely under: *{sus_policy}*\n")
    for i, f in enumerate(sus, 1):
        w(f"{i}. {ICON[f['severity']]} {f['id']} {one_line(f['title'], 90)}")
    if not sus:
        w("1. No open findings.")
    w("\n## SECTION D — Top 20 Critical Problems\n")
    w("| # | Sev | ID | Problem | Where | Policy | Fix in one line |\n|---|---|---|---|---|---|---|")
    for i, f in enumerate(top, 1):
        where = (f["urls"][0] + (f" (+{len(f['urls']) - 1})" if len(f["urls"]) > 1 else "")) if f.get("urls") else "site-wide"
        w(f"| {i} | {ICON[f['severity']]} | {f['id']} | {one_line(f['title'], 80)} ({f['result']}) | {where} | {one_line(f.get('policy') or '', 60)} | {one_line(f.get('recommendation') or 'see finding', 90)} |")
    w("\n## SECTION E — Quick Wins (under 30 minutes, no developer)\n")
    for i, f in enumerate(quick[:15], 1):
        w(f"{i}. {ICON[f['severity']]} **{f['id']}** {one_line(f['title'], 90)} — {one_line(f.get('recommendation') or 'see finding', 140)}")
    if not quick:
        w("None open.")
    w("\n## SECTION F — Advanced Improvements\n")
    for i, f in enumerate(adv[:15], 1):
        w(f"{i}. {ICON[f['severity']]} **{f['id']}** {one_line(f['title'], 90)} — {one_line(f.get('recommendation') or 'see finding', 140)}")
    if not adv:
        w("None open.")
    w(f"\n## SECTION G — Final Verdict\n\n**Would I approve this website as a Google Merchant Center reviewer? {verdict}**\n")
    w(meta.get("verdict_reasoning") or (
        "_Reasoning to be written by the auditor (SKILL.md Step 6): what a reviewer sees first, what makes them doubt the business, "
        "and what would change the answer._ Rule-based basis: "
        f"score {final}, {counts.get('critical', 0)} open Critical, {counts.get('high', 0)} open High, coverage {coverage}%."))
    w("\n---\n\n## Full findings\n")
    for k, name in AREAS.items():
        fs = sorted([f for f in findings if f["id"].startswith(k) and f["result"] in ("FAIL", "WARN")], key=sort_key)
        if not fs:
            continue
        w(f"### {name}\n")
        for f in fs:
            w(f"#### {f['id']} {f['title']}")
            w(f"- **Severity:** {ICON[f['severity']]} {f['severity'].title()} ({f['result']}) · effort: {f.get('effort', 'quick')} · source: {f.get('source', '')}")
            if f.get("urls"):
                w(f"- **Where:** {', '.join(f['urls'][:8])}" + (f" (+{len(f['urls']) - 8} more)" if len(f["urls"]) > 8 else ""))
            w(f"- **Evidence:** {f.get('evidence') or ''}")
            w(f"- **Why Google may reject it:** {f.get('why_google_may_reject') or '_to be written by the auditor_'}")
            w(f"- **Policy:** {f.get('policy') or '_to be named by the auditor_'}" + (f" — {f['policy_url']}" if f.get("policy_url") else ""))
            w(f"- **Exact recommendation:** {f.get('recommendation') or '_to be written by the auditor_'}")
            steps = f.get("fix_steps") or []
            w("- **Step-by-step fix:**" + ("" if steps else " _platform steps from references/platform-fixes.md_"))
            for j, s in enumerate(steps, 1):
                w(f"  {j}. {s}")
            w("")
    w("## Passed checks (with evidence)\n")
    for f in sorted([f for f in findings if f["result"] == "PASS"], key=lambda x: x["id"]):
        w(f"- ✅ {f['id']} {f['title']} — {one_line(f.get('evidence'), 160)}")
    w("\n## Not checked (and why)\n")
    for f in sorted(nc, key=lambda x: (SEV_ORDER.get(x["severity"], 4), x["id"])):
        w(f"- {ICON[f['severity']]} {f['id']} {f['title']} — {one_line(f.get('evidence'), 180)}")
    if test_mode:
        L.insert(0, "> TEST MODE: built from the self-test's files; the hard gates were not run. Not a real audit.\n")
    else:
        L.insert(0, "> All hard gates passed (scripts/validate_audit.py): work journal, coverage, evidence and quotes.\n")
    with open(os.path.join(a.out_dir, "audit-report.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    out = {"audit": {**meta, "score": final, "raw_score": raw, "caps": [c[1] for c in caps], "coverage": coverage,
                     "approval_likelihood": f"{apb} ({app})", "suspension_likelihood": f"{spb} ({spp})", "verdict": verdict},
           "findings": sorted(findings, key=lambda f: (list(AREAS).index(f["id"][:2]) if f["id"][:2] in AREAS else 99, f["id"]))}
    with open(os.path.join(a.out_dir, "findings.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    cols = ["id", "area", "title", "result", "severity", "effort", "urls", "evidence", "why_google_may_reject", "policy", "policy_url",
            "recommendation", "fix_steps", "source", "checked_at"]
    with open(os.path.join(a.out_dir, "findings.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        wr.writeheader()
        for f in out["findings"]:
            r = dict(f)
            r["urls"] = " ".join(f.get("urls") or [])
            r["fix_steps"] = " | ".join(f.get("fix_steps") or [])
            wr.writerow(r)
    if a.crawl:
        with open(a.crawl, encoding="utf-8") as fh:
            crawl = json.load(fh)
        orph = set(meta.get("orphans") or [])
        with open(os.path.join(a.out_dir, "page-inventory.csv"), "w", newline="", encoding="utf-8") as fh:
            wr = csv.writer(fh)
            wr.writerow(["url", "final_url", "status", "page_type", "linked_from_menu", "orphan", "in_sitemap", "audited", "title", "word_count", "notes"])
            for p in crawl.get("pages", []):
                src = p.get("sources", [])
                wr.writerow([p["url"], p.get("final_url"), p.get("status"), p.get("page_type"),
                             any(s in ("link:footer", "link:header", "link:nav") for s in src), p["url"] in orph, p.get("in_sitemap"),
                             "yes", p.get("title", ""), p.get("word_count", ""),
                             p.get("error") or ("probed path, does not exist" if (p.get("status") or 0) >= 400 and src == ["probe"] else "")])
            for u in crawl.get("found_not_fetched", []):
                wr.writerow([u, "", "", "", "", "", "", "no (over page cap)", "", "", "found, not audited"])
    print(f"score {final}/100 (raw {raw}), coverage {coverage}%, approval {apb}, suspension {spb}, verdict {verdict} -> {a.out_dir}/")


if __name__ == "__main__":
    main()
