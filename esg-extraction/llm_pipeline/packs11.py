"""Reading packs for the 11 companies extracted earlier by a friend (7 indicators).
Only the 12 indicators the friend did not extract: GHG_S2_MB, EN_REN_PCT, WA_WD, E-WST-HAZ, S-EMP, S-WOMEN-PCT,
S-LTIFR, S-FATAL, G-BOARD-SIZE, G-BOARD-IND-PCT, G-BOARD-WOMEN-PCT, FIN_REV.
Per year: best page per group from the year's own documents, plus best page from the following year's documents
that mentions the year (prior-year comparative).
Usage: python3 packs11.py [Company ...]  -> packs11/<Company>.txt
"""
import sys, os, json, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_packs as bp
ps = bp.ps
WORK = bp.WORK
COMPANIES = ['A2A', 'Air Liquide', 'Arkema', 'BASF', 'EVN', 'Endesa', 'Enel', 'Engie', 'Hera', 'Iren', 'Veolia']
ps.GROUPS.update({
    'GHG_MB': (r'market[- ]based|basata sul mercato|market based', r't\s*co2|tco2|co2\s*e|kt|mt\b'),
    'RENEW':  (r'renewable (energy|electricity|sources)|share of renewable|from renewable|rinnovabil|énergies? renouvelables?', r'%'),
})
NEED = {'GHG_MB': 'GHG_S2_MB', 'RENEW': 'EN_REN_PCT', 'WATER': 'WA_WD', 'WASTE': 'E-WST-HAZ',
        'SOCIAL': 'S-EMP, S-WOMEN-PCT', 'SAFETY': 'S-LTIFR, S-FATAL',
        'GOV': 'G-BOARD-SIZE, G-BOARD-IND-PCT, G-BOARD-WOMEN-PCT', 'FIN': 'FIN_REV'}
NOT_REPORT = re.compile(r'(^|[_\- ])(PR|CP)[_\- ]|press|presention|presentation|quorum|answers|forum|réponses|amend|update to|'
                        r'mise[_\- ]a[_\- ]dispo|availab|_sources|\(\d\)', re.I)
FRENCH = re.compile(r'[_\-]fr\b|[_\-]FR[_.\-]|document[_\- ]de[_\- ]reference|\bDEU\b|DEU[_\- ]|rapport|vigie|ddr', re.I)


def docs_by_year(comp):
    by = collections.defaultdict(list)
    for f in sorted(os.listdir(os.path.join(bp.CACHE, comp))):
        if not f.endswith('.jsonl') or NOT_REPORT.search(f):
            continue
        m = bp.YEAR.search(f)
        if m:
            by[int(m.group(1))].append(f)
    for y, fl in by.items():          # prefer English versions when both exist
        en = [f for f in fl if not FRENCH.search(f)]
        if en:
            by[y] = en
    return by


def pages_of(comp, files):
    out = []
    for f in files:
        for l in open(os.path.join(bp.CACHE, comp, f), encoding='utf-8'):
            p = json.loads(l); out.append((f[:-6], p['page'], p['text']))
    return out


def build(comp, cap=1300, window=30):
    by = docs_by_year(comp)
    out = [f'# {comp}: extract ONLY these codes: ' + '; '.join(f'{g} -> {c}' for g, c in NEED.items())]
    for y in range(2010, 2026):
        block, used = [], set()
        for label, files in (('own', by.get(y, [])), ('next-year', by.get(y + 1, []))):
            if not files:
                continue
            sc = [(d, pg, ps.page_scores(t, y), t) for d, pg, t in pages_of(comp, files)]
            for g in NEED:
                ranked = [x for x in sorted(sc, key=lambda x: -x[2].get(g, 0)) if x[2].get(g, 0) > 0]
                if label == 'next-year':
                    ranked = [x for x in ranked if re.search(rf'\b{y}\b', x[3])]
                for d, pg, s, t in ranked:
                    if (d, pg) in used:
                        continue
                    txt = ' | '.join(ps.table_lines(t, window, [g]))[:cap]
                    if txt:
                        block.append(f'-- [{label}] {d} p{pg} [{g}]: {txt}'); used.add((d, pg))
                    break
        if block:
            out.append(f'\n######## {comp} | year {y} | own documents: {"; ".join(f[:-6] for f in by.get(y, [])) or "none"}')
            out += block
    os.makedirs(os.path.join(WORK, 'packs11'), exist_ok=True)
    path = os.path.join(WORK, 'packs11', comp + '.txt')
    open(path, 'w', encoding='utf-8').write('\n'.join(out))
    return os.path.getsize(path)


if __name__ == '__main__':
    tot = 0
    for c in (sys.argv[1:] or COMPANIES):
        s = build(c); tot += s
        print(f'{c:12s} {s/1024:6.0f} KB', flush=True)
    print(f'TOTAL {tot/1024:.0f} KB ~ {tot/4/1000:.0f}k tokens')
