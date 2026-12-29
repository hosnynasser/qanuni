#!/usr/bin/env python3
"""Build the app data files from the parsed law JSONs.

Inputs : data/laws/*.json  (one file per law, see tools/parse_law.py)
         data/laws.json    (legacy single-file corpus, split on first run)
Outputs: data/index.json            law metadata + counts
         data/si/<bucket>.json      inverted search index (token -> law/article)
         data/si/num.json           article-number index
"""
import glob, json, os, re, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
LAWS = os.path.join(DATA, 'laws')
SI = os.path.join(DATA, 'si')

LEGACY_CAT = {'penal': 'جنائي', 'proc150': 'جنائي', 'proc174': 'جنائي', 'drugs': 'مخدرات',
              'civil': 'مدني', 'evidence': 'إثبات', 'family25': 'أحوال شخصية',
              'family1929': 'أحوال شخصية', 'family100': 'أحوال شخصية', 'family2000': 'أحوال شخصية'}

SUF = ['هما', 'كما', 'ها', 'هم', 'نا', 'كم', 'ات', 'ون', 'ين', 'ان', 'ه', 'ي']
# كلمات بتاعة هيكل القانون (باب/فصل/مادة) — مش معنى، فمش بندخلها فهرس العناوين
STRUCT_STOP = set('''فصل باب كتاب قسم فرع ماده مواد المواد بند البند اول اولي ثاني ثانيه ثالث ثالثه رابع رابعه
خامس خامسه سادس سادسه سابع سابعه ثامن ثامنه تاسع تاسعه عاشر عاشره عشر عشره حادي حاديه
واحد اثنان ثلاثه اربعه خمسه سته سبعه ثمانيه تسعه عشرون ثلاثون اربعون خمسون ستون سبعون ثمانون تسعون مائه'''.split())

ORD = {'الاولي': 1, 'الاولى': 1, 'الثانيه': 2, 'الثانية': 2, 'الثالثه': 3, 'الثالثة': 3,
       'الرابعه': 4, 'الرابعة': 4, 'الخامسه': 5, 'الخامسة': 5, 'السادسه': 6, 'السادسة': 6,
       'السابعه': 7, 'السابعة': 7, 'الثامنه': 8, 'الثامنة': 8, 'التاسعه': 9, 'التاسعة': 9,
       'العاشره': 10, 'العاشرة': 10}


def norm(s):
    """Must mirror norm() in index.html."""
    s = s or ''
    s = re.sub(r'[\u064B-\u0652\u0670\u0640]', '', s)
    for a, b in (('أ', 'ا'), ('إ', 'ا'), ('آ', 'ا'), ('ٱ', 'ا'), ('ى', 'ي'), ('ؤ', 'و'), ('ئ', 'ي'), ('ة', 'ه')):
        s = s.replace(a, b)
    s = ''.join(str(ord(c) - 0x0660) if '\u0660' <= c <= '\u0669' else c for c in s)
    s = ''.join(str(ord(c) - 0x06F0) if '\u06F0' <= c <= '\u06F9' else c for c in s)
    s = re.sub(r'[^\w\s]', ' ', s, flags=re.UNICODE)
    s = re.sub(r'\s+', ' ', s).strip().lower()
    return s


def strip_al(w):
    if len(w) > 4:
        w = re.sub(r'^[وف]', '', w)
    if len(w) > 5 and re.match(r'^(بال|وال|كال|فال)', w):
        w = w[3:]
    elif len(w) > 4 and w.startswith('لل'):
        w = w[2:]
    if len(w) > 3 and w.startswith('ال'):
        w = w[2:]
    return w


def stem(w):
    """Must mirror stem() in index.html."""
    w = strip_al(w)
    for s in SUF:
        if len(w) >= len(s) + 3 and w.endswith(s):
            return w[:-len(s)]
    return w


def clean_name(name):
    name = (name or '').strip()
    name = re.sub(r'^(قانون\s+)+', 'قانون ', name)
    name = re.sub(r'^الال', 'ال', name)
    name = re.sub(r'^قانون الال', 'قانون ال', name)
    if name.startswith('قانون'):
        return name
    m = re.match(r'^ب(إصدار|اصدار|تنظيم|تعديل|فرض|إنشاء|انشاء|شأن)(.*)$', name)
    if m:
        return 'قانون ' + m.group(1) + m.group(2)
    return 'قانون ' + name


