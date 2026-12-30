#!/usr/bin/env python3
"""Offline end-to-end test: a small mock Shopify-like store with known problems.

Usage:
    python3 tests/run_test.py

Starts a local HTTP server on 127.0.0.1, crawls it with crawl_site.py, runs
audit_checks.py, compare_feed.py and build_report.py, and checks that the
planted problems are found (placeholder text, missing address, no return
shipping info, fake discounts, price mismatch, broken footer link …) and
that the verdict is NO. Output goes to tests/out/.
"""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out")

FOOTER = """<footer class="site-footer"><ul>
<li><a href="/policies/refund-policy">Refund policy</a></li><li><a href="/policies/privacy-policy">Privacy</a></li>
<li><a href="/pages/contact">Contact</a></li><li><a href="/pages/about-us">About us</a></li>
<li><a href="/pages/faq">FAQ</a></li><li><a href="/pages/old-page">Old page</a></li></ul>
<p>support@gmail.com</p><a href="https://facebook.com/shopify">Facebook</a><p>&copy; 2021 Trendy Deals Store</p>
<img src="/img/norton-secured.png" alt="Norton secured"></footer>"""


def page(title, body, jsonld=None, h1=None):
    ld = f'<script type="application/ld+json">{json.dumps(jsonld)}</script>' if jsonld else ""
    return f"""<!doctype html><html lang="en"><head><title>{title}</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><link rel="canonical" href="{{CANON}}">
<script src="https://cdn.shopify.com/s/files/app.js"></script>{ld}</head><body>
<header class="site-header"><nav><a href="/">Home</a><a href="/collections/all">Shop</a></nav></header>
<main><h1>{h1 or title}</h1>{body}</main>{FOOTER}</body></html>"""


PRODUCTS = [
    {"handle": "blue-runner-rug", "title": "Blue Runner Rug", "vendor": "AliExpress", "product_type": "Rugs",
     "body_html": "<p>Brand Name: NoEnName_Null. Origin: Mainland China. Package include: 1 x rug. Cures back pain instantly.</p>",
     "images": [{"src": "https://ae01.alicdn.com/kf/H7d8f.jpg", "alt": "", "width": 400, "height": 400}],
     "variants": [{"id": 1, "title": "Default", "sku": "RUG-1", "price": "29.99", "compare_at_price": "99.99", "available": True, "barcode": "1234567890123"}]},
    {"handle": "oak-floor-tile", "title": "Oak Floor Tile", "vendor": "AliExpress", "product_type": "Flooring",
     "body_html": "<p>Brand Name: NoEnName_Null. Origin: Mainland China. Package include: 1 x rug. Cures back pain instantly.</p>",
     "images": [], "variants": [{"id": 2, "title": "Default", "sku": "RUG-1", "price": "19.00", "compare_at_price": "79.00", "available": True, "barcode": ""}]},
]


def product_html(p):
    v = p["variants"][0]
    ld = {"@context": "https://schema.org", "@type": "Product", "name": p["title"],
          "offers": {"@type": "Offer", "price": "24.99" if p["handle"] == "blue-runner-rug" else v["price"], "priceCurrency": "USD",
                     "availability": "https://schema.org/InStock"}}
    body = (f"<p class='price'>${v['price']}</p><p>23 people are viewing this right now! Hurry, only 2 left.</p>"
            f"<p>Fast shipping, delivered in 3-5 days.</p>{p['body_html']}<button name='add'>Add to cart</button>"
            f"<p>Good seller, fast shipping to Brazil, recommend the seller.</p>")
    return page(p["title"] + " – Trendy Deals", body, ld)


