"""Construit data/especes.db à partir des fichiers officiels INPN (TAXREF + BDC-Statuts).

    python scripts/build_db.py --bdc <bdc_XX_01.csv> --taxref <TAXREFvXX.txt>

Périmètre (décision du 08/12/2026) : TOUTES les espèces et taxons infraspécifiques valides de TAXREF
présents en France métropolitaine (statut FR = P, E, S, C, I, J, M ou B), avec tous leurs synonymes,
et tous leurs statuts applicables en métropole (État, territoire métropolitain, régions, anciennes
régions, départements), plus les listes rouges européenne et mondiale. L'outre-mer est exclu.
Nécessite pandas.
"""
import argparse, html, json, os, re, sqlite3, sys, time
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from territoires import territoire, hierarchie, NOUVELLES, ANCIENNES, DEPARTEMENTS  # noqa: E402

PRESENT = {'P', 'E', 'S', 'C', 'I', 'J', 'M', 'B'}
PRES_LIB = {'P': 'Présent', 'E': 'Endémique', 'S': 'Subendémique', 'C': 'Cryptogène', 'I': 'Introduit',
            'J': 'Introduit envahissant', 'M': 'Introduit non établi', 'B': 'Occasionnel'}
RANGS = {'ES', 'SSES', 'VAR', 'SVAR', 'FO', 'SSFO', 'RACE', 'CAR', 'NAT', 'AGES', 'MO', 'CVAR', 'HYB', 'LIN', 'CLO'}
TYPES = ['LRM', 'LRE', 'LRN', 'LRR', 'PN', 'PR', 'PD', 'DH', 'DO', 'PNA', 'exPNA', 'ZDET', 'BERN', 'BONN', 'BARC', 'OSPAR',
         'REGL', 'REGLSO', 'REGLII', 'REGLLUTTE', 'SENSNAT', 'SENSREG', 'SENSDEP']


def libelle_court(t, code, label, rq):
    if t.startswith('LR'):
        return code
    if t == 'ZDET':
        return 'Déterminante ZNIEFF'
    if t == 'PNA':
        return 'PNA en cours'
    if t == 'exPNA':
        return 'PNA terminé'
    if t.startswith('SENS'):
        return code
    court = label.rsplit(' : ', 1)[-1].strip() if ' : ' in label else label.strip()
    court = 'Article 1' if court == 'Article 1er' else court
    if t == 'DH' and 'prioritaire' in (rq or '').lower():
        court += ' prioritaire'
    if t == 'DO':
        court += ' (Directive Oiseaux)'
    return court


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s or ''))).strip()


