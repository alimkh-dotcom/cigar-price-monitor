#!/usr/bin/env python3
"""Two ways of loading the catalogues under Shopify's rate limit (2027-01-01 trial).

    python3 limit_test.py spread    iheart first, then two shops at a time, slow and
                                    with pauses. Still all or nothing, like monitor.py.
    python3 limit_test.py resume    sales pages first, every page kept as it loads, and
                                    up to three passes that continue where the last stopped.

Loads and counts only: it never touches the price baseline, findings or run logs.
Same honest user agent and the same rules for a refusal as monitor.py. A bot check
ends the test at once. Results go to limit_test_results.md.
"""
import datetime, gzip, json, os, sys, time
import monitor as M

RESULTS = os.path.join(M.HERE, "limit_test_results.md")
CACHE   = os.path.join(M.HERE, "snapshots", "limit_test_pages.json.gz")
PAGE_GAP, GROUP_GAP = 20, 300           # spread: seconds between pages / groups
PASSES, PASS_GAP    = 3, 420            # resume
MAX_AGE = 6 * 3600                      # resume: a kept page older than this is refetched
GROUPS = [["iheart"], ["tccigar", "mrbundles"], ["jackschwartz", "tobaccoreserve"],
          ["cigargod", "sunofagun"], ["cigarsdirect"]]
SALES = ["monday-madness", "weekly-burn"]

now   = lambda: datetime.datetime.now(datetime.timezone.utc)
stamp = lambda: now().strftime("%H:%M:%S")
LINES = []
def say(s):
    LINES.append(f"- {stamp()} {s}"); print(LINES[-1], flush=True)

def reset():
    M.LIMIT.update(waits=0, waited=0, loaded=False, stopped="")

def challenged():
    return any("bot challenge" in w or "HTTP 430" in w for w in M.FETCH_ERR.values())

def variants(prods): return sum(len(p["variants"]) for p in prods)

def spread():
    reset(); done = []
    for i, group in enumerate(GROUPS):
        if i: time.sleep(GROUP_GAP)
        for site in group:
            n = 0
            for page in range(1, 41):
                prods, ok = M.fetch(M.SITES[site], page)
                if not ok:
                    say(f"{site}: REFUSED ({M.FETCH_ERR[M.SITES[site]][:110]})")
                    return done, False
                if not prods: break
                n += variants(prods); time.sleep(PAGE_GAP)
            say(f"{site}: complete, {n} listings, {page} requests"); done.append(site)
    return done, True

def load_cache():
    try: c = json.load(gzip.open(CACHE, "rt"))
    except (OSError, ValueError): return {}
    return {k: v for k, v in c.items() if time.time() - v["t"] < MAX_AGE}

def resume(until):
    done = []
    for p in range(1, PASSES + 1):
        if p > 1:
            if until and now() + datetime.timedelta(seconds=PASS_GAP + 300) > until:
                say("out of time, no further pass"); break
            time.sleep(PASS_GAP)
        reset(); M.FETCH_ERR.clear(); cache = load_cache()
        say(f"pass {p}: {len(cache)} pages already kept")
        def get(key, url, who):
            if key in cache: return cache[key]["p"], True
            prods, ok = M.get_products(url, who, key)
            if ok:
                cache[key] = {"t": time.time(), "p": [
                    {"title": x["title"], "product_type": x.get("product_type"),
                     "variants": [{k: v.get(k) for k in ("id", "title", "price", "compare_at_price",
                                   "available")} for v in x["variants"]]} for x in prods]}
                with gzip.open(CACHE + ".tmp", "wt") as f: json.dump(cache, f)
                os.replace(CACHE + ".tmp", CACHE)        # a stopped run keeps its pages
                time.sleep(1.5)
            return prods, ok
        done, refused = [], False
        todo = [(h, f"https://iheartcigars.com/collections/{h}/products.json?limit=250&page=") for h in SALES] + \
               [(s, f"https://{d}/products.json?limit=250&page=") for s, d in M.SITES.items()]
        for name, url in todo:
            n = 0
            for page in range(1, 41):
                prods, ok = get(f"{name}/{page}", url + str(page), name)
                if not ok: break
                if not prods: break
                n += variants(prods)
            if not ok:
                say(f"{name}: REFUSED on page {page} ({M.FETCH_ERR[name][:110]}); {page - 1} page(s) kept")
                refused = True; break
            say(f"{name}: complete, {n} listings"); done.append(name)
        if not refused: return done, True
        if challenged(): say("bot check: stopping for good"); break
    return done, False

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("spread", "resume"): sys.exit(__doc__)
    until = None
    if len(sys.argv) > 2:                                # HH:MM UTC today
        h, m = map(int, sys.argv[2].split(":")); until = now().replace(hour=h, minute=m, second=0)
    start = now(); before = M.addresses()
    done, ok = spread() if mode == "spread" else resume(until)
    mins = (now() - start).total_seconds() / 60
    total = len(M.SITES) + (len(SALES) if mode == "resume" else 0)
    with open(RESULTS, "a") as f:
        f.write(f"\n## {mode} {start:%Y-%m-%d %H:%M} UTC: {'ALL LOADED' if ok else 'INCOMPLETE'}, "
                f"{len(done)} of {total}, {mins:.0f} min\naddresses before {before}, after {M.addresses()}\n"
                + "\n".join(LINES) + "\n")
    print("RESULT", mode, "ok" if ok else "incomplete", f"{len(done)}/{total}")
    return 0 if ok else 2

if __name__ == "__main__": sys.exit(main())
