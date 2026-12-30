# Audit checklist

Every check has an ID, a default severity, the policy it maps to (codes from `references/gmc-policies.md` §1), how to verify it and the fix in short. `Auto` = `scripts/audit_checks.py` produces a first result; you still confirm every automated `FAIL`/`WARN` by looking, and do every manual check yourself.

Severity: 🔴 Critical · 🟠 High · 🟡 Medium · 🟢 Low (definitions: `references/scoring.md` §1).
Result: `PASS` (seen, with evidence) · `FAIL` · `WARN` · `NOT_CHECKED` (with reason).

---

## A. Business trust (BT)

| ID | Check | Sev | Policy | How to verify | Fix |
|---|---|---|---|---|---|
| BT-01 | A business name is shown (legal or trading name), and it is the same on the site, policies, footer copyright, checkout and GMC | 🟠 | P2 Unacceptable business practices; P3 §3 | Read footer, About, Contact, every policy, checkout header, `Organization` JSON-LD. List every variant of the name. | Use one name everywhere; legal name in policies and Contact, trading name in branding. |
| BT-02 | A working email address is shown (Contact page and footer or a footer link to it) | 🔴 | P3 Insufficient contact information; P4 | Find a `mailto:` or a visible address. Free webmail is a WARN; on the store's own domain is best. | Add a monitored address (ideally `support@yourdomain`) to Contact and footer. |
| BT-03 | A phone number is shown | 🟠 | P3 §3 | Look for a `tel:` link or visible number with country code. | Add a real, answered number (a business VoIP number is fine). |
| BT-04 | A physical address is shown and is a real, specific place | 🔴 | P2 (hiding location, fake address); P3 §3 | Street, city, postcode, country on Contact or footer. Search the address: virtual office, mail-drop, residential or "registered agent" address presented as HQ/warehouse = FAIL. | Show the real business address; if it's a home address, use a business address you actually operate from — never a fake one. |
| BT-05 | The contact details match the GMC Business info | 🔴 | P3 §3 | Compare with `gmc_context`. Without it: NOT_CHECKED, tell the owner to compare. | Make GMC Business info and the site identical. |
| BT-06 | A working contact form or contact method on the Contact page | 🟡 | P6 §5; P4 | Contact page loads, has a form or clear method. Don't submit it. | Add a contact form plus email and phone. |
| BT-07 | Contact details are consistent across pages (no two different emails/phones/addresses) | 🟠 | P2; P3 §3 | Collect every email/phone/address found; more than one of each = WARN, conflicting countries = FAIL. | Remove leftovers from templates or old businesses. |
| BT-08 | About page exists, is linked, and is specific: who runs the store, where, since when, what they sell and why | 🟠 | P4 (clear About page) | Read it. Generic AI filler ("We are passionate about bringing you the best…") with no names, place or history = FAIL. | Write a real About: founder/team, location, story, how products are chosen and shipped. |
| BT-09 | Business transparency: where products ship from and who fulfils them is disclosed | 🟠 | P2 Unavailable offers / hiding shipping origin | Shipping policy and product pages mention origin (e.g. "ships from our partner warehouse in China"). Delivery times consistent with origin. | State the shipping origin and realistic times. |
| BT-10 | Legal entity details where the country expects them (company number, VAT ID, Impressum) | 🟡 | Legal requirements (P1); §4 | EU/UK/DE/AT: look for registration and VAT numbers. | Add to footer/Legal notice. |
| BT-11 | Domain and brand consistency: store name matches the domain or is clearly linked; no other brand's name in policies | 🟡 | P2 impersonation | Policies or About mentioning another store or a template brand = FAIL (High). | Rewrite policies with your own details. |
| BT-12 | Social profiles linked in header/footer exist, belong to the store and link back | 🟢 | P4 (social media linked correctly) | Open each; 404, theme default (`shopify`, `facebook.com/`), or someone else's page = FAIL (Medium). | Link real profiles or remove the icons. |

## B. Policies (PO)

