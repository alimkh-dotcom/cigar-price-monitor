#!/usr/bin/env python3
"""Scrape eight Shopify cigar catalogs, diff against the last run, report what changed.

Only one file persists between runs: snapshots/state.json.gz — prices/availability/
counts keyed by variant id, names stripped (~210 KB), plus the names of watched
listings only, so a watched item that VANISHES can still be named next run.
Tampa and Tobacconist of Greenwich are folded in from their own snapshots.
"""
import json, re, gzip, subprocess, sys, os, datetime, time, hashlib, unicodedata
from collections import defaultdict

HERE  = os.path.dirname(os.path.abspath(__file__))
SITES = json.load(open(os.path.join(HERE, "sites.json")))
STATE = os.path.join(HERE, "snapshots", "state.json.gz")
RIVALS = os.path.join(HERE, "snapshots", "rivals.json.gz")   # cache, gitignored
TAMPA  = os.path.join(HERE, "snapshots", "tampa.json.gz")
GREENWICH = os.path.join(HERE, "snapshots", "greenwich.json.gz")

# Identify honestly. Every script used to send "Mozilla/5.0", and on 2026-11-25
# iheart began answering that with a bot interstitial ("Verifying your
# connection...") while serving the same JSON to an honestly-named client. A
# spoofed browser UA making rapid identical requests is exactly what a bot filter
# looks for, so claiming to be Chrome was both dishonest and the thing tripping
# the check. Do NOT put anything identifying the user in here.
UA = "cigar-price-monitor/1.0"
# Use the machine's own curl, by full path. Since December 2026 Claude's cloud
# containers put a modified build first on PATH (/usr/local/bin/curl, same version
# but a different TLS library). Shopify answers that one "429 local_rate_limited"
# nearly every time and the stock one normally, from the same machine, address
# block and minute. See "Shopify rate limiting" in RETAILERS.md.
CURL = "/usr/bin/curl" if os.access("/usr/bin/curl", os.X_OK) else "curl"
# Text that means we were served a challenge page instead of data. Detected so it
# reports as a challenge rather than an opaque parse failure - and so nobody is
# tempted to answer it. If this fires, the shop is refusing automated access and
# the answer is to stop, not to work around it.
CHALLENGE = re.compile(r'verifying your connection|just a moment|cf-mitigated|'
                       r'enable javascript and cookies|challenge-platform|'
                       r'attention required', re.I)

DROP_PCT, BIG_DROP, CHEAP_RATIO, TRAP_RATIO = 0.20, 0.35, 0.70, 1.15
MAXQTY    = 200     # larger than any real box; beyond this the label is not a count
XR_GAP    = 0.25    # cross-retailer per-stick gap worth reporting
XR_MATCH  = 0.90    # Jaccard on distinctive tokens; below this we do not claim a match
XR_MINTOK = 3       # fewer distinctive words than this and the match means nothing
NEW_CAP   = 30      # new arrivals listed per section
SEP = "␟"

# Small formats sold inside a premium line are NOT the parent cigar. Matching a
# Coronet tin against a Belicoso box produced a string of bogus 60%+ "discounts"
# during manual analysis; never cross-match anything here.
# NOTE: 'short story' is deliberately NOT here. The Hemingway Short Story is
# 4 x 49 - a short figurado, a full cigar - and Rare Pink Short Story is one of
# the Rare Pink vitolas. Listing it as SMALL hid 38 listings from the rival set.
SMALL = re.compile(r'papas fritas|coronet|ponies|cigarrito|cigarillo|petit |petite|'
                   r'puritos|senoritas|half corona|\bminis?\b|breve|'
                   r'aperitif|prelude|prontos|amores|romeos|miniature|purito|chico|shorty|'
                   r'cubanito|junior|demi|\btins? of\b|x.press', re.I)
NONCIGAR = re.compile(r'ashtray|lighter|cutter|humidor|boveda|hygrometer|magazine|'
                      r'\bcase\b|wallet|keychain|mug|glass|solution|torch|\bpen\b|scissors?|'
                      r'\bhat\b|shirt|book|\bbag\b|match|gift card|watch winder|'
                      # Prometheus/God of Fire sell display pieces whose variant label
                      # says so outright; the brand name alone reads as a cigar hit.
                      r'box only|\bno cigars?\b', re.I)
# Shopify's own product_type, where the shop sets one. Matched ONLY against that
# field, never the title: cigar lines are routinely named after spirits (Diesel
# Whiskey Row, Perdomo Bourbon Barrel-Aged, Tatiana Rum, Punch Bottle Rocket), so
# a name-based spirits filter drops real cigars. An empty or unknown type is kept.
NONCIGAR_TYPE = re.compile(r'spirit|accessor|lighter|cutter|humidor|ashtray|apparel|'
                           r'\bswag\b|\bhats?\b|merch|gift ?(?:wrap|card)|barware|'
                           r'glassware', re.I)
