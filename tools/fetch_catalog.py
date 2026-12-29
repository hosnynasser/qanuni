#!/usr/bin/env python3
"""Crawl alhasswalawfirm law-library index pages -> data/catalog.json (url, name)."""
import json, re, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = 'https://alhasswalawfirm.com'
UA = {'User-Agent': 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36'}


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 + 2 * i)


def page_items(n):
    url = f'{BASE}/law-library' if n == 1 else f'{BASE}/law-library?page={n}'
    h = get(url)
    out = []
    for m in re.finditer(r'<script type="application/ld\+json"[^>]*id="collection-schema">(.*?)</script>', h, re.S):
        try:
            j = json.loads(m.group(1))
        except Exception:
            continue
        for it in (j.get('mainEntity') or {}).get('itemListElement', []):
            u, name = it.get('url'), it.get('name')
            if u and name:
                out.append({'url': u, 'name': name.strip()})
    return out


def main():
    pages = range(1, 29)
    with ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(page_items, pages))
    seen, items = set(), []
    for r in results:
        for it in r:
            if it['url'] in seen:
                continue
            seen.add(it['url'])
            items.append(it)
    json.dump({'source': BASE + '/law-library', 'count': len(items), 'items': items},
              open('data/catalog.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('items', len(items))
    for it in items[:5]:
        print(it['url'], '|', it['name'][:70])


if __name__ == '__main__':
    main()
