# GMC Policy Audit

An agent skill that turns any AI agent into a **seasoned Google Merchant Center policy auditor** — ten-plus years of GMC approvals and suspension recovery, reviewing your store exactly the way a strict Google manual reviewer would.

It is the third piece of the pipeline after [product-finder](https://github.com/withrahulraj/product-finder) and [Product-seo-optimise-](https://github.com/withrahulraj/Product-seo-optimise-):

```
product-finder  ──►  product-seo-optimizer  ──►  store (live)  ──►  gmc-policy-audit  ──►  fixes  ──►  Merchant Center review
```

Give it a **store URL** (Shopify, WooCommerce or any platform). It:

- **Crawls the entire website** — homepage, every product and collection page, About, Contact, FAQ, Shipping, Return & Refund, Privacy, Terms, Payment, Cancellation, Track order, cart, search, header, footer, sitemaps, platform endpoints (`/products.json`, `/policies/*`, WooCommerce Store API) and **hidden or orphan pages** — and walks the checkout up to (never past) the payment step.
- **Re-reads the live Google policy pages** at the start of every run, so the audit follows today's rules.
- **Checks every page** against Misrepresentation, Website or online store needs improvement, landing page requirements, editorial & professional requirements, checkout requirements, data collection, return policy and product data rules — 137 checks in ten areas: business trust, policies, product pages, landing page, trust signals, website quality, dropshipping risk, SEO & technical, footer, and additional checks.
- **Compares data that must match**: feed vs landing page vs structured data (price, availability, currency, link, GTIN), policy vs policy vs Merchant Center settings.
- **Rates every issue** 🔴 Critical · 🟠 High · 🟡 Medium · 🟢 Low with *why Google may reject it*, *which policy it breaks* (with the Help Centre link), *the exact recommendation* and a *step-by-step fix* for Shopify or WooCommerce.
- **Writes the final report**, Sections A–G: approval score (0–100), approval likelihood, suspension likelihood, top 20 problems, quick wins, advanced improvements, and the final verdict — **YES / LIKELY YES / UNCERTAIN / LIKELY NO / NO** — with the reviewer's reasoning.

**Strict by design.** Every result is PASS, FAIL, WARN or NOT_CHECKED. A PASS needs evidence from the live site in this run; anything not seen is NOT_CHECKED, never assumed fine. Coverage is reported next to the score, and low coverage blocks a positive verdict.

### Added beyond the brief
- Merchant Center account vs website match (business info, shipping and return settings)
- Country rules: EU/UK 14-day withdrawal, VAT-inclusive pricing, Impressum, cookie consent
- Restricted/prohibited product and trademark scan (counterfeit risk, health claims)
- Cloaking check (Googlebot vs browser), fake urgency, fake trust seals, imported reviews, inflated compare-at prices
- Dropshipping-risk classification with weighted signals and honest fixes
- Recovery plan for suspended or warned accounts, with an appeal note template

---

## How to use it

Point your agent at this repository and say:

> Read the skill in this repo (start with `SKILL.md`) and audit **https://yourstore.com** for Google Merchant Center.

Optional: `target country: GB`, `feed: products.tsv` (Merchant Center export or feed URL), the Merchant Center account issue or business info (paste it), `checkout_walk: false`.

The agent only reads: it never places orders, never enters payment details, never submits contact forms and never changes your store or Merchant Center account.

## What you get back

| File | What it is |
|---|---|
| `audit-report.md` | Sections A–G plus every finding with severity, evidence, why, policy, recommendation and fix steps; passed checks; what wasn't checked and why |
| `findings.json` / `findings.csv` | Every check result (pass, fail, warn, not checked) with evidence |
| `page-inventory.csv` | Every URL found: type, status, linked or orphan, in sitemap, audited |
| `feed-vs-landing.csv` | Feed value vs landing page value per product (when a feed is given) |

## Running the scripts yourself (Python 3.8+, no dependencies)

```bash
python3 scripts/crawl_site.py https://yourstore.com --out crawl.json
python3 scripts/audit_checks.py crawl.json --country GB --out findings.auto.json
python3 scripts/compare_feed.py feed.tsv crawl.json --fetch          # optional
python3 scripts/validate_audit.py findings.auto.json findings.feed.json manual.json --crawl crawl.json --meta meta.json
python3 scripts/build_report.py findings.auto.json findings.feed.json manual.json --crawl crawl.json --meta meta.json --out-dir report
python3 tests/run_test.py                                            # offline self-test: two mock stores + the hard gates
```

**Hard gates.** The auditor records the audit in `worklog.jsonl` with `scripts/worklog.py` while working: nine phases in order (live policy refresh, crawl, business trust, policies, product pages one at a time, checkout and mobile, quality and technical, additional checks, scoring), each with a time floor, about 2 h 20 min in total; every page opened with its real time; key pages saved. Lines are chained with SHA-256, so a journal edited afterwards fails. `build_report.py` refuses to write a report until `validate_audit.py` passes: every check recorded (max 10% not checked, key checks never), human-only checks done by hand, every manual result tied to a logged visit of its URL, every FAIL/WARN complete and quoting the page exactly (the quote is checked against the crawled or saved page), no automated failure overridden without a reason and a saved page, every key page and 10 product pages opened, checkout and mobile logged. The gates make a rushed or invented audit fail loudly; they can't prove what an unsaved page said.

The scripts do the automated part (about 90 checks). The agent adds the manual checks — mobile rendering, checkout walk, reading the About page and reviews, looking up the address, judging claims — and writes the verdict reasoning.

## Repository layout

```
gmc-policy-audit/
├── SKILL.md                      # The instructions the agent follows (start here)
├── references/
│   ├── gmc-policies.md           # Policy map, what each policy requires, live Google URLs to re-read
│   ├── crawl-plan.md             # Finding every page (sitemaps, endpoints, menus, orphans) + safe checkout walk
│   ├── audit-checklist.md        # 137 checks: ID, severity, policy, how to verify, fix
│   ├── dropshipping-risk.md      # Signals, weights, classification, honest fixes
│   ├── structured-data.md        # Product/Offer, return and shipping markup, what must match
│   ├── platform-fixes.md         # Where each fix lives in Shopify and WooCommerce
│   ├── scoring.md                # Severity, score formula + caps, likelihoods, verdict rules
│   ├── recovery.md               # Suspension/warning recovery and appeal note
│   └── free-resources.md         # Free official sources and test tools for a deep audit
├── templates/
│   ├── audit-report.md           # Report layout (Sections A–G + findings)
│   ├── findings.csv
│   ├── page-inventory.csv
│   └── feed-vs-landing.csv
├── examples/
│   └── findings.example.json     # Finding record format
├── scripts/
│   ├── crawl_site.py             # Crawler + extractor
│   ├── audit_checks.py           # Automated checks
│   ├── compare_feed.py           # Feed vs landing page
│   ├── build_report.py           # Merge, score, write the report (only after the gates pass)
│   ├── validate_audit.py         # The hard gates A1-A11
│   ├── worklog.py                # Tamper-evident work journal: real timestamps, phase floors, page snapshots
│   └── worklog_profile.json      # This skill's phases and floors
└── tests/
    └── run_test.py               # Mock-store self-test + hard-gate tests
```

Policy content was written from Google's Merchant Center Help Centre pages (checked December 2026). Google changes its policies; the skill tells the agent to re-read the live pages on every run and to follow them where they differ.
