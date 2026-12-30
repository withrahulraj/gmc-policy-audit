# Crawl plan — find and fetch every page

Goal: a complete `page-inventory.csv`, so nothing a reviewer could open is left unseen. `scripts/crawl_site.py` does §1–§5 automatically; this file is also the manual method when you fetch pages with your own tools.

## 1. Start points
1. `https://DOMAIN/` (and the `http://` and `www`/non-`www` variants — record where each redirects; they must all end on one HTTPS host).
2. `https://DOMAIN/robots.txt` — note every `Sitemap:` line, every `Disallow` that hits `/products`, `/collections`, `/product/`, `/shop`, `/cart`, `/checkout`, policy pages, or `Googlebot`/`Google-InspectionTool`/`Storebot-Google` user agents.
3. Sitemaps: every `Sitemap:` from robots.txt, else `/sitemap.xml`, `/sitemap_index.xml`, `/wp-sitemap.xml`, `/product-sitemap.xml`. Follow sitemap indexes to every child.

## 2. Platform endpoints

### Shopify
| Endpoint | Gives you |
|---|---|
| `/products.json?limit=250&page=N` | Every published product: handle, title, body_html, vendor, product_type, variants (sku, price, compare_at_price, available, barcode), images. Paginate until empty. |
| `/products/HANDLE.js` or `.json` | One product, variants and availability as the storefront sees it. |
| `/collections.json` and `/collections/HANDLE/products.json` | Collections, empty collections. |
| `/pages/HANDLE` | Static pages (About, Contact, FAQ, Track order…). Guess common handles (§3). |
| `/policies/refund-policy`, `/policies/shipping-policy`, `/policies/privacy-policy`, `/policies/terms-of-service`, `/policies/contact-information`, `/policies/legal-notice`, `/policies/subscription-policy` | Shopify's built-in policy pages (Settings → Policies). Empty or 404 = not set. |
| `/search?q=test`, `/search?q=` | Search page. |
| `/cart`, `/cart.js` | Cart page and JSON. |
| `/account/login` | Whether accounts are required. |
| `/password` | If the homepage redirects here, the store is password-protected → Critical. |

### WooCommerce / WordPress
| Endpoint | Gives you |
|---|---|
| `/wp-json/wc/store/v1/products?per_page=100&page=N` | Products as the shop shows them: prices (minor units + currency), stock status, SKU, images, permalink. |
| `/wp-json/wp/v2/pages?per_page=100` | All published pages (finds orphan policy pages). |
| `/wp-json/wp/v2/product_cat?per_page=100` | Categories, empty ones (`count: 0`). |
| `/shop/`, `/cart/`, `/checkout/`, `/my-account/` | Standard Woo pages (slugs can differ; find them in the footer or the pages list). |
| `/?s=test&post_type=product` | Search. |
| `/wp-sitemap.xml`, Yoast `/sitemap_index.xml`, Rank Math `/sitemap_index.xml` | Sitemaps. |

### Other platforms
Use sitemaps, menus and links only; look for a JSON product endpoint in the page source (e.g. BigCommerce `/api/storefront`, Wix `/_api`), but don't depend on it.

## 3. Common paths to probe (finds orphans and missing pages)
`/about`, `/about-us`, `/pages/about`, `/pages/about-us`, `/contact`, `/contact-us`, `/pages/contact`, `/faq`, `/faqs`, `/pages/faq`, `/shipping`, `/shipping-policy`, `/delivery`, `/returns`, `/refund-policy`, `/return-policy`, `/returns-and-refunds`, `/privacy-policy`, `/terms`, `/terms-of-service`, `/terms-and-conditions`, `/payment`, `/payment-policy`, `/payment-methods`, `/cancellation-policy`, `/track`, `/track-order`, `/order-tracking`, `/pages/track-order`, `/apps/track` (17Track/AfterShip), `/impressum`, `/legal`, `/legal-notice`, `/cookie-policy`, `/warranty`. Prefix with `/pages/` on Shopify. A page that exists but is linked from nowhere is an **orphan**: it doesn't help the shopper or the reviewer find the information.

## 4. Menus and links
- Parse the header, mobile drawer and footer navigation on the homepage and on one product page (themes can differ by template).
- Collect every internal link on every fetched page. Queue new internal URLs (same registered domain), skip `mailto:`, `tel:`, `#`, `javascript:`.
- Record external links in the footer and header (social profiles, payment providers) — check each for a 200 and that a social profile really belongs to the store.
- Normalise URLs: lower-case host, drop tracking parameters (`utm_*`, `fbclid`, `gclid`), keep `variant=` (Shopify) and `attribute_*` (Woo) parameters.

## 5. What to record for every fetched URL
Status code, final URL after redirects (a link that redirects to the homepage is a broken link), page type, `<title>`, meta description, canonical, `robots` meta / `X-Robots-Tag`, `hreflang`, `viewport`, H1, word count of the main text, every JSON-LD block (parsed), Open Graph price/availability, visible prices and currency symbols, buy-button text and state, images (src, alt, width/height if given), internal and external links, forms, mixed-content (`http://` resources on an HTTPS page), page weight (bytes) and response time.

## 6. The checkout walk (safe)
1. Choose the cheapest in-stock product. Add it to the cart (Shopify: `POST /cart/add.js` with the variant id, or click Add to cart in a browser; Woo: `?add-to-cart=ID`).
2. Open the cart: note subtotal, shown shipping, taxes, currency, discounts, policy links, any pre-ticked add-ons (shipping protection, insurance — pre-ticked paid add-ons are a misrepresentation risk).
3. Start checkout. Note: guest checkout available or account forced, SSL padlock and host (Shopify `checkout.shopify.com` or the store domain; Woo the store domain), currency, which payment methods are offered (compare with footer badges), footer links to refund/shipping/privacy/terms inside checkout, required fields (company/VAT should be optional), any surprise fees.
4. **Stop.** Do not enter an address, email, phone or card, and do not press Pay or Complete order. If totals only appear after an address, record "shipping and tax at checkout not visible without an address" as `NOT_CHECKED` with that reason — don't type a real or fake address.
5. Empty the cart afterwards if your tools allow.

## 7. Mobile pass
In a browser at about 390×844: homepage, 3 product pages (one with variants), one collection, cart, contact, returns. Look for: horizontal scrolling, text too small to read, buttons overlapping, sticky bars or pop-ups covering price or Add to cart, menus that don't open, footer links unreachable. Take a screenshot for every problem if you can.

## 8. Limits and politeness
- One request at a time, ≥0.5 s between requests, honour `Crawl-delay`.
- Default cap 500 pages; above that, sample products as SKILL.md Step 1.3 says and record the rest as `found, not audited`.
- Time-outs and 403/429 from a firewall: retry once after a pause; if still blocked, mark those pages `NOT_CHECKED (blocked)`. If the site blocks automated fetches but loads in a normal browser, note it — Google's crawler can be blocked the same way (check robots.txt and any bot protection).