# Standing watches. A listing matching one of these is reported the moment it is
# newly listed or comes back in stock, at ANY price, ahead of everything else.
# The ordinary restock path cannot do this: it is gated on cheapness(), which
# compares a variant only against other IN-STOCK variants of the same product at
# the same shop, so it returns None - and stays silent - exactly when a line is
# scarce enough that nothing else of it is in stock. That is the case these exist
# for. First pattern to match wins, so the more specific ones come first.
WATCH = [
    # Rare Pink FIRST. "Arturo Fuente Rare Black Pink Sampler" otherwise matches
    # the Heaven & Earth pattern's "rare black" (meant for Rare Black Diadema)
    # and gets filed under the wrong watch - which it did, on the one listing
    # Ali most wanted to see. No genuine Heaven & Earth item says "rare pink" or
    # "black pink", so taking this first is safe.
    # 'arturo fuente black' is the Tampa safety net. Arturo Fuente Jr. wrote on
    # 2026-12-19 that the Rare Black samplers are assembled and ship early in the
    # new year, and Tampa names its sets "Arturo Fuente Rare Pink <vitola>
    # <format>". Every likely name already fires, but a bare "Arturo Fuente Black
    # Sampler" matched nothing. Deliberately NOT 'rare black' here: that relabels
    # 36 genuine Heaven & Earth items (Opus X Rare Black Diadema and friends) as
    # Rare Pink. They still fire under the Heaven & Earth watch, just as before.
    ("Rare Pink",
     re.compile(r'rare pink|black pink|arturo fuente black|\baf black\b', re.I)),
    ("OpusX Heaven & Earth",
     re.compile(r'heaven\s*(?:&|and)\s*earth|\bbbmf\b|tauros|el escorpion|'
                r'rare black|rare purple|purple rain|\bscorpio\b|'
                r'angel.?s share|stairway to heaven|opus ?(?:5|6|11) ', re.I)),
    ("OpusX",
     re.compile(r'opus\s?x|\boxo\b|forbidden x', re.I)),
]

# Shops that sell far more than cigars tag their cigars explicitly, and for those a
# blacklist is the wrong shape: parkplaza carries ~2,774 wine, bourbon, beer and
# scotch listings whose product_type matches nothing in NONCIGAR_TYPE. Whitelist
# instead - keep only the "Cigar ..." types, minus the accessory ones sharing that
# prefix. Value is (keep, drop) matched against product_type.
# DORMANT 2026-11-24: parkplaza was removed from sites.json because it does not
# ship to New York. The entry is kept so re-adding it is a one-line change to
# sites.json, and the mechanism is generic - any future shop that sells more than
# cigars and tags them "Cigar ..." needs exactly this.
CIGAR_ONLY = {
    "parkplaza": (re.compile(r'^cigar', re.I),
                  re.compile(r'cutter|punch|\btools?\b', re.I)),
}
# Those shops also give every product one "Default Title" variant and carry the
# pack count in the PRODUCT title ("... 13ct Box"), so qty() on the variant label
# returns None for all 3,050 of them. Recovered here: 100% of singles, 99% of boxes.
PACK_CT = re.compile(r'(\d+)\s*(?:ct|count|pk|packs?|cigars?)\b', re.I)

def variant_qty(site, ptype, ptitle, vtitle):
    """Sticks in this variant, or None when nothing says."""
    if site not in CIGAR_ONLY:
        return qty(vtitle)
    if ptype.strip().lower().endswith("single"):
        return 1
    m = PACK_CT.search(ptitle)
    n = int(m.group(1)) if m else None
    return n if n and n <= MAXQTY else None

BUNDLE = re.compile(r'sampler|assort|collection|gift|taster|taste of| \+ |combo|variety', re.I)
STOP = {"the","of","by","cigar","cigars","and","le","natural","maduro","edicion",
        "serie","series","discontinued","original","release","box","pack","packs",
        "single","singles","tin","tins","boxes","bundle","count","each","boat",
        "cabinet","chest","case","sampler","pk"}
SYN = {"af":"arturo","opus":"opusx","ffox":"opusx","x":"","no":"","number":"",
       # cigargod writes "Casa Cub. Doble Cuatro"; everyone else "Casa Cuba".
       # Without this the 80 Casa Cuba listings in the set never match it.
       "cub":"cuba"}
# Words naming the HOUSE, not the cigar. Shops disagree about these on the same
# stick: iheart sells "Rare Pink Vintage 1960's Short Story" where everyone else
# sells "Arturo Fuente Rare Pink Short Story". Jaccard on the full titles is 0.50
# against a 0.90 threshold, so the match is missed and the item gets reported as
# the only source — which happened on 2026-11-20 while tccigar had it in stock
# $2.39 cheaper than the Burn tier. xr_check retries with these dropped, but only
# when XR_MINTOK distinctive words survive on BOTH sides, so "OpusX Robusto" can
# never match "Arturo Fuente Robusto" on the word Robusto.
HOUSE = frozenset({"arturo", "fuente", "opusx", "vintage", "1960"})

