#!/usr/bin/env python3
"""Run the automated Merchant Center checks on a crawl.

Usage:
    python3 scripts/audit_checks.py crawl.json [--out findings.auto.json] [--country GB]

Reads the output of crawl_site.py and writes findings (PASS / FAIL / WARN /
NOT_CHECKED) for every check that can be decided from the HTML, JSON-LD and
platform data. Each finding has the IDs used in references/audit-checklist.md,
evidence (URLs and short quotes) and source "auto".

Automated results are a first pass. The auditor confirms every FAIL and WARN
by looking at the page, and does every manual check (see SKILL.md Step 2).
Where a script cannot decide (for example whether an address is real), it
writes NOT_CHECKED with what it found, never PASS.
Python 3.8+, no dependencies.
"""
import argparse
import json
import re
import time
import urllib.parse
from collections import Counter, defaultdict
from difflib import SequenceMatcher

P = {
    "P2": "https://support.google.com/merchants/answer/6150127",
    "P3": "https://support.google.com/merchants/answer/6150244",
    "P4": "https://support.google.com/merchants/answer/12056511",
    "P5": "https://support.google.com/merchants/answer/4752265",
    "P6": "https://support.google.com/merchants/answer/9158778",
    "P7": "https://support.google.com/merchants/answer/6150122",
    "P8": "https://support.google.com/merchants/answer/14011730",
    "P9": "https://support.google.com/merchants/answer/7052112",
    "P10": "https://support.google.com/merchants/answer/7331077",
    "P11": "https://support.google.com/merchants/answer/6324350",
    "P15": "https://support.google.com/merchants/answer/6149993",
    "P17": "https://support.google.com/merchants/answer/6150151",
    "P18": "https://support.google.com/merchants/answer/6150004",
    "P19": "https://support.google.com/merchants/answer/6150118",
}
FREE_MAIL = re.compile(r"@(gmail|yahoo|hotmail|outlook|live|aol|icloud|proton(mail)?|gmx|yandex|mail)\.", re.I)
PLACEHOLDER = re.compile(
    r"lorem ipsum|dolor sit amet|your (store|shop|company|business) name|\[(store|company|your|email|address|phone)[^\]]*\]"
    r"|\{\{\s*\w+|add customer reviews here|your content here|write your content|example\.com|sample (product|text)"
    r"|this is a sample|insert (text|image)|placeholder text|coming soon|under construction|add your text"
    r"|tell your brand.s story|pair text with an image|share information about your brand|use this text to",
    re.I)
PROMO = re.compile(r"free shipping|free delivery|\bsale\b|best price|cheapest|buy now|limited time|% off|\bdiscount\b|best seller|#1|hot sale|clearance", re.I)
CLAIMS = re.compile(r"\bcures?\b|\bheals?\b|\btreats?\b|\bprevents? (disease|cancer|covid)|clinically proven|fda[- ]approved|"
                    r"miracle|guaranteed results|lose \d+ ?(kg|lbs|pounds)|weight loss|detox|anti[- ]aging|pain relief|"
                    r"anti[- ]?bacterial|kills \d+%|100% safe", re.I)
PROHIBITED = re.compile(r"\breplica\b|\b1:1\b|aaa quality|\bknock[- ]?off\b|\bdupe\b|inspired by|\bcbd\b|\bthc\b|kratom|"
                        r"\bvape\b|e-?cig|nicotine|\bgun\b|\bpistol\b|\bammo\b|ammunition|switchblade|brass knuckles|"
                        r"\btaser\b|stun gun|pepper spray|fireworks|steroid|sarms|viagra|sildenafil|\bsex toy|erotic", re.I)
BRANDS = re.compile(r"\b(nike|adidas|apple|iphone|airpods|samsung|dyson|gucci|louis vuitton|chanel|rolex|cartier|disney|"
                    r"lego|pok[eé]mon|marvel|ray-?ban|yeti|stanley|lululemon|north face|hermes|prada|balenciaga|"
                    r"dior|versace|supreme|off-white|jordan|new balance|ugg|crocs|birkenstock|bose|beats|playstation|"
                    r"xbox|nintendo|tesla|ferrari|hello kitty|barbie)\b", re.I)
URGENCY = re.compile(r"people (are )?(viewing|looking at|watching) this|\d+ (people|customers) (are )?(viewing|looking)|"
                     r"hurry[,!]? only|only \d+ left|selling fast|sold in (the )?last|\d+ sold in|offer ends in|"
                     r"ends in \d+|countdown|limited stock", re.I)
SUPPLIER = re.compile(r"noenname_null|brand name:\s|origin:\s*(mainland )?china|model number:|package include[sd]?:|"
                      r"asian size|please allow \d+-\d+ ?cm|due to (the )?(light|monitor)|1 x |aliexpress|dhgate|"
                      r"cjdropshipping|alibaba|wholesale price", re.I)
GENERIC_ABOUT = re.compile(r"passionate about|best quality products|customer satisfaction is our (top )?priority|"
                           r"we strive to|our mission is to provide|one-stop shop|wide range of products|"
                           r"high[- ]quality products at affordable prices", re.I)
DEFAULT_VENDORS = {"", "default", "default vendor", "aliexpress", "generic", "unbranded", "no brand", "oem", "none",
                   "n/a", "na", "my store", "dsers", "cjdropshipping", "zendrop"}
SOCIAL_HOSTS = ("facebook.com", "instagram.com", "twitter.com", "x.com", "tiktok.com", "youtube.com", "pinterest.",
                "linkedin.com", "snapchat.com", "threads.net")
SEAL = re.compile(r"norton|mcafee|truste|google[- ]verified|verified by google|ssl[- ]secure|100% secure|"
                  r"secure checkout guaranteed|bbb accredited|trusted ?shops|trust[- ]?badge", re.I)
CONSENT = re.compile(r"cookieyes|complianz|onetrust|cookiebot|usercentrics|iubenda|termly|shopify-pc__banner|"
                     r"privacy-banner|consent-banner|cookie-law-info|cmplz|gdpr", re.I)
