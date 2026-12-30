#!/usr/bin/env python3
"""Hard gates for a GMC policy audit: no report until the audit was really done.

Usage:
    python3 scripts/validate_audit.py findings.auto.json [findings.feed.json] manual.json \
        --crawl crawl.json --meta meta.json [--journal worklog.jsonl]

The journal defaults to worklog.jsonl next to the first findings file.
build_report.py runs the same gates and writes nothing until they pass.

Gates (SKILL.md section 0):
  A1 work journal (scripts/worklog.py) sound and finished; every phase floor, 3 minutes per product page
     reviewed by hand, run floor of max(2 hours, sum of phase floors); audit times match the journal
  A2 live policy refresh: 8+ Google policy pages opened in P0; every URL in audit.policies_rechecked opened
  A3 every check in references/audit-checklist.md has a result; NOT_CHECKED at most 10% and each with a reason;
     the [must] checks are never NOT_CHECKED
  A4 checks that need human eyes (Add to Cart, real reviews, mobile, checkout, About quality …) have a manual result
  A5 every manual result names the URL(s) looked at, a time that matches the journal page, and real evidence
  A6 every FAIL / WARN has all eight parts (severity, URLs, evidence, why, policy + URL, recommendation, 2+ fix steps, effort)
  A7 every manual FAIL / WARN carries the exact quote, found on the crawled page or a saved page snapshot
  A8 a manual result better than the automated one (auto FAIL -> manual PASS) needs override_reason and a saved page
  A9 every key page the crawl found (home, about, contact, FAQ, every policy, track order, cart, search, 3 collections)
     was opened in the journal; 10 product pages (or all, if fewer) reviewed in their own work window
  A10 checkout walk and mobile render logged (cart + checkout pages, 6+ mobile pages) unless the owner said no checkout walk
  A11 the crawl ran inside this audit
"""
import argparse
import json
import os
import re
import sys
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worklog as wl  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS_OUT = os.path.realpath(os.path.join(HERE, "..", "tests", "out"))
RANK = {"PASS": 0, "NOT_CHECKED": 1, "WARN": 2, "FAIL": 3}
SEVERITIES = ("critical", "high", "medium", "low")
MAX_NOT_CHECKED = 0.10
MIN_POLICY_PAGES = 8
MIN_PRODUCTS = 10
MIN_MOBILE_PAGES = 6
TOLERANCE_MIN = 3.0
MUST = {"BT-01", "BT-02", "BT-04", "BT-08", "PO-01", "PO-02", "PO-05", "PO-10", "PO-13", "PO-15", "PO-16", "PO-19",
        "PO-20", "PP-03", "PP-07", "PP-08", "PP-09", "PP-10", "PP-15", "PP-17", "PP-18", "PP-19", "LP-07", "LP-10",
        "TS-01", "TS-04", "TS-07", "WQ-01", "WQ-03", "WQ-06", "DR-01", "DR-08", "ST-05", "ST-07", "FT-01", "FT-02",
        "FT-03", "FT-04", "FT-05", "FT-12", "AX-04", "AX-09", "AX-12"}
MANUAL_REQUIRED = {"BT-08", "PO-19", "PP-04", "PP-06", "PP-15", "PP-17", "LP-07", "LP-08", "TS-04", "TS-05", "DR-06",
                   "WQ-14", "AX-07", "AX-11"}
KEY_TYPES = ("homepage", "about", "contact", "faq", "returns", "shipping", "privacy", "terms", "cancellation", "payment",
             "track_order", "cart", "search", "legal")


def is_test_file(path):
    return bool(path) and os.path.realpath(path).startswith(TESTS_OUT + os.sep)


def load_checklist(path):
    cat = OrderedDict()
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            m = re.match(r"\|\s*([A-Z]{2}-\d{2}[a-z]?)\s*\|\s*([^|]+?)\s*\|\s*(🔴|🟠|🟡|🟢)", line)
            if m:
                cat[m.group(1)] = m.group(2).strip()
    return cat


def merge(files):
    """Same merge rule as build_report.py: auto+auto keeps the worse, anything else replaces."""
    meta, merged, autos = {}, OrderedDict(), {}
    for path in files:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        meta.update({k: v for k, v in (d.get("audit") or {}).items() if v not in (None, "")})
        for x in d.get("findings", []):
            is_auto = str(x.get("source", "")).startswith("auto")
            if is_auto:
                old = autos.get(x["id"])
                autos[x["id"]] = x if not old or RANK[x["result"]] >= RANK[old["result"]] else old
            old = merged.get(x["id"])
            if old and is_auto and str(old.get("source", "")).startswith("auto"):
                merged[x["id"]] = x if RANK[x["result"]] >= RANK[old["result"]] else old
            else:
                merged[x["id"]] = x
    return meta, merged, autos