ROUTES = {
    "/": page("Trendy Deals Store", "<h2>Image with text</h2><p>Pair text with an image to focus on your chosen product.</p>"
          "<a href='/products/blue-runner-rug'>Rug</a><a href='/products/oak-floor-tile'>Tile</a><a href='/pages/shipping'>Shipping</a>"),
    "/pages/about-us": page("About us", "<p>We are passionate about bringing you the best quality products. Customer satisfaction is our top priority.</p>"),
    "/pages/contact": page("Contact", "<p>Write to us any time.</p><form><input name='email'><input type='submit' value='Send'></form>"),
    "/pages/faq": page("FAQ", "<p>Lorem ipsum dolor sit amet. You can return items for a 14 days money-back guarantee.</p>"),
    "/pages/shipping": page("Shipping", "<p>Orders are processed within 3 days. Delivery takes 15-30 business days. Free shipping on all orders. "
                            "We ship worldwide. " + "Details about our shipping. " * 30 + "</p>"),
    "/policies/refund-policy": page("Refund policy", "<p>You can return items within 30 days of purchase. Contact [store name] for details. "
                                    + "Items must be unused. " * 40 + "</p>"),
    "/policies/privacy-policy": page("Privacy policy", "<p>" + "We collect your data to process orders. " * 40 + "</p>"),
    "/collections/all": page("All products", "<a href='/products/blue-runner-rug'>Rug</a><a href='/products/oak-floor-tile'>Tile</a>"),
    "/search": page("Search", "<p>Results</p>"),
    "/cart": page("Cart", "<p>Your cart is empty</p>"),
    "/robots.txt": "User-agent: *\nDisallow: /checkout\nSitemap: {BASE}/sitemap.xml\n",
    "/sitemap.xml": "<?xml version='1.0'?><urlset><url><loc>{BASE}/</loc></url><url><loc>{BASE}/products/blue-runner-rug</loc></url>"
                    "<url><loc>{BASE}/pages/warranty-terms</loc></url></urlset>",
    "/pages/warranty-terms": page("Warranty terms", "<p>" + "Our warranty covers manufacturing defects. " * 10 + "</p>"),
    "/collections.json": json.dumps({"collections": [{"handle": "all", "title": "All", "products_count": 2},
                                                     {"handle": "summer", "title": "Summer", "products_count": 0}]}),
}
for p in PRODUCTS:
    ROUTES["/products/" + p["handle"]] = product_html(p)


CLEAN_FOOTER = """<footer class="site-footer"><ul>
<li><a href="/policies/refund-policy">Refund policy</a></li><li><a href="/policies/shipping-policy">Shipping policy</a></li>
<li><a href="/policies/privacy-policy">Privacy policy</a></li><li><a href="/policies/terms-of-service">Terms of service</a></li>
<li><a href="/pages/contact">Contact</a></li><li><a href="/pages/about-us">About us</a></li><li><a href="/pages/faq">FAQ</a></li></ul>
<p>Oak &amp; Grain Flooring Ltd, 14 Mill Lane, Leeds LS1 4AB, United Kingdom</p>
<p><a href="mailto:hello@oakandgrain.co.uk">hello@oakandgrain.co.uk</a> · <a href="tel:+441130000000">+44 113 000 0000</a></p>
<p>&copy; 2026 Oak &amp; Grain Flooring Ltd</p></footer>"""
CLEAN_POL = {
 "/policies/refund-policy": "You can return any unused item within 30 days of delivery. To start a return, email hello@oakandgrain.co.uk with your order number and we reply within one business day. Returns are free: we email you a prepaid return label for UK addresses. There is no restocking fee. Items must be unused and in the original packaging. If an item arrives damaged or defective, send us a photo within 14 days and we replace it or refund you in full, including delivery. Refunds go back to your original payment method within 5 business days of the return reaching our Leeds warehouse. You can also exchange an item for a different colour. ",
 "/policies/shipping-policy": "We ship from our warehouse in Leeds, United Kingdom, to addresses in the United Kingdom. Orders are processed within 1-2 business days. Delivery time is 2-4 business days with DPD; you get a tracking link by email. Shipping costs £6.95, and shipping is free on orders over £150. Prices include VAT; there are no customs duties for UK deliveries. If a parcel is lost or late, contact us and we resend it. ",
 "/policies/privacy-policy": "Oak & Grain Flooring Ltd collects your name, email, address and payment details to process orders. We use cookies for the basket and, with your consent, for analytics. We share data only with our payment provider and courier. You can ask to see or delete your data by emailing hello@oakandgrain.co.uk. ",
 "/policies/terms-of-service": "These terms apply to orders from Oak & Grain Flooring Ltd, company number 01234567, 14 Mill Lane, Leeds LS1 4AB. Prices are shown in GBP including VAT. You can cancel an order before it ships by emailing us. These terms are governed by the law of England and Wales. We accept Visa, Mastercard and PayPal. ",
}
CLEAN_PRODUCTS = [
    {"handle": "natural-oak-engineered-flooring", "title": "Natural Oak Engineered Wood Flooring 14mm", "vendor": "Oak & Grain", "product_type": "Flooring",
     "body_html": "<p>Engineered oak boards with a 3mm real oak top layer on a birch plywood core, brushed and matt lacquered. Each pack covers 1.98 square metres and holds 8 boards of 1200 x 190 mm. The click joint lets you float the floor over underlay without glue, and the boards suit underfloor heating up to 27 degrees. Sand and refinish the wear layer once. Clean with a damp mop and a wood floor cleaner.</p>",
     "images": [{"src": "/img/natural-oak-engineered-flooring-1.webp", "alt": "Natural oak engineered flooring in a living room", "width": 1600, "height": 1600}],
     "variants": [{"id": 11, "title": "Per pack", "sku": "OG-FLR-001", "price": "64.00", "compare_at_price": None, "available": True, "barcode": "5012345678900"}]},
    {"handle": "smoked-oak-herringbone", "title": "Smoked Oak Herringbone Parquet 15mm", "vendor": "Oak & Grain", "product_type": "Flooring",
     "body_html": "<p>Herringbone blocks in smoked oak with a deep brown tone that comes from fuming, not stain. Blocks measure 600 x 120 mm with a 4mm wear layer and tongue and groove edges for glue-down fitting over a level screed. Each pack covers 0.86 square metres. We recommend ordering ten percent extra for cutting. Oiled finish that you can refresh with maintenance oil every year or two.</p>",
     "images": [{"src": "/img/smoked-oak-herringbone-1.webp", "alt": "Smoked oak herringbone parquet floor", "width": 1600, "height": 1600}],
     "variants": [{"id": 12, "title": "Per pack", "sku": "OG-FLR-002", "price": "58.50", "compare_at_price": None, "available": True, "barcode": ""}]},
]


