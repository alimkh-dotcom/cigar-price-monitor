# Cigar price monitor

Thrice-daily diff of eight Shopify cigar catalogs (~31,300 variants). Reports only what
changed and is worth acting on — deliberately not a full anomaly scan.

## Why a diff and not a scan

Snapshot anomaly scans reliably surface *expensive* errors (a box priced above its own
single) and reliably miss *cheap* ones. Underpriced listings get bought out or corrected
within days, so a weekly scan arrives after they are gone.

Measured over 12 days of snapshots from one retailer: a mispriced 5-pack (Liga Privada
H99 Super Ancho — $69 for a cigar selling at $22.85/stick) was **corrected in 4 days**,
while three overpriced box listings sat untouched for **12+ days**, and a new one appeared
mid-window.

Every genuinely cheap find came from a *change* between two pulls, never from a single
snapshot. Hence: diff, twice a day.

## Usage

    ./monitor.py     # scrape, diff against last run, print report, append findings.md

~3 minutes. Exit 0 normally, 2 if a catalog could not be fetched.

## Signals

| signal | trigger |
|---|---|
| **DROP** | price fell ≥20% (≥35% flagged **BIG**) |
| **NEW PRODUCT** | a product that was not in the last pull — reported unconditionally |
| **NEW VARIANT** | a new variant on a product already tracked — reported unconditionally |
| **RESTOCK** | an out-of-stock variant returned at ≤70% of its product's next tier |
| **CROSS** | a new or just-dropped listing ≥25% per stick under the same cigar elsewhere |
| **BREAK** | a variant jumped ≥20% and is now ≥15% above its own cheapest sibling |

Thresholds are constants at the top of `monitor.py`.

New listings are reported whatever they cost. The earlier version only surfaced one that
undercut its own product's next tier, which silently dropped every single-variant product
and every new line priced normally — that is, most genuinely new arrivals. Items that *do*
undercut their own line still carry the `% of its next tier` note, and accessories are
filtered out.

### Cross-retailer matching

Only runs on listings that just changed, and refuses to guess:

- both sides in stock, both with a stated cigar count, compared per stick
- **singles match only singles, multipacks only multipacks.** A box is supposed to cost
  less per stick than a single; that gap is the shape of the market, not a mispricing
- titles must share ≥90% of their distinctive words (Jaccard), with ≥3 such words. The
  variant label is tokenised too — GT and tccigar put the vitola there, and matching on
  the product title alone read *Winston Churchill Petit Panetela* as plain *Churchill*
- numbers are kept in product titles: `858`, `No.5` and `Fifty Five` are what separate
  one cigar from another. Stripping them matched *Perfecxion No.5* to *No.4*
- samplers, collections, gift packs, accessories and small formats (Papas Fritas,
  Coronets, Petit/Petite, cigarillos, Cubanitos, Juniors) are excluded from matching
  entirely; a Coronet tin read against a Belicoso box produced a run of bogus 60%
  "discounts" in manual analysis

Tuning was empirical: a full-catalogue sweep at the first thresholds returned 49 gaps of
which roughly four were real — the rest were vitola confusions and box-vs-single pairs.
The rules above bring the same sweep to 14, with no false positive identifiable by hand.

Findings are still labelled **unverified** — the matcher cannot see vitola differences the
titles don't state, so check the actual cigar before buying. Note also that most gaps mean
the *other* retailer is expensive, not that this one is a steal.

## Files

| file | purpose |
|---|---|
| `sites.json` | domain per site — add a Shopify store here to track it |
| `monitor.py` | the whole pipeline |
| `snapshots/state.json.gz` | last run's prices, names stripped (~212 KB) |
| `findings.md` | append-only log of every report |
| `run_addresses.log` | one line per monitor run: ok or refused, the cloud addresses it went out from, and the TLS library curl used |
| `run_failures.md` | one line per aborted monitor run (which shops failed and why) and per `--wait` run (how long it waited) |

Only `state.json.gz` persists between runs; product names come from the live pull.

## Notes

- Per-stick figures appear only where the variant label states a count. `Default Title`
  and similar are tracked but never assigned a quantity — guessing there produced false
  60%+ "discounts" in earlier manual passes.
- `monitor.py` retries a failed page up to 6×, but treats a 429 as Shopify-wide: it waits as
  long as `Retry-After` asks (once if nothing has loaded yet, at most 4 times a run) and then
  stops. `python3 monitor.py --wait` is the patient second try: one request every 10 minutes for
  about 90 minutes. See "Shopify rate limiting" in `RETAILERS.md`. It **aborts without touching state** if
  any catalog comes back incomplete; a truncated pull would otherwise read as thousands of
  delistings.
