"""Enjeux espèces France — serveur local (bibliothèque standard Python uniquement).

    python server.py            -> ouvre http://127.0.0.1:8765 dans le navigateur
    python server.py --port 9000 --no-browser
"""
import argparse, gzip, json, os, pathlib, sqlite3, sys, threading, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, unquote

ROOT = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(ROOT, 'data', 'especes.db')
STATIC = os.path.join(ROOT, 'static')
XLSX = os.path.join(ROOT, 'data', 'BD_Statuts_France.xlsx')
TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
         '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon', '.json': 'application/json; charset=utf-8'}
TYPE_ORDER = ['LRM', 'LRE', 'LRN', 'LRR', 'PN', 'PR', 'PD', 'DH', 'DO', 'PNA', 'exPNA', 'ZDET', 'REGLSO', 'REGL', 'REGLII', 'REGLLUTTE', 'BERN', 'BONN', 'BARC', 'OSPAR', 'SENSNAT', 'SENSREG', 'SENSDEP']


def connect():
    con = sqlite3.connect(pathlib.Path(DB).resolve().as_uri() + '?mode=ro', uri=True, check_same_thread=False)  # URI compatible Windows
    con.row_factory = sqlite3.Row
    return con


LR_ORDER = {'CR': 5, 'CR*': 5, 'EN': 4, 'VU': 3, 'NT': 2, 'LC': 1, 'DD': 0.5, 'NA': 0.2, 'NE': 0.1, 'RE': 0.3}
DH_ORDER = ['Annexe II prioritaire', 'Annexe II', 'Annexe IV', 'Annexe V']
ROMAN = {'CDH2': 'II', 'CDH4': 'IV', 'CDH5': 'V'}
DOC = {'CDO1': 'I', 'CDO21': 'II/1', 'CDO22': 'II/2', 'CDO31': 'III/1', 'CDO32': 'III/2'}


def _worst(a, b):
    return b if LR_ORDER.get(b, 0) > LR_ORDER.get(a, 0) else a


def _pn_rank(lib):
    for i, a in enumerate(['Article 1', 'Article 2', 'Article 3']):
        if lib.startswith(a):
            return 0
    return 1 if lib.startswith('Article 4') else 2


def build_cache(con):
    """Liste compacte de tous les taxons (format décrit en tête de static/scoring.js)."""
    meta = {r['cle']: json.loads(r['valeur']) for r in con.execute('SELECT cle, valeur FROM meta')}
    terr = []  # [nom, niveau, index nouvelle région, index ancienne région]
    idx = {}
    for r in meta['regions']:
        idx[('reg', r)] = len(terr); terr.append([r, 'reg', len(terr), None])
    anc2reg = {}; dep2 = {}
    for row in con.execute('SELECT departement, ancienne_region, region FROM territoire'):
        anc2reg[row['ancienne_region']] = row['region']; dep2[row['departement']] = (row['ancienne_region'], row['region'])
    for a in meta['anciennes_regions']:
        idx[('anc', a)] = len(terr); terr.append([a, 'anc', idx[('reg', anc2reg[a])], None])
        terr[-1][3] = idx[('anc', a)]
    for d in meta['departements']:
        a, r = dep2[d]
        idx[('dep', d)] = len(terr); terr.append([d, 'dep', idx[('reg', r)], idx[('anc', a)]])
    meta['territoires'] = terr
    groups = [g for (g,) in con.execute('SELECT DISTINCT groupe FROM taxon ORDER BY groupe')]
    meta['groups'] = groups; gi = {g: i for i, g in enumerate(groups)}

    agg = {}
    def A(cd):
        a = agg.get(cd)
        if a is None:
            a = agg[cd] = {'lrm': '', 'lre': '', 'lrn': '', 'pn': '', 'dh': '', 'dhall': set(), 'do': set(), 'pna': 0, 'cnpn': 0,
                           'bern': set(), 'bonn': set(), 't': {}, 'pnatxt': ''}
        return a
    for r in con.execute('SELECT cd_ref, type, code, libelle, remarque, niveau, territoire FROM statut'):
        t, cd = r['type'], r['cd_ref']; a = A(cd)
        if t == 'LRM': a['lrm'] = _worst(a['lrm'], r['code'])
        elif t == 'LRE': a['lre'] = _worst(a['lre'], r['code'])
        elif t == 'LRN': a['lrn'] = _worst(a['lrn'], r['code'])
        elif t == 'PN' and r['niveau'] == 'nat':
            if not a['pn'] or _pn_rank(r['libelle']) < _pn_rank(a['pn']): a['pn'] = r['libelle']
        elif t == 'DH':
            a['dhall'].add(ROMAN.get(r['code'], r['code']))
            if not a['dh'] or DH_ORDER.index(r['libelle']) < DH_ORDER.index(a['dh']): a['dh'] = r['libelle']
        elif t == 'DO': a['do'].add(DOC.get(r['code'], r['code']))
        elif t == 'PNA':
            a['pna'] = 1; a['pnatxt'] = 'PNA en cours' + (f" ({r['remarque']})" if r['remarque'] else '')
        elif t == 'exPNA' and a['pna'] != 1:
            a['pna'] = 2; a['pnatxt'] = 'PNA terminé' + (f" ({r['remarque']})" if r['remarque'] else '')
        elif t == 'REGLSO' and r['code'] == 'CNPN1': a['cnpn'] = 1
        elif t == 'BERN': a['bern'].add(r['code'].replace('IBE', ''))
        elif t == 'BONN': a['bonn'].add(r['code'].replace('IBO', ''))
        elif t in ('LRR', 'PR', 'PD', 'ZDET') and r['niveau'] in ('reg', 'anc', 'dep'):
            ti = idx.get((r['niveau'], r['territoire']))
            if ti is None: continue
            k = {'LRR': 0, 'PR': 1, 'PD': 2, 'ZDET': 3}[t]
            cur = a['t'].get((ti, k))
            if k == 0: a['t'][(ti, k)] = _worst(cur or '', r['code'])
            elif cur is None: a['t'][(ti, k)] = r['libelle'] if k in (1, 2) else 1
    rows = [meta]
    for t in con.execute('SELECT * FROM taxon ORDER BY groupe, nom'):
        a = agg.get(t['cd_ref'])
        if a is None:
            rows.append([t['cd_ref'], t['nom'], t['auteur'], t['vern'], gi[t['groupe']], t['famille'], t['presence'],
                         '', '', '', '', '', '', '', 0, 0, '', '', [], '']); continue
        flat = []
        for (ti, k), v in sorted(a['t'].items()):
            flat += [ti, k, v]
        rows.append([t['cd_ref'], t['nom'], t['auteur'], t['vern'], gi[t['groupe']], t['famille'], t['presence'],
                     a['lrm'], a['lre'], a['lrn'], a['pn'], a['dh'], ', '.join(sorted(a['dhall'], key=['II', 'IV', 'V'].index)),
                     ', '.join(sorted(a['do'])), a['pna'], a['cnpn'], ', '.join(sorted(a['bern'])), ', '.join(sorted(a['bonn'])), flat, a['pnatxt']])
    raw = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return meta, raw, gzip.compress(raw, 6)