def complements(df, tx, keep, chemin):
    """Ajoute les statuts de sources_complementaires/complements.csv et retire les statuts BDC qu'ils remplacent.
    remplace = « taxon » : mêmes taxon, type et territoire ; « liste » : toute la liste BDC de même type et même code."""
    vide = pd.DataFrame(columns=['cd_doc', 'citation', 'url'])
    if not chemin or not os.path.exists(chemin):
        print('Sources complémentaires : aucune'); return df, vide
    sc = pd.read_csv(chemin, dtype=str, keep_default_na=False)
    ref = dict(zip(tx.CD_NOM, tx.CD_REF))
    sc['CD_REF'] = sc.cd_nom.map(ref)
    sc = sc[sc.CD_REF.isin(keep)].copy()
    n0 = len(df)
    for typ, code in sc[sc.remplace == 'liste'][['type', 'code']].drop_duplicates().itertuples(index=False):
        df = df[~((df.CD_TYPE_STATUT == typ) & (df.CODE_STATUT == code))]
    cles = set(zip(sc[sc.remplace == 'taxon'].CD_REF, sc[sc.remplace == 'taxon'].type, sc[sc.remplace == 'taxon'].territoire))
    df = df[[k not in cles for k in zip(df.CD_REF, df.CD_TYPE_STATUT, df.territoire)]]
    retires = n0 - len(df)
    docs = sc[['liste', 'source', 'url']].drop_duplicates('liste').reset_index(drop=True)
    docs['cd_doc'] = ['SC%02d' % i for i in range(len(docs))]
    num = dict(zip(docs.liste, docs.cd_doc))
    lib = {'LRN': 'Liste rouge nationale', 'LRR': 'Liste rouge régionale', 'REGLSO': 'Réglementation sans objet'}
    add = pd.DataFrame({'CD_REF': sc.CD_REF, 'CD_NOM': sc.cd_nom, 'CD_TYPE_STATUT': sc.type, 'LB_TYPE_STATUT': sc.type.map(lib).fillna(sc.type),
                        'CODE_STATUT': sc.code, 'LABEL_STATUT': sc.liste, 'RQ_STATUT': 'Source complémentaire : ' + sc.liste,
                        'niveau': sc.niveau, 'territoire': sc.territoire, 'CD_DOC': sc.liste.map(num),
                        'libelle': [c if t.startswith('LR') else 'Annexe Métropole' for t, c in zip(sc.type, sc.code)]})
    add = add.drop_duplicates(['CD_REF', 'CD_TYPE_STATUT', 'CODE_STATUT', 'territoire', 'CD_DOC'])
    df = pd.concat([df, add], ignore_index=True)
    docs_out = pd.DataFrame({'cd_doc': docs.cd_doc, 'citation': docs.source + ' — ' + docs.liste, 'url': docs.url})
    print(f'Sources complémentaires : {len(add):,} statuts ajoutés, {retires:,} statuts BDC remplacés ({len(docs)} listes)')
    return df, docs_out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bdc', required=True); ap.add_argument('--taxref', required=True)
    ap.add_argument('--out', default=os.path.join(os.path.dirname(__file__), '..', 'data', 'especes.db'))
    ap.add_argument('--version', default='', help='libellé de version des sources (ex. "BDC v18 / TAXREF v18")')
    ap.add_argument('--complements', default=os.path.join(os.path.dirname(__file__), '..', 'sources_complementaires', 'complements.csv'),
                    help='statuts issus de sources officielles hors BDC (vide = aucun)')
    ap.add_argument('--annee', default='', help="année de référence pour les PNA échus (défaut : année en cours)")
    ap.add_argument('--extrait-taxref', default='', help="écrit aussi l'extrait TAXREF utile (taxons de métropole + synonymes) en .tsv.gz")
    a = ap.parse_args(); t0 = time.time()

    # ---------- TAXREF : taxons présents en métropole + synonymes ----------
    tx = pd.read_csv(a.taxref, sep='\t', dtype=str, keep_default_na=False,
                     usecols=['CD_NOM', 'CD_REF', 'RANG', 'LB_NOM', 'LB_AUTEUR', 'NOM_VERN', 'REGNE', 'CLASSE', 'ORDRE', 'FAMILLE',
                              'GROUP1_INPN', 'GROUP2_INPN', 'FR'])
    val = tx[(tx.CD_NOM == tx.CD_REF) & tx.FR.isin(PRESENT) & tx.RANG.isin(RANGS)].copy()
    keep = set(val.CD_REF)
    noms = tx[tx.CD_REF.isin(keep)][['LB_NOM', 'CD_NOM', 'CD_REF']].copy()
    noms['valide'] = (noms.CD_NOM == noms.CD_REF).astype(int)
    print(f'TAXREF : {len(val):,} taxons présents en métropole, {len(noms):,} noms (avec synonymes) ({time.time()-t0:.0f} s)')
    if a.extrait_taxref:   # extrait versionné dans le dépôt : sert quand taxref.mnhn.fr refuse l'accès depuis GitHub Actions
        tx[tx.CD_REF.isin(keep)].sort_values(['CD_REF', 'CD_NOM']).to_csv(a.extrait_taxref, sep='\t', index=False, compression={'method': 'gzip', 'mtime': 0})
        print(f'Extrait TAXREF : {a.extrait_taxref} ({os.path.getsize(a.extrait_taxref)/1e6:.1f} Mo)')

    # ---------- BDC-Statuts ----------
    cols = ['CD_REF', 'CD_NOM', 'CD_TYPE_STATUT', 'LB_TYPE_STATUT', 'CODE_STATUT', 'LABEL_STATUT', 'RQ_STATUT', 'CD_SIG', 'CD_DOC',
            'LB_ADM_TR', 'NIVEAU_ADMIN', 'FULL_CITATION', 'DOC_URL']
    df = pd.read_csv(a.bdc, dtype=str, usecols=cols, keep_default_na=False)   # "NA" (Non applicable) doit rester "NA"
    df = df[df.CD_TYPE_STATUT.isin(TYPES) & df.CD_REF.isin(keep)].copy()
    terr = [territoire(s, n) for s, n in zip(df.CD_SIG, df.NIVEAU_ADMIN)]
    df['niveau'] = [t[0] if t else None for t in terr]
    df['territoire'] = [t[1] if t else None for t in terr]
    df = df[df.niveau.notna()]
    # LRN : seule la liste de France métropolitaine
    df = df[~((df.CD_TYPE_STATUT == 'LRN') & (df.niveau != 'nat'))]
    df['libelle'] = [libelle_court(t, c, l, r) for t, c, l, r in zip(df.CD_TYPE_STATUT, df.CODE_STATUT, df.LABEL_STATUT, df.RQ_STATUT)]
    df = df.drop_duplicates(['CD_REF', 'CD_TYPE_STATUT', 'CODE_STATUT', 'territoire', 'RQ_STATUT', 'CD_DOC'])
    print(f'BDC : {len(df):,} statuts applicables en métropole ({time.time()-t0:.0f} s)')

    # PNA dont la période est échue (ex. « 2016-2025 » alors que l'année en cours est 2026) : la BDC les garde « en cours »
    annee = int(a.annee or time.strftime('%Y'))
    fin = df.RQ_STATUT.str.extract(r'^\s*(?:19|20)\d\d\s*-\s*((?:19|20)\d\d)')[0]
    echu = (df.CD_TYPE_STATUT == 'PNA') & fin.notna() & (fin.fillna('9999').astype(int) < annee)
    df.loc[echu, 'CD_TYPE_STATUT'] = 'exPNA'; df.loc[echu, 'LB_TYPE_STATUT'] = 'Plan national terminé'; df.loc[echu, 'libelle'] = 'PNA terminé'
    print(f'PNA échus avant {annee} reclassés « terminé » : {int(echu.sum())} statuts')

    # Sources complémentaires (sources_complementaires/complements.csv, préparé par importer_sources.py)
    df, docs_sc = complements(df, tx, keep, a.complements)

    # ---------- écriture ----------
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    if os.path.exists(a.out):
        os.remove(a.out)
    con = sqlite3.connect(a.out)
    taxon = pd.DataFrame({'cd_ref': val.CD_REF.astype(int), 'nom': val.LB_NOM, 'auteur': val.LB_AUTEUR, 'vern': val.NOM_VERN,
                          'rang': val.RANG, 'regne': val.REGNE, 'classe': val.CLASSE, 'ordre': val.ORDRE, 'famille': val.FAMILLE,
                          'groupe1': val.GROUP1_INPN, 'groupe': val.GROUP2_INPN.replace('', 'Autres'),
                          'presence': val.FR.map(PRES_LIB)})
    taxon.sort_values(['groupe', 'nom']).to_sql('taxon', con, index=False)
    noms.columns = ['nom', 'cd_nom', 'cd_ref', 'valide']
    noms[['cd_nom', 'cd_ref']] = noms[['cd_nom', 'cd_ref']].astype(int)
    noms.sort_values(['valide', 'nom'], ascending=[False, True]).to_sql('nom', con, index=False)
    st = pd.DataFrame({'cd_ref': df.CD_REF.astype(int), 'cd_nom': df.CD_NOM.astype(int), 'type': df.CD_TYPE_STATUT, 'type_lib': df.LB_TYPE_STATUT,
                       'code': df.CODE_STATUT, 'libelle': df.libelle, 'libelle_complet': df.LABEL_STATUT, 'remarque': df.RQ_STATUT.map(clean),
                       'niveau': df.niveau, 'territoire': df.territoire, 'cd_doc': df.CD_DOC})
    st.to_sql('statut', con, index=False)
    docs = df[(df.CD_DOC != '') & ~df.CD_DOC.str.startswith('SC')].groupby('CD_DOC')[['FULL_CITATION', 'DOC_URL']].first().reset_index()
    docs.columns = ['cd_doc', 'citation', 'url']
    docs['citation'] = docs.citation.map(clean)
    docs = pd.concat([docs, docs_sc], ignore_index=True)
    docs.to_sql('document', con, index=False)
    rows = [(dep, anc, nouv) for dep, anc, nouv in hierarchie()]
    pd.DataFrame(rows, columns=['departement', 'ancienne_region', 'region']).to_sql('territoire', con, index=False)
    con.executescript('''
      CREATE UNIQUE INDEX ix_taxon ON taxon(cd_ref);
      CREATE INDEX ix_nom ON nom(nom);
      CREATE INDEX ix_statut ON statut(cd_ref);
      CREATE INDEX ix_statut_type ON statut(type);
      CREATE UNIQUE INDEX ix_doc ON document(cd_doc);
      CREATE TABLE meta(cle TEXT PRIMARY KEY, valeur TEXT);''')
    meta = {'version_sources': a.version or f'{os.path.basename(a.bdc)} / {os.path.basename(a.taxref)}',
            'construit_le': time.strftime('%d/%m/%Y'), 'n_taxons': int(len(taxon)), 'n_statuts': int(len(st)),
            'regions': list(NOUVELLES.values()), 'anciennes_regions': [v[0] for v in ANCIENNES.values()],
            'departements': [v[0] for v in DEPARTEMENTS.values()]}
    con.executemany('INSERT INTO meta VALUES (?,?)', [(k, json.dumps(v, ensure_ascii=False)) for k, v in meta.items()])
    con.commit(); con.execute('VACUUM'); con.close()
    print(f'OK : {a.out} ({os.path.getsize(a.out)/1e6:.0f} Mo, {len(taxon):,} taxons, {len(st):,} statuts, {time.time()-t0:.0f} s)')


if __name__ == '__main__':
    main()
