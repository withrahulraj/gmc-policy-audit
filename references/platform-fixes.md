# Where the fixes live — Shopify and WooCommerce

Use these exact places in the step-by-step fixes. Admin menus change; if a menu has moved, say where you expected it and tell the owner to search the admin for the setting name.

## 1. Shopify

| Fix | Where |
|---|---|
| Refund, privacy, terms, shipping, contact information, legal notice policies | Settings → Policies. Filled policies appear at `/policies/...` and are linked in checkout automatically. |
| Footer links (policies, About, Contact, FAQ, Track order) | Online Store → Navigation → Footer menu (then Online Store → Themes → Customize → Footer → choose that menu). |
| About, Contact, FAQ, Track order pages | Online Store → Pages → Add page (Contact: template `page.contact`). |
| Business name, address, email, phone (shown in checkout, emails, policies) | Settings → General → Store details / Store defaults. Contact info in checkout: Settings → Policies → Contact information. |
| Currency, markets, prices including tax | Settings → Markets; Settings → Taxes and duties ("Include tax in prices"). |
| Shipping rates and times | Settings → Shipping and delivery (also feeds the Google & YouTube app). |
| Product title, description, images, alt text, SKU, barcode, vendor, compare-at price, inventory | Products → product. Bulk: Products → select → Bulk edit. |
| Product structured data | Online Store → Themes → Edit code → `sections/main-product.liquid` or a `snippets/*schema*` file; check installed SEO apps. |
| robots.txt | Online Store → Themes → Edit code → Add a new template → `robots.txt.liquid` (only if robots.txt is wrong). |
| Password page | Online Store → Preferences → Password protection (turn off) — needs a paid plan. |
| Remove fake urgency/review imports | Apps → the timer/stock/review app → disable or uninstall; remove its app blocks in Customize. |
| Pop-ups covering content | The pop-up app settings (delay, exit-intent, mobile off) or Customize → app embeds. |
| Payment badges | Theme footer setting "Show payment icons" uses enabled gateways (Settings → Payments). Remove custom badge images. |
| Google feed and review | Google & YouTube app (sales channel) → product status, Merchant Center account link; request review in Merchant Center. |
| Checkout company/VAT fields | Settings → Checkout → Customer information → Company name: "Don't include" or "Optional". |
| Shipping protection pre-ticked | The protection app (Route, etc.) → default off. |

## 2. WooCommerce / WordPress

| Fix | Where |
|---|---|
| Privacy page | Settings → Privacy (WordPress) — pick the page; WooCommerce → Settings → Advanced → Page setup → Terms and conditions page. |
| Refund/return, shipping, terms, about, contact, FAQ pages | Pages → Add New. WooCommerce has no built-in returns page: create it, link it in the footer, and link it from the checkout terms text (the Terms and conditions page set in Advanced → Page setup). |
| Footer links | Appearance → Menus (classic) or Appearance → Editor → Patterns/Footer (block themes); Elementor/Theme builder footer if used. |
| Store address, currency | WooCommerce → Settings → General. |
| Prices including tax | WooCommerce → Settings → Tax → "Prices entered with tax" / "Display prices in the shop". |
| Shipping zones, rates, times | WooCommerce → Settings → Shipping. |
| Products (title, description, images, alt, SKU, GTIN, sale price, stock) | Products → Edit; alt text in Media Library. GTIN field: WooCommerce 9.2+ "GTIN, UPC, EAN or ISBN" on the Inventory tab, or the Google Listings & Ads plugin fields. |
| Structured data | WooCommerce core / Yoast WooCommerce SEO / Rank Math → Titles & Meta → Products → Schema. Keep one source. |
| robots.txt, sitemap, noindex | Settings → Reading ("Discourage search engines" must be OFF); Yoast/Rank Math → Sitemap and robots settings. |
| Checkout fields | WooCommerce → Settings → (block checkout) edit the Checkout page; company field optional; or Checkout Field Editor plugin. |
| Guest checkout | WooCommerce → Settings → Accounts & Privacy → "Allow customers to place orders without an account". |
| Cookie consent | A consent plugin with Google Consent Mode v2 (Complianz, CookieYes…). |
| Feed and Merchant Center | Google for WooCommerce (Google Listings & Ads) plugin → Product feed, issues. |
| Coming soon / maintenance | WooCommerce → Settings → Site visibility → Live. |

## 3. Any platform
- Footer: policy links + Contact + About, email, phone, address, payment icons, © year + legal name.
- Policies: one source of truth table (return days, return cost, refund time, handling time, transit time, shipping costs, countries) copied into every page and Merchant Center.
- After fixes: clear caches/CDN, check the live page logged out and on mobile, then request review.
