"""Build the team-format long + panel CSVs from 18-column indicator CSVs.
Usage: python3 build_final.py OUT_PREFIX  src1.csv[:label] src2.csv[:label] ...
label 'friend' marks rows from the friend's manual extraction."""
import csv, collections, sys
COUNTRY = {'ArcelorMittal': 'Luxembourg', 'Cemex': 'Mexico', 'Eni': 'Italy', 'Evonik': 'Germany', 'Heidelberg Materials': 'Germany',
           'Holcim': 'Switzerland', 'MOL': 'Hungary', 'Metsa Board': 'Finland', 'Mondi': 'United Kingdom', 'Nestle': 'Switzerland',
           'Norsk Hydro': 'Norway', 'Orlen': 'Poland', 'SCA': 'Sweden', 'Saint-Gobain': 'France', 'Smurfit Westrock': 'Ireland',
           'Solvay': 'Belgium', 'Stellantis': 'Netherlands', 'Stora Enso': 'Finland', 'Vicat': 'France', 'Wienerberger': 'Austria',
           'A2A': 'Italy', 'Air Liquide': 'France', 'Arkema': 'France', 'BASF': 'Germany', 'EVN': 'Austria', 'Endesa': 'Spain',
           'Enel': 'Italy', 'Engie': 'France', 'Hera': 'Italy', 'Iren': 'Italy', 'Veolia': 'France'}
NAME = {'GHG_S1': 'Scope 1 GHG emissions', 'GHG_S2': 'Scope 2 GHG emissions (location-based)', 'GHG_S2_MB': 'Scope 2 GHG emissions (market-based)',
        'GHG_S3': 'Scope 3 GHG emissions', 'EN_TOT': 'Total energy consumption', 'EN_ELEC': 'Electricity consumption', 'EN_REN_PCT': 'Renewable energy share',
        'WA_WD': 'Water withdrawal', 'WA_CONS': 'Water consumption', 'E-WST-GEN': 'Total waste generated', 'E-WST-HAZ': 'Hazardous waste generated',
        'S-EMP': 'Number of employees', 'S-WOMEN-PCT': 'Women in workforce', 'S-LTIFR': 'Lost-time injury frequency rate', 'S-FATAL': 'Fatalities',
        'G-BOARD-SIZE': 'Board size', 'G-BOARD-IND-PCT': 'Independent board members', 'G-BOARD-WOMEN-PCT': 'Women on board', 'FIN_REV': 'Revenue'}
SPEC_UNIT = {'GHG_S1': 'tCO2e', 'GHG_S2': 'tCO2e', 'GHG_S2_MB': 'tCO2e', 'GHG_S3': 'tCO2e', 'EN_TOT': 'GJ', 'EN_ELEC': 'kWh', 'EN_REN_PCT': '%',
             'WA_WD': 'm3', 'WA_CONS': 'm3', 'E-WST-GEN': 'MT', 'E-WST-HAZ': 'MT', 'S-EMP': 'persons', 'S-WOMEN-PCT': '%', 'S-LTIFR': 'rate',
             'S-FATAL': 'persons', 'G-BOARD-SIZE': 'persons', 'G-BOARD-IND-PCT': '%', 'G-BOARD-WOMEN-PCT': '%', 'FIN_REV': ''}
UNITCOL = dict(SPEC_UNIT, EN_TOT='MWh', EN_ELEC='MWh', **{'E-WST-GEN': 't', 'E-WST-HAZ': 't', 'FIN_REV': 'million, reported currency'})
NORM = {'EN_TOT': (1 / 3.6, 'MWh'), 'EN_ELEC': (1 / 1000, 'MWh'), 'E-WST-GEN': (1, 't'), 'E-WST-HAZ': (1, 't')}
ORDER = list(NAME)
TRIED = {'A2A', 'Air Liquide', 'Arkema', 'BASF', 'EVN', 'Endesa', 'Enel', 'Engie', 'Hera', 'Iren', 'Veolia'}
LONG = ['key', 'company', 'country', 'fiscal_year', 'indicator_code', 'indicator', 'value', 'unit', 'normalised_value', 'normalised_unit',
        'value_as_reported', 'unit_as_reported', 'status', 'disclosure_status', 'needs_review', 'origin', 'from_later_report',
        'measurement_basis', 'boundary', 'source_file', 'pdf_page', 'source_url', 'verbatim_quote', 'notes', 'verification_status', 'extraction_method']


def origin(r, label):
    if r['disclosure_status'] != 'reported':
        return ''
    n = r['note'].lower()
    if label == 'friend':
        return 'Friend extraction - manual read'
    if label == 'p11':
        return ('Pass 11 - following/later report (comparative)' if ('following year' in n or 'years later' in n)
                else 'Pass 11 - own-year report').replace('Pass 11', 'Extra pass (11 companies)')
    if 'years later' in n: return 'Pass 2 - report 2+ years later (comparative)'
    if 'following year' in n: return 'Pass 2 - following year report (comparative)'
    if 'pass 2' in n: return 'Pass 2 - own-year report'
    return 'Pass 1 - own-year report'