- A 1.5 s pause between pages is required — at least one retailer rate-limits without it.

## Data

Everything here is derived from public `/products.json` endpoints. No credentials, no
account data.

## Promo analysis — `promos.py`

    ./promos.py burn        # Weekly Burn, 10% at 5 sticks / 20% at 10 sticks
    ./promos.py madness     # Monday Madness, on-site markdowns that revert

Neither is scheduled against a guessed drop time — both detect their own promo.
`madness` finds an empty collection except during the sale. `burn` compares the
roster against the last archived one and stays quiet until it changes by more
than 20%. Run them as often as you like; they report once per new promo.

Both produce a **best 5** and a **best 10** with a stated reason per pick, drawn from
three comparisons: the other eight retailers (per stick, in stock), iheart's own other
formats for the same cigar, and every previous run of that promo in `archive/`.

### What the two promos actually are

Measured over 20 twice-daily snapshots, they behave completely differently:

| | Weekly Burn | Monday Madness |
|---|---|---|
| mechanism | checkout tier, list price unchanged | real on-site markdown |
| duration | the week's collection | **~24h, then reverts** |
| price stability | 0 of 99 singles moved in 9 days | 76 of 172 variants moved |
| when it is live | roster changes weekly, no price signal | one observed window, below |

Across 19 consecutive twice-daily snapshots (2026-09-17 to 09-25) exactly one
carried a markdown: **2026-09-22T00:01 UTC, 62 price cuts**, still in place at
12:22 UTC the same day, all 67 restored by 09-23T00:14 UTC. In US Eastern that
is live Monday evening through Tuesday, gone by Tuesday evening — so two
consecutive runs see it. No Friday snapshot showed any price change at all,
which is exactly what a checkout-tier promo looks like from the outside.

That is a single observed Monday. The window above is measured, not assumed,
but one week is one week.

Across three burns, 21 of 22 repeat cigars carried an identical list price. iheart does
not mark up before a burn — the discount is the entire edge. Monday Madness is the
opposite: the price genuinely drops and genuinely goes back up the next day.

### Matching rule

A rival only counts when one title's distinctive words are a **superset** of the other's,
with at least 3 shared. An overlap score, however tuned, kept pairing Rojo with Morado,
Corona Edwardian with Edwardian Robusto and Skinny Monsters Frank with Drac. Requiring a
superset means neither side may contradict the other.

Singles only match singles and multipacks only multipacks; samplers, accessories and small
formats are excluded. Out-of-stock listings never drive a pick — they appear only as
context ("sole in-stock source; nearest listing $50.40 at tccigar, out of stock"), because
a price you cannot act on is not a price.

`archive/<promo>/<date>.json` accumulates every run, which is what powers the
"same list price in N previous runs" and "list was $X on <date>" reasoning. The
2026-09-11 burn was reconstructed from truncated names, so a few of its entries will not
match later runs exactly.

## Tampa Sweethearts — `tampa.py`

    ./tampa.py              # crawl now
    ./tampa.py --if-stale   # crawl only if snapshots/tampa.json.gz is over 6 days old
    ./tampa.py --samplers   # daily check of the two sampler sections only
    ./tampa.py --samplers --force   # ignore the 20-hour throttle

The Fuente family's own shop, and the only tracked retailer that is not Shopify or
WooCommerce — no JSON API, no XML sitemap. It matters because it is frequently the
cheapest source for exactly the lines worth watching: on the first crawl it held the
cheapest in-stock price in **214 of 7,058** product/format slots, 47 of them Fuente,
Ashton VSG or Hemingway.

Weekly is deliberate. The Shopify sites moved 2% of variants in nine days and this
shop is slower still, so a twice-daily crawl would spend hundreds of requests to
learn nothing. `--if-stale` lets the scheduled run call it every time while only
crawling about once a week, which avoids needing a second Routine.

### The daily sampler check — `--samplers`

Weekly is right for prices and wrong for releases. Arturo Fuente Jr. wrote to Ali
on 2026-12-19 that Tampa has assembled the Rare Black samplers for release early
in the new year; the previous Black Pink run sold out before he could buy, and a
weekly crawl can miss a drop by six days.

`--samplers` walks only `/samplers.aspx` and `/newarrivalssamplers.aspx`, which is
**7 requests** against ~600 for the full crawl, so it is cheap enough to run every
day. The Routine fires three times a day, so it throttles itself to one real scan
per 20 hours rather than needing a second scheduled task — 20 and not 24 so a
fixed-time daily run never skips itself by drifting a few minutes later. It keeps its own cache at `snapshots/tampa_samplers.json.gz` and never writes
the main one, so it cannot disturb the weekly price snapshot.