def keytokens(title, keep_nums=True):
    """Distinctive words only. Parenthesised sizes and ring gauges are dropped.

    Numbers are KEPT in product titles: 858, No.5 and Fifty Five are what separate
    one cigar from another, and stripping them matched Perfecxion No.5 to No.4.
    They are dropped from variant titles, where every number is a pack count.
    """
    t = unicodedata.normalize("NFKD", title.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))   # Selección -> Seleccion
    t = re.sub(r'\(.*?\)', ' ', t)
    t = re.sub(r'[^a-z0-9 ]', ' ', t)
    out = set()
    for w in t.split():
        if w[0].isdigit():
            if not keep_nums or len(w) > 4: continue   # 4-digit+ = a year or a size
            out.add(w); continue
        w = re.sub(r'(.)\1+', r'\1', w)      # Anniversario -> Aniversario
        w = SYN.get(w, w)
        if w and w not in STOP and len(w) > 1:
            out.add(w)
    return frozenset(out)

def matchtokens(full):
    """Tokens for cross-retailer matching: product title PLUS the variant label.

    GT and tccigar put the vitola in the variant, not the product title, so matching
    on the product alone read Winston Churchill Petit Panetela as plain Churchill.
    """
    p, _, v = full.partition(SEP)
    return keytokens(p) | keytokens(v, keep_nums=False)

# ---------------------------------------------------------------- scraping
# Committed, unlike the terminal output: a scheduled run's session cannot be read
# afterwards, so an abort that is only printed leaves nothing to diagnose from.
FAILLOG = os.path.join(HERE, "run_failures.md")
ADDRLOG = os.path.join(HERE, "run_addresses.log")
FETCH_ERR = {}      # domain -> why its last failed fetch failed, for the ABORT line

# Shopify limits automated clients per caller, ACROSS shops: on 2026-12-22 all
# eight answered "429 local_rate_limited" to the first request of the run. So a
# 429 from one shop is an answer for every shop. Wait, and if we are still refused
# stop the whole run - the old loop tried each remaining shop six times.
#
# The refusals of 2026-12-21 to 2027-01-01 came from the modified curl described at
# CURL above, not from the shared addresses first suspected. --wait stays for a real
# limit: one request every 10 minutes, about 90 minutes in all. See "Shopify rate
# limiting" in RETAILERS.md.
PATIENT = False                             # set by --wait
WAIT_PLAN = [60] + [600] * 9                 # seconds between tries under --wait
LIMIT = {"waits": 0, "waited": 0, "loaded": False, "stopped": ""}

def next_wait(asked):
    """Seconds to wait after a 429, or None to give up. Never less than asked."""
    n = LIMIT["waits"]
    if PATIENT:
        return max(asked, WAIT_PLAN[n]) if n < len(WAIT_PLAN) and asked <= 900 else None
    return asked if n < (4 if LIMIT["loaded"] else 1) and asked <= 90 else None

def addresses(n=6):
    """The outgoing addresses this machine is using, for the logs, e.g. "160.79.106.76,98".

    Each connection can leave from a different one, so ask a few times. These are
    Anthropic's shared addresses, not Ali's. They did not decide who was refused on
    2027-01-01 (curl_build() did) but stay in the log to compare runs by.
    Never let this stop a run: any trouble just reads "unknown"."""
    seen = set()
    for _ in range(n):
        r = subprocess.run([CURL, "-sS", "-m", "10", "-A", UA,
                            "https://www.cloudflare.com/cdn-cgi/trace"], capture_output=True)
        m = re.search(r"^ip=(\d+\.\d+\.\d+)\.(\d+)\s*$", r.stdout.decode("ascii", "replace"), re.M)
        if m:
            seen.add((m.group(1), int(m.group(2))))
    nets = defaultdict(list)
    for net, last in sorted(seen):
        nets[net].append(str(last))
    return " ".join(f"{net}.{','.join(v)}" for net, v in nets.items()) or "unknown"

def curl_build():
    """The TLS library behind CURL, for the logs, e.g. "OpenSSL/3.0.13". If refusals
    return, look here first: the machine's stock curl may have been replaced too."""
    out = subprocess.run([CURL, "--version"], capture_output=True).stdout
    m = re.search(r"\b\w*SSL/\S+|GnuTLS/\S+", out.decode("ascii", "replace"))
    return m.group(0) if m else "unknown TLS library"

def log_addresses(ts, result, where):
    """One line per run, good or refused, so the two can be compared."""
    try:
        with open(ADDRLOG, "a") as f:
            f.write(f"{ts} {'wait ' if PATIENT else 'plain'} {result:7} {where}\n")
    except OSError as e:
        print(f"  address log not written: {e}", file=sys.stderr)