def clean_page(title, body, jsonld=None):
    return page(title, body, jsonld).replace(FOOTER, CLEAN_FOOTER).replace("{CANON}", "{CANON}")


def clean_routes():
    org = {"@context": "https://schema.org", "@type": "OnlineStore", "name": "Oak & Grain Flooring Ltd", "url": "/",
           "address": {"@type": "PostalAddress", "streetAddress": "14 Mill Lane", "addressLocality": "Leeds", "postalCode": "LS1 4AB", "addressCountry": "GB"}}
    r = {"/": clean_page("Oak & Grain Flooring", "<p>Real wood floors chosen and stocked in Leeds.</p>" +
                         "".join(f"<a href='/products/{p['handle']}'>{p['title']}</a>" for p in CLEAN_PRODUCTS), org),
         "/pages/about-us": clean_page("About us", "<p>Oak &amp; Grain was started in 2019 by Sam Patel, a floor fitter from Leeds. " +
                                       "We stock engineered and solid oak from two mills we visit every year and sell it from our Mill Lane warehouse. " * 4 + "</p>"),
         "/pages/contact": clean_page("Contact", "<p>Email hello@oakandgrain.co.uk or call +44 113 000 0000, Monday to Friday 9am to 5pm. Visit us at 14 Mill Lane, Leeds LS1 4AB.</p><form><input name='email'><input type='submit' value='Send'></form>"),
         "/pages/faq": clean_page("FAQ", "<p>How long is delivery? 2-4 business days. Can I return flooring? Yes, unused packs within 30 days of delivery, free.</p>"),
         "/pages/track-order": clean_page("Track your order", "<p>Enter your order number to see where your parcel is.</p><form><input name='order'></form>"),
         "/collections/all": clean_page("All flooring", "".join(f"<a href='/products/{p['handle']}'>{p['title']}</a>" for p in CLEAN_PRODUCTS)),
         "/search": clean_page("Search", "<p>Results</p>"), "/cart": clean_page("Cart", "<p>Your basket is empty</p>"),
         "/robots.txt": "User-agent: *\nDisallow: /checkout\nDisallow: /cart\nSitemap: {BASE}/sitemap.xml\n",
         "/sitemap.xml": "<?xml version='1.0'?><urlset><url><loc>{BASE}/</loc></url></urlset>",
         "/collections.json": json.dumps({"collections": [{"handle": "all", "title": "All", "products_count": 2}]})}
    for k, v in CLEAN_POL.items():
        r[k] = clean_page(k.split("/")[-1].replace("-", " ").title(), "<p>" + v * 2 + "</p>")
    for p in CLEAN_PRODUCTS:
        v = p["variants"][0]
        ld = {"@context": "https://schema.org", "@type": "Product", "name": p["title"], "sku": v["sku"], "brand": {"@type": "Brand", "name": "Oak & Grain"},
              "offers": {"@type": "Offer", "price": v["price"], "priceCurrency": "GBP", "availability": "https://schema.org/InStock",
                         "itemCondition": "https://schema.org/NewCondition"}}
        body = (f"<p class='price'>£{v['price']}</p>{p['body_html']}<p>Ships from Leeds in 1-2 business days, delivered in 2-4 business days. "
                f"Free delivery over £150.</p><img src='{p['images'][0]['src']}' alt='{p['images'][0]['alt']}'><button name='add'>Add to basket</button>")
        r["/products/" + p["handle"]] = clean_page(p["title"], body, ld)
    return r


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    routes, products = ROUTES, PRODUCTS

    def do_GET(self):
        u = urlparse(self.path)
        base = f"http://{self.headers.get('Host')}"
        if u.path == "/products.json":
            pg = int(parse_qs(u.query).get("page", ["1"])[0])
            body, ctype, code = json.dumps({"products": self.products if pg == 1 else []}), "application/json", 200
        elif u.path in self.routes:
            body = self.routes[u.path].replace("{BASE}", base).replace("{CANON}", base + u.path)
            ctype = "text/plain" if u.path.endswith(".txt") else "application/xml" if u.path.endswith(".xml") else \
                "application/json" if u.path.endswith(".json") else "text/html; charset=utf-8"
            code = 200
        else:
            body, ctype, code = page("Not found", "<p>404</p>"), "text/html", 404
        b = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


