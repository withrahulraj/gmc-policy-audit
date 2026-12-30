#!/usr/bin/env python3
"""Crawl a store for a Google Merchant Center policy audit.

Usage:
    python3 scripts/crawl_site.py https://yourstore.com [--max-pages 500]
        [--delay 0.6] [--out crawl.json] [--no-probe] [--no-bot-compare]

Discovers pages from robots.txt, sitemaps, menus, links, platform endpoints
(Shopify /products.json, /collections.json, /policies/*; WooCommerce Store
API and WP pages) and common policy paths, then fetches them one at a time
and extracts what scripts/audit_checks.py needs: status, redirects, title,
meta, canonical, robots, lang, viewport, headings, text, JSON-LD, prices,
buy-button state, images, links (header/nav/footer/body), contact details,
mixed content, size and timing.

It only reads. It never submits forms, never adds to cart, never logs in.
Python 3.8+, no dependencies. Uses the system proxy settings (HTTPS_PROXY).
"""
import argparse
import gzip
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from collections import OrderedDict
from html.parser import HTMLParser

UA_BROWSER = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 gmc-policy-audit/1.0")
UA_GOOGLEBOT = ("Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)")

PROBE_PATHS = [
    "about", "about-us", "contact", "contact-us", "faq", "faqs", "shipping", "shipping-policy",
    "delivery", "returns", "return-policy", "refund-policy", "returns-and-refunds",
    "privacy-policy", "terms", "terms-of-service", "terms-and-conditions", "payment",
    "payment-policy", "payment-methods", "cancellation-policy", "track", "track-order",
    "order-tracking", "impressum", "legal-notice", "cookie-policy", "warranty",
]
SHOPIFY_POLICIES = ["refund-policy", "shipping-policy", "privacy-policy", "terms-of-service",
                    "contact-information", "legal-notice", "subscription-policy"]
DROP_PARAMS = re.compile(r"^(utm_|fbclid|gclid|gbraid|wbraid|mc_|_pos|_sid|_ss|_psq|_v)")
SKIP_EXT = re.compile(r"\.(jpe?g|png|gif|webp|avif|svg|ico|css|js|pdf|zip|mp4|mov|woff2?|ttf|xml|json)(\?|$)", re.I)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+|00)?\d[\d\s().-]{7,}\d")
PRICE_RE = re.compile(r"(?:[$£€¥₹]|USD|GBP|EUR|CAD|AUD|Tk|৳)\s?\d[\d.,]*|\d[\d.,]*\s?(?:€|zł|kr|USD|GBP|EUR)")


def make_ctx():
    ctx = ssl.create_default_context()
    return ctx