def fail_reason(r, body, status):
    """One short line saying why a response was not a product page.

    Two runs aborted on 2026-12-21/22 and nobody could say why: a blocked network,
    a rate limit and a bot check all printed the same "incomplete catalogs"."""
    if r.returncode:
        return f"curl {r.returncode}: {r.stderr.decode('utf-8', 'replace').strip()[:160]}"
    text = body.decode("utf-8", "replace")
    if CHALLENGE.search(text):
        return f"HTTP {status}: bot challenge page"
    text = re.sub(r"\s+", " ", text).strip()[:120]
    return f"HTTP {status}: {text or 'empty body'}"

def get_products(url, who, what):
    """(products, ok) from any Shopify products.json URL. ok=False is a failed
    request, not an empty page; the reason is left in FETCH_ERR[who]."""
    if LIMIT["stopped"]:
        FETCH_ERR[who] = f"not tried: {LIMIT['stopped']}"
        return [], False
    failures, tries = 0, 6
    while True:
        r = subprocess.run([CURL, "-sS", "-m", "90", "-A", UA, "-w",
                            "\n%{http_code}|%header{retry-after}|%header{x-request-id}|%header{cf-ray}",
                            url], capture_output=True)
        body, _, meta = r.stdout.rpartition(b"\n")
        status, retry_after, req_id, ray = \
            (meta.decode("ascii", "replace").strip().split("|") + [""] * 4)[:4]
        status = status or "?"
        if r.returncode == 0:
            try:
                doc = json.loads(body)
            except Exception:
                doc = None
            # A dict WITHOUT "products" is an error body that happens to be valid
            # JSON - Shopify answers a throttle or a bad path with {"errors": ...}
            # and HTTP 200, and curl exits 0 for it. Returning ok=True there makes
            # scrape() read the empty list as the end of pagination and silently
            # truncate that shop's catalogue, which is worse than aborting: the
            # run commits a baseline missing a whole retailer and every later diff
            # is measured against it. Only an explicit "products" key is an answer.
            if isinstance(doc, dict) and "products" in doc:
                LIMIT["loaded"] = True
                return doc["products"], True
        why = fail_reason(r, body, status)
        FETCH_ERR[who] = f"{what}, {why}"
        print(f"  {who} {what}: {why}", file=sys.stderr)
        # A challenge page or a 430 ("Shopify Security Rejection") is a refusal,
        # not a queue. Do not hammer it.
        if "bot challenge" in why or status == "430":
            return [], False
        if status == "429":
            asked = int(retry_after) if retry_after.isdigit() else 60
            wait = next_wait(asked)
            if wait is None:
                LIMIT["stopped"] = "Shopify is rate-limiting this run"
                # Shopify staff ask for these ids when looking into a 429.
                FETCH_ERR[who] += (f" after {LIMIT['waits']} wait(s), retry-after {asked}s, "
                                   f"x-request-id {req_id or '?'}, cf-ray {ray or '?'}")
                return [], False
            LIMIT["waits"] += 1
            LIMIT["waited"] += wait
            print(f"  waiting {wait}s (Shopify asks {asked}s), wait {LIMIT['waits']}",
                  file=sys.stderr, flush=True)
            time.sleep(wait)
            continue
        failures += 1
        if failures >= tries:
            return [], False
        time.sleep(min(2 ** (failures - 1), 20))

def fetch(domain, page):
    return get_products(f"https://{domain}/products.json?limit=250&page={page}",
                        domain, f"page {page}")

def qty(title):
    """Cigars in this variant, or None when the label doesn't say.

    Some shops append a promo blurb to the variant label ("5-Pack - Save 5%",
    "Box of 12 - Limited-Time Price"). The percent sign used to trip the
    grams/percent guard below, which exists for Boveda packs, and the whole
    label returned None - 51% of tobaccoreserve's variants parsed as unknown.
    Strip the blurb before parsing.
    """
    title = re.sub(r'\s*[\u2014\u2013-]+\s*(?:save\s+\d+\s*%|limited[\s-]*time\s+price)\s*$',
                   '', title, flags=re.I)
    t = title.strip().lower().replace("-", " ")
    if t in ("single cigar", "single", "1 cigar", "single pack", "1 tubo", "1 pack"):
        return 1
    if t == "default title":
        return None                                  # unknown - never guess
    # "6 Pack of 320 Gram" is a Boveda humidity pack, not 1,920 cigars
    if re.search(r'\d+\s*(?:grams?|\bg\b|oz|ounces?|ml|percent|%)', t):
        return None
    m = re.search(r'(\d+)\s*(?:tins?|packs?)\s*of\s*(\d+)', t)
    if m:
        n = int(m.group(1)) * int(m.group(2))
        return n if n <= MAXQTY else None
    m = re.search(r'(?:box|bundle|tin|pack|boat|chest|cabinet|packs|case)\s*(?:of\s*)?(\d+)', t)
    if m: return int(m.group(1))
    m = re.search(r'^(\d+)\s*(?:cigars?|tubos?|pack)', t)
    if m: return int(m.group(1))
    if re.match(r'^five\s*pack', t): return 5
    return None

