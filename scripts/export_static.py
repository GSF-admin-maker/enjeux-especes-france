"""Exporte l'application en site statique (dossier docs/) pour GitHub Pages ou tout hébergeur de fichiers.

    python scripts/export_static.py

Produit :
  docs/index.html, app.js, scoring.js, style.css   (copiés depuis static/, mode statique activé)
  docs/data/taxa.json                              (même contenu que /api/taxa)
  docs/data/docs.json                              (textes de référence : citation + URL)
  docs/data/d/<n>.json                             (statuts détaillés, 256 paquets : cd_ref % 256)
  docs/data/noms.json                              (tous les noms, synonymes compris, pour « coller ma liste »)
Aucune dépendance hors bibliothèque standard.
"""
import json, os, shutil, sqlite3, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from server import build_cache, build_noms, TYPE_ORDER  # même format que l'API locale

DB = os.path.join(ROOT, 'data', 'especes.db')
OUT = os.path.join(ROOT, 'docs')
BUCKETS = 256


def main():
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, 'data', 'd'))
    meta, raw, _ = build_cache(con)
    with open(os.path.join(OUT, 'data', 'taxa.json'), 'wb') as f:
        f.write(raw)

    noms, _ = build_noms(con)
    with open(os.path.join(OUT, 'data', 'noms.json'), 'wb') as f:
        f.write(noms)
    docs = {r['cd_doc']: i for i, r in enumerate(con.execute('SELECT cd_doc FROM document ORDER BY cd_doc'))}
    doc_list = [[r['citation'], r['url']] for r in con.execute('SELECT citation, url FROM document ORDER BY cd_doc')]
    with open(os.path.join(OUT, 'data', 'docs.json'), 'w', encoding='utf-8') as f:
        json.dump(doc_list, f, ensure_ascii=False, separators=(',', ':'))

    type_lib = {r['type']: r['type_lib'] for r in con.execute('SELECT DISTINCT type, type_lib FROM statut')}
    buckets = [dict() for _ in range(BUCKETS)]
    for r in con.execute('SELECT cd_ref, type, code, libelle_complet, remarque, territoire, cd_doc FROM statut'):
        buckets[r['cd_ref'] % BUCKETS].setdefault(r['cd_ref'], []).append(
            [r['type'], r['libelle_complet'], r['remarque'], r['territoire'], docs.get(r['cd_doc'], -1), r['code']])
    for i, b in enumerate(buckets):
        for v in b.values():
            v.sort(key=lambda s: (TYPE_ORDER.index(s[0]) if s[0] in TYPE_ORDER else 99, s[3] or ''))
        with open(os.path.join(OUT, 'data', 'd', f'{i}.json'), 'w', encoding='utf-8') as f:
            json.dump(b, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(OUT, 'data', 'types.json'), 'w', encoding='utf-8') as f:
        json.dump(type_lib, f, ensure_ascii=False)

    for name in ['app.js', 'scoring.js', 'style.css']:
        shutil.copy(os.path.join(ROOT, 'static', name), os.path.join(OUT, name))
    html = open(os.path.join(ROOT, 'static', 'index.html'), encoding='utf-8').read()
    html = html.replace('<html lang="fr">', '<html lang="fr" data-static="1">', 1)
    with open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(html)
    open(os.path.join(OUT, '.nojekyll'), 'w').close()   # GitHub Pages : servir les fichiers tels quels
    size = sum(os.path.getsize(os.path.join(d, x)) for d, _, fs in os.walk(OUT) for x in fs)
    print(f'Site statique : {OUT} ({size/1e6:.1f} Mo, {meta["n_taxons"]} taxons)')


if __name__ == '__main__':
    main()
