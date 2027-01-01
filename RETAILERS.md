# Retailer quirks

Apply these before calling any finding real. The Routine reads this file on every
run, so correcting a retailer is a commit here, not a rewrite of the Routine
prompt. Date every measurement.

The tracked set: **eight Shopify shops** (iheart, tccigar, mrbundles, jackschwartz,
cigarsdirect, sunofagun, tobaccoreserve, cigargod) plus luxurycigarclub, Tampa
Sweethearts and Tobacconist of Greenwich. gtcigars was dropped 2026-12-09 - see
"Removed from the set" below.

## Shipping — check this FIRST when evaluating any shop

**Ali is in New York.** A shop that will not ship there is worth nothing to him
whatever its prices, so confirm it before measuring anything else. Published
exclusions, read 2026-11-24:

| shop | will not ship to |
|---|---|
| iheart | Utah, Hawaii (and P.O. boxes) |
| tccigar | Alaska, Hawaii, Maine, South Dakota, Utah, Washington, Wisconsin |
| mrbundles | Hawaii |
| Tampa Sweethearts | Hawaii, Puerto Rico, South Dakota, Utah |
| sunofagun | nothing published; has a "Cigars Shipped to New York City" page |
| cigargod | nothing published; Ali confirmed NY himself 2026-12-09 |
| jackschwartz, cigarsdirect, tobaccoreserve | nothing published found |

**None of them exclude New York.** The policy pages are often silent, so silence
is not confirmation — but no tracked cigar shop is known to refuse NY.

**parkplaza (Park Plaza Liquor) was added 2026-11-23 and removed 2026-11-24
because it does not ship to New York.** It is a liquor store, which is very likely
why — alcohol shipping is licensed state by state and NY is restrictive. Nothing
on its shipping-policy page says so; Ali found out himself. Its catalogue was
genuinely good (3,016 cigars, 80% in stock, median 1.052x on 620 matches, the only
in-stock Black Pink at a sane price), so **if it ever ships to NY it is worth
re-adding** — that is one line back into `sites.json`, since the `CIGAR_ONLY`
whitelist and `variant_qty()` it needed are still in `monitor.py`, marked dormant.

## Shopify rate limiting — why whole runs abort (updated 2026-12-23)

All eight tracked Shopify shops, and luxurycigarclub, sit behind **one** Shopify
bot limit. When it is hit, every shop answers the first request with `HTTP 429:
local_rate_limited` (or a bot-check page) and the run saves nothing.

**Most likely cause: we share our outgoing addresses.** Cloud sessions go out
through one block of Anthropic addresses (160.79.104.0/21), picked per connection,
that every Claude customer shares. Other people's traffic can use up Shopify's
allowance before our first request. Measured: the 2026-12-22 12:02 run was refused
on every shop and every retry, so it is not one bad address; and all four refusals
had cleared by the next check:

| refused (UTC) | next check that loaded | gap |
|---|---|---|
| 12-21 22:01 | 22:24 | 23 min |
| 12-22 00:01 | 00:45 | 44 min |
| 12-22 12:02 | 12:35 | 33 min |
| 12-23 12:25 | 12:37 | 12 min |

**It got worse on 12-30 and 12-31.** Both 22:25 runs and the 12-31 00:25 run were
lost, `--wait` included. On 12-31 the wait gave up at 23:18 and a single request
loaded at 23:27, so the wait was lengthened from 41 to 91 minutes that day. This
makes lost runs rarer; it cannot rule them out while we share addresses. The cure
is to run from Ali's own computer (his own connection) or to register, below.

**2027-01-01: the longer wait did not help, and the address is not the whole story.**
Two scheduled runs (04:25, 12:25 UTC) were refused for 90 minutes each. Twice that
morning (14:03, 14:15 UTC) a brand-new session was refused while an older session
loaded normally, with an identical request. The addresses seen did not overlap (through
on .76 .98 .119 .120 .122, refused on .84 .91 .126), but that looks like chance: minutes
later the same older session showed .81 .89 .92 .109 .111. Addresses change per connection
across a wide range, which makes a fixed "bad address" unlikely. Cause still unknown.
`run_addresses.log` records every run, ok or refused, to settle it. Never restart chats
to hunt for one that works.
Since then the schedule posts every run into ONE reused chat ("Cigar price reports")
instead of starting a new session each time. This is a trial: judge it from
`run_failures.md` after a few days. If that chat is refused too, stop adjusting the
schedule; what is left is another machine or Anthropic support.