def load_offline():
    """Fold the Tampa and Greenwich snapshots in as pseudo-sites.

    Both are crawled by their own scripts into their own files and had never
    reached report(), so the standing watch was blind to them — the worst possible
    gap, since Tampa is the cheapest Rare Pink source in the set. It cost a real
    find: an Arturo Fuente Rare Black Pink Sampler (6 cigars, $135.00) appeared at
    Tampa in the 2026-11-16 crawl and was gone by 2026-11-22, and nothing fired.

    Tampa publishes no stock field, so catalogue presence IS the stock signal: a
    row that is here counts as available, and one that disappears is a sell-out.
    Keys are hashed from name+variant so they stay stable across crawls.
    """
    cur, names = {}, {}
    for site, path, has_avail in (("tampa", TAMPA, False), ("greenwich", GREENWICH, True)):
        if not os.path.exists(path): continue
        try:
            d = json.load(gzip.open(path, "rt"))
        except Exception as e:
            print(f"  {site:14} snapshot unreadable: {e}", file=sys.stderr); continue
        rows = d["rows"] if isinstance(d, dict) else d
        n = 0
        for row in rows:
            try:
                name, var, price, q = row[0], row[1], float(row[2]), row[3]
                avail = bool(row[4]) if has_avail else True
            except (IndexError, TypeError, ValueError):
                continue
            if price <= 0:
                continue
            h = hashlib.md5(f"{name}{SEP}{var}".encode()).hexdigest()[:12]
            key = f"{site}:{h}"
            cur[key]   = [price, 1 if avail else 0, q if isinstance(q, int) else None]
            names[key] = f"{name}{SEP}{var}"
            n += 1
        print(f"  {site:14} {n:6}  (snapshot)", file=sys.stderr)
    return cur, names

def scrape():
    cur, names, bad = {}, {}, []
    for site, domain in SITES.items():
        n, failed = 0, False
        for page in range(1, 41):
            prods, ok = fetch(domain, page)
            if not ok:
                failed = True
                break
            if not prods:
                break
            for p in prods:
                ptype = p.get("product_type") or ""
                wl = CIGAR_ONLY.get(site)
                if wl:
                    keep, drop = wl
                    if not keep.search(ptype) or drop.search(ptype):
                        continue                    # wine, bourbon, cutters
                elif NONCIGAR_TYPE.search(ptype):
                    continue                        # spirits, ashtrays, apparel
                for var in p["variants"]:
                    try: price = float(var["price"])
                    except (TypeError, ValueError): continue
                    key = f"{site}:{var['id']}"
                    # "Default Title" carries no information and its two tokens would
                    # pollute every cross-retailer match, so use the product_type -
                    # "Cigar Single"/"Cigar Box" tokenise away entirely via STOP.
                    # The pack count lives in the PRODUCT title here ("... 50ct
                    # Box"). Left there it becomes a product token and no box ever
                    # matches the same box elsewhere, so move it to the label, where
                    # keytokens(keep_nums=False) strips it like every other count.
                    vlabel, ptitle = var["title"], p["title"]
                    if wl:
                        vlabel = f"{ptype} {PACK_CT.search(ptitle).group(0)}" \
                                 if PACK_CT.search(ptitle) else ptype
                        ptitle = PACK_CT.sub(" ", ptitle)
                        ptitle = re.sub(r"\s+", " ", ptitle).strip()
                    cur[key]   = [price, 1 if var["available"] else 0,
                                  variant_qty(site, ptype, p["title"], var["title"])]
                    names[key] = f"{ptitle}{SEP}{vlabel}"
                    n += 1
            time.sleep(1.5)                          # iheart 429s without this
        print(f"  {site:14} {n:6}{'  INCOMPLETE' if failed else ''}", file=sys.stderr)
        if failed:
            bad.append(site)
            if PATIENT and not LIMIT["stopped"]:    # the run is lost: do not wait on
                LIMIT["stopped"] = f"{site} already failed"
    return cur, names, bad

# ---------------------------------------------------------------- cross-retailer
def unitclass(q):
    """Singles and multipacks are different markets; never compare across them.

    A box is meant to cost less per stick than a single, so a box-vs-single gap is
    the normal shape of the market, not a mispricing. 2-4 counts are too ambiguous
    to place, so they are left out of matching entirely.
    """
    if q == 1: return "1"
    if q >= 5: return "m"
    return None

def xr_eligible(k, cur, names):
    """(tokens, unitclass, per-stick) for a listing safe to cross-match, else None."""
    price, avail, q = cur[k]
    if not avail or not q: return None
    cls = unitclass(q)
    if cls is None: return None
    full = names[k]
    if NONCIGAR.search(full) or BUNDLE.search(full) or SMALL.search(full): return None
    toks = matchtokens(full)
    if len(toks) < XR_MINTOK: return None
    return toks, cls, price / q

