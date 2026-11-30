"""Pass 2 reading packs: only (year, indicator group) cells still unclear after pass 1.

For each target cell it reads:
  * pages from that year's own documents (new downloads included) not already shown in pass 1 (top 2), and
  * the best page from the FOLLOWING year's documents (prior-year comparative column), scored for year Y.
Usage: python3 pass2_packs.py [Company ...]   -> packs19_p2/<Company>.txt
"""
import sys, os, json, re, csv, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_packs as bp
from followup19 import GROUP_OF
ps = bp.ps
WORK = bp.WORK
YEARS = range(2010, 2026)
SEEN_RE = re.compile(r'^-- (.+?) p(\d+) \[', re.M)


def targets(comp):
    path = os.path.join(WORK, 'results', 'llm19', f'{comp}_llm19.csv')
    cells = collections.defaultdict(set)          # year -> groups with an unclear indicator
    have = set()
    if os.path.exists(path):
        for r in csv.DictReader(open(path, encoding='utf-8-sig')):
            if not r['data_year'].isdigit():
                continue
            y = int(r['data_year']); have.add(y)
            if r['disclosure_status'] == 'unclear' and r['indicator_code'] in GROUP_OF:
                cells[y].add(GROUP_OF[r['indicator_code']])
    for y in YEARS:                                 # years with no pass-1 rows at all: everything is open
        if y not in have:
            cells[y] = set(GROUP_OF.values())
    return cells


def seen_pages(comp):
    s = set()
    for d in ('packs19', 'packs19_fu'):
        p = os.path.join(WORK, d, comp + '.txt')
        if os.path.exists(p):
            s.update((m.group(1), int(m.group(2))) for m in SEEN_RE.finditer(open(p, encoding='utf-8').read()))
    return s


def load_year_docs(comp):
    by_year = collections.defaultdict(list)
    for f in sorted(os.listdir(os.path.join(bp.CACHE, comp))):
        if f.endswith('.jsonl'):
            m = bp.YEAR.search(f)
            if m:
                by_year[int(m.group(1))].append(f)
    return by_year


def pages_of(comp, files):
    out = []
    for f in files:
        for l in open(os.path.join(bp.CACHE, comp, f), encoding='utf-8'):
            p = json.loads(l); out.append((f[:-6], p['page'], p['text']))
    return out


def build(comp, own_top=1, next_top=1, cap=1300, window=30):
    cells, seen, by_year = targets(comp), seen_pages(comp), load_year_docs(comp)
    out = []
    for y in YEARS:
        groups = sorted(cells.get(y, ()))
        if not groups:
            continue
        block = []
        used = set()
        for label, files, top in (('own', by_year.get(y, []), own_top), ('next-year', by_year.get(y + 1, []), next_top)):
            if not files:
                continue
            sc = [(d, pg, ps.page_scores(t, y), t) for d, pg, t in pages_of(comp, files)]
            for g in groups:
                ranked = [x for x in sorted(sc, key=lambda x: -x[2].get(g, 0)) if x[2].get(g, 0) > 0]
                if label == 'next-year':          # comparative page must mention year Y
                    ranked = [x for x in ranked if re.search(rf'\b{y}\b', x[3])]
                k = 0
                for d, pg, s, t in ranked:
                    if k >= top:
                        break
                    if (d, pg) in used or (label == 'own' and (d, pg) in seen):
                        continue
                    txt = ' | '.join(ps.table_lines(t, window, [g]))[:cap]
                    if txt:
                        block.append(f'-- [{label}] {d} p{pg} [{g}]: {txt}')
                        used.add((d, pg)); k += 1
        if block:
            out.append(f'\n######## {comp} | year {y} | still open: {",".join(groups)}')
            out += block
    os.makedirs(os.path.join(WORK, 'packs19_p2'), exist_ok=True)
    path = os.path.join(WORK, 'packs19_p2', comp + '.txt')
    open(path, 'w', encoding='utf-8').write('\n'.join(out))
    return os.path.getsize(path), sum(len(v) for v in cells.values())


if __name__ == '__main__':
    comps = sys.argv[1:] or sorted(f[:-10] for f in os.listdir(os.path.join(WORK, 'results', 'llm19')))
    tot = 0
    for c in comps:
        s, n = build(c); tot += s
        print(f'{c:22s} {n:3d} open cells  {s/1024:6.0f} KB', flush=True)
    print(f'TOTAL {tot/1024:.0f} KB ~ {tot/4/1000:.0f}k tokens')