class Page(HTMLParser):
    """Collects the parts of a page the audit needs."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.meta = {}
        self.links = []          # (href, text, zone)
        self.images = []         # {src, alt, width, height}
        self.jsonld_raw = []
        self.h1 = []
        self.headings = []
        self.html_lang = ""
        self.canonical = ""
        self.hreflang = []
        self.forms = 0
        self.buttons = []
        self.mixed = []
        self.text_parts = []
        self.footer_text = []
        self._stack = []
        self._in_title = False
        self._in_jsonld = False
        self._jsonld_buf = []
        self._skip = 0
        self._zone_stack = []
        self._cur_link = None
        self._cur_heading = None
        self._cur_button = None

    def zone(self):
        for z in reversed(self._zone_stack):
            if z:
                return z
        return "body"

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        cls = (a.get("class", "") + " " + a.get("id", "")).lower()
        z = None
        if tag in ("footer",) or re.search(r"\bfooter\b|site-footer|footer-", cls):
            z = "footer"
        elif tag in ("header",) or re.search(r"\bheader\b|site-header", cls):
            z = "header"
        elif tag == "nav" or re.search(r"\bmenu-drawer\b|\bmobile-nav\b", cls):
            z = "nav" if self.zone() == "body" else None
        if tag not in ("br", "img", "meta", "link", "input", "hr", "source", "wbr"):
            self._zone_stack.append(z)
            self._stack.append(tag)
        if tag == "html":
            self.html_lang = a.get("lang", "")
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("itemprop") or a.get("http-equiv") or "").lower()
            if key:
                self.meta.setdefault(key, a.get("content", ""))
        elif tag == "link":
            rel = a.get("rel", "").lower()
            if "canonical" in rel and not self.canonical:
                self.canonical = a.get("href", "")
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append((a.get("hreflang"), a.get("href", "")))
            if "stylesheet" in rel and a.get("href", "").startswith("http://"):
                self.mixed.append(a.get("href"))
        elif tag == "script":
            if "ld+json" in a.get("type", "").lower():
                self._in_jsonld = True
                self._jsonld_buf = []
            else:
                self._skip += 1
            if a.get("src", "").startswith("http://"):
                self.mixed.append(a.get("src"))
        elif tag in ("style", "noscript", "template", "svg"):
            self._skip += 1
        elif tag == "a":
            self._cur_link = [a.get("href", ""), [], self.zone()]
        elif tag == "img":
            src = a.get("src") or a.get("data-src") or a.get("data-srcset", "").split(" ")[0]
            self.images.append({"src": src, "alt": a.get("alt"), "width": a.get("width"),
                                "height": a.get("height"), "zone": self.zone()})
            if src.startswith("http://"):
                self.mixed.append(src)
        elif tag == "iframe" and a.get("src", "").startswith("http://"):
            self.mixed.append(a.get("src"))
        elif tag in ("h1", "h2", "h3"):
            self._cur_heading = [tag, []]
        elif tag == "form":
            self.forms += 1
        elif tag in ("button",) or (tag == "input" and a.get("type", "").lower() == "submit"):
            entry = {"name": a.get("name", ""), "disabled": "disabled" in a,
                     "text": a.get("value", ""), "aria": a.get("aria-label", "")}
            if tag == "input":
                self.buttons.append(entry)
            else:
                self._cur_button = entry

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "script":
            if self._in_jsonld:
                self.jsonld_raw.append("".join(self._jsonld_buf))
                self._in_jsonld = False
            elif self._skip:
                self._skip -= 1
        elif tag in ("style", "noscript", "template", "svg") and self._skip:
            self._skip -= 1
        elif tag == "a" and self._cur_link:
            href, txt, zone = self._cur_link
            self.links.append((href, " ".join("".join(txt).split())[:120], zone))
            self._cur_link = None
        elif tag in ("h1", "h2", "h3") and self._cur_heading:
            t = " ".join("".join(self._cur_heading[1]).split())
            self.headings.append((self._cur_heading[0], t))
            if self._cur_heading[0] == "h1":
                self.h1.append(t)
            self._cur_heading = None
        elif tag == "button" and self._cur_button is not None:
            self.buttons.append(self._cur_button)
            self._cur_button = None
        if self._stack and tag in self._stack:
            while self._stack:
                t = self._stack.pop()
                self._zone_stack.pop()
                if t == tag:
                    break

    def handle_data(self, data):
        if self._in_jsonld:
            self._jsonld_buf.append(data)
            return
        if self._in_title:
            self.title += data
            return
        if self._skip:
            return
        if self._cur_link is not None:
            self._cur_link[1].append(data)
        if self._cur_heading is not None:
            self._cur_heading[1].append(data)
        if self._cur_button is not None:
            self._cur_button["text"] += data
        if data.strip():
            self.text_parts.append(data.strip())
            if self.zone() == "footer":
                self.footer_text.append(data.strip())


def parse_jsonld(raw_blocks):
    out = []
    for raw in raw_blocks:
        raw = raw.strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            try:
                data = json.loads(re.sub(r",\s*([}\]])", r"\1", raw.replace("\n", " ")))
            except Exception:
                out.append({"_invalid": True, "_raw": raw[:300]})
                continue
        items = data if isinstance(data, list) else [data]
        for it in items:
            if isinstance(it, dict) and "@graph" in it and isinstance(it["@graph"], list):
                out.extend(x for x in it["@graph"] if isinstance(x, dict))
            elif isinstance(it, dict):
                out.append(it)
    return out


class Crawler:
    def __init__(self, start, max_pages=500, delay=0.6, probe=True, bot_compare=True, timeout=25):
        p = urllib.parse.urlparse(start if "://" in start else "https://" + start)
        # https unless the owner passes an http:// URL (local test stores)
        self.scheme = "http" if p.scheme == "http" else "https"
        self.host = p.netloc.lower()
        self.base = f"{self.scheme}://{self.host}"
        self.max_pages = max_pages
        self.delay = delay
        self.probe = probe
        self.bot_compare = bot_compare
        self.timeout = timeout
        self.ctx = make_ctx()
        self.pages = OrderedDict()
        self.queue = OrderedDict()
        self.found = {}          # url -> set(sources)
        self.platform = "unknown"
        self.platform_data = {}
        self.robots = {}
        self.sitemaps = []
        self.sitemap_urls = set()
        self.notes = []
        self.requests = 0
        self.last = 0.0
        self.crawl_delay = None

    # -- HTTP -----------------------------------------------------------------
    def fetch(self, url, ua=UA_BROWSER, method="GET", max_bytes=6_000_000, follow=True):
        wait = max(self.delay, self.crawl_delay or 0) - (time.time() - self.last)
        if wait > 0:
            time.sleep(wait)
        self.last = time.time()
        self.requests += 1
        req = urllib.request.Request(url, method=method, headers={
            "User-Agent": ua, "Accept": "text/html,application/xhtml+xml,application/json,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en", "Accept-Encoding": "gzip, deflate"})
        t0 = time.time()
        res = {"url": url, "status": None, "final_url": url, "headers": {}, "body": b"", "elapsed_ms": None,
               "error": None, "redirected": False}
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=self.ctx)) if follow else \
            urllib.request.build_opener(urllib.request.HTTPSHandler(context=self.ctx), NoRedirect())
        try:
            with opener.open(req, timeout=self.timeout) as r:
                res["status"] = r.status
                res["final_url"] = r.geturl()
                res["headers"] = {k.lower(): v for k, v in r.headers.items()}
                body = r.read(max_bytes)
        except urllib.error.HTTPError as e:
            res["status"] = e.code
            res["final_url"] = e.geturl() or url
            res["headers"] = {k.lower(): v for k, v in (e.headers or {}).items()}
            try:
                body = e.read(max_bytes)
            except Exception:
                body = b""
        except ssl.SSLError as e:
            res["error"] = f"ssl: {e}"
            body = b""
        except Exception as e:  # timeouts, DNS, connection resets
            res["error"] = f"{type(e).__name__}: {e}"
            body = b""
        enc = res["headers"].get("content-encoding", "")
        try:
            if "gzip" in enc:
                body = gzip.decompress(body)
            elif "deflate" in enc:
                body = zlib.decompress(body)
        except Exception:
            pass
        res["body"] = body
        res["bytes"] = len(body)
        res["elapsed_ms"] = int((time.time() - t0) * 1000)
        res["redirected"] = res["final_url"].rstrip("/") != url.rstrip("/")
        return res

    @staticmethod
    def text(res):
        ct = res["headers"].get("content-type", "")
        m = re.search(r"charset=([\w-]+)", ct)
        for enc in ([m.group(1)] if m else []) + ["utf-8", "latin-1"]:
            try:
                return res["body"].decode(enc)
            except Exception:
                continue
        return res["body"].decode("utf-8", "replace")

    # -- URL helpers ------------------------------------------------------------
    def norm(self, href, base=None):
        if not href:
            return None
        href = href.strip()
        if href.startswith(("mailto:", "tel:", "javascript:", "#", "data:", "sms:", "whatsapp:")):
            return None
        u = urllib.parse.urljoin(base or self.base + "/", href)
        p = urllib.parse.urlparse(u)
        if p.scheme not in ("http", "https"):
            return None
        host = p.netloc.lower()
        if not self.same_site(host):
            return None
        q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True) if not DROP_PARAMS.match(k)]
        path = p.path or "/"
        return urllib.parse.urlunparse((self.scheme, self.host if host.replace("www.", "") == self.host.replace("www.", "") else host,
                                        path, "", urllib.parse.urlencode(q), ""))

    def same_site(self, host):
        a = host.replace("www.", "")
        b = self.host.replace("www.", "")
        return a == b

    def add(self, url, source, prio=5):
        if not url or SKIP_EXT.search(urllib.parse.urlparse(url).path):
            return
        self.found.setdefault(url, set()).add(source)
        if url not in self.pages and (url not in self.queue or self.queue[url] > prio):
            self.queue[url] = prio

    # -- discovery -----------------------------------------------------------
    def discover(self):
        # host variants and HTTPS redirect
        variants = {}
        if self.scheme == "https":
            alt = "www." + self.host if not self.host.startswith("www.") else self.host[4:]
            for v in (f"http://{self.host}/", f"https://{self.host}/", f"https://{alt}/"):
                r = self.fetch(v, method="GET", max_bytes=200_000)
                variants[v] = {"status": r["status"], "final_url": r["final_url"], "error": r["error"]}
        else:
            self.notes.append("Crawled over plain http (test mode): HTTPS checks are not meaningful.")
        self.platform_data["host_variants"] = variants
        home = self.fetch(self.base + "/")
        if home["final_url"]:
            fh = urllib.parse.urlparse(home["final_url"]).netloc.lower()
            if fh and self.same_site(fh):
                self.host = fh
                self.scheme = urllib.parse.urlparse(home["final_url"]).scheme or self.scheme
                self.base = f"{self.scheme}://{fh}"
        html = self.text(home)
        self.detect_platform(html, home)
        self.add(self.base + "/", "start", 0)

        rob = self.fetch(self.base + "/robots.txt", max_bytes=500_000)
        rtxt = self.text(rob) if rob["status"] == 200 else ""
        self.robots = {"status": rob["status"], "text": rtxt[:20000]}
        m = re.search(r"(?im)^crawl-delay:\s*([\d.]+)", rtxt)
        if m:
            try:
                self.crawl_delay = min(float(m.group(1)), 5.0)
            except ValueError:
                pass
        sm = re.findall(r"(?im)^sitemap:\s*(\S+)", rtxt) or [self.base + "/sitemap.xml"]
        if self.platform == "woocommerce":
            sm += [self.base + "/wp-sitemap.xml", self.base + "/sitemap_index.xml"]
        self.read_sitemaps(sm)

        if self.platform == "shopify":
            self.shopify_endpoints()
        elif self.platform == "woocommerce":
            self.woo_endpoints()

        if self.probe:
            prefixes = ["/pages/"] if self.platform == "shopify" else ["/"]
            if self.platform == "shopify":
                for pol in SHOPIFY_POLICIES:
                    self.add(f"{self.base}/policies/{pol}", "probe", 2)
            for pre in prefixes:
                for path in PROBE_PATHS:
                    self.add(f"{self.base}{pre}{path}", "probe", 3)
            for extra in ("/cart", "/search?q=a", "/collections/all" if self.platform == "shopify" else "/shop/"):
                self.add(self.base + extra, "probe", 2)

    def detect_platform(self, html, res):
        h = res["headers"]
        low = html.lower()
        if "cdn.shopify.com" in low or "shopify.theme" in low or "x-shopid" in h or "x-shopify-stage" in h \
                or "myshopify.com" in low:
            self.platform = "shopify"
            m = re.search(r'Shopify\.theme\s*=\s*({.*?});', html)
            if m:
                try:
                    self.platform_data["theme"] = json.loads(m.group(1)).get("name")
                except Exception:
                    pass
        elif "wp-content" in low or "woocommerce" in low or "wp-json" in low:
            self.platform = "woocommerce" if "woocommerce" in low else "wordpress"
        if "/password" in res["final_url"]:
            self.notes.append("Homepage redirects to /password: store is password-protected.")
            self.platform_data["password_protected"] = True

    def read_sitemaps(self, start, limit=60):
        seen, todo = set(), list(dict.fromkeys(start))
        while todo and len(seen) < limit:
            u = todo.pop(0)
            if u in seen:
                continue
            seen.add(u)
            r = self.fetch(u, max_bytes=20_000_000)
            if r["status"] != 200:
                continue
            body = self.text(r)
            self.sitemaps.append({"url": u, "status": r["status"]})
            locs = re.findall(r"<loc>\s*(.*?)\s*</loc>", body, re.I | re.S)
            if "<sitemapindex" in body.lower():
                todo.extend(html_unescape(l) for l in locs)
            else:
                for l in locs:
                    n = self.norm(html_unescape(l))
                    if n:
                        self.sitemap_urls.add(n)
                        self.add(n, "sitemap", 6 if "/product" in n else 4)

    def shopify_endpoints(self):
        products = []
        for page in range(1, 41):
            r = self.fetch(f"{self.base}/products.json?limit=250&page={page}", max_bytes=30_000_000)
            if r["status"] != 200:
                self.notes.append(f"/products.json page {page}: status {r['status']}")
                break
            try:
                batch = json.loads(self.text(r)).get("products", [])
            except Exception:
                break
            if not batch:
                break
            products.extend(batch)
        self.platform_data["products"] = [{
            "handle": p.get("handle"), "title": p.get("title"), "vendor": p.get("vendor"),
            "product_type": p.get("product_type"), "tags": p.get("tags"),
            "published_at": p.get("published_at"), "created_at": p.get("created_at"),
            "body_text": strip_tags(p.get("body_html") or "")[:4000],
            "images": [{"src": i.get("src"), "alt": i.get("alt"), "width": i.get("width"), "height": i.get("height")}
                       for i in (p.get("images") or [])],
            "variants": [{"id": v.get("id"), "title": v.get("title"), "sku": v.get("sku"), "price": v.get("price"),
                          "compare_at_price": v.get("compare_at_price"), "available": v.get("available"),
                          "barcode": v.get("barcode")} for v in (p.get("variants") or [])],
        } for p in products]
        for p in products:
            self.add(f"{self.base}/products/{p.get('handle')}", "products.json", 6)
        r = self.fetch(f"{self.base}/collections.json?limit=250", max_bytes=10_000_000)
        cols = []
        if r["status"] == 200:
            try:
                cols = json.loads(self.text(r)).get("collections", [])
            except Exception:
                cols = []
        self.platform_data["collections"] = [{"handle": c.get("handle"), "title": c.get("title"),
                                              "products_count": c.get("products_count")} for c in cols]
        for c in cols:
            self.add(f"{self.base}/collections/{c.get('handle')}", "collections.json", 4)

    def woo_endpoints(self):
        prods = []
        for page in range(1, 41):
            r = self.fetch(f"{self.base}/wp-json/wc/store/v1/products?per_page=100&page={page}", max_bytes=30_000_000)
            if r["status"] != 200:
                if page == 1:
                    self.notes.append(f"WooCommerce Store API not reachable (status {r['status']}).")
                break
            try:
                batch = json.loads(self.text(r))
            except Exception:
                break
            if not batch:
                break
            prods.extend(batch)
        out = []
        for p in prods:
            pr = p.get("prices") or {}
            minor = int(pr.get("currency_minor_unit") or 2)
            def money(v):
                try:
                    return f"{int(v) / (10 ** minor):.{minor}f}"
                except Exception:
                    return None
            out.append({"handle": p.get("slug"), "title": html_unescape(p.get("name") or ""), "permalink": p.get("permalink"),
                        "sku": p.get("sku"), "price": money(pr.get("price")), "regular_price": money(pr.get("regular_price")),
                        "sale_price": money(pr.get("sale_price")), "currency": pr.get("currency_code"),
                        "in_stock": p.get("is_in_stock"), "body_text": strip_tags(p.get("description") or "")[:4000],
                        "images": [{"src": i.get("src"), "alt": i.get("alt")} for i in (p.get("images") or [])]})
            n = self.norm(p.get("permalink"))
            if n:
                self.add(n, "store-api", 6)
        self.platform_data["products"] = out
        r = self.fetch(f"{self.base}/wp-json/wp/v2/pages?per_page=100&_fields=link,title,slug", max_bytes=5_000_000)
        if r["status"] == 200:
            try:
                for pg in json.loads(self.text(r)):
                    n = self.norm(pg.get("link"))
                    if n:
                        self.add(n, "wp-pages", 3)
            except Exception:
                pass
        r = self.fetch(f"{self.base}/wp-json/wp/v2/product_cat?per_page=100&_fields=link,name,count", max_bytes=5_000_000)
        if r["status"] == 200:
            try:
                cats = json.loads(self.text(r))
                self.platform_data["collections"] = [{"handle": c.get("link"), "title": c.get("name"),
                                                      "products_count": c.get("count")} for c in cats]
                for c in cats:
                    n = self.norm(c.get("link"))
                    if n:
                        self.add(n, "product_cat", 4)
            except Exception:
                pass

    # -- page processing ---------------------------------------------------------
    def classify(self, url, page):
        path = urllib.parse.urlparse(url).path.lower().rstrip("/") or "/"
        if path == "/":
            return "homepage"
        rules = [
            (r"/products?/[^/]+$|/product/", "product"),
            (r"/collections?/|/product-category/|/shop$|/category/", "collection"),
            (r"refund|return", "returns"), (r"shipping|delivery", "shipping"), (r"privacy", "privacy"),
            (r"terms-of-service|terms-and-conditions|terms-conditions|/terms$|/tos$|conditions-of|/agb", "terms"), (r"cancel", "cancellation"), (r"payment", "payment"),
            (r"about", "about"), (r"contact", "contact"), (r"faq", "faq"), (r"track", "track_order"),
            (r"impressum|legal", "legal"), (r"cookie", "cookies"), (r"/cart", "cart"), (r"/checkout", "checkout"),
            (r"/search|[?&]s=", "search"), (r"/blogs?/|/news/", "blog"), (r"/account|/my-account|/login", "account"),
            (r"/policies/", "policy"), (r"/pages/", "page"),
        ]
        target = path + ("?" + urllib.parse.urlparse(url).query if urllib.parse.urlparse(url).query else "")
        for pat, t in rules:
            if re.search(pat, target):
                return t
        if any(isinstance(j, dict) and "Product" in str(j.get("@type")) for j in page.get("jsonld", [])):
            return "product"
        return "other"

    def process(self, url):
        r = self.fetch(url)
        rec = {"url": url, "status": r["status"], "final_url": r["final_url"], "redirected": r["redirected"],
               "error": r["error"], "bytes": r.get("bytes"), "elapsed_ms": r["elapsed_ms"],
               "content_type": r["headers"].get("content-type", ""), "x_robots_tag": r["headers"].get("x-robots-tag", ""),
               "sources": sorted(self.found.get(url, [])), "in_sitemap": url in self.sitemap_urls}
        if r["status"] and r["status"] < 400 and "html" in rec["content_type"]:
            html = self.text(r)
            p = Page()
            try:
                p.feed(html)
            except Exception as e:
                rec["parse_error"] = str(e)
            text = " ".join(p.text_parts)
            jsonld = parse_jsonld(p.jsonld_raw)
            links = []
            for href, txt, zone in p.links:
                full = urllib.parse.urljoin(r["final_url"], href) if href and not href.startswith(("mailto:", "tel:", "javascript:")) else href
                links.append({"href": full, "text": txt, "zone": zone,
                              "internal": bool(self.norm(href, r["final_url"]))})
                n = self.norm(href, r["final_url"])
                if n:
                    self.add(n, f"link:{zone}", 4 if zone in ("footer", "header", "nav") else 6 if "/product" in n else 5)
            rec.update({
                "title": " ".join(p.title.split()), "meta_description": p.meta.get("description", ""),
                "meta_robots": p.meta.get("robots", ""), "viewport": p.meta.get("viewport", ""),
                "og": {k: v for k, v in p.meta.items() if k.startswith(("og:", "product:"))},
                "canonical": urllib.parse.urljoin(r["final_url"], p.canonical) if p.canonical else "",
                "html_lang": p.html_lang, "hreflang": p.hreflang, "h1": p.h1, "headings": p.headings[:60],
                "word_count": len(text.split()), "text": text[:30000],
                "footer_text": " | ".join(p.footer_text)[:4000],
                "jsonld": jsonld, "images": p.images[:200], "links": links[:600], "forms": p.forms,
                "buttons": [b for b in p.buttons if (b.get("text") or b.get("aria") or b.get("name"))][:60],
                "mixed_content": sorted(set(p.mixed))[:50],
                "emails": sorted(set(e for e in EMAIL_RE.findall(html) if not re.search(r"\.(png|jpe?g|gif|webp|svg)$", e, re.I)))[:20],
                "mailto": sorted(set(l["href"][7:].split("?")[0] for l in links if (l["href"] or "").startswith("mailto:")))[:10],
                "tel": sorted(set(l["href"][4:] for l in links if (l["href"] or "").startswith("tel:")))[:10],
                "phones_in_text": sorted(set(x.strip() for x in PHONE_RE.findall(text) if 8 <= len(re.sub(r"\D", "", x)) <= 15))[:10],
                "visible_prices": PRICE_RE.findall(text)[:20],
            })
        self.pages[url] = rec
        rec["page_type"] = self.classify(url, rec)
        return rec

    def run(self):
        self.discover()
        products_done = 0
        product_cap = None
        while self.queue and len(self.pages) < self.max_pages:
            url = min(self.queue, key=lambda u: self.queue[u])
            self.queue.pop(url)
            if url in self.pages:
                continue
            is_prod = bool(re.search(r"/products?/[^/]+/?$|/product/", urllib.parse.urlparse(url).path))
            if is_prod:
                remaining = self.max_pages - len(self.pages)
                if product_cap is None:
                    product_cap = max(10, remaining - sum(1 for u in self.queue if not re.search(r"/products?/", u)))
                if products_done >= product_cap:
                    continue
                products_done += 1
            self.process(url)
            sys.stderr.write(f"\r[{len(self.pages)}] {url[:100]:<100}")
        sys.stderr.write("\n")
        if self.bot_compare:
            self.compare_bot()
        not_fetched = [u for u in self.found if u not in self.pages]
        return {
            "store_url": self.base, "host": self.host, "platform": self.platform, "platform_data": self.platform_data,
            "robots": self.robots, "sitemaps": self.sitemaps, "sitemap_url_count": len(self.sitemap_urls),
            "crawled_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "requests": self.requests,
            "pages": list(self.pages.values()), "found_not_fetched": not_fetched[:5000], "notes": self.notes,
        }

    def compare_bot(self):
        """Fetch the homepage and up to 3 product pages as Googlebot and compare (cloaking check, LP-10)."""
        sample = [self.base + "/"] + [p["url"] for p in self.pages.values() if p.get("page_type") == "product"][:3]
        out = []
        for u in sample:
            user = self.pages.get(u, {})
            r = self.fetch(u, ua=UA_GOOGLEBOT)
            pb = Page()
            try:
                pb.feed(self.text(r))
            except Exception:
                pass
            jl = parse_jsonld(pb.jsonld_raw)
            out.append({"url": u, "status_bot": r["status"], "status_user": user.get("status"),
                        "title_bot": " ".join(pb.title.split()), "title_user": user.get("title"),
                        "price_bot": offer_prices(jl), "price_user": offer_prices(user.get("jsonld", []))})
        self.platform_data["bot_compare"] = out


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def offer_prices(jsonld):
    prices = []
    for j in jsonld or []:
        if "Product" in str(j.get("@type")):
            offers = j.get("offers")
            offers = offers if isinstance(offers, list) else [offers] if offers else []
            for o in offers:
                if isinstance(o, dict):
                    prices.append(str(o.get("price") or o.get("lowPrice") or ""))
    return prices


def strip_tags(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html_unescape(html)).split())


def html_unescape(s):
    import html as _h
    return _h.unescape(s or "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--max-pages", type=int, default=500)
    ap.add_argument("--delay", type=float, default=0.6)
    ap.add_argument("--timeout", type=int, default=25)
    ap.add_argument("--out", default="crawl.json")
    ap.add_argument("--no-probe", action="store_true", help="don't probe common policy paths")
    ap.add_argument("--no-bot-compare", action="store_true", help="skip the Googlebot vs browser comparison")
    a = ap.parse_args()
    c = Crawler(a.url, a.max_pages, a.delay, not a.no_probe, not a.no_bot_compare, a.timeout)
    data = c.run()
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    types = {}
    for p in data["pages"]:
        types[p.get("page_type")] = types.get(p.get("page_type"), 0) + 1
    print(f"platform={data['platform']} pages={len(data['pages'])} found_not_fetched={len(data['found_not_fetched'])} "
          f"requests={data['requests']} types={types} -> {a.out}")


if __name__ == "__main__":
    main()