| ID | Check | Sev | Policy | How to verify | Fix |
|---|---|---|---|---|---|
| PO-01 | Return & refund policy page exists, loads (200), linked in the footer | 🔴 | P3 §4; P8 | Footer link + URL status + text length > ~150 words. | Create it and link it in the footer menu. |
| PO-02 | Return window stated in days, and starts at **delivery** (not purchase/order) for cross-border | 🟠 | P8; P2 hidden conditions | Quote the sentence. "Within 30 days of purchase" on a store shipping 2–3 weeks = High. | "You can return within 30 days of delivery." |
| PO-03 | Return conditions (condition of item, packaging), exceptions and non-returnable items listed | 🟡 | P8 | Read. | List conditions and exceptions clearly. |
| PO-04 | Return method and **how to start a return** (email, form, portal) | 🟠 | P3 §4; P8 | Read. "Contact us" with no address = WARN. | Describe the steps and the contact used. |
| PO-05 | Who pays return shipping, and how much / free returns | 🟠 | P2 Omitted costs (return shipping); P3 §4 | Read. Silence = FAIL. | State it, with the amount or "free". |
| PO-06 | Restocking fee disclosed (or "no restocking fee") | 🟡 | P2 hidden conditions | Read. A fee mentioned only in checkout or FAQ = High. | State it in the policy before checkout. |
| PO-07 | Refund method and processing time | 🟠 | P3 §4; P8 | Read: "refunded to the original payment method within X days of receiving the return". | Add both. |
| PO-08 | Defective/damaged/wrong item process | 🟡 | P8; P2a | Read. | Add steps and timeframe. |
| PO-09 | Return address or method is real (not "ship back to China at your cost" hidden) | 🟠 | P2 hidden cross-border fees | Read; cross-border return address must be disclosed. | Disclose where returns go and the cost. |
| PO-10 | Shipping policy exists, linked in footer | 🔴 | P4 (shipping information); P3 §1 | Footer link + status + content. | Create and link it. |
| PO-11 | Shipping countries/regions listed | 🟡 | P6 §1 | Read; compare with checkout countries and GMC shipping. | List them. |
| PO-12 | Shipping costs (and free-shipping threshold) stated | 🟠 | P2 Omitted costs; P6 §2 | Read; compare with cart/checkout. | Table of rates. |
| PO-13 | Handling (processing) time AND transit time stated separately, realistic | 🟠 | P2 hidden conditions; Unavailable offers | Read; compare with product page promises and origin. | "Processed in 1–3 business days; delivered in 7–14 business days." |
| PO-14 | Tracking, lost/delayed parcels, customs/duties responsibility | 🟡 | P2 Omitted costs (duties) | Read. Cross-border without duties info = High. | Explain who pays duties and what happens with lost parcels. |
| PO-15 | Privacy policy exists, linked in footer, store-specific | 🟠 | P7; P3 §1 | Status + footer + mentions the store name, data collected, cookies, third parties, rights, contact. | Shopify/Woo generator, then edit with your details. |
| PO-16 | Terms of Service exist, linked in footer, store-specific (seller identity, governing law) | 🟠 | P3 §1; P6 §5 | Read. | Generate, then add your legal name, address, country. |
| PO-17 | Cancellation policy (how and until when an order can be cancelled) | 🟡 | P2 transaction conditions | In a page of its own, in Terms or in Returns. | Add a section. |
| PO-18 | Payment methods page or section (methods accepted, when charged, currency, security) | 🟡 | P2 Omitted costs (payment model); P6 | Page or FAQ section; compare with checkout. | Add a payment section listing only real methods. |
| PO-19 | All policies agree with each other, the FAQ, product pages, banners and GMC settings (days, costs, times, emails) | 🟠 | P8 (consistent with GMC and site); P2 | Build a small table of every value found per page. Any conflict = High; return window conflict with GMC = Critical. | One source of truth; update every page. |
| PO-20 | No template leftovers in policies (`[store name]`, `[email]`, another company's name, countries not served, "Lorem") | 🔴 | P4 placeholders; P2 false identity | Search for `[`, `{{`, "your store", "company name", "example.com". | Fill every placeholder. |
| PO-21 | Policies are reachable without login and from checkout | 🟠 | P8; P6 §5 | Open logged out; check links inside checkout. | Enable policy links in checkout (Shopify adds them when Settings → Policies are filled). |
| PO-22 | Region rules: EU/UK 14-day withdrawal; AU consumer guarantees; US/CA taxes wording | 🟡 | Legal requirements; §4 | Read against `gmc-policies.md` §4. | Add the required wording. |

## C. Product pages (PP) — check every audited product; report one finding per root cause

| ID | Check | Sev | Policy | How to verify | Fix |
|---|---|---|---|---|---|
| PP-01 | Title is specific, accurate, no promo text ("Free shipping", "Sale", "Best"), no ALL CAPS, no emojis, ≤150 chars | 🟡 | P9 title; P3 editorial | Auto + read. | Brand + product type + key attributes. |
| PP-02 | Description is present, specific to the product, >50 words, no copied supplier text, no links to other sites, no promo text | 🟡 | P4; P9 description | Auto word count + duplicate check across products + read. | Write a unique description. |
| PP-03 | No unrealistic or unprovable claims (medical, "cures", "100% guaranteed results", eco claims without proof) | 🔴 | P2 Unreliable claims; P17 | Read; search for cure, heal, treat, anti-, guaranteed, FDA, clinically. | Remove or substantiate claims. |
| PP-04 | Main image shows the real product, no watermark/supplier logo/promo text/border; adequate resolution | 🟠 | P11; P2 manipulated media | Look at the images; auto size check where width is known. | Clean original images (see product-seo-optimizer image standard). |
| PP-05 | Images have alt text and meaningful file names | 🟢 | Best practice (SEO, accessibility) | Auto. | Add alt text. |
| PP-06 | Variants: every option selectable, each variant has its own price/availability, variant image changes, `?variant=` pre-selects the right one | 🟠 | P5 (pre-select variant; no change after load) | Open the page with a `variant=` URL; switch options. | Fix variant setup; one variant per real option. |
| PP-07 | Price shown clearly, in the store currency, near the buy button | 🔴 | P5 | Read; auto finds visible price. | Theme setting / template. |
| PP-08 | Compare-at (was) price is real: the product was sold at it; discount not inflated (e.g. every product "-70%") | 🟠 | P2 Dishonest pricing / misleading pricing | Auto: share of products with compare-at and average discount. >50% of catalogue on sale or discounts >60% = FAIL. | Remove fake compare-at prices; use real promotions. |
| PP-09 | Availability shown and matches the buy button (in stock = active button; out of stock = "Sold out"/disabled) | 🔴 | P5 | Auto from JSON-LD + button text; confirm visually. | Fix inventory tracking / theme. |
| PP-10 | Brand: the store's own brand or the real manufacturer; never a famous brand for an unbranded item; vendor not "Default"/"AliExpress" | 🔴 | P15 Counterfeit; P16 Trademarks; P9 brand | Auto flags known marketplace/vendor defaults; read titles for brand names. | Set vendor to your brand; remove other brands' names. |
| PP-11 | SKU present per variant; GTIN only if real; MPN where relevant | 🟡 | P9 identifiers | JSON-LD `sku`/`gtin*`/`mpn`; Shopify `.js`. Invented GTINs = High. | Unique SKUs; real GTINs or `identifier_exists: no`. |
| PP-12 | Condition is shown or implied as new; used/refurbished stated where true | 🟢 | P5 condition; P9 | JSON-LD `itemCondition`; text. | Add condition. |
| PP-13 | Shipping info on the product page (cost or "free over X", delivery estimate) consistent with shipping policy | 🟡 | P2 hidden conditions; P5 | Read; compare with PO-12/13. | Add a delivery block that matches the policy. |
| PP-14 | Product structured data present in server HTML with price, priceCurrency, availability, itemCondition | 🟠 | P10; P5 | Auto. | `references/structured-data.md` §5. |
| PP-15 | Reviews are genuine: no copied marketplace reviews, not 100% five-star, not identical dates/names, reviewer photos not stolen, review count plausible for the store's age | 🔴 | P2 (deceptive); fake reviews | Read 10+ reviews; look for AliExpress phrasing ("good seller", "fast shipping to Brazil"), same date clusters, review app import tags. | Remove imported reviews; collect real ones (Judge.me/Woo reviews with verified buyers). |
| PP-16 | Review/rating markup (`aggregateRating`) matches visible reviews | 🟡 | Search structured-data guidelines | Auto compares counts. | Remove markup that doesn't match. |
| PP-17 | Add to Cart works (adds the right variant at the right price) | 🔴 | P3 §6 | Click or POST `/cart/add.js`; cart shows product and price. | Fix theme/app conflicts. |
| PP-18 | No fake urgency or scarcity (resetting timers, "X people viewing", "only 3 left" on everything) | 🟠 | P2 misleading; Dishonest pricing | Reload twice; timers resetting or stock always 3 = FAIL. | Remove the apps or show real data only. |
| PP-19 | Product is not prohibited/restricted (weapons, CBD, supplements, adult, counterfeit, medical devices) | 🔴 | P15–P18 | Scan titles, types, tags and descriptions (auto keyword list + judgement). | Remove from the feed or the store; get certification where allowed. |
| PP-20 | Bulk/pack pricing, unit pricing (EU/UK per m², per kg) shown where required | 🟡 | P5 bulk; legal requirement | Read (flooring: price per m² / sq ft and pack coverage). | Show unit price and pack size. |

## D. Landing page (LP)

| ID | Check | Sev | Policy | How to verify | Fix |
|---|---|---|---|---|---|
| LP-01 | Feed price = landing page price = structured data price (sale price where the shopper pays it) | 🔴 | P5; P10; P6 §2 | `compare_feed.py`; without a feed compare JSON-LD vs visible price vs `/products.json`. | Sync feed (Google channel app), fix theme markup. |
| LP-02 | Feed availability = page availability | 🔴 | P5 | Same. | Sync inventory; out-of-stock handling. |
| LP-03 | Feed link opens that exact product (not a collection, the homepage or a 404) | 🔴 | P5 | Status + final URL + product title on the page. | Fix handles/redirects. |
| LP-04 | Feed variant = variant pre-selected on the page | 🟠 | P5 | Open the feed link with its `variant=` parameter. | Include variant in link; theme pre-select. |
| LP-05 | Currency on the page = feed currency; no geo-switch to another currency for the target country | 🟠 | P5; P6 §3 | Read; check `og:price:currency`, JSON-LD. | Set market currency. |
| LP-06 | Page language = feed language | 🟡 | P5; P6 §4 | `html lang`, content. | Match languages or separate feeds per language. |
| LP-07 | Mobile-friendly: viewport tag, no horizontal scroll, readable text, buy button reachable | 🟠 | P5 mobile; P3 §1 | Auto viewport; mobile render. | Responsive theme; fix overflowing elements. |
| LP-08 | No pop-up, banner or sticky bar covering price, image or buy button; pop-ups closable | 🟠 | P5; P3 §5 | Mobile + desktop render; newsletter/spin-wheel pop-ups. | Delay pop-ups, add close button, smaller sticky bars. |
| LP-09 | No price/availability/variant change after load (JS overrides, currency converters) | 🟠 | P5 | Compare server HTML price with rendered price. | Remove client-side price rewriting. |
| LP-10 | Same content for bots and users (no cloaking, no bot-only pages) | 🔴 | P5; P19 | Fetch with a Googlebot user agent vs a browser UA; compare price, title, availability. | Remove bot-specific rendering. |
| LP-11 | No broken layout, missing images or misleading content above the fold | 🟡 | P3 §1 | Render. | Fix theme. |

## E. Trust signals (TS)

| ID | Check | Sev | Policy | How to verify | Fix |
|---|---|---|---|---|---|
| TS-01 | Valid SSL certificate; HTTPS on every page | 🔴 | P6 §1; P7 | Auto: HTTPS fetch succeeds, certificate valid. | Enable SSL (platform default). |
| TS-02 | HTTP and www/non-www redirect to one HTTPS host | 🟡 | P5 (stay on claimed domain) | Auto. | Set primary domain and redirects. |
| TS-03 | No mixed content (http resources on HTTPS pages) | 🟡 | P7 | Auto. | Replace `http://` asset URLs. |
| TS-04 | Checkout is secure (HTTPS, recognised gateway, on store domain or platform checkout) | 🔴 | P6 §1, §6 | Checkout walk. | Use the platform checkout / a recognised gateway. |
| TS-05 | Payment badges shown match the gateways offered at checkout | 🟠 | P2 (misleading) | Compare footer icons with checkout methods. Badges for methods not offered = FAIL. | Show only real methods (Shopify shows them automatically from enabled gateways). |
| TS-06 | Contact details reachable from every page (footer or header) | 🟠 | P3 §3 | Footer on homepage, product, collection, cart. | Add to footer. |
| TS-07 | No fake trust seals ("Norton secured", "McAfee", "Google Verified", "SSL secure 100%") without a real subscription | 🔴 | P2 False affiliation | Look for seal images; real seals link to the issuer's verification. | Remove fake seals. |
| TS-08 | Business legitimacy signals: real social presence, consistent name, GBP/registration where applicable, store age plausible for review count | 🟡 | P2 | Judgement from BT and PP-15 evidence. | Build real presence. |

## F. Website quality (WQ)

| ID | Check | Sev | Policy | How to verify | Fix |
|---|---|---|---|---|---|
| WQ-01 | No broken internal links (404/5xx) | 🟠 | P4 broken links; P3 §2 | Auto. | Fix or remove links; add redirects. |
| WQ-02 | No links that redirect to the homepage instead of the intended page | 🟠 | P4 | Auto (final URL = homepage for a non-home link). | Point links to real pages. |
| WQ-03 | No placeholder text (Lorem ipsum, "Your content", "Add customer reviews here", theme demo copy, example.com, sample products) | 🔴 | P4; P3 §1 | Auto pattern scan + read. | Replace with real content. |
| WQ-04 | No default/template images (theme demo, "placeholder", grey boxes) | 🟠 | P4 | Auto (src contains placeholder/demo); visual. | Replace images. |
| WQ-05 | No empty pages or empty collections linked in menus | 🟡 | P3 §1 | Auto word count; collections with 0 products. | Fill or unlink. |
| WQ-06 | No "coming soon", under-construction or password page | 🔴 | P3 §2 | Auto. | Launch the store / remove password. |
| WQ-07 | Duplicate content: the same description on many products, or copied supplier/competitor text | 🟡 | P4 (customised for your business) | Auto similarity across products; spot-check a sentence in a web search. | Unique descriptions. |
| WQ-08 | Generic/thin descriptions (< 50 words, specs only, "High quality product") | 🟡 | P3 §1 complete product details | Auto. | Expand with real details. |
| WQ-09 | Missing product images or broken image URLs | 🟠 | P5; P11 | Auto. | Upload images. |
| WQ-10 | Search works and returns products | 🟢 | P3 §1 | Auto `/search?q=<word from a product title>`. | Fix search template/app. |
| WQ-11 | Track order page works (form or app loads) | 🟢 | Best practice (trust) | Fetch; don't submit real data. | Install a tracking page. |
| WQ-12 | Loading speed: server response < ~1 s, page weight reasonable, LCP < 2.5 s where measurable | 🟡 | P3 §1 (functional); landing page experience | Auto response time + bytes; PageSpeed Insights if you can reach it. | Compress images (WebP), remove unused apps. |
| WQ-13 | No intrusive interstitials, age gates without reason, forced login to browse | 🟠 | P3 §5 | Render. | Remove. |
| WQ-14 | Spelling, grammar and language quality (machine-translated text, mixed languages) | 🟡 | P3 editorial | Read 3 pages. | Edit copy. |
| WQ-15 | FAQ exists and answers shipping/returns/contact consistently | 🟢 | Best practice | Read. | Add FAQ. |

## G. Dropshipping risk (DR) — see `references/dropshipping-risk.md` for detection detail

| ID | Check | Sev | Policy |
|---|---|---|---|
| DR-01 | Shipping origin hidden while delivery looks local/fast | 🔴 | P2 Unavailable offers; Unacceptable business practices |
| DR-02 | Supplier fingerprints in content (AliExpress/CJ text, "Brand Name: NoEnName_Null", Chinese size charts, supplier watermarks) | 🟠 | P4; P2 |
| DR-03 | Unfocused catalogue (unrelated niches, hundreds of random products) with a generic store name | 🟡 | P4 (customised for business) |
| DR-04 | Generic theme with no customisation (default banners, sample sections) | 🟡 | P4 |
| DR-05 | Prices/discounts unrealistic for the category; same discount on everything | 🟠 | P2 Dishonest pricing |
| DR-06 | No identifiable people, location or story | 🟠 | P2; P4 |
| DR-07 | Delivery times buried or 15–30+ days without clear disclosure on product pages | 🟠 | P2 hidden conditions |
| DR-08 | Returns effectively impossible (ship to China at own cost, "no returns" despite advertised guarantee) | 🔴 | P2 / P2a inoperable returns |
| DR-09 | Trending "viral" products with health/beauty claims | 🟠 | P2 Unreliable claims; P17 |
| DR-10 | Store age vs review volume / "thousands of happy customers" claims | 🟠 | P2 |

## H. SEO & technical (ST)

| ID | Check | Sev | Policy | How to verify | Fix |
|---|---|---|---|---|---|
| ST-01 | `Organization`/`OnlineStore` JSON-LD with name, url, logo, contact point; ideally `hasMerchantReturnPolicy` and `hasShippingService` | 🟢 | P12–P14 (recommended) | Auto. | `structured-data.md` §3. |
| ST-02 | Product + Offer JSON-LD valid (types, required fields, decimal point, ISO currency) | 🟠 | P10 | Auto. | Fix theme/SEO plugin. |
| ST-03 | Only one Product block per product page (no conflicting duplicates from theme + app) | 🟡 | P10 | Auto count; compare their prices. | Disable one source. |
| ST-04 | Canonical present, self-referencing on products/policies, same host, not pointing to a collection-path URL or another domain | 🟡 | Indexing best practice; P5 | Auto. | Theme canonical fix. |
| ST-05 | `robots.txt` doesn't block products, collections, policy pages or Google crawlers | 🔴 | P3 §2 (inaccessible); P5 | Auto. | Edit robots.txt (Shopify `robots.txt.liquid`). |
| ST-06 | Sitemap exists, lists products and pages, URLs return 200 | 🟡 | Best practice | Auto. | Platform sitemap; remove dead URLs. |
| ST-07 | No `noindex` (meta or header) on products, collections, policies, homepage | 🟠 | P3 §2 | Auto. | Remove noindex. |
| ST-08 | Meta title present, unique, 30–65 chars; meta description present, unique, 70–160 chars | 🟢 | Best practice | Auto. | Write them. |
| ST-09 | One H1 per page, meaningful | 🟢 | Best practice | Auto. | Theme fix. |
| ST-10 | `hreflang` correct if several languages/countries | 🟢 | P5 language | Auto. | Markets/language plugin settings. |
| ST-11 | `html lang` set and matches content | 🟢 | P6 §4 | Auto. | Theme setting. |
| ST-12 | Favicon and Open Graph tags present (brand completeness) | 🟢 | Best practice | Auto. | Add. |

## I. Footer (FT)

Check the footer on homepage, a product page, a collection, cart and a policy page (themes can use different footers).

| ID | Footer must have | Sev | Policy |
|---|---|---|---|
| FT-01 | Link to Refund/Return policy | 🔴 | P3 §4; P8 |
| FT-02 | Link to Shipping policy | 🟠 | P4 |
| FT-03 | Link to Privacy policy | 🟠 | P7 |
| FT-04 | Link to Terms of Service | 🟠 | P6 §5 |
| FT-05 | Link to Contact page | 🟠 | P3 §3 |
| FT-06 | Link to About page | 🟡 | P4 |
| FT-07 | Email and phone (or the Contact link plus at least one of them visible) | 🟠 | P3 §3 |
| FT-08 | Business name and address (or Legal notice link) | 🟡 | P2; P3 §3 |
| FT-09 | Payment icons matching real gateways | 🟢 | P2 |
| FT-10 | Copyright with the correct business name and current year | 🟢 | Professionalism |
| FT-11 | FAQ / Track order links where offered | 🟢 | Best practice |
| FT-12 | Every footer link returns 200 and lands on the intended page | 🟠 | P4 broken links |

## J. Additional checks (AX)

| ID | Check | Sev | Policy |
|---|---|---|---|
| AX-01 | GMC Business info (name, address, phone, website) = site | 🔴 | P3 §3 |
| AX-02 | GMC shipping settings (rates, times, countries) = site shipping policy and checkout | 🟠 | P6 §2; P2 |
| AX-03 | GMC return policy (window, fees, method) = site return policy | 🔴 | P8 |
| AX-04 | Prices include VAT where required (EU/UK) and exclude sales tax (US/CA) | 🟠 | P6 §2 |
| AX-05 | Checkout language and currency = feed | 🟠 | P6 §3–4 |
| AX-06 | Business fields (company, VAT ID) optional at checkout; guest checkout or OTP available | 🟠 | P3 §6; P6 §1 |
| AX-07 | Pre-ticked paid add-ons at cart/checkout (shipping protection, insurance, "priority processing") | 🟠 | P2 Omitted costs / misleading |
| AX-08 | Cookie consent for EEA/UK visitors; consent before remarketing tags | 🟡 | P7 |
| AX-09 | Password page, geo-block or bot protection that stops Google's crawler | 🔴 | P3 §2 |
| AX-10 | Same store content on several domains / several GMC accounts | 🔴 | P19 |
| AX-11 | Promotions advertised (banners, popups) are real and redeemable; codes work | 🟠 | P2 Unavailable offers |
| AX-12 | Trademark terms in product titles/descriptions/images (e.g. "Dyson-style", "for Apple") | 🟠 | P16 |
| AX-13 | Store has had real orders (owner confirms) — reviewers check fulfilment complaints and non-delivery | 🟡 | P2a non-delivery |
| AX-14 | Google Customer Reviews / seller ratings readiness (optional) | 🟢 | Best practice |
| AX-15 | Google Business Profile (if any) uses the same name, address and phone | 🟢 | P2 consistency |
