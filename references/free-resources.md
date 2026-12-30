# Free resources for a deep audit

Everything here is free and public. Use only what opens without signing in (the owner's own Merchant Center or Search Console data only if they paste or export it). Log every page in the journal (`scripts/worklog.py page`); save the pages you quote with `--snapshot` or `--fetch`.

## 1. Google's own rules (phase P0, every run)

Re-read every page in `references/gmc-policies.md` §1 (at least 8 of them in P0: the overview, Misrepresentation and its 2025 clarification, Editorial & professional, fully functional store, landing page, checkout, data collection, return policies, structured data). The live page beats this skill; note any change in the report.

## 2. Free test tools Google and others provide

| Tool | Use it for | Checks |
|---|---|---|
| Rich Results Test — `https://search.google.com/test/rich-results` | Product / Offer / merchant listing markup as Google renders it | PP-14, ST-01–ST-03, LP-01 |
| Schema Markup Validator — `https://validator.schema.org` | Every JSON-LD block, duplicates, wrong types | ST-02, ST-03 |
| PageSpeed Insights — `https://pagespeed.web.dev` | Field and lab Core Web Vitals, mobile rendering | WQ-12, LP-07 |
| Google Safe Browsing site status — `https://transparencyreport.google.com/safe-browsing/search` | Whether Google flags the domain as unsafe | TS-08, AX-09 |
| SSL Labs server test — `https://www.ssllabs.com/ssltest/` | Certificate validity, chain, protocol problems | TS-01, TS-02 |
| ICANN registration lookup — `https://lookup.icann.org` | Domain age (review volume and "since 2010" claims vs a domain registered last month) | DR-10, TS-08 |
| Internet Archive Wayback Machine — `https://web.archive.org` | Whether a compare-at price, a policy or an About story existed before; how long the store has been live | PP-08, DR-05, DR-10 |
| Google Maps / Street View | Whether the address is a real business place, a residence or a virtual office | BT-04 |
| The country's company register (e.g. Companies House in the UK, the EU business registers portal, a US state's business search) | Whether the legal name and company number exist and match | BT-01, BT-10 |

## 3. Legal and consumer rules to check against (country-specific)

| Topic | Where to read it | Checks |
|---|---|---|
| Withdrawal and returns rights | UK: gov.uk guidance on the Consumer Contracts Regulations (14 days); EU: Your Europe pages on guarantees and returns | PO-02, PO-22 |
| Pricing honesty and fake discounts | UK: CMA and ASA guidance on pricing practices; US: FTC guides against deceptive pricing; EU: Omnibus Directive guidance on prior price | PP-08, DR-05, AX-11 |
| Fake reviews | US: FTC rule on consumer reviews and testimonials; UK: CMA guidance on fake reviews | PP-15, DR-10 |
| Legal notice / Impressum | Germany and Austria: the Impressum duty (company, address, register, VAT ID) | BT-10 |
| Cookie consent | UK ICO and EU data protection authority guidance on cookies | AX-08 |

Cite these as legal context in a finding; the Google policy remains the policy the finding breaks.

## 4. What a strict reviewer does in their first 15 minutes

1. Opens the homepage as a shopper: who is this, where are they, can I contact them?
2. Opens the footer links one by one: return policy, shipping, contact, About.
3. Opens 3 products: price, availability, images, reviews, Add to Cart, delivery promise.
4. Compares the return window and shipping times across policy, FAQ, product page and checkout.
5. Searches the business name and domain outside the site (reviews, scam reports, company register, domain age).
6. Asks: would a shopper who has never heard of this store trust it with their card? If not, why not - that is a finding.