def build_noms(con):
    """Tous les noms (valides puis synonymes) -> cd_ref, pour reconnaître une liste d'inventaire."""
    rows = [[r[0], r[1]] for r in con.execute('SELECT nom, cd_ref FROM nom ORDER BY valide DESC, nom')]
    raw = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return raw, gzip.compress(raw, 6)


def taxon_detail(con, cd):
    t = con.execute('SELECT * FROM taxon WHERE cd_ref=?', (cd,)).fetchone()
    if not t:
        return None
    st = [dict(r) for r in con.execute(
        'SELECT s.type, s.type_lib, s.code, s.libelle, s.libelle_complet, s.remarque, s.territoire AS lieu, s.niveau, d.citation, d.url '
        'FROM statut s LEFT JOIN document d ON d.cd_doc = s.cd_doc WHERE s.cd_ref=?', (cd,))]
    st.sort(key=lambda s: (TYPE_ORDER.index(s['type']) if s['type'] in TYPE_ORDER else 99, s['lieu'] or ''))
    return {'taxon': dict(t), 'statuts': st}


class Handler(BaseHTTPRequestHandler):
    server_version = 'EnjeuxEspeces/1.0'

    def log_message(self, fmt, *args):  # console silencieuse sauf erreurs
        if args and str(args[1]).startswith(('4', '5')):
            sys.stderr.write('%s - %s\n' % (self.address_string(), fmt % args))

    def send(self, code, body, ctype='application/json; charset=utf-8', gz=False):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-cache')
        if gz:
            self.send_header('Content-Encoding', 'gzip')
        self.end_headers()
        self.wfile.write(body)

    def json(self, obj, code=200):
        self.send(code, json.dumps(obj, ensure_ascii=False).encode('utf-8'))

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        app = self.server.app
        if path == '/api/taxa':
            if 'gzip' in self.headers.get('Accept-Encoding', ''):
                return self.send(200, app['gz'], gz=True)
            return self.send(200, app['raw'])
        if path == '/api/noms':
            return self.send(200, app['noms_gz'], gz=True) if 'gzip' in self.headers.get('Accept-Encoding', '') else self.send(200, app['noms'])
        if path == '/api/meta':
            return self.json(app['meta'])
        if path.startswith('/api/taxon/'):
            try:
                cd = int(path.rsplit('/', 1)[1])
            except ValueError:
                return self.json({'erreur': 'CD_REF invalide'}, 400)
            with app['lock']:
                d = taxon_detail(app['con'], cd)
            return self.json(d) if d else self.json({'erreur': 'Taxon introuvable'}, 404)
        if path.startswith('/api/'):
            return self.json({'erreur': 'Route inconnue'}, 404)
        if path == '/BD_Statuts_France.xlsx' and os.path.exists(XLSX):
            with open(XLSX, 'rb') as fh:
                return self.send(200, fh.read(), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        f = os.path.normpath(os.path.join(STATIC, (path.lstrip('/') or 'index.html')))
        if not f.startswith(STATIC) or not os.path.isfile(f):
            f = os.path.join(STATIC, 'index.html')
        with open(f, 'rb') as fh:
            self.send(200, fh.read(), TYPES.get(os.path.splitext(f)[1], 'application/octet-stream'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--no-browser', action='store_true')
    a = ap.parse_args()
    if not os.path.exists(DB):
        sys.exit("Base introuvable : data/especes.db. Lancez d'abord scripts/build_db.py (voir README.md).")
    con = connect()
    meta, raw, gz = build_cache(con)
    noms, noms_gz = build_noms(con)
    srv = None
    for port in range(a.port, a.port + 20):
        try:
            srv = ThreadingHTTPServer(('127.0.0.1', port), Handler); break
        except OSError:
            continue
    if not srv:
        sys.exit('Aucun port libre trouvé.')
    srv.app = {'con': con, 'meta': meta, 'raw': raw, 'gz': gz, 'noms': noms, 'noms_gz': noms_gz, 'lock': threading.Lock()}
    url = f'http://127.0.0.1:{srv.server_address[1]}/'
    print(f"Enjeux espèces France — {meta['n_taxons']} taxons — {url}\nFermez cette fenêtre (ou Ctrl+C) pour arrêter.")
    if not a.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
