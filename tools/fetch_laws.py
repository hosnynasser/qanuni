#!/usr/bin/env python3
"""Fetch + parse many law pages in parallel, skipping ones already on disk.

Usage: python3 tools/fetch_laws.py <slugs-file> [max]
<slugs-file> has one slug per line (e.g. law-14-2025).
"""
import json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_law import parse, OUT  # noqa: E402

UA = {'User-Agent': 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36'}


def get(url, tries=2):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception:
            if i == tries - 1:
                return None
            time.sleep(1.5)


def one(slug):
    path = os.path.join(OUT, slug + '.json')
    if os.path.exists(path):
        return (slug, 'skip')
    h = get('https://alhasswalawfirm.com/law-library/' + slug)
    if h is None:
        return (slug, 'fetch-fail')
    try:
        d = parse(slug, page=h)
    except Exception as e:
        return (slug, 'parse-fail ' + str(e)[:40])
    if not d['articles']:
        return (slug, 'no-articles')
    json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    return (slug, f"{len(d['articles'])}")


def main():
    slugs = [l.strip() for l in open(sys.argv[1], encoding='utf-8') if l.strip()]
    cap = int(sys.argv[2]) if len(sys.argv) > 2 else len(slugs)
    todo = [s for s in slugs if not os.path.exists(os.path.join(OUT, s + '.json'))][:cap]
    print(f'pending {len(todo)} of {len(slugs)}')
    if not todo:
        return
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(one, todo))
    ok = [r for r in results if r[1].isdigit()]
    print(f'done in {time.time()-t0:.0f}s: parsed {len(ok)}, other {len(results)-len(ok)}')
    for r in results:
        if not r[1].isdigit() and r[1] != 'skip':
            print(' ', r[0], r[1])


if __name__ == '__main__':
    main()