def build_xindex(cur, names):
    """Cheapest in-stock per-stick price per (site, tokens, unit class).

    Deliberately narrow: known cigar counts only, no samplers, no accessories,
    no small formats. Everything it cannot be sure about is left out.
    """
    best, tok2rows = {}, defaultdict(set)
    for k in cur:
        e = xr_eligible(k, cur, names)
        if not e: continue
        toks, cls, ps = e
        ident = (k.split(":")[0], toks, cls)
        if ident not in best or ps < best[ident][0]:
            best[ident] = (ps, k)
    rows = [(site, toks, cls, ps, k) for (site, toks, cls), (ps, k) in best.items()]
    for i, (_, toks, _, _, _) in enumerate(rows):
        for t in toks:
            tok2rows[t].add(i)
    return rows, tok2rows

def xr_check(k, cur, names, rows, tok2rows):
    """Best same-cigar price at another retailer, or None. Conservative by design."""
    e = xr_eligible(k, cur, names)
    if not e: return None
    toks, cls, mine = e
    site = k.split(":")[0]
    cand = defaultdict(int)
    for t in toks:
        for i in tok2rows.get(t, ()): cand[i] += 1
    out = None
    for i, shared in cand.items():
        osite, otoks, ocls, ops, ok_ = rows[i]
        if osite == site or ocls != cls: continue
        ok = shared >= XR_MINTOK and shared / len(toks | otoks) >= XR_MATCH
        if not ok:
            a, b = toks - HOUSE, otoks - HOUSE
            if len(a) >= XR_MINTOK and len(b) >= XR_MINTOK:
                ok = len(a & b) / len(a | b) >= XR_MATCH
        if not ok: continue
        if out is None or ops < out[0]: out = (ops, osite, ok_)
    if out is None: return None
    return out if mine <= out[0] * (1 - XR_GAP) else None

