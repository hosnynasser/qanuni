#!/usr/bin/env python3
"""Fetch + parse law pages from alhasswalawfirm.com into the app's per-law JSON.

Usage: python3 tools/parse_law.py <slug> [<slug> ...]
Writes data/laws/<slug>.json and prints a one-line summary per law.
"""
import json, os, re, sys, time, urllib.request, html

BASE = 'https://alhasswalawfirm.com/law-library/'
UA = {'User-Agent': 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36'}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'laws')
STATUS_OVERRIDE = os.path.join(ROOT, 'data', 'status-overrides.json')

STRUCT = re.compile(r'^(الكتاب|الباب|الفصل|القسم|الفرع|المواد|الديباجة|تمهيد)')
DIGITS = {ord(c): ord('٠') + i for i, c in enumerate('۰۱۲۳۴۵۶۷۸۹')}
DIGITS.update({ord(c): ord('٠') + i for i, c in enumerate('0123456789')})


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 + 2 * i)


def norm_digits(s):
    return s.translate(DIGITS)


def clean(s, joiner=' '):
    s = re.sub(r'<[^>]+>', joiner, s)
    s = html.unescape(s)
    s = s.replace('\u200f', '').replace('\u200e', '')
    s = re.sub(r'[ \t\u00a0]+', ' ', s)
    return s.strip()


def split_title(title):
    """'قانون رقم ١٤ لسنة ٢٠٢٥ بإصدار قانون العمل' -> (no, name)"""
    t = norm_digits(title)
    m = re.search(r'رقم\s*([٠-٩]+)\s*لسنة\s*([٠-٩]{4})', t)
    no = f'{m.group(1)} لسنة {m.group(2)}' if m else ''
    name = t
    if m:
        rest = t[m.end():].strip()
        rest = re.sub(r'^بإصدار\s*', '', rest).strip()
        name = rest or t
    name = re.sub(r'\s+', ' ', name).strip(' .،')
    return no, name


def parse(slug, page=None):
    h = page if page is not None else get(BASE + slug)
    m = re.search(r'<h1[^>]*>(.*?)</h1>', h, re.S)
    title = norm_digits(clean(m.group(1), '')) if m else slug
    m = re.search(r'border-amber-500[^>]*>\s*<p[^>]*>(.*?)</p>', h, re.S)
    summary = norm_digits(clean(m.group(1), '')) if m else ''
    m = re.search(r'class="article-body[^"]*"[^>]*>(.*?)</div>\s*</div>', h, re.S)
    body = m.group(1) if m else ''
    if not body:
        m = re.search(r'class="article-body[^"]*"[^>]*>(.*)', h, re.S)
        body = m.group(1) if m else ''
    tags = [norm_digits(clean(t, '')) for t in re.findall(r'tag=[^"]*"[^>]*>.*?</i>(.*?)</a>', h, re.S)]
    tags = [t for t in tags if t]
    cat = tags[-1] if tags else ''

    tokens = re.findall(r'<(h2|h3|p|li)\b[^>]*>(.*?)</\1>', body, re.S)
    arts, preface = [], []
    crumb_parts, cur = [], None

    def flush():
        nonlocal cur
        if cur and cur.get('text'):
            arts.append(cur)
        cur = None

    for tag, inner in tokens:
        txt = norm_digits(clean(inner, '' if tag in ('h2', 'h3') else ' '))
        if not txt:
            continue
        if tag == 'h3':
            mm = re.match(r'^مادة\s*[\(\[]\s*([^\)\]]+?)\s*[\)\]]\s*:?\s*(.*)$', txt)
            if not mm:
                mm = re.match(r'^مادة\s+([^\s:]+)\s*:?\s*(.*)$', txt)
            if mm:
                flush()
                num = mm.group(1).strip()
                cur = {'n': num, 'label': f'مادة ({num})', 'text': mm.group(2).strip(),
                       'note': None, 'crumb': ' › '.join(crumb_parts), 'i': len(arts)}
                continue
            if cur:
                cur['text'] = (cur['text'] + '\n' + txt).strip()
            else:
                preface.append(txt)
            continue
        if tag == 'h2':
            if txt in ('المواد', 'الديباجة'):
                if cur is None:
                    preface.append(txt)
            elif cur is None:
                preface.append(txt)
            else:
                cur['text'] = (cur['text'] + '\n' + txt).strip()
            continue
        # paragraph / list item
        if cur is None:
            preface.append(txt)
            continue
        if STRUCT.match(txt) and len(txt) < 70:
            flush()
            crumb_parts = [txt]
            continue
        cur['text'] = (cur['text'] + '\n' + txt).strip()
    flush()
    for i, a in enumerate(arts):
        a['i'] = i

    no, name = split_title(title)
    status = 'نافذ'
    low = summary + ' ' + title
    if re.search(r'ملغ(ى|ي)|غير نافذ|حل محله', low):
        status = 'ملغى'
    overrides = {}
    if os.path.exists(STATUS_OVERRIDE):
        overrides = json.load(open(STATUS_OVERRIDE, encoding='utf-8'))
    status = overrides.get(slug, {}).get('status', status)
    amend = overrides.get(slug, {}).get('amend', '')
    if not amend:
        m = re.search(r'آخر تعديل[^.]{0,80}', summary)
        amend = ('آخر تعديل: ' + m.group(0).split('صادر في')[-1].strip()) if m else ''
        amend = re.sub(r'\s+', ' ', amend)[:120]
    return {'id': slug, 'name': name, 'no': no, 'short': overrides.get(slug, {}).get('short', ''),
            'cat': cat, 'url': BASE + slug, 'title': title, 'summary': summary,
            'status': status, 'amend': amend, 'tags': tags[:2],
            'preface': '\n'.join(preface)[:4000], 'articles': arts}


def main():
    os.makedirs(OUT, exist_ok=True)
    for slug in sys.argv[1:]:
        try:
            d = parse(slug)
        except Exception as e:
            print(f'{slug}: FAIL {e}')
            continue
        json.dump(d, open(os.path.join(OUT, slug + '.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=0)
        print(f"{slug}: {len(d['articles'])} art | {d['no']} | {d['name'][:60]} | {d['status']} | {d['cat']}")


if __name__ == '__main__':
    main()