def load_laws():
    os.makedirs(LAWS, exist_ok=True)
    legacy = os.path.join(DATA, 'laws.json')
    if os.path.exists(legacy):
        d = json.load(open(legacy, encoding='utf-8'))
        for L in d['laws']:
            p = os.path.join(LAWS, L['id'] + '.json')
            if not os.path.exists(p):
                L = dict(L)
                L['cat'] = L.get('cat') or LEGACY_CAT.get(L['id'], '')
                L['title'] = L.get('title') or f"{L['name']} {L.get('no','')}".strip()
                json.dump(L, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        print(f'legacy: split {len(d["laws"])} laws into data/laws/')
    out = []
    for f in sorted(glob.glob(os.path.join(LAWS, '*.json'))):
        d = json.load(open(f, encoding='utf-8'))
        d.setdefault('id', os.path.basename(f)[:-5])
        d['name'] = clean_name(d.get('name') or d.get('title') or d['id'])
        d['short'] = (d.get('short') or '').strip() or d['name'].replace('قانون ', '')[:28]
        d['cat'] = d.get('cat') or LEGACY_CAT.get(d['id'], '')
        d['url'] = d.get('url') or ''
        d['count'] = len(d.get('articles') or [])
        d['status'] = d.get('status') or 'نافذ'
        d['amend'] = d.get('amend') or ''
        out.append(d)
    return out


LEGACY = set(LEGACY_CAT)


def dedupe(laws):
    """نفس القانون ممكن يتحمّل مرتين (نسخة الفهرس القديمة + نسخة المكتبة)؛
       بنسيب النسخة الأكمل، ولو متساويتين بنسيب اللي ليها اسم مختصر مضبوط"""
    def key(L):
        no = re.sub(r'\s+', ' ', (L.get('no') or '')).strip()
        no = re.sub(r'[٠-٩]', lambda m: str('٠١٢٣٤٥٦٧٨٩'.index(m.group(0))), no)
        return no or L['id']
    best = {}
    for L in laws:
        k = key(L)
        cur = best.get(k)
        if cur is None:
            best[k] = L
            continue
        score_new = (L['count'], L['id'] in LEGACY)
        score_cur = (cur['count'], cur['id'] in LEGACY)
        if score_new > score_cur:
            best[k] = L
    return list(best.values())


def main():
    laws = dedupe(load_laws())
    laws.sort(key=lambda L: (-L['count'], L['id']))
    os.makedirs(SI, exist_ok=True)
    for f in glob.glob(os.path.join(SI, '*.json')):
        os.remove(f)

    index = {'generated': __import__('datetime').date.today().isoformat(),
             'count': len(laws), 'articles': sum(L['count'] for L in laws),
             'laws': [{k: L.get(k) for k in ('id', 'name', 'no', 'short', 'cat', 'status', 'amend', 'url', 'count')} for L in laws]}
    json.dump(index, open(os.path.join(DATA, 'index.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)

    buckets, nums = {}, {}
    for li, L in enumerate(laws):
        for ai, a in enumerate(L.get('articles') or []):
            text_tokens = {}
            for w in norm(a.get('text', '') + ' ' + a.get('label', '')).split(' '):
                if len(w) < 2:
                    continue
                s = stem(w)
                if len(s) < 2:
                    continue
                text_tokens[s] = text_tokens.get(s, 0) + 1
            head_tokens = set()
            for w in norm(a.get('crumb', '') + ' ' + a.get('label', '')).split(' '):
                if len(w) < 2:
                    continue
                st = stem(w)
                if len(st) < 2 or st in STRUCT_STOP or w in STRUCT_STOP:
                    continue
                head_tokens.add(st)
            for tok in text_tokens:
                buckets.setdefault(tok[0], {'t': {}, 'h': {}})
                buckets[tok[0]]['t'].setdefault(tok, {}).setdefault(str(li), []).append(ai)
            for tok in head_tokens:
                if len(tok) < 2:
                    continue
                buckets.setdefault(tok[0], {'t': {}, 'h': {}})
                buckets[tok[0]]['h'].setdefault(tok, {}).setdefault(str(li), []).append(ai)
            # article number index
            n = norm(a.get('n', ''))
            digits = ''.join(ch for ch in n if ch.isdigit())
            if not digits:
                digits = str(ORD.get(n, ''))
            if digits:
                nums.setdefault(digits, {}).setdefault(str(li), []).append(ai)

    for c, payload in buckets.items():
        safe = c if re.match(r'^[\w\u0600-\u06FF]$', c) else '_'
        path = os.path.join(SI, f'{safe}.json')
        prev = {'t': {}, 'h': {}}
        if os.path.exists(path):
            prev = json.load(open(path, encoding='utf-8'))
        for k in ('t', 'h'):
            for tok, post in payload[k].items():
                prev[k].setdefault(tok, {}).update(post)
        json.dump(prev, open(path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

    json.dump(nums, open(os.path.join(SI, 'num.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    sizes = sum(os.path.getsize(os.path.join(SI, f)) for f in os.listdir(SI))
    print(f'laws={len(laws)} articles={index["articles"]} buckets={len(buckets)} si={sizes/1e6:.2f}MB')


if __name__ == '__main__':
    main()