It prints new listings, delistings and price moves, and anything new that matches
a `WATCH` pattern in `monitor.py` is flagged `*** WATCH HIT ***`. The first run on
a fresh cache seeds silently rather than reporting all 86 listings as new, and a
scan returning under 20 listings aborts without writing, so a parse break or a bad
fetch cannot read as "everything was delisted".

Paging past the last real page re-serves the last page's content rather than an
empty one, so it stops when a page adds no name that section has not shown yet —
not on an empty page, which never arrives.

### How it crawls

Walks the category tree from `/cigars.aspx` and `/newarrivals.aspx`, honouring the
robots.txt disallow list and skipping accessories and humidors. Two shortcuts keep it
cheap:

- listing pages already carry name and price in `product-list-cost-value`, so
  single-format products need no detail fetch
- only multi-format products show `From $79.95 to $342.50`, and only those are
  fetched, where `<option> Box of 25 / $342.50 </option>` gives format and price
  together

Product URLs are never queued as listing pages. Expanding every link swept product
pages into the frontier, pushing the queue past 1,300 and tripping the page cap with
most of the catalogue unseen; excluding them, the crawl converges in 190 pages.

It refuses to overwrite the cache with fewer than 50 products, so a partial crawl
cannot quietly poison the comparison pool.

### The one thing to be careful about

**The site publishes no stock status.** No "out of stock", "sold out" or "notify me"
marker appears anywhere in the markup — sold-out items appear to be delisted instead.
So a listing is treated as available. That is an assumption, not an observation.
Everywhere else out-of-stock prices are excluded from driving a pick; here the data
simply does not say, so anything Tampa wins on is worth confirming before buying.

## Tobacconist of Greenwich — `greenwich.py`

    ./greenwich.py              # pull now
    ./greenwich.py --if-stale   # pull only if snapshots/greenwich.json.gz is over 10 hours old

A BigCommerce shop with a deep rare-Fuente and Davidoff list - where the eight Shopify
sites are thinnest. No products.json, but every page carries the public storefront
token for its own GraphQL endpoint, which returns each product's variants
(Single / Box of N) with price and **real per-variant stock**, 50 products a request.

robots.txt asks AI agents for a 10-second crawl delay, which is honoured: ~55 requests,
about ten minutes, so `--if-stale` keeps it to roughly twice a day.

It feeds the rival pool for the promos, and `errors` checks Greenwich's own in-stock
prices too (against the other shops plus iheart). A variant **in stock at $0.00** is
reported as a broken listing and never used as a price - on 2026-10-23 the Destino al
Siglo de Familias box of 13 (normally $535) listed at $0 and accepted an order.

## Herf deals — `promos.py herf`

iheart's group-price deals, which go ahead only if enough people join by a deadline. One
request to a page that `products.json` does not cover. Live deals print every run with
their join count; a deal that fills or disappears is reported once. Memory is in
`archive/herf.json`. See "Herf deals" in `RETAILERS.md`.

## Pricing errors — `promos.py errors`

The detector that was missing. Every other part of this repo reports **change**, so an
error that already existed when tracking began stays invisible forever. The AJ Fernandez
Dorado Figurado sat at half its own box price, and half the market, from the first
snapshot on 2026-09-17 to at least 2026-10-22 without a single mention in 79 reports.

It slipped through three separate gaps: the monitor only diffs; its cross-retailer check
only runs on items that just changed; and the tier check compared each format to its
*cheapest* sibling, so when the single and 5-pack were both underpriced, each looked
normal beside the other.

`errors` compares every in-stock iheart price (and, since 2026-10-23, every in-stock Greenwich price) to the market directly, whatever its
history. Two refinements make the result trustworthy:

- **Retailer markups are removed first.** Measured on the 2026-10-21 scrape, cigarsdirect
  runs **1.41x** iheart on Fuente/OpusX but **0.98x** on everything else; tccigar and
  tampasweet sit ~10% *under* iheart across the board. Each rival price is divided by that
  site's measured premium for the brand group, recomputed every run. Without this, every
  OpusX looked like a 30% bargain against cigarsdirect.
- **It must also be a real saving** of at least 20% against the cheapest place to buy.

Matching for this, and for the promos, also now treats wrapper words as identity:
"maduro" was a stop-word, so a Connecticut Robusto matched a Maduro Robusto.

Output: new hits, still-live hits with the date they first appeared, and fixed ones.
It writes to `errors_findings.md` only when something changes, so it can run every pass.
Across 2,622 in-stock iheart prices the first run found **two** likely errors — the
population is genuinely small; the problem was that the system could not see it.