EEA_UK = {"AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU",
          "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "LI", "NO", "GB", "UK", "CH"}


class Audit:
    def __init__(self, crawl, country=None):
        self.c = crawl
        self.country = (country or "").upper()
        self.pages = [p for p in crawl.get("pages", [])]
        self.ok = [p for p in self.pages if (p.get("status") or 0) < 400 and p.get("status") and "text" in p]
        self.by_type = defaultdict(list)
        for p in self.ok:
            self.by_type[p.get("page_type")].append(p)
        self.home = next((p for p in self.ok if p.get("page_type") == "homepage"), None)
        self.products = self.by_type.get("product", [])
        self.pdata = crawl.get("platform_data", {})
        self.catalog = self.pdata.get("products", []) or []
        self.findings = []
        self.now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    # -- helpers ---------------------------------------------------------------
    def add(self, id_, area, title, result, severity, evidence="", urls=None, policy="", policy_key=None,
            why="", rec="", effort="quick", steps=None):
        self.findings.append({
            "id": id_, "area": area, "title": title, "result": result, "severity": severity, "effort": effort,
            "urls": sorted(set(u for u in (urls or []) if u))[:25], "evidence": evidence[:900],
            "why_google_may_reject": why, "policy": policy, "policy_url": P.get(policy_key, "") if policy_key else "",
            "recommendation": rec, "fix_steps": steps or [], "source": "auto", "checked_at": self.now})

    def page_of(self, *types):
        out = []
        for t in types:
            out.extend(self.by_type.get(t, []))
        return out

    def text_of(self, pages):
        return " ".join(p.get("text", "") for p in pages)

    def footer_links(self, page):
        return [l for l in page.get("links", []) if l.get("zone") == "footer"]

    @staticmethod
    def quote(text, m, width=90):
        s = max(0, m.start() - width // 2)
        return "…" + " ".join(text[s:m.end() + width // 2].split()) + "…"

    def find_policy(self, kind):
        kinds = {"returns": ("returns",), "shipping": ("shipping",), "privacy": ("privacy",), "terms": ("terms",),
                 "about": ("about",), "contact": ("contact",), "payment": ("payment",), "faq": ("faq",),
                 "cancellation": ("cancellation",), "track_order": ("track_order",)}[kind]
        pages = [p for p in self.page_of(*kinds) if p.get("word_count", 0) > 20]
        pol_pat = {"returns": "refund|return", "shipping": "shipping|delivery", "privacy": "privacy", "terms": "terms",
                   "contact": "contact", "about": "about", "payment": "payment", "faq": "faq", "cancellation": "cancel",
                   "track_order": "track"}[kind]
        if kind == "terms":
            pol_pat = "terms-of-service|terms-and-conditions|terms-conditions|/terms/?$|/tos/?$"
        pages += [p for p in self.page_of("policy", "page", "legal") if re.search(pol_pat, p["url"], re.I)
                  and p.get("word_count", 0) > 20]
        uniq = {}
        for p in pages:
            uniq[p.get("final_url") or p["url"]] = p
        return sorted(uniq.values(), key=lambda p: -p.get("word_count", 0))

    # -- checks ----------------------------------------------------------------
    def run(self):
        if not self.ok:
            self.add("WQ-06", "Website quality", "Site reachable", "FAIL", "critical",
                     evidence="No page returned a usable HTML response: " + "; ".join(
                         f"{p['url']} → {p.get('status')} {p.get('error') or ''}" for p in self.pages[:5]),
                     policy="Editorial & professional > Site inaccessible", policy_key="P3",
                     why="Google can't review a store it can't load.", rec="Make the site reachable for everyone, Google included.")
            return self.findings
        self.access(); self.business(); self.policies(); self.products_checks(); self.landing()
        self.trust(); self.quality(); self.dropship(); self.technical(); self.footer(); self.extra()
        return self.findings

    def access(self):
        pw = self.pdata.get("password_protected") or any("/password" in (p.get("final_url") or "") for p in self.pages[:3])
        cs = [p for p in [self.home] if p and re.search(r"coming soon|under construction|opening soon|store is closed", p.get("text", "")[:3000], re.I)]
        if pw or cs:
            self.add("WQ-06", "Website quality", "Store is password-protected or 'coming soon'", "FAIL", "critical",
                     evidence="Homepage redirects to /password." if pw else "Homepage text says coming soon/under construction.",
                     urls=[self.c.get("store_url")], policy="Editorial & professional > Site inaccessible", policy_key="P3",
                     why="Reviewers and shoppers can't see products.", rec="Remove the password / launch the store.")
        else:
            self.add("WQ-06", "Website quality", "Store is open (no password or coming-soon page)", "PASS", "critical",
                     evidence=f"Homepage {self.home['url'] if self.home else ''} returned {self.home.get('status') if self.home else ''}.",
                     urls=[self.home["url"]] if self.home else [])

    def business(self):
        contact = self.find_policy("contact")
        foot = " ".join((p.get("footer_text") or "") for p in ([self.home] if self.home else []) + self.products[:1])
        contactish = contact + ([self.home] if self.home else [])
        emails = set()
        for p in self.ok:
            emails.update(e.lower() for e in p.get("mailto", []))
        for p in contactish:
            emails.update(e.lower() for e in p.get("emails", []) if not re.search(r"sentry|wixpress|example\.|@2x|domain\.com", e, re.I))
        site_dom = self.c.get("host", "").replace("www.", "")
        if not emails:
            self.add("BT-02", "Business trust", "No email address found on the site", "FAIL", "critical",
                     evidence="No mailto link and no email in Contact page, homepage or footer.",
                     urls=[p["url"] for p in contact] or [self.c.get("store_url")],
                     policy="Editorial & professional > Insufficient contact information", policy_key="P3",
                     why="Google needs a clear way to contact the business; no email reads as a hidden business.",
                     rec="Show a monitored email (ideally on your domain) on the Contact page and in the footer.")
        else:
            free = [e for e in emails if FREE_MAIL.search(e)]
            own = [e for e in emails if site_dom and site_dom in e]
            res = "WARN" if free and not own else "PASS"
            self.add("BT-02", "Business trust", "Email address shown" if res == "PASS" else "Only free webmail address shown",
                     res, "critical" if res == "PASS" else "medium", evidence="Emails found: " + ", ".join(sorted(emails)[:6]),
                     urls=[p["url"] for p in contact[:2]], policy="Editorial & professional > Insufficient contact information",
                     policy_key="P3", why="A free webmail address looks less like an established business." if res == "WARN" else "",
                     rec="Use an address on your own domain (support@yourdomain)." if res == "WARN" else "")
        if len(emails) > 2:
            self.add("BT-07", "Business trust", "Several different email addresses on the site", "WARN", "high",
                     evidence=", ".join(sorted(emails)[:8]), policy="Misrepresentation; Insufficient contact information",
                     policy_key="P2", why="Different contact details look like a copied template or several businesses.",
                     rec="Use one support address everywhere.")
        phones = set()
        for p in contactish + self.ok:
            phones.update(re.sub(r"[^\d+]", "", t) for t in p.get("tel", []))
        for p in contactish:
            phones.update(re.sub(r"[^\d+]", "", t) for t in p.get("phones_in_text", []))
        phones = {x for x in phones if 8 <= len(x.replace("+", "")) <= 15}
        if phones:
            self.add("BT-03", "Business trust", "Phone number shown (confirm it is answered)", "PASS", "high",
                     evidence="Numbers found: " + ", ".join(sorted(phones)[:5]), urls=[p["url"] for p in contact[:1]])
        else:
            self.add("BT-03", "Business trust", "No phone number found", "FAIL", "high",
                     evidence="No tel: link and no phone-like number on Contact page, homepage or footer.",
                     urls=[p["url"] for p in contact[:1]], policy="Editorial & professional > Insufficient contact information",
                     policy_key="P3", why="Missing phone weakens the contact information Google checks.",
                     rec="Add a real business phone number to the Contact page and footer.")
        addr = self.find_address(contactish + self.find_policy("terms")[:1] + self.find_policy("returns")[:1])
        if addr:
            self.add("BT-04", "Business trust", "Address-like text found — confirm it is a real business location", "NOT_CHECKED",
                     "critical", evidence="Candidate: " + addr[0] + " (on " + addr[1] + "). Look the address up: virtual office, "
                     "mail-drop or a home address presented as a warehouse is a FAIL.", urls=[addr[1]])
        else:
            self.add("BT-04", "Business trust", "No physical business address found", "FAIL", "critical",
                     evidence="No street address, postcode or PostalAddress markup on Contact, homepage, footer, Terms or Returns.",
                     urls=[p["url"] for p in contact[:1]] or [self.c.get("store_url")],
                     policy="Misrepresentation > Unacceptable business practices (hiding location); Insufficient contact information",
                     policy_key="P2", why="A reviewer can't tell where the business is, which reads as hiding its location.",
                     rec="Show the real business address on the Contact page, footer and Terms; use the same in Merchant Center.")
        about = self.find_policy("about")
        if not about:
            self.add("BT-08", "Business trust", "No About page found", "FAIL", "high",
                     evidence="No /about, /pages/about-us or similar page with content.",
                     policy="Website needs improvement (clear About page)", policy_key="P4",
                     why="Google lists a clear About page among the information a functional store needs.",
                     rec="Create an About page: who runs the store, where, since when, what you sell and why.")
        else:
            a = about[0]
            m = GENERIC_ABOUT.findall(a.get("text", ""))
            if a.get("word_count", 0) < 150 or len(m) >= 2:
                self.add("BT-08", "Business trust", "About page is thin or generic", "WARN", "high",
                         evidence=f"{a.get('word_count')} words; generic phrases: {', '.join(sorted(set(x if isinstance(x, str) else x[0] for x in m)))[:200] or 'none'}",
                         urls=[a["url"]], policy="Website needs improvement (clear About page)", policy_key="P4",
                         why="A generic About page doesn't show a real business behind the store.",
                         rec="Name the people, place and history; explain how products are chosen and shipped.")
            else:
                self.add("BT-08", "Business trust", "About page has content (confirm it is specific)", "NOT_CHECKED", "high",
                         evidence=f"{a.get('word_count')} words at {a['url']}. Read it: real names, place, history?", urls=[a["url"]])
        bad_social = []
        for p in ([self.home] if self.home else []):
            for l in p.get("links", []):
                h = l.get("href") or ""
                if any(s in h for s in SOCIAL_HOSTS):
                    path = urllib.parse.urlparse(h).path.strip("/")
                    if path in ("", "shopify", "shopifyplus", "wordpress", "woocommerce", "people", "pages") or path.startswith("sharer"):
                        bad_social.append(h)
        if bad_social:
            self.add("BT-12", "Business trust", "Social icons link to default or empty profiles", "FAIL", "medium",
                     evidence=", ".join(sorted(set(bad_social))[:6]), urls=[self.home["url"]],
                     policy="Website needs improvement (social media linked correctly)", policy_key="P4",
                     why="Template social links look like an unfinished site.", rec="Link real profiles or remove the icons.")

    def find_address(self, pages):
        for p in pages:
            for j in p.get("jsonld", []):
                a = j.get("address") if isinstance(j, dict) else None
                if isinstance(a, dict) and (a.get("streetAddress") or a.get("postalCode")):
                    return (", ".join(str(a.get(k)) for k in ("streetAddress", "addressLocality", "postalCode", "addressCountry") if a.get(k)), p["url"])
            txt = (p.get("footer_text") or "") + " " + p.get("text", "")
            pats = [r"\b\d{1,5}[A-Za-z]?\s+[A-Z][\w'.-]+(?:\s+[A-Z][\w'.-]+)*\s+(Street|St\.?|Road|Rd\.?|Avenue|Ave\.?|Lane|Ln\.?|Drive|Dr\.?|Way|Boulevard|Blvd\.?|Court|Ct\.?|Place|Pl\.?|Close|Parade|Terrace|Highway|Hwy)\b",
                    r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b",                       # UK postcode
                    r"\b[A-Z][a-z]+,\s*[A-Z]{2}\s+\d{5}(-\d{4})?\b",                 # US city, ST 12345
                    r"\b(Straße|Strasse|str\.|Rue|Calle|Via|Weg)\s+\w+\s*\d+"]
            for pat in pats:
                m = re.search(pat, txt)
                if m:
                    return (self.quote(txt, m, 80), p["url"])
        return None

    def policies(self):
        specs = [("PO-01", "returns", "Return & refund policy", "critical", "Editorial & professional > Missing return and refund policy", "P3"),
                 ("PO-10", "shipping", "Shipping policy", "critical", "Website needs improvement (shipping information)", "P4"),
                 ("PO-15", "privacy", "Privacy policy", "high", "Data collection & use (appropriate disclosures)", "P7"),
                 ("PO-16", "terms", "Terms of Service", "high", "Checkout requirements > Provide relevant information", "P6")]
        self.pol = {}
        for id_, kind, name, sev, pol, key in specs:
            pages = self.find_policy(kind)
            self.pol[kind] = pages
            if not pages:
                self.add(id_, "Policies", f"{name} page not found", "FAIL", sev,
                         evidence=f"No page with content found at the usual {kind} URLs, in menus or sitemaps.",
                         policy=pol, policy_key=key, why=f"Google expects a clear, easy-to-find {name.lower()}.",
                         rec=f"Create a specific {name.lower()} and link it in the footer.")
            else:
                p = pages[0]
                res = "PASS" if p["word_count"] >= 120 else "WARN"
                self.add(id_, "Policies", f"{name} page exists" + ("" if res == "PASS" else " but is very short"), res, sev,
                         evidence=f"{p['url']} — {p['word_count']} words.", urls=[p["url"]], policy=pol, policy_key=key,
                         why="" if res == "PASS" else "A very short policy usually misses required details.",
                         rec="" if res == "PASS" else f"Expand the {name.lower()} with every detail in the checklist.")
        r = self.text_of(self.pol.get("returns", [])[:2])
        rurl = [p["url"] for p in self.pol.get("returns", [])[:1]]
        if r:
            days = re.findall(r"(\d{1,3})\s*(?:-|\s)?(?:calendar |business |working )?days?", r, re.I)
            if not days:
                self.add("PO-02", "Policies", "Return window in days not stated", "FAIL", "high", evidence="No 'N days' found in the return policy.",
                         urls=rurl, policy="Return policies; Editorial & professional > return and refund policy", policy_key="P8",
                         why="The return time frame is a required detail.", rec="State: 'You can return items within 30 days of delivery.'")
            else:
                from_del = re.search(r"days?\s+(?:of|from|after)\s+(?:the\s+)?(?:date\s+of\s+)?(delivery|receiv|receipt|arriv)", r, re.I)
                from_buy = re.search(r"days?\s+(?:of|from|after)\s+(?:the\s+)?(?:date\s+of\s+)?(purchase|order|buying|dispatch|shipment)", r, re.I)
                res = "PASS" if from_del else ("WARN" if from_buy else "WARN")
                self.add("PO-02", "Policies", "Return window stated" if res == "PASS" else "Return window does not clearly start at delivery",
                         res, "high", evidence="Days found: " + ", ".join(sorted(set(days))[:5]) + (f"; {self.quote(r, from_buy)}" if from_buy else ""),
                         urls=rurl, policy="Misrepresentation > Hidden conditions (return window from purchase)", policy_key="P2",
                         why="" if res == "PASS" else "A window that starts at purchase shortens returns for slow cross-border deliveries.",
                         rec="" if res == "PASS" else "Count the return window from the day of delivery.")
            checks = [
                ("PO-04", r"how to (start|request|make|initiate) a return|to (start|initiate|request) a return|return (form|portal|request)|contact us at .*@|email us", "How to start a return", "high", "P3"),
                ("PO-05", r"return (shipping|postage|delivery) (cost|fee|charge)s?|free returns?|prepaid (return )?label|return label|customer (is|are|will be)? ?responsible for (the )?(return )?(shipping|postage)|pay(s)? for return", "Who pays return shipping", "high", "P2"),
                ("PO-06", r"restocking", "Restocking fee disclosed", "medium", "P2"),
                ("PO-07", r"refund.{0,120}(\d+\s*(business |working )?days|within|original (form|method) of payment|original payment)", "Refund method and processing time", "high", "P8"),
                ("PO-08", r"defective|damaged|faulty|wrong item|incorrect item", "Defective / damaged item process", "medium", "P8"),
            ]
            for id_, pat, name, sev, key in checks:
                m = re.search(pat, r, re.I)
                self.add(id_, "Policies", name + (" — stated" if m else " — not found in the return policy"),
                         "PASS" if m else ("WARN" if id_ == "PO-06" else "FAIL"), sev,
                         evidence=self.quote(r, m) if m else "Searched the return policy text; nothing matched.", urls=rurl,
                         policy="Return policies / Misrepresentation (omitted costs, hidden conditions)", policy_key=key,
                         why="" if m else "Google expects return method, fees and refund handling to be clear before purchase.",
                         rec="" if m else f"Add a clear sentence on: {name.lower()}.")
        else:
            for id_ in ("PO-02", "PO-04", "PO-05", "PO-06", "PO-07", "PO-08"):
                self.add(id_, "Policies", "Return policy details", "NOT_CHECKED", "high", evidence="No return policy page to read (see PO-01).")
        s = self.text_of(self.pol.get("shipping", [])[:2])
        surl = [p["url"] for p in self.pol.get("shipping", [])[:1]]
        if s:
            cost = re.search(r"free (shipping|delivery)|shipping (cost|rate|fee)s?|[$£€]\s?\d|\d+(\.\d+)?\s?(usd|gbp|eur)|flat rate|calculated at checkout", s, re.I)
            proc = re.search(r"(processing|handling|dispatch|fulfil+ment)\s+(time|within|takes|in)|processed within|ships? within|dispatched within", s, re.I)
            trans = re.search(r"(delivery|transit|shipping)\s+(time|takes|within)|arrive[s]? (in|within)|\d+\s*(-|to|–)\s*\d+\s*(business |working )?days", s, re.I)
            duties = re.search(r"duties|customs|import (tax|fee|charge)s?|vat", s, re.I)
            countries = re.search(r"we (ship|deliver) to|countries|worldwide|international|united states|united kingdom|nationwide|within the", s, re.I)
            for id_, m, name, sev, pk in [("PO-12", cost, "Shipping costs stated", "high", "P2"),
                                          ("PO-13", proc and trans, "Handling time and transit time stated", "high", "P2"),
                                          ("PO-14", duties, "Customs/duties responsibility stated", "medium", "P2"),
                                          ("PO-11", countries, "Shipping countries stated", "medium", "P6")]:
                ev = self.quote(s, m) if m and hasattr(m, "start") else ("Found processing and transit wording." if m else "Not found in the shipping policy.")
                if id_ == "PO-13" and not m:
                    ev = f"processing wording: {'yes' if proc else 'no'}; transit wording: {'yes' if trans else 'no'}"
                self.add(id_, "Policies", name if m else name.replace("stated", "not stated"), "PASS" if m else ("WARN" if id_ == "PO-14" else "FAIL"),
                         sev, evidence=ev, urls=surl, policy="Misrepresentation > omitted costs / hidden conditions; Checkout requirements",
                         policy_key=pk, why="" if m else "Shoppers must see costs and delivery times before buying.",
                         rec="" if m else f"Add to the shipping policy: {name.lower().replace(' stated', '')}.")
        else:
            for id_ in ("PO-11", "PO-12", "PO-13", "PO-14"):
                self.add(id_, "Policies", "Shipping policy details", "NOT_CHECKED", "high", evidence="No shipping policy page to read (see PO-10).")
        alltxt = self.text_of(self.pol.get("terms", []) + self.pol.get("returns", []) + self.find_policy("cancellation") + self.find_policy("faq"))
        m = re.search(r"cancel(l)?(ation|ing)? (an |your )?order|cancel(l)?ation polic", alltxt, re.I)
        self.add("PO-17", "Policies", "Order cancellation terms" + (" found" if m else " not found"), "PASS" if m else "WARN", "medium",
                 evidence=self.quote(alltxt, m) if m else "No cancellation wording in Terms, Returns, FAQ or a cancellation page.",
                 policy="Misrepresentation > transaction conditions", policy_key="P2",
                 rec="" if m else "Explain how and until when an order can be cancelled.")
        pay = self.find_policy("payment")
        alltxt2 = self.text_of(pay + self.find_policy("faq") + self.pol.get("terms", []))
        m = re.search(r"we accept|payment methods?|accepted payments?|pay (with|by|using)|visa|mastercard|paypal", alltxt2, re.I)
        self.add("PO-18", "Policies", "Payment methods explained" + ("" if m else " — not found"), "PASS" if m else "WARN", "medium",
                 evidence=self.quote(alltxt2, m) if m else "No payment page or payment section in FAQ/Terms.",
                 urls=[p["url"] for p in pay[:1]], policy="Misrepresentation > omitted payment model", policy_key="P2",
                 rec="" if m else "Add a payment section listing the methods offered at checkout.")
        polpages = sum((self.pol.get(k, []) for k in ("returns", "shipping", "privacy", "terms")), [])
        hits = []
        for p in polpages:
            for m in PLACEHOLDER.finditer(p.get("text", "")):
                hits.append(f"{p['url']}: {self.quote(p['text'], m, 70)}")
        self.add("PO-20", "Policies", "Template placeholders in policies" if hits else "No template placeholders in policies",
                 "FAIL" if hits else ("PASS" if polpages else "NOT_CHECKED"), "critical", evidence="; ".join(hits[:5]) or f"Scanned {len(polpages)} policy pages.",
                 urls=[h.split(": ")[0] for h in hits], policy="Website needs improvement (placeholders)", policy_key="P4",
                 why="Placeholder policy text shows the store isn't finished and the policy isn't real.", rec="Replace every placeholder with your details.")
        # PO-19 conflicting return windows across the site
        windows = defaultdict(set)
        for p in self.ok:
            for m in re.finditer(r"(\d{1,3})[- ]?days?\s+(?:money[- ]back|return|refund|to return|guarantee|for (a )?(full )?refund)", p.get("text", ""), re.I):
                windows[m.group(1)].add(p["url"])
            for m in re.finditer(r"return[^.]{0,60}?within\s+(\d{1,3})\s*days", p.get("text", ""), re.I):
                windows[m.group(1)].add(p["url"])
        if len(windows) > 1:
            ev = "; ".join(f"{d} days on {len(u)} page(s), e.g. {sorted(u)[0]}" for d, u in sorted(windows.items(), key=lambda x: -len(x[1]))[:4])
            self.add("PO-19", "Policies", "Different return windows on different pages", "FAIL", "high", evidence=ev,
                     urls=[u for s_ in windows.values() for u in s_], policy="Return policies (consistent across site and Merchant Center); Misrepresentation",
                     policy_key="P8", why="Conflicting terms look misleading and stop Google verifying the return policy.",
                     rec="Use one return window everywhere (policy, FAQ, banners, product pages, Merchant Center).")
        elif windows:
            d = list(windows)[0]
            self.add("PO-19", "Policies", f"Return window consistent across pages ({d} days) — compare with Merchant Center", "NOT_CHECKED", "high",
                     evidence=f"{d} days found on {len(windows[d])} page(s). Delivery times and costs still need a manual comparison.")

    def products_checks(self):
        prods = self.products
        cat = self.catalog
        if not prods and not cat:
            for id_ in ("PP-01", "PP-02", "PP-09", "PP-14"):
                self.add(id_, "Product pages", "Product checks", "NOT_CHECKED", "high", evidence="No product pages were fetched.")
            return
        promo = [(p["url"], p.get("h1", [""])[0] if p.get("h1") else p.get("title", "")) for p in prods]
        promo = [(u, t) for u, t in promo if t and (PROMO.search(t) or (len(t) > 12 and t.upper() == t) or re.search(r"[\U0001F300-\U0001FAFF]", t))]
        self.add("PP-01", "Product pages", f"Promotional text, caps or emoji in {len(promo)} product title(s)" if promo else "Product titles free of promo text, caps and emoji",
                 "FAIL" if promo else "PASS", "medium", evidence="; ".join(f"'{t[:70]}'" for _, t in promo[:5]) or f"Checked {len(prods)} titles.",
                 urls=[u for u, _ in promo], policy="Product data specification (title); Editorial", policy_key="P9",
                 why="Promo words and caps in titles get products disapproved.", rec="Titles: brand + product type + key attributes, no promo text.")
        descs = {}
        for c in cat:
            descs[c.get("handle") or c.get("title")] = c.get("body_text", "")
        if not descs:
            for p in prods:
                descs[p["url"]] = p.get("text", "")[:3000]
        thin = [h for h, d in descs.items() if len((d or "").split()) < 50]
        self.add("WQ-08", "Website quality", f"{len(thin)} of {len(descs)} products have descriptions under 50 words" if thin else "Product descriptions have substance (50+ words)",
                 "WARN" if thin and len(thin) < len(descs) / 3 else ("FAIL" if thin else "PASS"), "medium",
                 evidence=", ".join(thin[:8]), policy="Editorial & professional > complete product details", policy_key="P3",
                 why="Thin descriptions read as an unfinished or generic store.", rec="Write specific descriptions: what it is, materials, sizes, use, care.", effort="advanced")
        items = [(h, " ".join((d or "").lower().split())[:1500]) for h, d in descs.items() if len((d or "").split()) >= 30][:300]
        dup = []
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i][1], items[j][1]
                if abs(len(a) - len(b)) < 0.5 * max(len(a), len(b)) and SequenceMatcher(None, a[:600], b[:600]).quick_ratio() > 0.9 \
                        and SequenceMatcher(None, a[:600], b[:600]).ratio() > 0.85:
                    dup.append((items[i][0], items[j][0]))
            if len(dup) > 40:
                break
        self.add("WQ-07", "Website quality", f"{len(dup)} pair(s) of near-identical product descriptions" if dup else "No near-identical product descriptions",
                 "FAIL" if len(dup) >= 5 else ("WARN" if dup else "PASS"), "medium",
                 evidence="; ".join(f"{a} ≈ {b}" for a, b in dup[:6]) or f"Compared {len(items)} descriptions.",
                 policy="Website needs improvement (customised for your business)", policy_key="P4",
                 why="Copied or templated descriptions are a low-quality / dropshipping signal.", rec="Write a unique description per product.", effort="advanced")
        claims, prohib, brands, supplier, urgency = [], [], [], [], []
        for p in prods:
            t = p.get("text", "")
            title = (p.get("h1") or [p.get("title", "")])[0] if (p.get("h1") or p.get("title")) else ""
            for lst, rx, src in ((claims, CLAIMS, t), (prohib, PROHIBITED, title + " " + t[:4000]), (brands, BRANDS, title),
                                 (supplier, SUPPLIER, t), (urgency, URGENCY, t)):
                m = rx.search(src)
                if m:
                    lst.append((p["url"], self.quote(src, m, 70)))
        for c in cat:
            if not prods:
                for lst, rx, src in ((claims, CLAIMS, c.get("body_text", "")), (brands, BRANDS, c.get("title", "")),
                                     (supplier, SUPPLIER, c.get("body_text", ""))):
                    m = rx.search(src or "")
                    if m:
                        lst.append((c.get("handle"), self.quote(src, m, 70)))
        self.add("PP-03", "Product pages", f"Health/unrealistic claims on {len(claims)} product page(s)" if claims else "No health or unrealistic claims found by the keyword scan",
                 "FAIL" if claims else "PASS", "critical", evidence="; ".join(f"{u}: {q}" for u, q in claims[:5]) or "Keyword scan only; read the copy too.",
                 urls=[u for u, _ in claims], policy="Misrepresentation > Unreliable claims; Healthcare and medicines", policy_key="P2",
                 why="Claims you can't prove are treated as misleading.", rec="Remove or substantiate every claim.")
        self.add("PP-19", "Product pages", f"Possible prohibited/restricted products ({len(prohib)})" if prohib else "No prohibited/restricted keywords found",
                 "WARN" if prohib else "PASS", "critical", evidence="; ".join(f"{u}: {q}" for u, q in prohib[:6]) or "Keyword scan only; review the catalogue.",
                 urls=[u for u, _ in prohib], policy="Counterfeit products; Dangerous products; Healthcare and medicines", policy_key="P15",
                 why="Restricted or counterfeit items can suspend the account without warning.", rec="Remove them from the feed (or the store), or confirm they are allowed in the country.")
        self.add("AX-12", "Additional", f"Other brands' names in {len(brands)} product title(s)" if brands else "No famous brand names in product titles",
                 "WARN" if brands else "PASS", "high", evidence="; ".join(f"{u}: {q}" for u, q in brands[:6]),
                 urls=[u for u, _ in brands], policy="Trademarks; Counterfeit products", policy_key="P15",
                 why="Using another brand's name for an unbranded item reads as counterfeit or trademark misuse.", rec="Remove brand names unless you sell the genuine brand.")
        self.add("DR-02", "Dropshipping risk", f"Supplier fingerprints in {len(supplier)} product page(s)" if supplier else "No supplier text fingerprints found",
                 "FAIL" if len(supplier) >= 3 or (prods and len(supplier) >= 0.2 * len(prods)) else ("WARN" if supplier else "PASS"), "high",
                 evidence="; ".join(f"{u}: {q}" for u, q in supplier[:5]), urls=[u for u, _ in supplier],
                 policy="Website needs improvement; Misrepresentation", policy_key="P4",
                 why="Copied supplier listings are the clearest sign of a generic dropshipping store.", rec="Rewrite descriptions and remove supplier text.", effort="advanced")
        self.add("PP-18", "Product pages", f"Urgency/scarcity wording on {len(urgency)} product page(s) — confirm it is real" if urgency else "No fake-urgency wording found in page text",
                 "WARN" if urgency else "PASS", "high", evidence="; ".join(f"{u}: {q}" for u, q in urgency[:5]) +
                 ("" if urgency else " (timers drawn by JavaScript are not visible to this scan; check in a browser)"),
                 urls=[u for u, _ in urgency], policy="Misrepresentation (misleading); Dishonest pricing", policy_key="P2",
                 why="Timers that reset and invented stock counts are misleading.", rec="Remove the urgency app or show only real data.")
        # vendors / brand
        vend = Counter((c.get("vendor") or "").strip().lower() for c in cat)
        badv = {v: n for v, n in vend.items() if v in DEFAULT_VENDORS}
        if cat:
            self.add("PP-10", "Product pages", f"Default or marketplace vendor/brand on {sum(badv.values())} product(s)" if badv else "Vendor/brand set on all products",
                     "FAIL" if badv else "PASS", "high", evidence=", ".join(f"'{v or '(empty)'}' ×{n}" for v, n in badv.items()) or ", ".join(f"{v} ×{n}" for v, n in vend.most_common(3)),
                     policy="Product data specification (brand); Counterfeit/Trademarks", policy_key="P9",
                     why="'AliExpress', 'Default' or empty brands look like an unfinished dropshipping catalogue.", rec="Set the brand to your own brand or the real manufacturer.")
        # compare-at prices
        disc = []
        priced = 0
        for c in cat:
            for v in c.get("variants", []) or [{"price": c.get("price"), "compare_at_price": c.get("regular_price") if c.get("sale_price") else None}]:
                try:
                    pr = float(v.get("price") or 0)
                    ca = float(v.get("compare_at_price") or 0)
                except (TypeError, ValueError):
                    continue
                if pr > 0:
                    priced += 1
                    if ca > pr:
                        disc.append((c.get("handle"), round(100 * (1 - pr / ca))))
                break
        if priced:
            share = len(disc) / priced
            avg = sum(d for _, d in disc) / len(disc) if disc else 0
            big = [h for h, d in disc if d >= 60]
            res = "FAIL" if share > 0.5 or big else ("WARN" if share > 0.3 else "PASS")
            self.add("PP-08", "Product pages", f"{round(share * 100)}% of products on 'sale', average discount {round(avg)}%" + (f", {len(big)} at 60%+" if big else ""),
                     res, "high", evidence=", ".join(f"{h} -{d}%" for h, d in disc[:8]) or "No compare-at prices.",
                     policy="Misrepresentation > Dishonest pricing (misleading pricing)", policy_key="P2",
                     why="Permanent or inflated 'was' prices are misleading pricing." if res != "PASS" else "",
                     rec="Keep compare-at prices only where the product was really sold at that price recently." if res != "PASS" else "")
            self.add("DR-05", "Dropshipping risk", "Discounts look unrealistic" if res == "FAIL" else "Discount pattern looks normal", "FAIL" if res == "FAIL" else "PASS",
                     "high", evidence=f"{len(disc)}/{priced} products discounted, average {round(avg)}%.", policy="Misrepresentation > Dishonest pricing", policy_key="P2")
        # SKUs and GTINs
        skus = Counter()
        missing_sku, bad_gtin = 0, []
        for c in cat:
            for v in c.get("variants", []) or [c]:
                s = (v.get("sku") or "").strip()
                if s:
                    skus[s] += 1
                else:
                    missing_sku += 1
                g = re.sub(r"\D", "", str(v.get("barcode") or ""))
                if g and not gtin_ok(g):
                    bad_gtin.append(f"{c.get('handle')}: {g}")
        dupe = [s for s, n in skus.items() if n > 1]
        if cat:
            res = "FAIL" if bad_gtin or dupe else ("WARN" if missing_sku else "PASS")
            self.add("PP-11", "Product pages", "SKU / GTIN problems" if res != "PASS" else "Every variant has a unique SKU; barcodes valid",
                     res, "high" if bad_gtin else "medium",
                     evidence="; ".join(filter(None, [f"{missing_sku} variant(s) without SKU" if missing_sku else "",
                                                      f"duplicate SKUs: {', '.join(dupe[:6])}" if dupe else "",
                                                      f"invalid GTINs: {', '.join(bad_gtin[:5])}" if bad_gtin else ""])) or f"{sum(skus.values())} SKUs checked.",
                     policy="Product data specification (identifiers)", policy_key="P9",
                     why="Invalid GTINs get products disapproved; duplicate SKUs break feed matching." if res != "PASS" else "",
                     rec="Give every variant a unique SKU; use only real GTINs, otherwise identifier_exists = no." if res != "PASS" else "")
        # images
        noimg = [c.get("handle") for c in cat if not c.get("images")]
        small = [c.get("handle") for c in cat if c.get("images") and (c["images"][0].get("width") or 9999) < 500]
        alic = [c.get("handle") for c in cat if any("alicdn" in (i.get("src") or "") for i in c.get("images") or [])]
        if cat:
            self.add("WQ-09", "Website quality", f"{len(noimg)} product(s) without images" if noimg else "Every product has at least one image",
                     "FAIL" if noimg else "PASS", "high", evidence=", ".join(noimg[:8]), policy="Landing page requirements; Image requirements", policy_key="P11",
                     why="A product with no image can't be listed.", rec="Upload real product images.")
            if small:
                self.add("PP-04", "Product pages", f"Main image under 500 px wide on {len(small)} product(s)", "FAIL", "high", evidence=", ".join(small[:8]),
                         policy="Image requirements", policy_key="P11", why="Images below Google's minimum size are disapproved.", rec="Use images at least 1000–1500 px.")
            if alic:
                self.add("DR-02b", "Dropshipping risk", f"Images loaded from AliExpress CDN on {len(alic)} product(s)", "FAIL", "medium", evidence=", ".join(alic[:6]),
                         policy="Website needs improvement", policy_key="P4", why="Hot-linked supplier images are a dropshipping fingerprint.", rec="Upload cleaned images to your own store.")
        alt_total = alt_missing = 0
        for p in prods:
            for im in p.get("images", []):
                if im.get("zone") in ("header", "footer"):
                    continue
                alt_total += 1
                if not (im.get("alt") or "").strip():
                    alt_missing += 1
        if alt_total:
            r = alt_missing / alt_total
            self.add("PP-05", "Product pages", f"{round(r * 100)}% of product-page images have no alt text", "WARN" if r > 0.2 else "PASS", "low",
                     evidence=f"{alt_missing}/{alt_total} images without alt.", rec="Add descriptive alt text." if r > 0.2 else "")
        # structured data on product pages
        nosd, nofields, multi = [], [], []
        for p in prods:
            prodj = [j for j in p.get("jsonld", []) if "Product" in str(j.get("@type")) and "ProductGroup" not in str(j.get("@type"))]
            groups = [j for j in p.get("jsonld", []) if "ProductGroup" in str(j.get("@type"))]
            for g in groups:
                hv = g.get("hasVariant") or []
                prodj.extend(x for x in (hv if isinstance(hv, list) else [hv]) if isinstance(x, dict))
            if not prodj:
                nosd.append(p["url"])
                continue
            offers = offers_of(prodj[0])
            miss = []
            if not offers:
                miss.append("offers")
            else:
                o = offers[0]
                for f in ("price", "priceCurrency", "availability"):
                    if not (o.get(f) or (f == "price" and o.get("lowPrice"))):
                        miss.append(f)
                if not (o.get("itemCondition") or prodj[0].get("itemCondition")):
                    miss.append("itemCondition")
                if o.get("price") and "," in str(o.get("price")):
                    miss.append("price uses a comma")
            if miss:
                nofields.append(f"{p['url']}: missing {', '.join(miss)}")
            prices = {str(o.get("price")) for j in prodj[:1] for o in offers_of(j)}
            if len([j for j in p.get("jsonld", []) if j.get("@type") == "Product"]) > 1:
                multi.append(p["url"])
        if prods:
            self.add("PP-14", "Product pages", f"No Product structured data on {len(nosd)} of {len(prods)} product pages" if nosd else "Product structured data present on every product page",
                     "FAIL" if nosd else "PASS", "high", evidence=", ".join(nosd[:6]) or f"{len(prods)} pages checked (server HTML).",
                     urls=nosd, policy="Structured data for Merchant Center; Landing page (structured data in initial HTML)", policy_key="P10",
                     why="Without price/availability markup in the HTML Google can't verify the landing page.", rec="Output Product + Offer JSON-LD in the theme.", effort="advanced")
            self.add("ST-02", "SEO & technical", f"Required Offer fields missing on {len(nofields)} page(s)" if nofields else "Offer markup has price, priceCurrency, availability and itemCondition",
                     "FAIL" if [x for x in nofields if "price," in x or "priceCurrency" in x or "availability" in x or x.endswith("price")] else ("WARN" if nofields else ("PASS" if len(nosd) < len(prods) else "NOT_CHECKED")),
                     "high", evidence="; ".join(nofields[:5]), policy="Structured data for Merchant Center (required for automatic item updates)", policy_key="P10",
                     rec="Add the missing Offer properties." if nofields else "", effort="advanced")
            if multi:
                self.add("ST-03", "SEO & technical", f"Several Product blocks on {len(multi)} page(s)", "WARN", "medium", evidence=", ".join(multi[:5]),
                         policy="Structured data", policy_key="P10", rec="Keep one source of Product markup (theme or app).")
        # availability vs button
        mism = []
        for p in prods:
            avail = [str(o.get("availability", "")) for j in p.get("jsonld", []) if "Product" in str(j.get("@type")) for o in offers_of(j)]
            btxt = " ".join(((b.get("text") or "") + " " + (b.get("aria") or "") + " " + (b.get("name") or "")).lower() for b in p.get("buttons", []))
            sold = re.search(r"sold out|out of stock|unavailable", btxt)
            add = [b for b in p.get("buttons", []) if re.search(r"add to (cart|bag|basket)|buy now|add", (b.get("text") or "") + (b.get("name") or ""), re.I)]
            add_active = any(not b.get("disabled") for b in add)
            if avail:
                first = avail[0]
                if "InStock" in first and sold and not add_active:
                    mism.append(f"{p['url']}: markup InStock, page shows sold out")
                elif ("OutOfStock" in first or "SoldOut" in first) and add_active and not sold:
                    mism.append(f"{p['url']}: markup OutOfStock, Add to cart active")
        if prods:
            self.add("PP-09", "Product pages", f"Availability mismatch on {len(mism)} page(s)" if mism else "Availability in markup matches the buy button (server HTML)",
                     "FAIL" if mism else "PASS", "critical", evidence="; ".join(mism[:5]) or f"{len(prods)} pages checked; confirm visually for JS-driven buttons.",
                     urls=[m.split(":")[0] + ":" + m.split(":")[1] for m in mism], policy="Landing page requirements (availability)", policy_key="P5",
                     why="Availability that disagrees with the page leads to disapprovals and, at scale, misrepresentation.", rec="Fix inventory tracking and the theme's sold-out state.")
        # ratings
        perfect = []
        for p in prods:
            for j in p.get("jsonld", []):
                ar = j.get("aggregateRating") if isinstance(j, dict) else None
                if isinstance(ar, dict):
                    try:
                        if float(ar.get("ratingValue", 0)) >= 4.95 and int(float(ar.get("reviewCount") or ar.get("ratingCount") or 0)) >= 20:
                            perfect.append(f"{p['url']}: {ar.get('ratingValue')} from {ar.get('reviewCount') or ar.get('ratingCount')}")
                    except (TypeError, ValueError):
                        pass
        rv = re.compile(r"fast shipping to|good seller|seller (is|was) (very )?(good|nice)|recommend (the )?seller|arrived to (brazil|russia|ukraine|spain|poland)|"
                        r"thanks? (to )?the seller|corresponds to the description|aliexpress", re.I)
        rtexts = [(p["url"], self.quote(p["text"], m, 70)) for p in prods for m in [rv.search(p.get("text", ""))] if m]
        if perfect or rtexts:
            self.add("PP-15", "Product pages", "Review pattern needs a manual check (possible imported or inflated reviews)", "WARN", "critical",
                     evidence="; ".join(perfect[:3] + [f"{u}: {q}" for u, q in rtexts[:3]]), urls=[u for u, _ in rtexts],
                     policy="Misrepresentation (deceptive practices)", policy_key="P2",
                     why="Imported marketplace reviews and perfect scores across many reviews look fake.", rec="Remove imported reviews; collect reviews from real orders.")
        else:
            self.add("PP-15", "Product pages", "Reviews: no automatic red flags — read 10+ reviews to confirm", "NOT_CHECKED", "critical",
                     evidence="Scan found no perfect-score clusters or marketplace phrasing in server HTML (review apps often load by JavaScript).")

    def landing(self):
        prods = self.products
        if not prods:
            return
        mism, cur_mism, checked = [], [], 0
        cat_by_handle = {c.get("handle"): c for c in self.catalog}
        for p in prods:
            offers = [o for j in p.get("jsonld", []) if "Product" in str(j.get("@type")) for o in offers_of(j)]
            if not offers:
                continue
            checked += 1
            sd_prices = {norm_price(o.get("price") or o.get("lowPrice")) for o in offers} - {None}
            visible = {norm_price(re.sub(r"[^\d.,]", "", v)) for v in p.get("visible_prices", [])} - {None}
            if sd_prices and visible and not (sd_prices & visible):
                mism.append(f"{p['url']}: markup {sorted(sd_prices)[:3]} vs visible {sorted(visible)[:3]}")
            handle = urllib.parse.urlparse(p["url"]).path.rstrip("/").split("/")[-1]
            c = cat_by_handle.get(handle)
            if c and c.get("variants"):
                api = {norm_price(v.get("price")) for v in c["variants"]} - {None}
                if sd_prices and api and not (sd_prices & api):
                    mism.append(f"{p['url']}: markup {sorted(sd_prices)[:3]} vs catalogue {sorted(api)[:3]}")
            ogc = (p.get("og") or {}).get("og:price:currency") or (p.get("og") or {}).get("product:price:currency")
            sdc = {str(o.get("priceCurrency") or "").upper() for o in offers} - {""}
            if ogc and sdc and ogc.upper() not in sdc:
                cur_mism.append(f"{p['url']}: markup {sorted(sdc)} vs og {ogc}")
        self.add("LP-01", "Landing page", f"Price differs between markup, page and catalogue on {len(mism)} page(s)" if mism else
                 ("Prices consistent between markup, visible page and catalogue" if checked else "Price consistency"),
                 "FAIL" if mism else ("PASS" if checked else "NOT_CHECKED"), "critical",
                 evidence="; ".join(mism[:5]) or f"{checked} product pages compared. Run compare_feed.py with the real feed too.",
                 urls=[m.split(": markup")[0] for m in mism], policy="Landing page requirements (price consistent with product data)", policy_key="P5",
                 why="Price mismatches cause disapprovals and, at scale, a misrepresentation review.", rec="Sync the feed and fix the theme markup.")
        if cur_mism:
            self.add("LP-05", "Landing page", "Currency differs between markup and page tags", "FAIL", "high", evidence="; ".join(cur_mism[:5]),
                     policy="Landing page / Checkout (currency)", policy_key="P5", rec="Show and mark up one currency for the target country.")
        vp = [p["url"] for p in self.ok if "width=device-width" not in (p.get("viewport") or "")]
        self.add("LP-07", "Landing page", f"No mobile viewport tag on {len(vp)} page(s)" if vp else "Mobile viewport tag on every page (render on a phone to finish LP-07)",
                 "FAIL" if vp else "NOT_CHECKED", "high", evidence=", ".join(vp[:5]) or "Viewport present; layout not rendered by this script.",
                 urls=vp, policy="Landing page requirements (mobile)", policy_key="P5", rec="Use a responsive theme with a device-width viewport." if vp else "")
        bc = self.pdata.get("bot_compare") or []
        diff = [b for b in bc if b.get("status_bot") != b.get("status_user") or (b.get("title_bot") or "") != (b.get("title_user") or "")
                or sorted(b.get("price_bot") or []) != sorted(b.get("price_user") or [])]
        if bc:
            self.add("LP-10", "Landing page", "Googlebot sees different content than a browser" if diff else "Googlebot and a browser get the same title, price and status",
                     "WARN" if diff else "PASS", "critical",
                     evidence="; ".join(f"{b['url']}: bot {b.get('status_bot')} '{(b.get('title_bot') or '')[:40]}' {b.get('price_bot')} / user {b.get('status_user')} '{(b.get('title_user') or '')[:40]}' {b.get('price_user')}" for b in (diff or bc)[:3]),
                     policy="Landing page (same content for bots and users); Abuse of the network (cloaking)", policy_key="P19",
                     why="Different content for Google is cloaking." if diff else "", rec="Remove bot-specific rendering (check geo/currency apps too)." if diff else "")

    def trust(self):
        su = self.c.get("store_url", "")
        sslerr = [p["url"] for p in self.pages if (p.get("error") or "").startswith("ssl")]
        if su.startswith("https") and not sslerr:
            self.add("TS-01", "Trust signals", "HTTPS with a valid certificate on all fetched pages", "PASS", "critical", evidence=f"{len(self.ok)} pages over HTTPS.")
        elif sslerr:
            self.add("TS-01", "Trust signals", "SSL errors", "FAIL", "critical", evidence=", ".join(sslerr[:5]), urls=sslerr,
                     policy="Checkout requirements (valid SSL); Data collection & use", policy_key="P6", rec="Install a valid certificate.")
        else:
            self.add("TS-01", "Trust signals", "Not crawled over HTTPS", "NOT_CHECKED", "critical", evidence="Store URL is not https (test mode?).")
        hv = self.pdata.get("host_variants") or {}
        bad = [f"{k} → {v.get('final_url')} ({v.get('status')})" for k, v in hv.items()
               if v.get("status") and not (v.get("final_url") or "").startswith(self.c.get("store_url", "").rstrip("/"))]
        if hv:
            self.add("TS-02", "Trust signals", "HTTP / www variants don't all end on the main HTTPS host" if bad else "HTTP and www variants redirect to the main HTTPS host",
                     "WARN" if bad else "PASS", "medium", evidence="; ".join(bad) or "; ".join(f"{k} → {v.get('final_url')}" for k, v in hv.items()),
                     policy="Landing page (stay on the claimed domain, minimise redirects)", policy_key="P5")
        mixed = [(p["url"], p["mixed_content"][0]) for p in self.ok if p.get("mixed_content")]
        self.add("TS-03", "Trust signals", f"Mixed content on {len(mixed)} page(s)" if mixed else "No mixed (http) content", "WARN" if mixed else "PASS", "medium",
                 evidence="; ".join(f"{u}: {m}" for u, m in mixed[:5]), urls=[u for u, _ in mixed], policy="Data collection & use (secure pages)", policy_key="P7",
                 rec="Load every resource over https." if mixed else "")
        seals = []
        for p in ([self.home] if self.home else []) + self.products[:5] + self.by_type.get("cart", []):
            for im in p.get("images", []):
                s = (im.get("src") or "") + " " + (im.get("alt") or "")
                if SEAL.search(s):
                    seals.append(f"{p['url']}: {s.strip()[:90]}")
            m = SEAL.search(p.get("text", ""))
            if m:
                seals.append(f"{p['url']}: {self.quote(p['text'], m, 60)}")
        self.add("TS-07", "Trust signals", "Trust-seal images/wording found — confirm each seal is real and links to its issuer" if seals else "No third-party trust seals found",
                 "WARN" if seals else "PASS", "critical", evidence="; ".join(sorted(set(seals))[:5]), urls=[s.split(": ")[0] for s in seals],
                 policy="Misrepresentation > Unacceptable business practices (false affiliation)", policy_key="P2",
                 why="Seals you don't hold (Norton, McAfee, 'Google verified') are false affiliation." if seals else "", rec="Remove seals that are not real subscriptions." if seals else "")
        if self.home:
            ft = (self.home.get("footer_text") or "")
            fl = self.footer_links(self.home)
            has = bool(re.search(r"@|\+?\d[\d\s()-]{7,}", ft)) or any(re.search(r"contact", (l.get("text") or "") + (l.get("href") or ""), re.I) for l in fl)
            self.add("TS-06", "Trust signals", "Contact details or a Contact link in the footer" if has else "No contact details or Contact link in the footer",
                     "PASS" if has else "FAIL", "high", evidence=ft[:200] if has else "Footer text and links have no email, phone or Contact link.",
                     urls=[self.home["url"]], policy="Insufficient contact information", policy_key="P3", rec="" if has else "Add email, phone and a Contact link to the footer.")

    def quality(self):
        broken = [p for p in self.pages if (p.get("status") or 0) >= 400 and any(s.startswith("link:") for s in p.get("sources", []))]
        self.add("WQ-01", "Website quality", f"{len(broken)} broken internal link target(s)" if broken else "No broken internal links among fetched pages",
                 "FAIL" if broken else "PASS", "high", evidence="; ".join(f"{p['url']} → {p.get('status')} (linked from {', '.join(s for s in p['sources'] if s.startswith('link:'))})" for p in broken[:6]),
                 urls=[p["url"] for p in broken], policy="Website needs improvement (broken links)", policy_key="P4",
                 why="Broken links are named by Google as a reason a store isn't fully functional.", rec="Fix the links or add redirects." if broken else "")
        home = (self.c.get("store_url") or "").rstrip("/")
        tohome = [p for p in self.pages if p.get("redirected") and (p.get("final_url") or "").rstrip("/") in (home, home + "/")
                  and p["url"].rstrip("/") != home and any(s.startswith("link:") for s in p.get("sources", []))]
        if tohome:
            self.add("WQ-02", "Website quality", f"{len(tohome)} link(s) redirect to the homepage instead of their page", "FAIL", "high",
                     evidence=", ".join(p["url"] for p in tohome[:6]), urls=[p["url"] for p in tohome], policy="Website needs improvement (links redirecting to the homepage)",
                     policy_key="P4", rec="Point each link to the real page or create the page.")
        ph = []
        for p in self.ok:
            if p.get("page_type") in ("cart", "search"):
                continue
            m = PLACEHOLDER.search(p.get("text", ""))
            if m:
                ph.append((p["url"], self.quote(p["text"], m, 70)))
        self.add("WQ-03", "Website quality", f"Placeholder or demo text on {len(ph)} page(s)" if ph else "No placeholder text found",
                 "FAIL" if ph else "PASS", "critical", evidence="; ".join(f"{u}: {q}" for u, q in ph[:6]) or f"Scanned {len(self.ok)} pages.",
                 urls=[u for u, _ in ph], policy="Website needs improvement (placeholders)", policy_key="P4",
                 why="Google names Lorem Ipsum and template text as reasons a store can't be verified.", rec="Replace with real content." if ph else "")
        phimg = []
        for p in self.ok:
            for im in p.get("images", []):
                if re.search(r"placeholder|no[-_]?image|default[-_]?image|sample|demo", im.get("src") or "", re.I):
                    phimg.append(f"{p['url']}: {im.get('src')[:90]}")
        if phimg:
            self.add("WQ-04", "Website quality", f"Placeholder/demo images on {len(set(x.split(': ')[0] for x in phimg))} page(s)", "FAIL", "high",
                     evidence="; ".join(phimg[:5]), urls=[x.split(": ")[0] for x in phimg], policy="Website needs improvement (placeholder images)", policy_key="P4",
                     rec="Replace with real images.")
        empty_cols = [c for c in self.pdata.get("collections", []) if c.get("products_count") == 0]
        empty_pages = [p["url"] for p in self.ok if p.get("word_count", 0) < 40 and p.get("page_type") in ("about", "faq", "page", "policy", "contact", "shipping", "returns", "terms", "privacy")]
        if empty_cols or empty_pages:
            self.add("WQ-05", "Website quality", "Empty collections or near-empty pages", "WARN", "medium",
                     evidence="; ".join([f"collection '{c.get('title')}' has 0 products" for c in empty_cols[:5]] + empty_pages[:5]),
                     urls=empty_pages, policy="Editorial & professional (website needs improvement)", policy_key="P3", rec="Fill them or remove them from menus.")
        search = self.by_type.get("search", [])
        self.add("WQ-10", "Website quality", "Search page loads" if search else "Search page not reachable", "PASS" if search else "WARN", "low",
                 urls=[p["url"] for p in search[:1]], evidence="" if search else "No /search response.")
        track = self.find_policy("track_order") or self.by_type.get("track_order", [])
        self.add("WQ-11", "Website quality", "Track order page found" if track else "No track order page", "PASS" if track else "WARN", "low",
                 urls=[p["url"] for p in track[:1]], rec="" if track else "Add an order tracking page (e.g. AfterShip, 17TRACK, Woo Shipment Tracking).")
        slow = [p for p in self.ok if (p.get("elapsed_ms") or 0) > 2500]
        heavy = [p for p in self.ok if (p.get("bytes") or 0) > 1_500_000]
        self.add("WQ-12", "Website quality", "Slow or heavy pages" if (slow or heavy) else "Server response and HTML size reasonable",
                 "WARN" if (slow or heavy) else "PASS", "medium",
                 evidence="; ".join([f"{p['url']} {p['elapsed_ms']} ms" for p in slow[:4]] + [f"{p['url']} {p['bytes'] // 1024} KB HTML" for p in heavy[:3]]) or
                 f"Median response {median([p.get('elapsed_ms') or 0 for p in self.ok])} ms. Measure LCP/CLS with PageSpeed Insights too.",
                 rec="Compress images, remove unused apps, use a CDN." if (slow or heavy) else "", effort="advanced")

    def dropship(self):
        s = self.text_of(self.pol.get("shipping", [])[:2]) if hasattr(self, "pol") else ""
        long_ = re.search(r"(\d{1,2})\s*(?:-|to|–)\s*(\d{1,2})\s*(business |working )?days", s, re.I)
        origin = re.search(r"ships? from|shipped from|warehouse in|our (suppliers?|partners?) in|china|overseas|international warehouse", s, re.I)
        fast = []
        for p in self.products[:40] + ([self.home] if self.home else []):
            m = re.search(r"fast (shipping|delivery)|express delivery|delivered in \d\s*(-|to)\s*\d\s*days|next[- ]day delivery", p.get("text", ""), re.I)
            if m:
                fast.append((p["url"], self.quote(p["text"], m, 60)))
        if long_ and int(long_.group(2)) >= 10:
            res = "FAIL" if fast and not origin else "WARN" if not origin else "PASS"
            self.add("DR-07", "Dropshipping risk", "Long delivery times in the policy" + (" while pages promise fast delivery" if fast else "") + ("; shipping origin not stated" if not origin else ""),
                     res, "high", evidence=f"Policy: {self.quote(s, long_)}" + (f"; page: {fast[0][1]} ({fast[0][0]})" if fast else ""),
                     urls=[u for u, _ in fast], policy="Misrepresentation > Hidden conditions / Unavailable offers (shipping origin)", policy_key="P2",
                     why="Fast-delivery claims with long real delivery times and an undisclosed origin are misleading.",
                     rec="State the shipping origin and real delivery time on product pages and in the policy.")
        if s:
            self.add("BT-09", "Business trust", "Shipping origin disclosed" if origin else "Shipping origin not disclosed in the shipping policy",
                     "PASS" if origin else "WARN", "high", evidence=self.quote(s, origin) if origin else "No 'ships from'/warehouse wording.",
                     urls=[p["url"] for p in self.pol.get("shipping", [])[:1]], policy="Misrepresentation (hiding shipping origin)", policy_key="P2",
                     rec="" if origin else "Say where orders ship from.")
        types = Counter((c.get("product_type") or "").strip().lower() for c in self.catalog if c.get("product_type"))
        if len(self.catalog) >= 30 and len(types) >= 12:
            self.add("DR-03", "Dropshipping risk", f"Unfocused catalogue: {len(types)} product types across {len(self.catalog)} products", "WARN", "medium",
                     evidence=", ".join(t for t, _ in types.most_common(12)), policy="Website needs improvement (customised for your business)", policy_key="P4",
                     rec="Narrow the catalogue to a clear niche.", effort="advanced")
        if self.home:
            m = re.search(r"image with text|pair text with an image|talk about your brand|your (brand|store) story|use this section|"
                          r"subscribe to our emails|be the first to know about new collections", self.home.get("text", ""), re.I)
            if m:
                self.add("DR-04", "Dropshipping risk", "Default theme sections on the homepage", "FAIL", "medium", evidence=self.quote(self.home["text"], m, 70),
                         urls=[self.home["url"]], policy="Website needs improvement (customised for your business)", policy_key="P4", rec="Customise or remove demo sections.")

    def technical(self):
        if self.home:
            org = [j for j in self.home.get("jsonld", []) if re.search(r"Organization|OnlineStore|LocalBusiness|Store", str(j.get("@type")))]
            rp = any("hasMerchantReturnPolicy" in json.dumps(j) for j in org)
            self.add("ST-01", "SEO & technical", "Organization markup on the homepage" + (" (with return policy)" if rp else "") if org else "No Organization/OnlineStore markup on the homepage",
                     "PASS" if org else "WARN", "low", evidence=", ".join(str(j.get("@type")) for j in org) or "None in server HTML.", urls=[self.home["url"]],
                     rec="" if org else "Add OnlineStore markup with contact point and return policy (structured-data.md §3).", effort="advanced")
        badcan = []
        for p in self.ok:
            can = p.get("canonical")
            if p.get("page_type") in ("product", "returns", "shipping", "privacy", "terms", "about", "contact", "homepage", "collection"):
                if not can:
                    badcan.append(f"{p['url']}: no canonical")
                elif not self.c.get("host", "x") in urllib.parse.urlparse(can).netloc and urllib.parse.urlparse(can).netloc.replace("www.", "") != self.c.get("host", "").replace("www.", ""):
                    badcan.append(f"{p['url']}: canonical to {can}")
        self.add("ST-04", "SEO & technical", f"Canonical problems on {len(badcan)} page(s)" if badcan else "Canonical tags present and on the store domain",
                 "WARN" if badcan else "PASS", "medium", evidence="; ".join(badcan[:5]), urls=[b.split(":")[0] + ":" + b.split(":")[1] for b in badcan])
        rtxt = (self.c.get("robots") or {}).get("text", "")
        blocks = robots_blocks(rtxt)
        if (self.c.get("robots") or {}).get("status") != 200:
            self.add("ST-05", "SEO & technical", "robots.txt not found", "WARN", "low", evidence=f"Status {(self.c.get('robots') or {}).get('status')}")
        else:
            self.add("ST-05", "SEO & technical", "robots.txt blocks Google from important pages" if blocks else "robots.txt doesn't block products, collections, policies or Google crawlers",
                     "FAIL" if blocks else "PASS", "critical", evidence="; ".join(blocks[:5]) or "Checked Disallow rules for *, Googlebot, Storebot-Google, Google-InspectionTool.",
                     policy="Editorial & professional > Site inaccessible", policy_key="P3", rec="Remove those Disallow rules." if blocks else "")
        sm = self.c.get("sitemaps") or []
        self.add("ST-06", "SEO & technical", f"Sitemap found ({self.c.get('sitemap_url_count', 0)} URLs)" if sm else "No sitemap found",
                 "PASS" if sm else "WARN", "medium", evidence=", ".join(s["url"] for s in sm[:3]))
        noidx = [p["url"] for p in self.ok if re.search(r"noindex", (p.get("meta_robots") or "") + " " + (p.get("x_robots_tag") or ""), re.I)
                 and p.get("page_type") not in ("cart", "search", "account", "checkout")]
        self.add("ST-07", "SEO & technical", f"noindex on {len(noidx)} important page(s)" if noidx else "No noindex on products, collections or policies",
                 "FAIL" if noidx else "PASS", "high", evidence=", ".join(noidx[:6]), urls=noidx, policy="Site inaccessible / indexability", policy_key="P3",
                 rec="Remove noindex from those pages." if noidx else "")
        titles = Counter(p.get("title") for p in self.ok if p.get("title"))
        no_t = [p["url"] for p in self.ok if not p.get("title")]
        no_d = [p["url"] for p in self.ok if not p.get("meta_description") and p.get("page_type") in ("product", "collection", "homepage")]
        dup_t = [t for t, n in titles.items() if n > 1]
        bad = no_t or no_d or len(dup_t) > 3
        self.add("ST-08", "SEO & technical", "Meta title/description gaps" if bad else "Meta titles and descriptions present", "WARN" if bad else "PASS", "low",
                 evidence="; ".join(filter(None, [f"{len(no_t)} without title" if no_t else "", f"{len(no_d)} products/collections without meta description" if no_d else "",
                                                  f"{len(dup_t)} duplicated titles, e.g. '{dup_t[0][:60]}'" if dup_t else ""])))
        h1 = [p["url"] for p in self.ok if len(p.get("h1", [])) != 1 and p.get("page_type") in ("product", "collection", "homepage")]
        if h1:
            self.add("ST-09", "SEO & technical", f"{len(h1)} page(s) without exactly one H1", "WARN", "low", evidence=", ".join(h1[:5]), urls=h1)
        nolang = [p["url"] for p in self.ok if not p.get("html_lang")]
        self.add("ST-11", "SEO & technical", "html lang missing" if nolang else f"html lang set ({self.home.get('html_lang') if self.home else ''})",
                 "WARN" if nolang else "PASS", "low", evidence=", ".join(nolang[:4]))

    def footer(self):
        samples = [p for p in ([self.home] if self.home else []) + self.products[:1] + self.by_type.get("collection", [])[:1] if p]
        if not samples:
            return
        need = [("FT-01", r"refund|return", "Refund/Return policy", "critical"), ("FT-02", r"shipping|delivery", "Shipping policy", "high"),
                ("FT-03", r"privacy", "Privacy policy", "high"), ("FT-04", r"terms|conditions", "Terms of Service", "high"),
                ("FT-05", r"contact", "Contact page", "high"), ("FT-06", r"about|our story|who we are", "About page", "medium"),
                ("FT-11", r"faq|track", "FAQ / Track order", "low")]
        for id_, pat, name, sev in need:
            missing = []
            for p in samples:
                fl = self.footer_links(p)
                if not any(re.search(pat, (l.get("text") or "") + " " + (l.get("href") or ""), re.I) for l in fl):
                    missing.append(p["url"])
            nofoot = all(not self.footer_links(p) for p in samples)
            if nofoot:
                self.add(id_, "Footer", f"Footer link to {name}", "NOT_CHECKED", sev, evidence="No <footer> zone detected in the HTML; check the footer by eye.")
                continue
            self.add(id_, "Footer", f"Footer links to {name}" if not missing else f"No footer link to {name}", "PASS" if not missing else "FAIL", sev,
                     evidence="Missing on: " + ", ".join(missing) if missing else f"Found on {len(samples)} page template(s).", urls=missing,
                     policy="Editorial & professional / Website needs improvement (policies easy to find)", policy_key="P3" if sev != "low" else None,
                     rec="" if not missing else f"Add {name} to the footer menu.")
        ft = " ".join(p.get("footer_text") or "" for p in samples)
        mail = bool(re.search(r"[\w.+-]+@[\w-]+\.\w+", ft)) or any((l.get("href") or "").startswith("mailto:") for p in samples for l in self.footer_links(p))
        tel = bool(re.search(r"\+?\d[\d\s()-]{7,}\d", ft)) or any((l.get("href") or "").startswith("tel:") for p in samples for l in self.footer_links(p))
        if ft:
            self.add("FT-07", "Footer", "Email and phone in the footer" if mail and tel else "Footer lacks " + " and ".join(x for x, ok in (("email", mail), ("phone", tel)) if not ok),
                     "PASS" if mail and tel else "WARN", "high", evidence=ft[:220], urls=[samples[0]["url"]], policy="Insufficient contact information", policy_key="P3")
            yr = time.gmtime().tm_year
            m = re.search(r"(©|&copy;|copyright)\s*(\d{4})?", ft, re.I)
            years = [int(y) for y in re.findall(r"(?:©|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})", ft, re.I)]
            self.add("FT-10", "Footer", "Copyright line current" if years and max(years) >= yr - 1 else "Copyright line missing or out of date",
                     "PASS" if years and max(years) >= yr - 1 else "WARN", "low", evidence=self.quote(ft, m, 60) if m else "No © line found.")
        badf = [p for p in self.pages if (p.get("status") or 0) >= 400 and "link:footer" in p.get("sources", [])]
        self.add("FT-12", "Footer", f"{len(badf)} footer link(s) broken" if badf else "Footer links load", "FAIL" if badf else "PASS", "high",
                 evidence=", ".join(f"{p['url']} → {p['status']}" for p in badf[:6]), urls=[p["url"] for p in badf], policy="Website needs improvement (broken links)", policy_key="P4")

    def extra(self):
        if self.country in EEA_UK and self.home:
            raw = json.dumps(self.home.get("jsonld", [])) + " " + " ".join(l.get("href") or "" for l in self.home.get("links", [])) + " " + self.home.get("text", "")[:20000]
            m = CONSENT.search(raw)
            self.add("AX-08", "Additional", "Cookie consent tool detected" if m else "No cookie consent banner detected in server HTML (confirm in a browser)",
                     "PASS" if m else "WARN", "medium", evidence=m.group(0) if m else "Consent banners often load by script; check in a browser from the EEA/UK.",
                     policy="Data collection & use (EEA/UK consent)", policy_key="P7")
        for id_, name in (("AX-01", "Merchant Center Business info = site"), ("AX-02", "GMC shipping settings = site"),
                          ("AX-03", "GMC return policy settings = site")):
            self.add(id_, "Additional", name, "NOT_CHECKED", "critical" if id_ != "AX-02" else "high",
                     evidence="Needs the Merchant Center details from the owner (gmc_context).")


def offers_of(j):
    o = j.get("offers")
    if isinstance(o, dict) and o.get("@type") == "AggregateOffer" and o.get("offers"):
        o = o.get("offers")
    if isinstance(o, dict):
        return [o]
    if isinstance(o, list):
        return [x for x in o if isinstance(x, dict)]
    return []


def norm_price(v):
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    if re.search(r"\d,\d{2}$", s) and "." not in s[-3:]:
        s = s.replace(".", "").replace(",", ".")
    s = s.replace(",", "")
    try:
        return f"{float(s):.2f}"
    except ValueError:
        return None


def gtin_ok(g):
    if len(g) not in (8, 12, 13, 14) or len(set(g)) == 1:
        return False
    digits = [int(x) for x in g]
    check = digits.pop()
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(digits)))
    return (10 - total % 10) % 10 == check


def robots_blocks(txt):
    out, agents, groups = [], [], []
    cur = None
    for line in txt.splitlines():
        line = line.split("#")[0].strip()
        if not line or ":" not in line:
            continue
        k, v = [x.strip() for x in line.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if cur is None or cur["rules"]:
                cur = {"agents": [], "rules": []}
                groups.append(cur)
            cur["agents"].append(v.lower())
        elif k in ("disallow", "allow") and cur is not None:
            cur["rules"].append((k, v))
    important = [r"^/$", r"^/products", r"^/product/", r"^/collections", r"^/shop", r"^/pages", r"^/policies", r"^/product-category"]
    for g in groups:
        if not any(a in ("*", "googlebot", "storebot-google", "google-inspectiontool", "googlebot-image", "adsbot-google") for a in g["agents"]):
            continue
        for k, v in g["rules"]:
            if k == "disallow" and v:
                for pat in important:
                    if re.match(pat, v) and not re.search(r"[?*=]|/collections/\*|/products/\*.*\+", v) or v == "/":
                        out.append(f"{', '.join(g['agents'])}: Disallow {v}")
                        break
    return sorted(set(out))


def median(xs):
    xs = sorted(x for x in xs if x)
    return xs[len(xs) // 2] if xs else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("crawl")
    ap.add_argument("--out", default="findings.auto.json")
    ap.add_argument("--country", default="", help="target country (ISO code), enables region checks")
    a = ap.parse_args()
    with open(a.crawl, encoding="utf-8") as f:
        crawl = json.load(f)
    au = Audit(crawl, a.country)
    findings = au.run()
    out = {"audit": {"store_url": crawl.get("store_url"), "platform": crawl.get("platform"),
                     "theme": (crawl.get("platform_data") or {}).get("theme"), "target_country": a.country or None,
                     "crawled_at": crawl.get("crawled_at"), "pages_found": len(crawl.get("pages", [])) + len(crawl.get("found_not_fetched", [])),
                     "pages_audited": len(crawl.get("pages", [])), "orphans": orphans(crawl)},
           "findings": findings}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    c = Counter(x["result"] for x in findings)
    print(f"{len(findings)} automated results: " + ", ".join(f"{k} {v}" for k, v in c.most_common()) + f" -> {a.out}")
    for x in findings:
        if x["result"] in ("FAIL", "WARN"):
            print(f"  {x['result']:<5} {x['severity']:<8} {x['id']:<7} {x['title']}")


def orphans(crawl):
    out = []
    for p in crawl.get("pages", []):
        src = p.get("sources", [])
        if p.get("status") == 200 and src and not any(s.startswith("link:") for s in src) and p.get("page_type") not in ("homepage", "product", "cart", "search"):
            out.append(p["url"])
    return out


if __name__ == "__main__":
    main()
