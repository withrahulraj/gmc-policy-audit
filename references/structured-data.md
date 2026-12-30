# Structured data — what to check and what "correct" looks like

Sources: P10 (Merchant Center structured data), P12 (return policy markup), P13 (shipping policy markup), P14 (merchant listing). Re-check the live pages each run.

## 1. Rules from Merchant Center (P10)
- Landing pages carry a `Product` with a nested `Offer` (or `AggregateOffer` only for summary; Google prefers one `Offer` per variant).
- **JSON-LD recommended.** The markup must be in the **HTML the server returns** — not injected by JavaScript after load.
- Values must equal what the shopper sees, and must not change by IP or browser.
- A page with several offers (variants): each offer identified by `sku` or `gtin` that matches the feed `id`/`gtin`.
- Required for **automatic item updates**: `price`, `priceCurrency`, `availability`, `itemCondition`. Price uses a **period** as decimal separator (`"24.99"`, not `"24,99"`), no currency symbol, no thousands separator.
- Several currencies → several `Offer`s, each with its `priceCurrency`.
- If the shopper pays a sale price, the sale price is the `price` in the markup.

## 2. What the audit checks on every product page
| Check | FAIL when |
|---|---|
| Product block exists in server HTML | No `"@type":"Product"` in JSON-LD/microdata in the raw HTML |
| Only one Product block (or several with the same values) | Theme + app both output Product with different prices |
| `offers.price` = visible price | Differs (allow the sale price if that's what's paid) |
| `offers.priceCurrency` = visible currency, ISO 4217 | Missing, symbol (`"$"`), or another currency |
| `offers.availability` = button state | `InStock` while page shows Sold out, or the reverse |
| `offers.itemCondition` present | Missing (WARN) |
| `sku`/`gtin` per offer on variant pages | Missing (WARN) |
| `gtin` valid (8/12/13/14 digits, checksum) | Invalid or obviously invented (e.g. `1234567890123`) |
| `brand.name` | `"AliExpress"`, `"Generic"`, a famous brand you don't sell, or empty |
| `aggregateRating` / `review` | Present without visible reviews, or numbers differ from the page |
| `priceValidUntil` | In the past (WARN) |
| `url` / `@id` | Points to another domain or a non-canonical URL |

## 3. Organisation-level markup (recommended, not required)
On the homepage (or one page), an `Organization` (subtype `OnlineStore` where appropriate) with:
```json
{
  "@context": "https://schema.org",
  "@type": "OnlineStore",
  "name": "All Floorever",
  "url": "https://example.com/",
  "logo": "https://example.com/logo.png",
  "email": "support@example.com",
  "telephone": "+44 20 0000 0000",
  "address": {"@type": "PostalAddress", "streetAddress": "…", "addressLocality": "…", "postalCode": "…", "addressCountry": "GB"},
  "hasMerchantReturnPolicy": {
    "@type": "MerchantReturnPolicy",
    "applicableCountry": "GB",
    "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
    "merchantReturnDays": 30,
    "returnMethod": "https://schema.org/ReturnByMail",
    "returnFees": "https://schema.org/FreeReturn",
    "refundType": "https://schema.org/FullRefund"
  }
}
```
(Example values only — the audit compares the real values with the return policy page; any difference is PO-19.)

`MerchantReturnPolicy` (P12): either `applicableCountry` + `returnPolicyCategory` (`MerchantReturnFiniteReturnWindow` needs `merchantReturnDays`), or a `merchantReturnLink`. Recommended: `returnFees` (`FreeReturn` / `ReturnFeesCustomerResponsibility` / `ReturnShippingFees` + `returnShippingFeesAmount`), `returnMethod`, `refundType`, `restockingFee`. Offer-level policies override the organisation-level one for that product.

Shipping (P13): organisation-level `ShippingService` / offer-level `shippingDetails` (`OfferShippingDetails` with `shippingRate`, `shippingDestination`, `deliveryTime` → `handlingTime` and `transitTime`). Times must match the shipping policy.

## 4. Merchant Center wins over markup
Shipping and return settings in Merchant Center override markup. Markup that contradicts Merchant Center or the page is itself an inconsistency finding.

## 5. Fixing it per platform
- **Shopify**: most Online Store 2.0 themes output Product JSON-LD in `main-product` / `product.liquid` via `{{ product | structured_data }}` or a custom block. Check the theme first; if an SEO app also outputs it, disable one. Shopify's own `structured_data` filter outputs offers per variant.
- **WooCommerce**: WooCommerce core outputs Product markup; Yoast WooCommerce SEO, Rank Math and the Google Listings & Ads plugin can add or replace it. Keep one source. Make sure caching plugins don't serve stale prices in markup.
- Validate with Google's Rich Results Test and the Schema Markup Validator (validator.schema.org) after changes; check Search Console → Merchant listings / Product snippets reports.
