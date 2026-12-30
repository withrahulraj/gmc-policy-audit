# Dropshipping risk — how a reviewer recognises a "generic dropshipping" store

Dropshipping is allowed in Merchant Center. What gets stores suspended is when the store **looks like a throwaway**: hidden origin, unrealistic promises, no real business behind it, copied content. Google's enforcement for these patterns is mostly under **Misrepresentation** (P2) and **Website needs improvement** (P3/P4). This file lists the signals, how to detect each, and how they add up.

## 1. Signals and how to detect them

| Signal | How to detect | Weight |
|---|---|---|
| **Hidden shipping origin** | Shipping policy says nothing about where items ship from; delivery promise 3–5 days while products are AliExpress/CJ items (image matches, supplier text, 2–4 week transit in small print or FAQ). | 3 |
| **Buried delivery times** | Product page says "Fast shipping" but the policy says 10–25 business days; or delivery estimate only in FAQ. | 2 |
| **Impossible returns** | Return to an overseas address at customer's cost without disclosure; "no returns" while banners say "30-day money-back guarantee"; return needs a video, photos and a fee. | 3 |
| **No real business** | No address, or a virtual office; no names; About page is generic; email is a free webmail; phone missing. | 3 |
| **Supplier fingerprints** | Text like "Brand Name: NoEnName_Null", "Origin: Mainland China", "Model Number:", "Package include: 1 x"; Chinese sizing ("Asian size, please choose 2 sizes up"); watermarks of supplier shops; image file names like `H7d8f...jpg`, `Sb1c...jpg` (AliExpress CDN hashes `ae01.alicdn.com`). | 2 |
| **Copied descriptions** | Same sentence found on many other stores (web search a distinctive sentence in quotes); the same description on several products of this store. | 2 |
| **Unfocused catalogue** | Products across unrelated niches (pet + phone + beauty + tools), or hundreds of products added the same day; store name generic ("BestDealsStore", "TrendyShop"). | 1 |
| **Template look** | Default theme with demo sections, stock hero images, "Image with text" placeholders, demo collections ("Frontpage", "Bags"). | 1 |
| **Inflated discounts and fake urgency** | Every product on sale, compare-at 2–5× price, countdown timers that reset, "X people viewing", "Only 2 left" on everything, fake "sold" counters. | 2 |
| **Fake social proof** | Imported marketplace reviews, review counts too high for a new domain, "As seen on" logos of media that never covered the store, fake trust seals. | 3 |
| **Viral/claims products** | Posture correctors, "anti-snoring", "detox", teeth whitening, weight-loss, "pain relief" — with health claims. | 2 |
| **Payment and checkout red flags** | Only one obscure gateway; badges for methods not offered; checkout redirects to another domain; pre-ticked shipping protection. | 2 |
| **New domain + big claims** | Domain registered in the last months (check WHOIS/RDAP if reachable) but "Since 2010", "1 million customers". | 2 |

## 2. How to add them up
Sum the weights of the signals you **found with evidence** (not ones you suspect):

| Total | Classification risk | What it means |
|---|---|---|
| 0–3 | Low | Store reads as a real, focused business. |
| 4–7 | Medium | Some signals; fix them before applying or requesting review. |
| 8–12 | High | A reviewer is likely to label the store generic dropshipping / untrustworthy; expect Misrepresentation. |
| 13+ | Very high | Rebuild trust elements first; applying now likely ends in suspension. |

Report the classification under DR in the report, list the signals that contributed, and add each signal as its own finding (DR-01…DR-10 in `audit-checklist.md`).

## 3. Honest fixes (never the dishonest ones)
- State the shipping origin and real delivery times on product pages and the shipping policy. Use a local warehouse/3PL only if you actually use one.
- Make returns workable: a clear process, a disclosed return address and cost, or a "keep it, we refund" rule for low-value items.
- Show the real business: legal name, real address, a person's name, a phone number, a domain email.
- Rewrite descriptions; clean images (no supplier marks); narrow the catalogue to a niche; customise the theme.
- Remove fake timers, fake stock counters, imported reviews and fake seals. Collect real reviews from real orders.
- Never: invent an address, borrow another company's details, write a fake founder story, hide "ships from China" to look local, or show Google a different page than shoppers.