The gap is when we next looked, so the real refusal may be shorter. Start time is
not the cause: moving from :00 to :25 on 12-22 gave two good runs, then a refusal.

What to do with it:
- `./monitor.py` gives up after one 60-second wait. **`python3 monitor.py --wait`**
  is the second try: one request every 10 minutes, about 90 minutes in all. The
  Routine prompt says when to use it. Once per run, never in a loop.
- Every `--wait` run adds a line to `run_failures.md`: how long it waited, or that
  it was refused throughout. Tune `WAIT_PLAN` from those lines, not from guesses.
- If `--wait` fails too, report it in one line. The next good run diffs against
  the last good baseline, so no change is lost, only late.
- **A bot-check page is different: it is a refusal of us. Never retry it.** Never
  change the user agent or use proxies to get past either one.
- Tampa and Greenwich are not on Shopify and are unaffected.

What Shopify says:
- **2026-05-07, developer changelog:** stricter limits for bots on hosted store
  pages; unsigned bots get the strictest.
  https://shopify.dev/changelog/bots-and-agents-should-identify-themselves-via-web-bot-auth
- **Staff, 2026-10-09:** signing alone is not enough, the bot must also be
  registered with Shopify. https://community.shopify.dev/t/38215
- **Staff, 2026-11-03:** registering only affects the limit. `products.json` is
  still under Shopify's API terms, and registration does not authorize product
  indexing. https://community.shopify.dev/t/39291
- Being registered would have us judged as ourselves rather than by the shared
  address, so it is the lasting fix. It needs Ali: a Shopify account, a public web
  address, and a straight answer from Shopify on those terms first.
- The official Global Catalog is not a substitute: its rules cap price caching at
  10 minutes and forbid automated data collection.

## iheart code HOHO25 — 25% off through 2026-12-27, 11:59 PM

Emailed 2026-12-24. **Until it ends, multiply every eligible iheart price by 0.75
before comparing it with another shop.** The feed shows full price. After the 27th,
ignore this section.
- Covers singles, 5-packs and boxes, OpusX included. Excludes samplers, combos, live
  Herf deals and clearance. Does not stack with other codes or the Weekly Burn, and
  beats the Burn's 20%.
- `/collections/sale-eligible-items` appears to be the list it covers (1,388 products
  on 2026-12-24). Tins of 3 are inconsistent: the OpusX Robusto tin is not on it.
- It makes iheart cheapest on **singles**, which its sales rarely touch. Judge a 5-pack
  against past sales first: the Belicoso XXX 5-pack was $108.00 on
  12-18 to 12-21 against $112.50 now, and the Añejo 46 5-pack was $53.90 on 12-21
  against $57.75.
- **It covers none of the 55 samplers, so most now lose to their own cigars bought
  as singles with the code** (Fuente Unicorns $187.00 against $142.50). Still
  ahead on 12-24: Davidoff Discovery $87.00 (singles $92.70), Fuente Fan Favourites
  $125.00 ($128.55), Taste of Meerapfel $185.00 ($229.50).

## iheart's Herf deals and Stick or Switch (both first seen 2026-12-23)

**The Herf check is off since 2026-12-26** (see INTERESTS.md). Kept for reference.