def run_gates(files, crawl_path=None, meta_path=None, journal=None, checklist=None):
    """Return a list of failure strings (empty = the audit may be reported)."""
    errs = []
    meta, merged, autos = merge(files)
    if meta_path:
        with open(meta_path, encoding="utf-8") as fh:
            meta.update(json.load(fh))
    crawl = {}
    if crawl_path and os.path.exists(crawl_path):
        with open(crawl_path, encoding="utf-8") as fh:
            crawl = json.load(fh)
    else:
        errs.append("A9 crawl: crawl.json is required (--crawl) so page coverage can be checked")
    pages = crawl.get("pages", [])
    products = [p for p in pages if p.get("page_type") == "product" and (p.get("status") or 0) < 400]
    need_items = min(MIN_PRODUCTS, len(products)) if products else 1

    # A1 journal
    jpath = journal or os.path.join(os.path.dirname(os.path.abspath(files[0])), "worklog.jsonl")
    prof = wl.load_profile()
    entries = wl.read_journal(jpath)
    st = wl.state(entries) if entries and "_bad_line" not in entries[-1] else None
    declared = st["items_declared"] if st else 0
    jerrs, _ = wl.verify(jpath, prof, items=max(declared, need_items))
    errs += ["A1 " + e for e in jerrs]
    if st is None:
        return errs
    snaps = wl.snapshot_texts(jpath, entries)
    for key, ent in (("started_at", st["started"]), ("finished_at", st["finished"])):
        t = wl.parse_time(meta.get(key))
        if ent is None or t is None or abs(wl.minutes_between(wl.parse_time(ent["at"]), t)) > 2:
            errs.append("A1 journal: audit.%s (%s) does not match the journal (%s)"
                        % (key, meta.get(key), ent["at"] if ent else "not finished"))
    if declared < need_items:
        errs.append("A9 products: the journal declared %d product pages; review at least %d" % (declared, need_items))
    opened = {wl.norm_url(p.get("url")) for p in st["pages"]}

    # A2 live policy refresh
    p0 = [p for p in st["pages"] if p.get("phase") == "P0" and "support.google.com" in p.get("url", "")]
    if len({wl.norm_url(p["url"]) for p in p0}) < MIN_POLICY_PAGES:
        errs.append("A2 policies: %d Google policy pages re-read in P0 (need %d)" % (len(p0), MIN_POLICY_PAGES))
    for u in meta.get("policies_rechecked") or []:
        if wl.norm_url(u) not in opened:
            errs.append("A2 policies: %s is listed as re-checked but was never opened in the journal" % u)
            break

    # A3 coverage
    cat = load_checklist(checklist or os.path.join(HERE, "..", "references", "audit-checklist.md"))
    results = {cid: merged.get(cid) for cid in cat}
    missing = [cid for cid, f in results.items() if not f]
    nc = [cid for cid, f in results.items() if f and f.get("result") == "NOT_CHECKED"]
    if len(missing) + len(nc) > MAX_NOT_CHECKED * max(len(cat), 1):
        errs.append("A3 coverage: %d of %d checks not recorded or NOT_CHECKED (max %d%%)"
                    % (len(missing) + len(nc), len(cat), int(MAX_NOT_CHECKED * 100)))
    gmc_given = bool(str(meta.get("gmc_context", "")).strip())
    for cid in sorted(MUST):
        f = results.get(cid)
        if cid in cat and (not f or f.get("result") == "NOT_CHECKED"):
            errs.append("A3 coverage: [must] check %s (%s) is not checked" % (cid, cat[cid][:60]))
    for cid in nc:
        if len(str(results[cid].get("evidence", "")).strip()) < 20 and not (cid.startswith("AX-0") and not gmc_given):
            errs.append("A3 coverage: %s is NOT_CHECKED without a reason" % cid)

    # A4-A8 per finding
    for cid, f in merged.items():
        res, manual = f.get("result"), not str(f.get("source", "")).startswith("auto")
        if res not in RANK:
            errs.append("A6 %s: result '%s' is not PASS / FAIL / WARN / NOT_CHECKED" % (cid, res))
            continue
        if manual and res != "NOT_CHECKED":
            urls = [u for u in f.get("urls") or [] if str(u).startswith("http")]
            if not urls:
                errs.append("A5 %s: manual result without the URL(s) you looked at" % cid)
            elif not any(wl.norm_url(u) in opened for u in urls):
                errs.append("A5 %s: none of its URLs was opened in the journal" % cid)
            elif not any(wl.match_page(st, u, f.get("checked_at"), tolerance_min=TOLERANCE_MIN) for u in urls):
                errs.append("A5 %s: checked_at %s doesn't match a journal visit to its URLs" % (cid, f.get("checked_at")))
            if len(str(f.get("evidence", "")).strip()) < 40:
                errs.append("A5 %s: evidence must say what you saw (40+ characters)" % cid)
        if res in ("FAIL", "WARN"):
            parts = {"severity": f.get("severity") in SEVERITIES, "urls": bool(f.get("urls")),
                     "evidence": len(str(f.get("evidence", ""))) >= 40,
                     "why_google_may_reject": len(str(f.get("why_google_may_reject", ""))) >= 30,
                     "policy": bool(str(f.get("policy", "")).strip()),
                     "policy_url": bool(re.match(r"https://(support|developers)\.google\.com/", str(f.get("policy_url", "")))),
                     "recommendation": len(str(f.get("recommendation", ""))) >= 30,
                     "fix_steps": len(f.get("fix_steps") or []) >= 2,
                     "effort": f.get("effort") in ("quick", "advanced")}
            lack = [k for k, ok in parts.items() if not ok]
            if lack:
                errs.append("A6 %s: %s finding is missing %s" % (cid, res, ", ".join(lack)))
            if manual:
                q = str(f.get("quote", "")).strip()
                texts = [wl.norm_text(p.get("text", "") + " " + p.get("footer_text", "")) for p in pages
                         if wl.norm_url(p.get("url")) in {wl.norm_url(u) for u in f.get("urls") or []}]
                texts += [t for u in f.get("urls") or [] for t in snaps.get(wl.norm_url(u), [])]
                if f.get("quote_kind") == "absence":
                    if len(str(f.get("searched", "")).strip()) < 20:
                        errs.append("A7 %s: a missing-element finding needs 'searched' (where you looked)" % cid)
                elif not q:
                    errs.append("A7 %s: manual %s without the exact quote (or quote_kind 'absence' + searched)" % (cid, res))
                elif not wl.quote_found(q, texts):
                    errs.append("A7 %s: quote '%s' is not on the crawled or saved page of its URLs" % (cid, q[:60]))
        a = autos.get(cid)
        if manual and a and a["result"] in ("FAIL", "WARN") and RANK[a["result"]] > RANK.get(res, 0) and res != "NOT_CHECKED":
            if len(str(f.get("override_reason", "")).strip()) < 30:
                errs.append("A8 %s: manual %s overrides the automated %s without override_reason" % (cid, res, a["result"]))
            elif not any(wl.norm_url(u) in snaps for u in f.get("urls") or []):
                errs.append("A8 %s: overriding the automated %s needs a saved snapshot of the page" % (cid, a["result"]))
    for cid in sorted(MANUAL_REQUIRED):
        f = merged.get(cid)
        if cid in cat and f and str(f.get("source", "")).startswith("auto") and f.get("result") != "NOT_CHECKED":
            errs.append("A4 %s: needs your own manual check (the script can't see it): add a manual result" % cid)

    # A9 key pages and products
    by_type = {}
    for p in pages:
        if (p.get("status") or 0) < 400 and p.get("page_type"):
            by_type.setdefault(p["page_type"], []).append(p)
    for t in KEY_TYPES:
        for p in by_type.get(t, [])[:3]:
            if wl.norm_url(p["url"]) not in opened and wl.norm_url(p.get("final_url")) not in opened:
                errs.append("A9 pages: %s page %s was never opened by you in the journal" % (t, p["url"]))
    cols = by_type.get("collection", [])
    if cols and sum(1 for p in cols if wl.norm_url(p["url"]) in opened) < min(3, len(cols)):
        errs.append("A9 pages: open at least %d collection pages yourself" % min(3, len(cols)))
    product_urls = {wl.norm_url(p["url"]) for p in products}
    reviewed = [k for k, w in st["items"].items()
                if any(wl.norm_url(x.get("url")) in product_urls for x in st["pages"] if x.get("item") == k)]
    if products and len(reviewed) < need_items:
        errs.append("A9 products: %d product pages reviewed in their own work window (need %d)" % (len(reviewed), need_items))

    # A10 checkout and mobile
    p5 = [p for p in st["pages"] if p.get("phase") == "P5"]
    no_walk = str(meta.get("checkout_walk", "")).lower().startswith(("no", "false", "skipped by owner"))
    if not no_walk and sum(1 for p in p5 if (p.get("tag") or "") == "checkout") < 2:
        errs.append("A10 checkout: log the cart and checkout pages (--tag checkout) in P5, or record checkout_walk: no "
                    "(owner's choice)")
    if sum(1 for p in p5 if (p.get("tag") or "") == "mobile") < MIN_MOBILE_PAGES:
        errs.append("A10 mobile: %d pages rendered on mobile logged (--tag mobile); need %d"
                    % (sum(1 for p in p5 if (p.get("tag") or "") == "mobile"), MIN_MOBILE_PAGES))

    # A11 crawl inside the audit
    ct = wl.parse_time(crawl.get("crawled_at"))
    if crawl and (ct is None or (st["started"] and ct < wl.parse_time(st["started"]["at"]))
                  or (st["finished"] and ct > wl.parse_time(st["finished"]["at"]))):
        errs.append("A11 crawl: crawl.json (%s) was not made during this audit" % crawl.get("crawled_at"))
    return errs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--crawl")
    ap.add_argument("--meta")
    ap.add_argument("--journal")
    a = ap.parse_args()
    errs = run_gates(a.files, a.crawl, a.meta, a.journal)
    for e in errs:
        print("FAIL " + e)
    if errs:
        print("Result: FAIL (%d). Do the missing audit work; never edit the journal or invent evidence." % len(errs))
        sys.exit(1)
    print("Result: PASS")


if __name__ == "__main__":
    main()