# ---------------------------------------------------------------- diffing
def report(cur, names, prev, prev_ts, ts, prev_names=None):
    per  = lambda r: (r[0] / r[2]) if r[2] else None
    prod = lambda k: names[k].split(SEP)[0]

    peers = defaultdict(list)
    groups = defaultdict(list)
    for k, r in cur.items():
        site = k.split(":")[0]
        groups[(site, prod(k))].append(k)
        p = per(r)
        if p is not None and r[1]:
            peers[(site, prod(k))].append(p)

    def cheapness(k):
        p = per(cur[k])
        if p is None: return None
        o = [x for x in peers[(k.split(":")[0], prod(k))] if abs(x - p) > 1e-9]
        return (p / min(o)) if o else None

    # --- A: every new listing, split by whether the product itself is new
    new_prod, new_var = [], []
    for (site, title), keys in groups.items():
        fresh = [k for k in keys if k not in prev]
        if not fresh: continue
        if NONCIGAR.search(title): continue
        bucket = new_prod if all(k not in prev for k in keys) else new_var
        for k in fresh:
            price, avail, q = cur[k]
            bucket.append((price, k, q, avail, cheapness(k)))

    drops, restocks, breaks = [], [], []
    for k, r in cur.items():
        price, avail, q = r
        old = prev.get(k)
        if old is None: continue
        if NONCIGAR.search(names[k]): continue   # ashtrays, lighters, Boveda, gift cards
        op, oa, _ = old
        if op > 0 and price < op * (1 - DROP_PCT):
            drops.append((price / op - 1, k, op, price, q, avail))
        elif not oa and avail:
            c = cheapness(k)
            if c is not None and c <= CHEAP_RATIO:
                restocks.append((c, k, price, q))
        if op > 0 and price > op * 1.20 and q:
            o = [x for x in peers[(k.split(":")[0], prod(k))] if abs(x - price / q) > 1e-9]
            if o and price / q >= min(o) * TRAP_RATIO:
                breaks.append((price / op - 1, k, op, price, q, price / q, min(o)))

    # --- A2: standing watches - any new listing or restock, at any price
    watch = []
    for k, r in cur.items():
        nm = names[k]
        if NONCIGAR.search(nm): continue
        price, avail, q = r
        if not avail: continue
        label = next((lab for lab, rx in WATCH if rx.search(nm)), None)
        if label is None: continue
        old = prev.get(k)
        if old is None:          watch.append((label, "NEW listing", k, price, q))
        elif not old[1]:         watch.append((label, "back IN STOCK", k, price, q))
        elif old[0] > price:
            # Any cut at all, not just one over DROP_PCT. A watched line easing 8%
            # never reaches the drops section, and "report ANY movement" means any.
            watch.append((label, f"price cut {1 - price/old[0]:.0%} from ${old[0]:,.2f}",
                          k, price, q))
    # A watched listing that DISAPPEARED. For Tampa that is the only sell-out
    # signal there is; elsewhere it means delisted. Scoped to watched lines
    # because ordinary shops drop products constantly.
    for k, nm in (prev_names or {}).items():
        if k in cur or NONCIGAR.search(nm): continue
        label = next((lab for lab, rx in WATCH if rx.search(nm)), None)
        if label is None: continue
        was = prev.get(k, [None])[0]
        watch.append((label, f"GONE from the catalogue (was ${was:,.2f})" if was
                      else "GONE from the catalogue", k, was or 0, None))
    # A shop that re-keys its catalogue (renames products, merges them into variant
    # groups, fixes a spelling) gives every item a new id, so the same cigar reads
    # as GONE plus NEW listing. tobaccoreserve did exactly that on 2026-11-26 and
    # produced 72 watch lines with nothing actually gone, burying two real price
    # cuts. Pair them back on folded tokens + unit class and report the one thing
    # that changed. Pair against the whole catalogue, not just the available half:
    # a replacement that is merely out of stock still means the item is listed,
    # and calling that GONE is what made BBMF look delisted when it was not.
    def sig(k, nm, q):
        return (k.split(":")[0], frozenset(keytokens(nm.replace(SEP, " "))) - HOUSE,
                unitclass(q) if q else None)
    newsig = {}
    for k in cur:
        if k in prev: continue
        nm = names.get(k)
        if not nm or NONCIGAR.search(nm): continue
        newsig.setdefault(sig(k, nm, cur[k][2]), []).append(k)
    drop_i, drop_k, relisted = set(), set(), []
    for i, w in enumerate(watch):
        if not w[1].startswith("GONE"): continue
        label, _, k, was, _ = w
        nm = (prev_names or {}).get(k, "")
        s_ = sig(k, nm, prev.get(k, [None, None, None])[2])
        if not (s_[1] and len(s_[1]) >= XR_MINTOK and newsig.get(s_)): continue
        nk = newsig[s_].pop(0)
        if not newsig[s_]: newsig.pop(s_)
        now, av, _q = cur[nk]
        drop_i.add(i); drop_k.add(nk)
        if abs(now - was) < 0.005:
            why = "relisted under a new id, same price"
        else:
            why = (f"relisted, price {'cut' if now < was else 'up'} "
                   f"{abs(1 - now / was):.0%} from ${was:,.2f}")
        if not av: why += " (out of stock)"
        relisted.append((label, why, nk, now, _q))
    if drop_i or drop_k:
        watch = [w for i, w in enumerate(watch)
                 if i not in drop_i and not (w[1] == "NEW listing" and w[2] in drop_k)]
        watch += relisted
    watch.sort(key=lambda x: (x[0], names.get(x[2], "")))

    # --- B: cross-retailer, only for things that just changed
    rows, tok2rows = build_xindex(cur, names)
    seen, xr = set(), []
    for k in ([x[1] for x in new_prod] + [x[1] for x in new_var] +
              [x[1] for x in drops]    + [x[1] for x in restocks]):
        if k in seen: continue
        seen.add(k)
        hit = xr_check(k, cur, names, rows, tok2rows)
        if hit:
            ops, osite, ok_ = hit
            mine = cur[k][0] / cur[k][2]
            xr.append((mine / ops - 1, k, mine, osite, ops, ok_))

    drops.sort(key=lambda x: x[0]);     restocks.sort(key=lambda x: x[0])
    breaks.sort(key=lambda x: -x[0]);   xr.sort(key=lambda x: x[0])
    new_prod.sort(key=lambda x: -x[0]); new_var.sort(key=lambda x: -x[0])

    def fmt(k, q, price):
        p, v = (names[k].split(SEP) + [""])[:2]
        return f"{p} [{v}]" + (f" = ${price/q:,.2f}/stick" if q else "")

    def tail(c, avail):
        s = "" if avail else " _(out of stock)_"
        return s + (f" · **{c*100:.0f}% of its next tier**" if c is not None and c <= CHEAP_RATIO else "")

    L = [f"# Cigar price monitor — {ts}",
         f"previous run {prev_ts} · {len(cur):,} variants tracked"]
    total = len(drops) + len(restocks) + len(breaks) + len(new_prod) + len(new_var) + len(xr) + len(watch)
    if not total:
        L.append("\n**No actionable changes.**")
        return "\n".join(L), 0

    if watch:
        L.append(f"\n## \u2691 Standing watch  ({len(watch)})")
        for label, why, k, pr, q in watch:
            ps = f" = ${pr/q:,.2f}/stick" if q else ""
            nm = names.get(k) or (prev_names or {}).get(k, k)
            suffix = "" if why.startswith("GONE") else f"{ps} \u2014 ${pr:,.2f}"
            L.append(f"- **{label}** \u2014 {why}: `{k.split(':')[0]}` "
                     f"{nm.replace(SEP, ' ')}{suffix}")

    if drops:
        L.append(f"\n## Price drops ≥{int(DROP_PCT*100)}%  ({len(drops)})")
        for d, k, o, p, q, av in drops[:40]:
            L.append(f"- **{-d*100:.0f}%**{' **BIG**' if -d >= BIG_DROP else ''} "
                     f"`{k.split(':')[0]}` {fmt(k,q,p)} — ${o:,.2f} → **${p:,.2f}**"
                     f"{'' if av else ' _(out of stock)_'}")
    if new_prod:
        L.append(f"\n## New products  ({len(new_prod)})")
        for p, k, q, av, c in new_prod[:NEW_CAP]:
            L.append(f"- `{k.split(':')[0]}` {fmt(k,q,p)} — ${p:,.2f}{tail(c, av)}")
        if len(new_prod) > NEW_CAP: L.append(f"- _…{len(new_prod)-NEW_CAP} more_")
    if new_var:
        L.append(f"\n## New variants on existing products  ({len(new_var)})")
        for p, k, q, av, c in new_var[:NEW_CAP]:
            L.append(f"- `{k.split(':')[0]}` {fmt(k,q,p)} — ${p:,.2f}{tail(c, av)}")
        if len(new_var) > NEW_CAP: L.append(f"- _…{len(new_var)-NEW_CAP} more_")
    if restocks:
        L.append(f"\n## Cheap restocks  ({len(restocks)})")
        for c, k, p, q in restocks[:20]:
            L.append(f"- `{k.split(':')[0]}` {fmt(k,q,p)} — back at ${p:,.2f} ({c*100:.0f}% of its next tier)")
    if xr:
        L.append(f"\n## Cheaper than the same cigar elsewhere  ({len(xr)}) — _unverified, check the vitola_")
        for d, k, mine, osite, ops, ok_ in xr[:20]:
            oname = names[ok_].split(SEP)[0]
            L.append(f"- **{-d*100:.0f}% under** `{k.split(':')[0]}` {fmt(k, cur[k][2], cur[k][0])} "
                     f"vs ${ops:,.2f}/stick at `{osite}` ({oname})")
    if breaks:
        L.append(f"\n## Newly inflated variants  ({len(breaks)})")
        for d, k, o, p, q, ps, best in breaks[:20]:
            L.append(f"- `{k.split(':')[0]}` {fmt(k,q,p)} — ${o:,.2f} → ${p:,.2f}; "
                     f"now ${ps:,.2f}/stick vs ${best:,.2f} for its sibling")
    return "\n".join(L), total