def status(s, nr):
    if s == 'reported': return 'Reported - needs review' if nr == '1' else 'Reported'
    return {'unclear': 'Not found', 'not_reported': 'Not disclosed', 'not_extracted': 'Not extracted yet'}.get(s, s)


def main(prefix, srcs):
    rows = {}
    for s in srcs:
        path, _, label = s.partition(':')
        for r in csv.DictReader(open(path, encoding='utf-8-sig')):
            if not r['data_year'].isdigit() or not 2010 <= int(r['data_year']) <= 2025: continue
            k = (r['company'], int(r['data_year']), r['indicator_code'])
            # later sources only fill cells that earlier sources did not report
            if k in rows and rows[k][0]['disclosure_status'] == 'reported': continue
            if k in rows and r['disclosure_status'] != 'reported': continue
            rows[k] = (r, label)
    # every company-year gets all 19 codes
    for (c, y) in {(k[0], k[1]) for k in rows}:
        for code in ORDER:
            if (c, y, code) not in rows:
                tried = c in TRIED
                rows[(c, y, code)] = ({'company': c, 'data_year': str(y), 'indicator_code': code, 'disclosure_status': 'unclear' if tried else 'not_extracted',
                                       'value_numeric': '', 'unit': SPEC_UNIT[code], 'source_value_text': '', 'source_unit': '',
                                       'measurement_basis': '', 'boundary': '', 'pdf_page': '', 'source_file': '', 'source_url': '',
                                       'source_excerpt': '', 'verification_status': '', 'needs_review': '', 'extraction_method': '',
                                       'note': 'No report text for this year/indicator in the folder' if tried else 'Indicator not in the source extraction'}, '')
    out = []
    for (c, y, code), (r, label) in rows.items():
        v = r['value_numeric'] if r['disclosure_status'] == 'reported' else ''
        nv, nu = '', UNITCOL[code] if code != 'FIN_REV' else r['unit']
        if v:
            try:
                f, _ = NORM.get(code, (1, None)); nv = round(float(v) * f, 4)
            except ValueError:
                nv = ''
        o = origin(r, label)
        out.append({'key': f'{c}|{y}|{code}', 'company': c, 'country': COUNTRY.get(c, ''), 'fiscal_year': y, 'indicator_code': code,
                    'indicator': NAME[code], 'value': v, 'unit': r['unit'] or SPEC_UNIT[code], 'normalised_value': nv, 'normalised_unit': nu,
                    'value_as_reported': r['source_value_text'], 'unit_as_reported': r['source_unit'],
                    'status': status(r['disclosure_status'], r['needs_review']), 'disclosure_status': r['disclosure_status'],
                    'needs_review': r['needs_review'], 'origin': o,
                    'from_later_report': 'yes' if 'comparative' in o else ('no' if o else ''),
                    'measurement_basis': r['measurement_basis'], 'boundary': r['boundary'], 'source_file': r['source_file'],
                    'pdf_page': r['pdf_page'], 'source_url': r['source_url'], 'verbatim_quote': r['source_excerpt'], 'notes': r['note'],
                    'verification_status': r['verification_status'], 'extraction_method': r['extraction_method']})
    out.sort(key=lambda x: (x['company'], x['fiscal_year'], ORDER.index(x['indicator_code'])))
    with open(prefix + '_long_2010-2025.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, LONG); w.writeheader(); w.writerows(out)
    cells = collections.defaultdict(dict)
    for x in out: cells[(x['company'], x['fiscal_year'])][x['indicator_code']] = x
    hdr = ['company', 'country', 'fiscal_year'] + [f'{NAME[c]} ({UNITCOL[c]})' for c in ORDER] + \
          ['revenue_currency', 'indicators_found', 'values_needing_review', 'indicators_not_extracted_yet']
    with open(prefix + '_panel_2010-2025.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(hdr)
        for (c, y) in sorted(cells):
            d = cells[(c, y)]
            vals = [d[code]['normalised_value'] for code in ORDER]
            rev = d['FIN_REV']; cur = rev['unit_as_reported'] if rev['value'] else ''
            w.writerow([c, COUNTRY.get(c, ''), y] + vals + [cur, sum(v != '' for v in vals),
                                                         sum(d[k]['status'] == 'Reported - needs review' for k in ORDER),
                                                         sum(d[k]['status'] == 'Not extracted yet' for k in ORDER)])
    print(len(out), 'long rows;', len(cells), 'company-years;', len({k[0] for k in cells}), 'companies')
    print(collections.Counter(x['status'] for x in out))
    print(collections.Counter(x['origin'] for x in out if x['origin']))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