**Herf deals** (https://iheartcigars.com/apps/herf/deals) are group prices: a deal
goes ahead only if enough people join before its deadline. You check out at $0 and
are charged only if it fills; one per person per deal. `./promos.py herf` reads the
page in one request. The prices are not in `products.json`, so nothing else here
can see them.
- **"Save $X off $Y" overstates it.** Y is the crossed-out price. The Rare Pink
  sampler claimed $65 off $164 while iheart was selling it at $149, so really $50.
  The script prints iheart's actual price when the monitor's pull is fresh.
- **Price a sampler or tin against in-stock singles before calling it good.** On
  2026-12-23 the Rare Pink sampler at $99 beat $132.45 for the same five singles;
  the OpusX Robusto tin of 3 at $99 lost to three singles at $30.65 ($91.95).
- Adding the item from its ordinary product page costs full price.
- The email gave a 1 PM ET deadline and the page 12 PM. Go by the page.
- Size matters more than price for whether it fills: the 30-person deal filled in
  about an hour while the two 50-person ones had 4 and 6.

**Stick or Switch** (`/pages/stick-or-switch`) shows one personal offer a day, both
seen at 25% off a 5-pack. "Risk it" swaps it for a second and final offer. It is
tied to the visitor, so it cannot be monitored - only judged from a screenshot.

## The traps that have produced bad findings

- **Inflated base.** A percentage off `compare_at_price` is meaningless if
  `compare_at` is fabricated. Divide the sale price by the pack count and compare
  it against the SAME product's single and 5-pack at that retailer. If the
  discounted box costs more per stick than the single, it is not a deal. Common at
  iheart: OpusX OXO Oro Oscuro Robusto box of 29 "25% off" works out to
  $45.62/stick against a $42.00 single; several Davidoff `Box of 4` SKUs carry
  `compare_at` implying 66-84% off when the price is exactly 4x the single;
  Rare Pink Signature box of 5 at $185.00 is $37.00/stick against its own $32.80
  single. Same on iheart's "Stick or Switch" game: Destino Siglo de Amor box of 13
  at "25% off $650" is $37.50/stick against a $44.00 single, and iheart's own
  Monday Madness sold that cigar at $35.20/stick on 2026-11-09.
- **Samplers carry the same trap, usually worse.** Always price one against its
  components as in-stock singles. cigarsdirect's 2026 God of Fire KKP 4-Cigar
  Sampler is $395.00 against $204.00 for the same four singles at tobaccoreserve.
- **Combo packs are not one cigar.** "OpusX Belicoso XXX + E.P. Carrillo" at
  $20.90/stick and "Casa Cuba Doble Tres + Añejo Reserva" at $12.00/stick are two
  different cigars in a tin; the per-stick is not comparable to a single.
- **Small formats are not the parent cigar.** Papas Fritas, Papas Bravas, Coronets,
  Petit/Petite, Ponies, Cubanitos, Juniors, cigarillos, tins. Rare Pink Short Story
  is the small vitola in that line. **Exception:** Byron Petit Poemas is a line
  name in its own right, not a small format of Poemas.
- **`Default Title` variants** have no reliable stick count, except at parkplaza
  where `variant_qty()` derives it from `product_type` plus the product title.
- Verify anything that looks too good against that retailer's raw /products.json
  (or, for Greenwich, the product page) before reporting it.

## **Matching is weaker than it looks — read this before claiming "sole source"**

The cross-retailer matcher requires near-identical distinctive tokens
(`XR_MATCH` 0.90). Shops name the same cigar differently, so it misses matches and
then reports the item as unique. **This has produced false findings three times.**

- **House prefixes.** iheart sells "Rare Pink **Vintage 1960's** Short Story";
  everyone else sells "**Arturo Fuente** Rare Pink Short Story". Jaccard 0.50, so
  on 2026-11-20 the Weekly Burn reported it as "no listing at all at the other
  retailers" while tccigar had it in stock at $18.25, under the $20.64 tier price.
  Same shape: tobaccoreserve's "Opus X Don Carlos Edicion de **Anniversario**" vs
  everyone else's "Arturo Fuente Don Carlos Edicion de **Aniversario**".
- **Omitted vitolas.** tobaccoreserve lists "Atabey Hechizos"; everyone else lists
  "Atabey Hechizos **Petit Corona**". Same cigar. Those two-token titles also fall
  below the three-distinctive-token floor, so they are never fuzzy-matched either.
- **Unit class.** A comparison restricted to singles will miss a rival's in-stock
  5-pack entirely. On 2026-11-23 that led to calling parkplaza the first Black Pink
  source in the set when sunofagun, tccigar and cigarsdirect had all carried it for
  weeks.

**So: never present "no match at the other shops" as evidence a shop is the only
source, or as a reason to buy there. Check the brand and line by hand, across all
pack sizes, before saying it.** The 2026-11-17 claim that tobaccoreserve had "53
unique in-stock variants" was about double the truth; re-measured it is ~28 on the
same brand set, ~36 including God of Fire.

## Per-retailer

- **iheart** — the promo engine (Monday Madness, Weekly Burn, Stick or Switch) and
  the inflated-`compare_at` source above. Its "Discontinued" Davidoffs carry a
  vintage premium.
- **cigarsdirect — high outlier on scarce Fuente.** Measured 2026-10-21: ~1.41x
  iheart on Fuente, ~0.98x on everything else; on Davidoff it is priced normally
  and often cheapest. A big "% under cigarsdirect" on a Fuente usually means they
  are overpriced. **God of Fire is a Fuente/Prometheus collaboration so the caveat
  applies there too — except on the four core God of Fire lines, where cigarsdirect
  really is cheapest in the set.** Worked example 2026-11-13: sunofagun's Rare Pink
  Queen of Hearts 5-pack showed "-43% vs cigarsdirect" at $36.99/stick, but Tampa
  sells it at $22.59 — sunofagun was 64% OVER the market, not under.
- **Greenwich** — ~7% under iheart on Fuente/OpusX, level elsewhere (2026-10-23).
  Its OXO Oro Oscuro 5-packs at $29-31/stick against iheart's $36-49 are normal
  pricing, not an error. Honours a 10s crawl delay; do not shorten it.
- **Tampa Sweethearts** — consistently the cheapest Rare Pink: Mini Box of 5 Short
  Story $64.95, Signature $83.95, Work of Art $85.95, Queen of Hearts $112.95
  (2026-11-09). Normal prices, not errors. **Rank Tampa on price like any other
  retailer.** No machine-readable stock field, so do NOT demote it for "unknown
  stock" — that under-ranks the cheapest source on Ali's main watch line. Treat
  **catalogue presence as the stock proxy**: a product that disappears between
  weekly crawls has almost certainly sold out, one that reappears is a restock
  worth reporting. Rare Pink Happy Ending Mini Box appeared 2026-10-28 and was gone
  by 2026-11-09; Signature had gone by 2026-11-19. `snapshots/tampa.json.gz` is a
  dict `{ts, rows}`, not a bare list.
- **sunofagun (added 2026-11-13)** — ~3,765 cigar variants, **85% in stock**,
  highest availability in the set. Baseline 2026-11-13 on 882 matches: median
  **1.062x** the cheapest rival, **1.029x** on Ali's lines; cheapest of anyone on
  32%, 15%+ dearer on 30%. A breadth source, not a discounter. **Deepest source for
  Byron (56 variants / 45 in stock) and cheapest on every Atabey single.** Wins on
  Davidoff BOXES (Grand Cru Toro $26.07/stick, -19%; Millennium Robusto $25.23,
  -18%). Expensive on everyday small Fuente (Exquisitos Maduro +74%). Best Padrón
  (184) coverage, joint-best Davidoff (187). **No Meerapfel.**
- **tobaccoreserve (added 2026-11-17)** — small but concentrated: 198 cigar
  products, 526 variants, 66% in stock. Baseline 2026-11-17 on 101 matches: median
  **1.055x**, cheapest on 38%. A high-end Fuente/OpusX/Atabey/God of Fire
  specialist.
  - **Why it is here: 64 God of Fire variants, all 64 in stock, the best
    availability in the set**, and cheapest on KKP — a flat $49.50 for Gran Toro 56,
    Piramide 58, Toro Extra 54 and Diadema 60; $52.50 Diadema 56, $55.00 Diadema 54.
    On Serie B, Don Carlos, Carlito and Aniversario it is the dearest (median 1.14x)
    and cigarsdirect is cheapest. Route by line.
  - **Not a reason to buy Atabey**: cheapest on **0 of 12** Atabey singles, a flat
    10-14% over sunofagun on every one.
  - Pack pricing is honest — "5-Pack — Save 5%" and "Box of 10 — Save 10%" and the
    arithmetic matches. No fabricated `compare_at`.
  - **Zero Liga Privada, zero Meerapfel**, only 7 Davidoff products. **Rare Pink: no
    longer zero** - as of 2026-12-05 it lists Sophisticated Hooker single $40.00 and
    Black Pink Signature single $42.50, both in stock (cut from $52/$53 that day).
    The Hooker is the cheapest in-stock single in the set.
  - It omits vitolas from titles (see matching, above) and prefixes several Arturo
    Fuente lines with "Opus X", which looks like a mislabel.
  - `PRE-ORDER — ` titles are pre-orders listed as `available: true`. Ali wants them
    reported, but **say plainly that an item is a pre-order**.
- **parkplaza (added 2026-11-23)** — a liquor store with a serious cigar
  department: 5,790 products, **3,016 cigars, 80% in stock**, fourth-largest cigar
  catalogue in the set. 25% of it (747 products) is in Ali's lines. Baseline
  2026-11-23 on **620** head-to-head in-stock singles, the largest sample measured
  for any shop: median **1.052x**, cheapest of anyone on **36%**, 15%+ dearer on
  16% — better than sunofagun.
  - **Cheapest Rare Pink singles anywhere**, and the only shop with **Black Pink in
    stock** at a sane price (see INTERESTS.md).
  - **No Atabey, Byron, God of Fire or Meerapfel.** 33 Davidoff singles in stock
    from $13.50 — good breadth, not cheapest.
  - Two integration quirks, both handled in `monitor.py` and both worth knowing:
    its ~2,774 wine/bourbon/beer/scotch listings are excluded by the `CIGAR_ONLY`
    whitelist rather than the `NONCIGAR_TYPE` blacklist, which they do not match;
    and every product has one `Default Title` variant with the pack count in the
    PRODUCT title, so `variant_qty()` derives the count and moves it into the
    variant label.
- **federalcigar.com — evaluated 2026-11-24, NOT added.** WooCommerce (Store API
  open, robots.txt fine), 173 products / 723 variations, 100% in stock, 32% of it
  in Ali's lines, ships to NY (only Hawaii and Utah excluded), free shipping over
  $175, NH tax-free. Rejected on price: **median 1.106x the cheapest tracked rival
  and cheapest of anyone on only 22%** — the worst baseline measured, against
  sunofagun 1.062x/32% and tobaccoreserve 1.055x/38%. Its apparent Rare Pink
  "wins" are all against cigarsdirect, the Fuente outlier; read against Tampa it
  loses on four of six vitolas. Atabey is dearer than sunofagun on every size with
  no pack discount at all. No Black Pink, 2 OpusX products. Being WooCommerce it
  would need a bespoke scraper plus a variation call per product — not worth it.
  **Worth a MANUAL check for two things only:** Rare Pink Happy Ending 5-pack
  ($119.75, $23.95/stick, cheapest anywhere) and Sophisticated Hooker box of 20
  ($691.50, $34.58/stick, best per-stick anywhere). Ali passed on both on
  2026-11-24, preferring Tampa's Sampler IV.
- **User agent and pacing — do not revert.** Every script sends `monitor.UA`
  (`cigar-price-monitor/1.0`). They used to send `Mozilla/5.0`, and on 2026-11-25
  both promo scripts failed twice against an iheart bot interstitial ("Verifying
  your connection..."). Claiming to be a browser while firing rapid identical
  requests is exactly what a bot filter targets, and it was dishonest besides.
  `promos.collection()` also paged a collection five times back-to-back with no
  delay while `monitor.py` has always slept 1.5s between pages with the comment
  "iheart 429s without this"; it now paces the same way, and `lux_products()`
  sleeps 1s. **Never put anything identifying Ali in the user agent.**
  `monitor.CHALLENGE` detects a challenge page so it is reported as a block
  rather than an opaque parse error. **If it fires, the shop is refusing
  automated access: stop and report it. Do not try to answer or defeat it.**
- **tinderbox.com (Tinder Box, Haverford PA) — evaluated 2026-11-25, NOT added.**
  Shopify, open products.json, no challenge, ships to NY (only Washington
  excluded), free shipping over $150. Rejected on mechanics: 1,024 products but
  only **573 are cigars** — 321 are pipes and pipe tobacco whose product_type
  ("Pipes", "Pipe Tobacco", "Tin Pipe Tobacco") matches nothing in
  NONCIGAR_TYPE, so it would need the parkplaza-style CIGAR_ONLY whitelist.
  **Only 47% in stock**, the worst measured. 13% of the catalogue is in Ali's
  lines. `qty()` resolves just **5%** of variants — labels are "Individual",
  "Individual / Toro", "Box (20 Count)" — so it would need bespoke qty logic too.
  No Davidoff, Atabey, Byron, God of Fire, Destino or Meerapfel. Rare Pink: four
  products, all out of stock. OpusX: eight products, one in stock.
  **Worth a MANUAL check for its Haverford-exclusive four-cigar Packs**, which
  are genuine unique inventory in Ali's preferred format and do sell out: the
  Black Pink Work of Art Pack ($64.00, in stock 2026-11-25) puts a Black Pink VS
  Work of Art alongside a Foundation Highclere Castle Toro, an AF Double Chateau
  Sungrown and an El Titan de Bronze Redemption Robusto — the three companions
  price at $42.59 in stock elsewhere, making the Black Pink effectively $21.41,
  the cheapest obtainable anywhere that ships to NY. A Rare Pink Short Story
  Pack ($55.00, four cigars) exists but is out of stock. If these packs start
  mattering repeatedly, revisit the integration decision.
- **Bot-protected, do not retry and never work around a challenge:** CigarPage and
  Regency Cigar (Cloudflare managed challenge, covering even /robots.txt), JR
  Cigars (Imperva).
- **Not in the set:** Famous, Cigars International, Atlantic, JR, Neptune, Nice Ash,
  Holts. Ali buys from Neptune himself. **Never claim a cigar is scarce or
  unavailable on the strength of this set alone** — say "cheapest among the
  retailers we track" and check the open web before calling anything hard to find.

## Non-cigar filtering

Two layers. `NONCIGAR_TYPE` matches Shopify `product_type` only — never the title,
because cigar lines are routinely named after spirits (Diesel Whiskey Row, Perdomo
Bourbon Barrel-Aged, M Bourbon by Macanudo, Tatiana Rum, Punch Bottle Rocket,
Kentucky Cheroots Bourbon RamRod). `NONCIGAR` matches titles for accessories, and
includes "watch winder", "box only" and `\bno cigars\b` to catch the Prometheus and
OpusX display pieces that carry a cigar brand. **The word boundary on
`\bno cigars\b` must not be removed** — without it the pattern matches inside
"25 Premium Habano Cigars (Naked Bundle)" and drops five real cigars.

tccigar tags almost nothing, so its accessories rely entirely on the name regex.
If a whisky, an ashtray or an empty humidor reaches a report, say so — a filter has
a gap — and do not present it as a cigar deal.

## Sale prices that are NOT in the feed (checkout-applied)

Learned 2026-11-26, after it produced a wrong answer.

**cigarsdirect's Black Friday 25% is applied at checkout, not on the product
feed.** `/products/<handle>.js` returns `price == compare_at_price` all through
the sale: Don Carlos No.4 single reads $11.55, and $8.66 is only what you pay.
So every per-stick figure the matcher produces for cigarsdirect during a
site-wide sale is 33% too high, and a comparison run straight off the snapshot
will wrongly hand the win to another shop. Apply the multiplier yourself before
ranking, and say which prices are shelf and which are after-code.

**tccigar's 15% customer discount excludes Padrón.** Confirmed by Ali at checkout
2026-12-24. Quote Padrón there at full price, and do not assume the discount covers
OpusX or Destino al Siglo until a cart shows it. Free shipping starts at $76,
otherwise $7.76.

**tobaccoreserve stacks nothing.** `BLACKFRIDAY26` is 20% but excludes Opus;
Opus takes `OPUS10` at 10%. Apply the better single code per line, never both.
Whether `BLACKFRIDAY26` covers God of Fire KKP is unconfirmed - do not quote a
KKP price as final.

**sunofagun's `compare_at_price` is mostly permanent MSRP anchoring, not a
sale.** Its real Black Friday set is `/collections/black-friday` (499 products;
20 in Ali's lines, all Arturo Fuente boxes of 24-30). The Davidoff tins and
4-packs showing -15/-20% site-wide are not part of it and sit there year-round.
Read the collection, not the whole catalogue, when asked "what's on sale".

**foxcigar moves fast.** The God of Fire Macassar Sampler was in stock at
$134.50 at midday and `is_in_stock=false` by evening the same day. Re-check
stock immediately before recommending anything there. Its shipping policy to NY
is still unverified - no policy page found.

### cigarsdirect Black Friday 2026: God of Fire is excluded

Confirmed by Ali at checkout 2026-11-26. The banner said only "Exclusions
apply", and the feed carries no sale price at all, so there was nothing to read
the exclusion off of. **God of Fire / Prometheus takes no discount at
cigarsdirect**, so its God of Fire shelf prices are final and the shop loses the
line to sunofagun's 30%.

General rule this establishes: when a shop's sale is checkout-applied AND its
banner says "exclusions apply" without listing them, an allocated or
distributor-controlled brand (God of Fire/Prometheus, Opus X Lost City, Heaven
& Earth) is the likeliest exclusion. Quote those at shelf price and name the
risk, rather than assuming the site-wide percentage.

## cigargod.com — added 2026-12-09

Shopify, 1,738 products / 3,470 variants, 17% in stock. **Ships to NY** (confirmed
by Ali; their published policy says nothing about destinations, so this rests on
his word, not a page).

**Added for concentration, not price.** 645 of its 1,738 products match the
INTEREST regex - **37%**, the best of any candidate since tobaccoreserve and far
above pyramidcigars (6.5%) or oxfordcigarcompany (12%). OpusX 341 products / 56
in-stock variants, Padrón 58/73, God of Fire 44/21, Hemingway 24/37, Rare &
Black Pink 21/7. On price it is **median 1.068x the field, cheaper on 26%** - it
will rarely win a recommendation outright, same bargain as tobaccoreserve.

Three quirks, all found during the evaluation:

- **`product_type` is empty on every product**, so `NONCIGAR_TYPE` filters nothing
  here. The `NONCIGAR` title regex handles it: of 167 accessory-looking products
  it catches 150, and the rest are cigars (Punch, Viaje PHAT, Lost and Found)
  that only a sloppier test regex flags. No `CIGAR_ONLY` whitelist needed.
- **It writes "Casa Cub." where everyone else writes "Casa Cuba."** `cub` and
  `cuba` are different tokens, so its Casa Cuba stock never matched the 80 Casa
  Cuba listings already in the set, and the line read as sole-source when it is
  not. `SYN` now folds `cub -> cuba`.
- **Combo trap.** "Rare Pink & Legendary Sampler Combos" is a Rare Pink 5-count
  box paired with a *separate* 5-cigar sampler - **10 cigars, not 5** - and the
  variant title names only the Rare Pink size, never the sampler. Read naively it
  prices Rare Pink at $48/stick when the combo is $24/stick across ten. Its
  "OpusX 25th Green Tin & Short Story Maduro Combo" at $12/stick is the same
  trap. `BUNDLE` catches `combo` and `sampler`, so these are excluded from
  matching - never quote a per-stick figure off one. Same shape as sunofagun's
  Black Pink pack.

## Removed from the set

**gtcigars - dropped 2026-12-09.** Not for lack of inventory: it listed 153
products in Ali's brands, 104 of them in stock. It was dropped because **almost
none of them could be priced per stick.** Its variant label is the vitola with
no count - `Plasencia Alma Del Campo` / `Tribu (5" X 50)` at $166.99, plainly a
box but of unknown size - and `product_type` is empty, so neither filter nor
count has anything to read. Only 27% of its variants carry a count anywhere, and
effectively none in Ali's brands.

Measured on the 2026-12-09 snapshot: of **2,627 rows scraped, 18 survived** the
count filter (0.7%), 13 in stock, and it was cheapest on **2** comparable lines
in the whole set. Every other shop contributed hundreds to thousands. It also
matched **zero** standing-watch patterns - no Rare Pink, OpusX, Heaven & Earth,
Padrón or God of Fire - so dropping it cannot cost a restock alert.

This is the same structural fault that disqualified oxfordcigarcompany, and
worse: keeping one while rejecting the other would have been inconsistent.
Re-adding is one line in `sites.json` if gtcigars ever publishes stick counts.
The dormant `CIGAR_ONLY` / `variant_qty` machinery in `monitor.py` stays put for
that case and for parkplaza.

## Evaluated and rejected, 2026-12

| shop | why not |
|---|---|
| **coronacigar.com** | Cloudflare managed challenge - `monitor.CHALLENGE` fires on `challenge-platform` + `cType`. Blocked like CigarPage, JR and Regency. Do not retry. |
| **2guyscigars.com** | Custom platform on nginx; no Shopify `products.json`, no Woo Store API. Needs a bespoke HTML crawler. robots.txt allows general crawling (its `Disallow: /` lines target named SEO bots); only `/store/filtered/` is off limits. |
| **pleasantsmoke.com** | Magento, 2,673 products, flat product URLs, no JSON endpoint - bespoke crawler again. Shipping is the best of the rejects: excludes only military addresses, no states. The one to revisit if a crawler is ever worth building. |
| **pyramidcigars.com** | Shopify and easy to add, but only 6.5% of 4,961 products are Ali's brands, median **1.000x** the field, allocated lines out (OpusX 1 in-stock variant, Pink and Heaven & Earth zero), God of Fire well above market (KKP $53.95 vs the $39.89 he paid). Its sole-source depth is budget Fuente in boxes of 25-50. Plasencia is its one real edge (~0.81x) - worth a manual look, not a slot. |
| **oxfordcigarcompany.com** | WooCommerce, 2,386 products but **17% in stock** (verified honest at variation level), median **1.150x**, zero God of Fire carried, zero in-stock OpusX or Ashton, 1 of 87 Padróns. Structural blocker: boxes are labelled `Box – <vitola>` with **no stick count anywhere** - 75 of 77 unparseable labels - so ~63% of its relevant inventory cannot be normalised per-stick without a hand-maintained box-count table. Shipping is explicit and fine (excludes only UT, SD, MA). |
| **puffedcigars.com** | Evaluated 2026-12-18, declined. Magento out of Charlotte NC, and the **best-structured catalogue of any shop screened**: `/preview/shop.json` is a live 1.17 MB feed with `observedAt`, and **1,686 of 1,686 variants carry an explicit stick `count`** plus separate `vitola`/`line`/`brand`/`flavored` fields - no tokenisation guesswork, the box-count gate passed cleanly. Ships to NY (stated outright; its own `blockedStates` lists 16 and NY is not one). 875 products, 40% in stock - a better rate than cigargod or oxford. Declined on price: **median 1.194x the field, cheapest on 13 of 76 (17%)**, the worst median of any candidate considered. Its one real edge was Rare Pink singles (Short Story $16.50, Work of Art $22.00, under tccigar's $18.25/$25.10) - but **Tampa's 5-count mini boxes beat it by 13-21%** at $12.99 and $17.19, so the edge only applies to buying exactly one. Also no God of Fire, and no Padrón or Don Carlos in stock. Unlike the other rejects it would need a small reader folded in (~30 lines, like greenwich.py) rather than a `sites.json` line, and `/preview/shop.json` is a non-standard path that could vanish. Revisit only if its prices move or Tampa stops carrying Rare Pink. |
