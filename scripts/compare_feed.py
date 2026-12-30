#!/usr/bin/env python3
"""Compare a product feed with the store's landing pages (LP-01 to LP-05).

Usage:
    python3 scripts/compare_feed.py FEED crawl.json [--fetch] [--out feed-vs-landing.csv]
        [--findings findings.feed.json] [--max 300]

FEED is a Merchant Center export or a feed file: CSV, TSV or XML (RSS 2.0 /
Atom with the g: namespace). Columns/elements used: id, title, link,
price, sale_price, availability, gtin, mpn, brand, condition, image_link,
item_group_id. Prices like "24.99 GBP" are split into amount and currency.

Each feed item is matched to a crawled page by its link (path and variant);
with --fetch, links that were not crawled are fetched (read-only, polite).
Writes one row per item to feed-vs-landing.csv and LP-* findings to a JSON
file that build_report.py can merge.
Python 3.8+, no dependencies.
"""
import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_checks import offers_of, norm_price, gtin_ok  # noqa: E402

FIELDS = ["id", "title", "link", "price", "sale_price", "availability", "gtin", "mpn", "brand", "condition",
          "image_link", "item_group_id"]


def read_feed(path):
    with open(path, "rb") as f:
        raw = f.read()
    txt = raw.decode("utf-8-sig", "replace")
    if txt.lstrip().startswith("<"):
        root = ET.fromstring(raw)
        items = []
        for el in root.iter():
            tag = el.tag.split("}")[-1]
            if tag in ("item", "entry"):
                rec = {}
                for ch in el:
                    k = ch.tag.split("}")[-1]
                    if k == "link" and not (ch.text or "").strip():
                        k_val = ch.attrib.get("href", "")
                    else:
                        k_val = (ch.text or "").strip()
                    rec.setdefault(k, k_val)
                items.append(rec)
        return items
    delim = "\t" if txt.split("\n", 1)[0].count("\t") > txt.split("\n", 1)[0].count(",") else ","
    rows = list(csv.DictReader(txt.splitlines(), delimiter=delim))
    out = []
    for r in rows:
        out.append({re.sub(r"^g:", "", (k or "").strip().lower().replace(" ", "_")): (v or "").strip() for k, v in r.items()})
    return out


def split_price(v):
    if not v:
        return None, None
    m = re.match(r"\s*([\d.,]+)\s*([A-Za-z]{3})?", v)
    if not m:
        return None, None
    return norm_price(m.group(1)), (m.group(2) or "").upper() or None


def key(url):
    p = urllib.parse.urlparse(url or "")
    q = dict(urllib.parse.parse_qsl(p.query))
    return p.path.rstrip("/").lower(), q.get("variant") or q.get("attribute_pa_color") or ""


def page_values(page, variant=""):
    offers = [o for j in page.get("jsonld", []) if "Product" in str(j.get("@type")) for o in offers_of(j)]
    for j in page.get("jsonld", []):
        if "ProductGroup" in str(j.get("@type")):
            for v in (j.get("hasVariant") or []):
                if isinstance(v, dict):
                    offers.extend(offers_of(v))
    chosen = offers
    if variant:
        vo = [o for o in offers if variant in str(o.get("url", "")) or variant == str(o.get("sku", ""))]
        chosen = vo or offers
    prices = sorted({norm_price(o.get("price") or o.get("lowPrice")) for o in chosen} - {None})
    cur = sorted({str(o.get("priceCurrency") or "").upper() for o in chosen} - {""})
    av = sorted({str(o.get("availability") or "").rsplit("/", 1)[-1].lower() for o in chosen} - {""})
    gt = sorted({str(o.get("gtin13") or o.get("gtin") or o.get("gtin12") or o.get("gtin14") or o.get("gtin8") or "") for o in chosen} - {""})
    vis = sorted({norm_price(re.sub(r"[^\d.,]", "", v)) for v in page.get("visible_prices", [])} - {None})
    title = (page.get("h1") or [page.get("title", "")])[0] if (page.get("h1") or page.get("title")) else ""
    return {"schema_prices": prices, "currency": cur, "availability": av, "gtin": gt, "visible": vis, "title": title}


