"""Arma la lista de casos (expedientes) del repositorio público, con sus documentos.
Uso: python3 casos.py RUTA_REPO SALIDA_DIR
Claves de un documento: (1) expediente del índice; (2) sigla y número en la carátula;
(3) sigla y número en los primeros 4.000 caracteres del texto; (4) número de expediente
ministerial (064-, S01:, EX-) en los primeros 2.500 caracteres. Documentos que comparten
una clave forman un caso (unión de conjuntos)."""
import csv, re, sys, os, collections
REPO, OUT = sys.argv[1], sys.argv[2]
TIPO_SIGLA = {'concentraciones':'CONC','conductas':'COND','opi':'OPI','diligencias_preliminares':'DP',
              'investigaciones_de_mercado':'IM','opiniones_art28':'RP'}
SIG = r'(CONC|COND|OPI|D\.?P|I\.?M|RP)'
P1 = re.compile(r'\b' + SIG + r'\.?\s*(?:N\s*[°ºo*]\.?\s*|Nro\.?\s*)?(\d{1,4})\b', re.I)
P2 = re.compile(r'\b(\d{1,4})\s*[-–]?\s*' + SIG + r'\b', re.I)
PC = re.compile(r'\(\s*C\.?\s*(?:N\s*[°ºo*]\.?\s*)?(\d{1,4})\s*\)')
PM = re.compile(r'(064-\d{3,7}/\d{2,4}|S01:\d{4,8}/\d{2,4}|EX-\d{4}-\d{6,9})', re.I)
def sig(s, n):
    s = s.upper().replace('.', '')
    return f'{s} {int(n)}'
def buscar(txt, tipo):
    m = P1.search(txt)
    if m: return sig(m.group(1), m.group(2))
    m = P2.search(txt)
    if m: return sig(m.group(2), m.group(1))
    m = PC.search(txt)
    if m and tipo in ('conductas', 'concentraciones'): return f"{TIPO_SIGLA[tipo]} {int(m.group(1))}"
    return ''
def norm_idx(e):
    m = re.match(r'([A-Z]+)\s*(\d+)', e.strip().upper())
    return f'{m.group(1)} {int(m.group(2))}' if m else e.strip()
r = list(csv.DictReader(open(f'{REPO}/datos/indice.csv', encoding='utf-8')))
for a in r:
    f = f"{REPO}/texto/{a['tipo']}/{a['id']}.txt"
    txt = open(f, encoding='utf-8', errors='ignore').read() if os.path.exists(f) else ''
    exp, origen = norm_idx(a['expediente']), 'indice'
    if not a['expediente'].strip():
        exp, origen = buscar(a['caratula'], a['tipo']), 'caratula'
        if not exp: exp, origen = buscar(txt[:4000], a['tipo']), 'texto'
        if not exp: origen = 'sin_dato'
    if a['tipo'] == 'fallos':
        exp = ''  # un fallo no es un expediente de la autoridad: se agrupa por causa y se vincula aparte
        origen = 'fallo'
    m = PM.search(txt[:2500]); minis = m.group(1).upper() if m else ''
    minis = re.sub(r'/(\d{2})$', lambda x: '/' + ('19' if int(x.group(1)) > 50 else '20') + x.group(1), minis)
    ref = buscar(a['caratula'] + ' ' + txt[:6000], 'fallos') if a['tipo'] == 'fallos' else ''
    a['_exp'], a['_origen'], a['_minis'], a['_ref'] = exp, origen, minis, ref
# número ministerial -> siglas
min_sig = collections.defaultdict(set)
for a in r:
    if a['_exp'] and a['_minis']: min_sig[a['_minis']].add(a['_exp'])
grupos = collections.defaultdict(list)
for a in r:
    if a['_exp']:
        k = a['_exp']
    elif a['tipo'] != 'fallos' and a['_minis'] and len(min_sig.get(a['_minis'], ())) == 1:
        k = next(iter(min_sig[a['_minis']])); a['_origen'] = 'ministerial'
    elif a['tipo'] == 'fallos' and a['_ref']:
        k = a['_ref']; a['_origen'] = 'fallo_vinculado'
    elif a['tipo'] == 'fallos':
        k = 'FALLO ' + a['id']
    elif a['_minis']:
        k = 'MIN ' + a['_minis']
    else:
        k = 'DOC ' + a['id']
    a['_caso'] = k
    grupos[k].append(a)
rel = collections.defaultdict(set)
for m, ss in min_sig.items():
    for x in ss: rel[x] |= (ss - {x})
casos = []
for k, docs in grupos.items():
    tipos = collections.Counter(d['tipo'] for d in docs)
    fechas = sorted(d['fecha'] for d in docs if d['fecha'][:4].isdigit() and d['fecha'][:4] > '1950')
    sin_fallos = [d['tipo'] for d in docs if d['tipo'] != 'fallos']
    if 'investigaciones_de_mercado' in sin_fallos: materia = 'investigaciones_de_mercado'
    elif sin_fallos: materia = collections.Counter(sin_fallos).most_common(1)[0][0]
    else: materia = 'fallos'
    casos.append({'caso': k, 'materia': materia, 'tipo_caso': k.split(' ')[0], 'n_documentos': len(docs),
                  'tipos_documento': ';'.join(f'{t}:{n}' for t, n in tipos.most_common()),
                  'fecha_primera': fechas[0] if fechas else '', 'fecha_ultima': fechas[-1] if fechas else '',
                  'caratula': max((d['caratula'] for d in docs), key=len)[:200],
                  'expediente_ministerial': ';'.join(sorted(set(d['_minis'] for d in docs if d['_minis']))),
                  'casos_relacionados': ';'.join(sorted(rel.get(k, ()))),
                  'ids': ';'.join(d['id'] for d in docs),
                  'origen_clave': ';'.join(sorted(set(d['_origen'] for d in docs)))})
def orden(c):
    p = c['caso'].split(' ', 1); n = re.sub(r'\D', '', p[1]) if len(p) > 1 else ''
    return (p[0], int(n) if n and p[0] in TIPO_SIGLA.values() else 0, c['caso'])
casos.sort(key=orden)
os.makedirs(OUT, exist_ok=True)
with open(f'{OUT}/casos.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(casos[0])); w.writeheader(); w.writerows(casos)
with open(f'{OUT}/documentos_caso.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['id', 'tipo', 'caso', 'expediente_documento', 'origen', 'expediente_ministerial', 'expediente_citado_en_fallo'])
    for a in r: w.writerow([a['id'], a['tipo'], a['_caso'], a['_exp'], a['_origen'], a['_minis'], a['_ref']])
c = collections.Counter(x['materia'] for x in casos)
d = collections.Counter(); [d.update({x['materia']: x['n_documentos']}) for x in casos]
for m, n in c.most_common(): print(f'{m}: {n} casos, {d[m]} documentos')
print('documentos:', len(r), 'casos:', len(casos))
print('origen:', collections.Counter(a['_origen'] for a in r))
