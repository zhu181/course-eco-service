import urllib.request, csv, json, os

URLS = {
    'fred_mcoilwtico_monthly.csv': 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=MCOILWTICO&cosd=2023-01-01&coed=2026-11-14',
    'fred_mcoilbrenteu_monthly.csv': 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=MCOILBRENTEU&cosd=2023-01-01&coed=2026-11-14',
    'fred_poilbreusdm_monthly.csv': 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=POILBREUSDM&cosd=2023-01-01&coed=2026-11-14',
}
for fn, u in URLS.items():
    try:
        req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=45) as r:
            data = r.read().decode('utf-8', 'replace')
        open(os.path.join('research/raw', fn), 'w', encoding='utf-8').write(data)
        lines = data.strip().splitlines()
        print('OK', fn, 'status', r.status, 'lines', len(lines))
        print('   first:', lines[0], '| second:', lines[1] if len(lines) > 1 else '')
        print('   last:', lines[-1], '| prev:', lines[-2] if len(lines) > 1 else '')
    except Exception as e:
        print('FAIL', fn, type(e).__name__, e)