def run(cmd):
    env = dict(os.environ, NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
    r = subprocess.run([sys.executable, "-I"] + cmd, cwd=OUT, env=env, capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode:
        print(r.stderr)
        sys.exit(f"FAILED: {' '.join(cmd)}")


def main():
    os.makedirs(OUT, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    s = os.path.join(ROOT, "scripts")
    run([os.path.join(s, "crawl_site.py"), base, "--delay", "0", "--max-pages", "80", "--out", "crawl.json"])
    run([os.path.join(s, "audit_checks.py"), "crawl.json", "--country", "US", "--out", "findings.auto.json"])
    with open(os.path.join(OUT, "feed.tsv"), "w") as f:
        f.write("id\ttitle\tlink\tprice\tavailability\tgtin\n")
        f.write(f"RUG-1\tBlue Runner Rug\t{base}/products/blue-runner-rug\t29.99 USD\tin_stock\t1234567890123\n")
        f.write(f"TILE-1\tOak Floor Tile\t{base}/products/oak-floor-tile\t19.00 USD\tout_of_stock\t\n")
        f.write(f"GONE-1\tOld Product\t{base}/products/gone\t10.00 USD\tin_stock\t\n")
    run([os.path.join(s, "compare_feed.py"), "feed.tsv", "crawl.json", "--fetch"])
    run([os.path.join(s, "build_report.py"), "findings.auto.json", "findings.feed.json", "--crawl", "crawl.json", "--out-dir", "report"])
    srv.shutdown()
    with open(os.path.join(OUT, "report", "findings.json")) as f:
        res = {x["id"]: x for x in json.load(f)["findings"]}
    expect_fail = ["WQ-03", "BT-04", "PO-05", "PO-20", "PP-08", "PP-03", "PP-10", "DR-02", "WQ-01", "FT-02", "FT-04", "BT-12", "LP-01",
                   "LP-02", "LP-03", "PP-11", "WQ-09", "BT-03", "PO-16", "PO-19"]
    expect_warn = ["BT-02", "PP-18", "TS-07", "PP-15", "BT-08", "PO-02"]
    bad = [i for i in expect_fail if res.get(i, {}).get("result") != "FAIL"] + \
          [i for i in expect_warn if res.get(i, {}).get("result") not in ("WARN", "FAIL")]
    with open(os.path.join(OUT, "report", "findings.json")) as f:
        verdict = json.load(f)["audit"]["verdict"]
    if bad or verdict != "NO":
        for i in bad:
            print("  expected problem not found:", i, res.get(i, {}).get("result"), res.get(i, {}).get("title"))
        sys.exit(f"TEST FAILED (verdict {verdict})")
    print("TEST 1 PASSED: all planted problems found, verdict NO")

    # Test 2: a clean store must not get automated Critical/High FAILs (false alarms)
    class C(H):
        routes, products = clean_routes(), CLEAN_PRODUCTS
    srv = ThreadingHTTPServer(("127.0.0.1", 0), C)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    run([os.path.join(s, "crawl_site.py"), base, "--delay", "0", "--max-pages", "80", "--out", "crawl-clean.json"])
    run([os.path.join(s, "audit_checks.py"), "crawl-clean.json", "--country", "GB", "--out", "findings-clean.json"])
    srv.shutdown()
    with open(os.path.join(OUT, "findings-clean.json")) as f:
        fs = json.load(f)["findings"]
    alarms = [x for x in fs if x["result"] == "FAIL" and x["severity"] in ("critical", "high")]
    for x in alarms:
        print("  false alarm:", x["id"], x["title"], "|", x["evidence"][:160])
    if alarms:
        sys.exit("TEST 2 FAILED: clean store got Critical/High FAILs")
    print("TEST 2 PASSED: clean store has no automated Critical/High FAILs")
    gate_tests(os.path.join(OUT, "crawl-clean.json"), os.path.join(OUT, "findings-clean.json"))


# ---------------------------------------------------------------- Test 3: hard gates
def gate_tests(crawl_path, auto_path):
    """A complete honest audit passes validate_audit.py; edited, rushed or invented ones fail."""
    import copy
    import shutil
    from datetime import datetime, timedelta, timezone
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import worklog as wl
    import validate_audit as va
    gdir = os.path.join(OUT, "gates")
    prof = wl.load_profile()
    crawl = json.load(open(crawl_path))
    auto = json.load(open(auto_path))
    pages = {p["page_type"] + ":" + p["url"]: p for p in crawl["pages"] if (p.get("status") or 0) < 400}
    url = lambda t: next(p["url"] for k, p in pages.items() if k.startswith(t + ":"))  # noqa: E731
    products = [p["url"] for p in crawl["pages"] if p["page_type"] == "product" and p["status"] < 400]
    base = url("homepage").rstrip("/")

    def build(squeeze=1.0):
        if os.path.isdir(gdir):
            shutil.rmtree(gdir)
        os.makedirs(gdir)
        jp = os.path.join(gdir, "worklog.jsonl")
        end = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(seconds=30)
        t = [end - timedelta(minutes=150 * squeeze)]
        ents, visits = [], {}

        def add(mins, kind, **f):
            t[0] += timedelta(minutes=mins * squeeze)
            prev = ents[-1]["hash"] if ents else wl.GENESIS
            e = {"seq": len(ents), "at": t[0].strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": kind}
            e.update({k: v for k, v in f.items() if v not in (None, "", [])})
            e["prev"] = prev
            e["hash"] = wl.entry_hash(prev, e)
            ents.append(e)
            if kind == "page":
                visits.setdefault(f["url"], e["at"])
            return e

        def snap(u):
            pg = next((p for p in crawl["pages"] if p["url"] == u), {})
            src = os.path.join(gdir, "_s.html")
            open(src, "w").write("<html><body>%s %s</body></html>" % (pg.get("text", ""), pg.get("footer_text", "")))
            s = wl.store_snapshot(jp, src)
            os.remove(src)
            return s

        add(0, "start", skill=prof["skill"], target=base, items=len(products), profile_sha256=prof["_sha256"])
        g = ["https://support.google.com/merchants/answer/%s" % n for n in
             ("6150127", "16608300", "6150244", "12056511", "4752265", "9158778", "6150122", "14011730", "7331077")]
        plan = [("P0", 11, [(u, None, None) for u in g]),
                ("P1", 11, [(base + "/robots.txt", None, None), (base + "/sitemap.xml", None, None), (url("homepage"), None, None)]),
                ("P2", 16, [(url(x), None, None) for x in ("homepage", "about", "contact", "faq", "track_order", "collection")]),
                ("P3", 21, [(url(x), None, snap(url(x))) for x in ("returns", "shipping", "privacy", "terms")]
                 + [(url("faq"), None, None), (url("contact"), None, None)]),
                ]
        for pid, mins, lst in plan:
            add(1, "phase-start", phase=pid)
            for i, (u, tag, sn) in enumerate(lst):
                add(mins / (len(lst) + 1), "page", phase=pid, url=u, tag=tag, snapshot=sn, found="%s: page %d read in full, noted" % (pid, i))
            add(mins / (len(lst) + 1), "phase-end", phase=pid)
        add(1, "phase-start", phase="P4")
        for i, pu in enumerate(products):
            add(0.2, "item-start", item="product-%d" % i, phase="P4")
            add(1.5, "page", phase="P4", item="product-%d" % i, url=pu, snapshot=snap(pu), found="product %d: images, price, variants checked" % i)
            add(1.5, "page", phase="P4", item="product-%d" % i, url=pu + "?variant=1", found="product %d: variant URL pre-selects" % i)
            add(0.5, "item-end", item="product-%d" % i, phase="P4")
        add(0.5, "phase-end", phase="P4")
        p5 = [(u, "mobile") for u in (url("homepage"), products[0], products[1], url("collection"), url("cart"), url("contact"))]
        p5 += [(url("cart"), "checkout"), (base + "/checkouts/c/test", "checkout")]
        add(1, "phase-start", phase="P5")
        for i, (u, tag) in enumerate(p5):
            add(16 / (len(p5) + 1), "page", phase="P5", url=u, tag=tag, found="P5: %s view %d looked at" % (tag, i))
        add(16 / (len(p5) + 1), "phase-end", phase="P5")
        for pid, mins, n in (("P6", 21, 10), ("P7", 11, 3), ("P8", 11, 2)):
            add(1, "phase-start", phase=pid)
            for i in range(n):
                u = [url("search"), url("track_order"), url("collection"), url("homepage"), url("faq")][i % 5] + ("?p=%d" % i if i >= 5 else "")
                add(mins / (n + 1), "page", phase=pid, url=u, found="%s: check %d done on this page" % (pid, i))
            add(mins / (n + 1), "phase-end", phase=pid)
        add(1, "finish")
        with open(jp, "w") as fh:
            fh.write("".join(json.dumps(e) + "\n" for e in ents))
        c2 = dict(crawl, crawled_at=ents[30]["at"])
        json.dump(c2, open(os.path.join(gdir, "crawl.json"), "w"))
        shutil.copy(auto_path, os.path.join(gdir, "findings.auto.json"))
        cat = va.load_checklist(os.path.join(ROOT, "references", "audit-checklist.md"))
        autos = {f["id"]: f for f in auto["findings"]}
        man = []
        for cid in cat:
            a = autos.get(cid)
            need = cid in va.MANUAL_REQUIRED or not a or a["result"] in ("NOT_CHECKED", "WARN")
            if not need:
                continue
            if cid in ("AX-01", "AX-02", "AX-03"):
                man.append({"id": cid, "result": "NOT_CHECKED", "source": "manual", "severity": "high", "urls": [],
                            "evidence": "Owner gave no Merchant Center settings; compare them with the site."})
                continue
            u = url("about") if cid.startswith("BT") else url("returns") if cid.startswith("PO") else products[0] if cid[:2] in ("PP", "LP") else url("homepage")
            f = {"id": cid, "result": "PASS", "source": "manual", "severity": "medium", "urls": [u], "checked_at": visits[u],
                 "evidence": "Looked at this page myself in a browser and the requirement is met as described."}
            if a and va.RANK[a["result"]] > 0 and a["result"] != "NOT_CHECKED":
                f["override_reason"] = "Checked in a real browser: the automated warning was a false alarm here."
                f["urls"] = [url("returns")]
                f["checked_at"] = visits[url("returns")]
            man.append(f)
        json.dump({"findings": man}, open(os.path.join(gdir, "manual.json"), "w"), indent=1)
        meta = {"started_at": ents[0]["at"], "finished_at": ents[-1]["at"], "checkout_walk": "done (stopped before payment)",
                "policies_rechecked": g[:4]}
        json.dump(meta, open(os.path.join(gdir, "meta.json"), "w"))
        return [os.path.join(gdir, "findings.auto.json"), os.path.join(gdir, "manual.json")]

    def gate(files):
        return va.run_gates(files, os.path.join(gdir, "crawl.json"), os.path.join(gdir, "meta.json"))

    def expect(cond, label, errs):
        print(("PASS " if cond else "FAIL ") + label)
        if not cond:
            print("\n".join(errs[:30]))
            sys.exit("TEST 3 FAILED")

    files = build()
    errs = gate(files)
    expect(not errs, "gates: complete honest audit passes", errs)
    import tempfile
    tmp = tempfile.mkdtemp()
    shutil.copytree(gdir, os.path.join(tmp, "g"))
    tf = [os.path.join(tmp, "g", os.path.basename(f)) for f in files]
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_report.py")] + tf +
                       ["--crawl", os.path.join(tmp, "g", "crawl.json"), "--meta", os.path.join(tmp, "g", "meta.json"),
                        "--out-dir", os.path.join(tmp, "report")], capture_output=True, text=True)
    ok = os.path.exists(os.path.join(tmp, "report", "audit-report.md")) and \
        "All hard gates passed" in open(os.path.join(tmp, "report", "audit-report.md")).read()
    shutil.rmtree(tmp, ignore_errors=True)
    expect(r.returncode == 0 and ok,
           "gates: build_report writes the report after the gates pass", [r.stdout + r.stderr])

    lines = open(os.path.join(gdir, "worklog.jsonl")).read().splitlines()
    lines[3] = lines[3].replace("read in full", "Read in full")
    open(os.path.join(gdir, "worklog.jsonl"), "w").write("\n".join(lines) + "\n")
    errs = gate(files)
    expect(any("hash chain broken" in e for e in errs), "gates: edited journal is rejected", errs)
    import tempfile
    tmp = tempfile.mkdtemp()   # outside tests/out, so build_report runs the gates
    shutil.copytree(gdir, os.path.join(tmp, "g"))
    tf = [os.path.join(tmp, "g", os.path.basename(f)) for f in files]
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_report.py")] + tf +
                       ["--crawl", os.path.join(tmp, "g", "crawl.json"), "--meta", os.path.join(tmp, "g", "meta.json"),
                        "--out-dir", os.path.join(tmp, "report2")], capture_output=True, text=True)
    shutil.rmtree(tmp, ignore_errors=True)
    expect(r.returncode != 0 and "Report NOT written" in (r.stdout + r.stderr),
           "gates: build_report refuses to write a report for a failed audit", [r.stdout + r.stderr])

    files = build(squeeze=0.2)
    errs = gate(files)
    expect(any("floor" in e for e in errs), "gates: a rushed audit fails the floors", errs)

    files = build()
    man = json.load(open(files[1]))
    good = copy.deepcopy(man)
    man["findings"].append({"id": "PO-05", "result": "FAIL", "source": "manual", "severity": "high", "urls": [url("returns")],
                            "checked_at": json.load(open(os.path.join(gdir, "meta.json")))["started_at"],
                            "quote": "customer pays a 30% restocking fee", "evidence": "Refund policy charges a restocking fee that is hidden.",
                            "why_google_may_reject": "Hidden fees are omitted costs under Misrepresentation.", "policy": "Misrepresentation",
                            "policy_url": "https://support.google.com/merchants/answer/6150127",
                            "recommendation": "State the restocking fee clearly or remove it.", "fix_steps": ["a", "b"], "effort": "quick"})
    json.dump(man, open(files[1], "w"))
    errs = gate(files)
    expect(any(e.startswith("A7 PO-05") for e in errs) and any(e.startswith("A5 PO-05") for e in errs),
           "gates: invented quote and wrong time are caught", errs)

    man = copy.deepcopy(good)
    for f in man["findings"]:
        if f.get("override_reason"):
            f.pop("override_reason")
    json.dump(man, open(files[1], "w"))
    errs = gate(files)
    expect(any(e.startswith("A8") for e in errs) or not any(f for f in good["findings"] if f.get("override_reason")),
           "gates: overriding an automated result without a reason is caught", errs)

    man = copy.deepcopy(good)
    man["findings"] = [f for f in man["findings"] if f["id"] != "PP-17"]
    json.dump(man, open(files[1], "w"))
    errs = gate(files)
    expect(any("PP-17" in e for e in errs), "gates: a [must] check left unchecked is caught", errs)
    print("TEST 3 PASSED: the hard gates accept an honest audit and reject edited, rushed or invented ones")


if __name__ == "__main__":
    main()