# ---------------------------------------------------------------- main
def main():
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    cur, names, bad = scrape()
    where = f"{addresses()} using {curl_build()}"
    log_addresses(ts, "REFUSED" if LIMIT["stopped"] else "failed" if bad else "ok", where)
    if bad:
        why = "; ".join(f"{s} ({FETCH_ERR.get(SITES[s], 'no reason recorded')})" for s in bad)
        print(f"ABORT: {len(bad)} of {len(SITES)} catalogs incomplete: {why}; "
              f"state not updated", file=sys.stderr)
        with open(FAILLOG, "a") as f:
            f.write(f"- **{ts}**{' (--wait)' if PATIENT else ''} — {len(bad)} of {len(SITES)} "
                    f"catalogs incomplete: {why}; sent from {where}\n")
        print(f"# Cigar price monitor — {ts}\n\n**Run aborted** — could not fully "
              f"fetch {len(bad)} of {len(SITES)}: {why}. State left untouched; next run will diff normally.")
        return 2
    if PATIENT:
        # Say how long the refusal lasted, so WAIT_PLAN can be tuned from evidence.
        ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        with open(FAILLOG, "a") as f:
            f.write(f"- **{ts}** (--wait) — recovered: all {len(SITES)} catalogs loaded "
                    f"after waiting {LIMIT['waited'] // 60} min; sent from {where}\n")

    # RIVALS stays Shopify-only: promos.py loads Tampa and Greenwich itself and
    # would double-count them. Write it before folding the snapshots in.
    with gzip.open(RIVALS, "wt") as f:
        json.dump({"ts": ts, "cur": cur, "names": names}, f, separators=(",", ":"))

    off_cur, off_names = load_offline()
    cur.update(off_cur); names.update(off_names)

    prev, prev_ts, prev_names = {}, None, {}
    if os.path.exists(STATE):
        old = json.load(gzip.open(STATE, "rt"))
        prev, prev_ts = old["v"], old["ts"]
        prev_names = old.get("wn", {})

    if prev:
        text, n = report(cur, names, prev, prev_ts, ts, prev_names)
    else:
        text, n = (f"# Cigar price monitor — {ts}\n\nBaseline captured "
                   f"({len(cur):,} variants). Next run will report changes."), 0
    print(text)

    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    # Names of watched listings only, so one that vanishes can still be named.
    wn = {k: nm for k, nm in names.items()
          if not NONCIGAR.search(nm) and any(rx.search(nm) for _, rx in WATCH)}
    with gzip.open(STATE, "wt") as f:
        json.dump({"ts": ts, "v": cur, "wn": wn}, f, separators=(",", ":"))
    with open(os.path.join(HERE, "findings.md"), "a") as f:
        f.write("\n\n---\n\n" + text + "\n")
    return 0

if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--wait"]):
        sys.exit("usage: monitor.py [--wait]")
    PATIENT = sys.argv[1:] == ["--wait"]
    sys.exit(main())