def avail_norm(v):
    v = (v or "").lower().replace(" ", "_")
    if v in ("in_stock", "instock", "limitedavailability", "onlineonly", "in stock"):
        return "in_stock"
    if v in ("out_of_stock", "outofstock", "soldout", "discontinued"):
        return "out_of_stock"
    if v in ("preorder", "backorder"):
        return v
    return v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("feed")
    ap.add_argument("crawl")
    ap.add_argument("--fetch", action="store_true", help="fetch feed links that were not crawled")
    ap.add_argument("--out", default="feed-vs-landing.csv")
    ap.add_argument("--findings", default="findings.feed.json")
    ap.add_argument("--max", type=int, default=300)
    a = ap.parse_args()
    items = read_feed(a.feed)[: a.max]
    with open(a.crawl, encoding="utf-8") as f:
        crawl = json.load(f)
    pages = {}
    for p in crawl.get("pages", []):
        for u in (p["url"], p.get("final_url")):
            if u:
                pages.setdefault(key(u)[0], p)
    crawler = None
    if a.fetch:
        from crawl_site import Crawler
        crawler = Crawler(crawl.get("store_url"), delay=0.8, probe=False, bot_compare=False)
    rows, f_price, f_avail, f_link, f_cur, f_title = [], [], [], [], [], []
    for it in items:
        link = it.get("link", "")
        path, var = key(link)
        page = pages.get(path)
        if page is None and crawler and link:
            page = crawler.process(link)
            pages[path] = page
        fp, fc = split_price(it.get("sale_price") or it.get("price"))
        row = {"id": it.get("id"), "title": it.get("title", "")[:120], "feed_link": link,
               "feed_price": fp, "feed_currency": fc, "feed_availability": avail_norm(it.get("availability")),
               "feed_gtin": it.get("gtin", "")}
        if page is None:
            row.update({"landing_status": "not crawled", "result": "NOT_CHECKED", "notes": "Run with --fetch or crawl more pages."})
            rows.append(row)
            continue
        st = page.get("status")
        row["landing_status"] = f"{st} → {page.get('final_url')}" if page.get("redirected") else str(st)
        if not st or st >= 400 or page.get("page_type") != "product":
            row.update({"result": "FAIL", "notes": f"Link does not open a product page (status {st}, type {page.get('page_type')})."})
            f_link.append(link)
            rows.append(row)
            continue
        v = page_values(page, var)
        # the feed price must equal the markup price AND appear on the page (where each exists)
        pm = None
        if fp and (v["schema_prices"] or v["visible"]):
            pm = (fp in v["schema_prices"] if v["schema_prices"] else True) and (fp in v["visible"] if v["visible"] else True)
        cm = (fc in v["currency"]) if fc and v["currency"] else None
        am = (avail_norm(v["availability"][0]) == row["feed_availability"]) if v["availability"] and row["feed_availability"] else None
        tm = None
        if it.get("title") and v["title"]:
            a_ = set(re.findall(r"\w+", it["title"].lower()))
            b_ = set(re.findall(r"\w+", v["title"].lower()))
            tm = len(a_ & b_) / max(1, len(a_)) >= 0.5
        row.update({"page_price": "|".join(v["visible"][:4]), "schema_price": "|".join(v["schema_prices"][:4]),
                    "price_match": pm, "page_currency": "|".join(v["currency"]), "currency_match": cm,
                    "page_availability": "|".join(v["availability"]), "availability_match": am,
                    "page_gtin": "|".join(v["gtin"]), "title_match": tm})
        bad = [n for n, ok in (("price", pm), ("currency", cm), ("availability", am)) if ok is False]
        g = re.sub(r"\D", "", it.get("gtin", ""))
        if g and not gtin_ok(g):
            bad.append("invalid GTIN in feed")
        row["result"] = "FAIL" if bad else ("PASS" if pm else "WARN")
        row["notes"] = ", ".join(bad) if bad else ("" if pm else "price not found on page/markup")
        if pm is False:
            f_price.append(f"{link}: feed {fp} vs page {row['page_price'] or row['schema_price']}")
        if am is False:
            f_avail.append(f"{link}: feed {row['feed_availability']} vs page {row['page_availability']}")
        if cm is False:
            f_cur.append(f"{link}: feed {fc} vs page {row['page_currency']}")
        if tm is False:
            f_title.append(f"{link}: '{it.get('title', '')[:50]}' vs '{v['title'][:50]}'")
        rows.append(row)
    cols = ["id", "title", "feed_link", "landing_status", "feed_price", "page_price", "schema_price", "price_match", "feed_currency",
            "page_currency", "currency_match", "feed_availability", "page_availability", "availability_match", "feed_gtin", "page_gtin",
            "title_match", "result", "notes"]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    checked = [r for r in rows if r["result"] != "NOT_CHECKED"]
    pol = "https://support.google.com/merchants/answer/4752265"

    def f(id_, title, lst, sev, why, rec):
        return {"id": id_, "area": "Landing page", "title": (f"{title}: {len(lst)} of {len(checked)} feed items" if lst else title + ": all matched"),
                "result": "FAIL" if lst else ("PASS" if checked else "NOT_CHECKED"), "severity": sev, "effort": "advanced",
                "urls": [x.split(": ")[0] for x in lst][:25], "evidence": "; ".join(lst[:6]) or f"{len(checked)} feed items compared.",
                "why_google_may_reject": why if lst else "", "policy": "Landing page requirements", "policy_url": pol,
                "recommendation": rec if lst else "", "fix_steps": [], "source": "auto:feed", "checked_at": now}
    findings = [
        f("LP-01", "Feed price vs landing page", f_price, "critical", "Google compares the feed price with the page; mismatches disapprove items and repeated ones trigger misrepresentation review.", "Resync the feed from the store; make the theme markup use the price the shopper pays."),
        f("LP-02", "Feed availability vs landing page", f_avail, "critical", "Items shown in stock in ads but sold out on the page are disapproved.", "Sync inventory; let the channel app update availability."),
        f("LP-03", "Feed link opens the product", f_link, "critical", "A link to a 404, the homepage or a collection fails the landing page rules.", "Fix the links in the feed (handles changed?) or add redirects."),
        f("LP-05", "Feed currency vs landing page", f_cur, "high", "The landing page must show the feed currency.", "Use the market currency for the feed's country."),
        f("PP-01b", "Feed title vs page title", f_title, "medium", "Very different titles suggest the wrong product or an old feed.", "Resync titles."),
    ]
    with open(a.findings, "w", encoding="utf-8") as fh:
        json.dump({"findings": findings}, fh, ensure_ascii=False, indent=1)
    from collections import Counter
    c = Counter(r["result"] for r in rows)
    print(f"{len(rows)} feed items: " + ", ".join(f"{k} {v}" for k, v in c.most_common()) + f" -> {a.out}, {a.findings}")


if __name__ == "__main__":
    main()
