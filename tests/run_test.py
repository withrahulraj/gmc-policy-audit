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


if __name__ == "__main__":
    main()
