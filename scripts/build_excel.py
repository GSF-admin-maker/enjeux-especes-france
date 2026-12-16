"""Génère le classeur BD_Statuts_France.xlsx au format du fichier de référence BD_Statuts (amphibiens),
étendu à TOUTES les espèces présentes en France métropolitaine.

    python scripts/build_excel.py [--out data/BD_Statuts_France.xlsx] [--lignes 500]

Mêmes onglets et mêmes colonnes que le classeur de référence : Accueil, Formulaire, Statuts, Tableau, Base,
Calcul_Enjeu, Enjeu. Toutes les formules sont reprises, avec les corrections documentées dans CLAUDE.md
(repérées par « CORRIGÉ » ci-dessous). Aucune macro : les colonnes « OUI » se règlent par liste déroulante.
Nécessite xlsxwriter (pip install xlsxwriter).
"""
import argparse, json, os, re, sqlite3, sys, time, unicodedata
import xlsxwriter
from xlsxwriter.utility import xl_col_to_name as COL, xl_cell_to_rowcol

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from territoires import NOUVELLES, ANCIENNES, DEPARTEMENTS, NAT_ETAT, NAT_TERR  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LR_ORDER = {'CR': 5, 'CR*': 5, 'EN': 4, 'VU': 3, 'NT': 2, 'LC': 1, 'DD': 0.5, 'NA': 0.2, 'NE': 0.1, 'RE': 0.3}
DH_ORDER = ['Annexe II prioritaire', 'Annexe II', 'Annexe IV', 'Annexe V']
ABREV = {'reg': 'anc_reg_', 'anc': 'dept_'}


def c(ref):  # 'L' -> index de colonne
    return xl_cell_to_rowcol(ref + '1')[1]


def ascii_name(prefix, nom, n):
    s = unicodedata.normalize('NFD', nom.title())
    return prefix + ''.join(ch for ch in s if ch.isascii() and ch.isalpha())[:n]


def worst(a, b):
    return b if LR_ORDER.get(b, 0) > LR_ORDER.get(a, 0) else a


def collect(con):
    """Prépare les blocs de l'onglet Base (listes de lignes)."""
    q = lambda sql, *a: con.execute(sql, a).fetchall()
    B = {}
    # Noms (valides puis synonymes)
    art = re.compile(r"\s*\((?:Le|La|Les|L'|L’)\)")
    tax = {r[0]: (r[0], r[1], art.sub('', r[2] or '').strip(), r[3], r[4]) for r in q('SELECT cd_ref, nom, vern, groupe, famille FROM taxon')}
    B['noms'] = [[n, cr, cn, tax[cr][2], tax[cr][3], tax[cr][4]] for n, cn, cr in q('SELECT nom, cd_nom, cd_ref FROM nom ORDER BY valide DESC, nom')]

    def per_taxon(types, niveau=None):
        sql = 'SELECT cd_ref, type, code, libelle, remarque, territoire, niveau, cd_doc FROM statut WHERE type IN (%s)' % ','.join('?' * len(types))
        rows = q(sql, *types)
        return [r for r in rows if niveau is None or r[6] in niveau]

    # LRN (pire statut), LRE, LRM
    for key, t in [('lrn', 'LRN'), ('lre', 'LRE'), ('lrm', 'LRM')]:
        d = {}
        for r in per_taxon([t]):
            d[r[0]] = worst(d.get(r[0], ''), r[2])
        B[key] = sorted(d.items())
    # Protection nationale : meilleur article (1-3 > 4 > autres) + conditions
    def pn_rank(lib):
        return 0 if lib.startswith(('Article 1', 'Article 2', 'Article 3')) else 1 if lib.startswith('Article 4') else 2
    d = {}
    for r in per_taxon(['PN'], {'nat'}):
        cur = d.get(r[0])
        if cur is None or pn_rank(r[3]) < pn_rank(cur[0]):
            d[r[0]] = [r[3], r[4]]
    B['pn'] = [[k, v[0], v[1]] for k, v in sorted(d.items())]
    # Directives : meilleure annexe DH, sinon DO ; conditions = toutes les annexes
    d = {}
    for r in per_taxon(['DH', 'DO']):
        e = d.setdefault(r[0], {'best': '', 'all': [], 'all_lib': []})
        lib = r[3]
        e['all_lib'].append(lib)
        e['all'].append(lib + (f' ({r[4]})' if r[4] and r[1] == 'DH' and 'prioritaire' not in lib else ''))
        rank = lambda x: DH_ORDER.index(x) if x in DH_ORDER else (1.5 if x.startswith('Annexe I (') else 9)
        if not e['best'] or rank(lib) < rank(e['best']):
            e['best'] = lib
    def dir_texte(libs):
        dh = sorted({x.replace('Annexe ', '') for x in libs if x in DH_ORDER}, key=lambda a: ['II prioritaire', 'II', 'IV', 'V'].index(a))
        if 'II prioritaire' in dh and 'II' in dh: dh.remove('II')
        do = sorted({x.replace('Annexe ', '').replace(' (Directive Oiseaux)', '') for x in libs if '(Directive Oiseaux)' in x})
        out = []
        if dh: out.append(('Annexes ' + ', '.join(dh[:-1]) + ' et ' + dh[-1]) if len(dh) > 1 else 'Annexe ' + dh[0])
        if do: out.append('DO Annexe ' + ', '.join(do))
        return ' / '.join(out)
    B['dir'] = [[k, v['best'], dir_texte(v['all_lib'])] for k, v in sorted(d.items())]
    # PNA
    d = {}
    for r in per_taxon(['PNA', 'exPNA']):
        e = d.setdefault(r[0], ['', ''])
        txt = r[3] + (f' ({r[4]})' if r[4] else '')
        e[0 if r[1] == 'PNA' else 1] = txt
    B['pna'] = [[k] + v for k, v in sorted(d.items())]

    def keyed(types, niveaux, agg='first'):
        out = {}
        for r in per_taxon(types, niveaux):
            k = f'{r[0]}_{r[5]}'
            if k in out:
                if agg == 'worst':
                    out[k][3] = worst(out[k][3], r[2])
                elif r[3] not in out[k][3]:
                    out[k][3] += ' ; ' + r[3]
                continue
            out[k] = [k, r[0], r[5], r[2] if agg == 'worst' else r[3], r[4], r[7]]
        return sorted(out.values(), key=lambda x: (x[1], x[2]))
    B['znieff'] = keyed(['ZDET'], {'reg', 'anc', 'dep'})
    B['lrr'] = keyed(['LRR'], {'reg', 'anc'}, agg='worst')
    B['pr'] = keyed(['PR'], {'reg', 'anc'})
    B['pd'] = keyed(['PD'], {'dep'})
    docs = dict(q('SELECT cd_doc, citation FROM document'))
    B['regl'] = [x[:5] + [docs.get(x[5], '')] for x in keyed(['REGL'], {'nat', 'reg', 'anc', 'dep'})]
    B['autres'] = [x[:5] + [docs.get(x[5], '')] for x in keyed(['REGLSO', 'REGLII', 'REGLLUTTE'], {'nat', 'reg', 'anc', 'dep'})]
    B['sensdep'] = keyed(['SENSDEP'], {'dep'})
    B['sensreg'] = keyed(['SENSREG'], {'reg', 'anc'})
    # CNPN : par nom (tous les noms du taxon, synonymes compris)
    cnpn = {r[0] for r in per_taxon(['REGLSO']) if r[2] == 'CNPN1'}
    B['cnpn'] = [[n, 'CNPN'] for n, cn, cr in q('SELECT nom, cd_nom, cd_ref FROM nom ORDER BY valide DESC, nom') if cr in cnpn]
    # Conventions (toutes annexes regroupées)
    for key, t, pref in [('barc', 'BARC', 'AIBA'), ('bern', 'BERN', 'IBE'), ('bonn', 'BONN', 'IBO'), ('ospar', 'OSPAR', 'IOS'), ('sensnat', 'SENSNAT', '')]:
        d = {}
        for r in per_taxon([t]):
            e = d.setdefault(r[0], [[], []])
            if r[3] not in e[0]: e[0].append(r[3])
            if r[4] and r[4] not in e[1]: e[1].append(r[4])
        B[key] = [[k, ' ; '.join(v[0]), ' ; '.join(v[1])] for k, v in sorted(d.items())]
    return B


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.path.join(ROOT, 'data', 'especes.db'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'data', 'BD_Statuts_France.xlsx'))
    ap.add_argument('--lignes', type=int, default=500, help="nombre de lignes du formulaire (espèces saisies)")
    ap.add_argument('--exemple', nargs='*', default=[], help='noms à pré-remplir dans le formulaire (tests)')
    a = ap.parse_args(); t0 = time.time()
    con = sqlite3.connect(a.db)
    meta = {k: json.loads(v) for k, v in con.execute('SELECT cle, valeur FROM meta')}
    B = collect(con)
    print(f'Blocs préparés ({time.time()-t0:.0f} s) : ' + ', '.join(f'{k} {len(v):,}' for k, v in B.items()))
    N = a.lignes
    F1, FL = 5, 5 + N - 1          # lignes du formulaire
    S1, SL = 3, 3 + N - 1          # lignes des onglets Statuts / Calcul_Enjeu
    wb = xlsxwriter.Workbook(a.out, {'constant_memory': True, 'strings_to_numbers': False, 'strings_to_formulas': False})
    wb.set_calc_mode('auto')
    base_font = {'font_name': 'Arial', 'font_size': 10}
    F = lambda **k: wb.add_format({**base_font, **k})
    f_txt, f_b, f_wrap = F(), F(bold=True), F(text_wrap=True, valign='top')
    f_title = F(bold=True, font_size=16, font_color='#1F5C3A', text_wrap=True, align='center', valign='vcenter')
    f_h = F(bold=True, font_color='#FFFFFF', bg_color='#1F5C3A', text_wrap=True, align='center', valign='vcenter', border=1)
    f_h2 = F(bold=True, bg_color='#D9E7DC', text_wrap=True, align='center', valign='vcenter', border=1)
    f_in = F(bg_color='#FFF2CC', font_color='#0000FF', bold=True, border=1)
    f_ok = F(align='center', bg_color='#E2EFDA', border=1)
    f_cell = F(border=1, valign='top')
    f_sci = F(italic=True, border=1)
    f_note = F(font_color='#6B7B70', italic=True, text_wrap=True, valign='top')
    BLOCK_COLORS = ['#E2EFDA', '#FCE4D6', '#DDEBF7', '#FFF2CC', '#EDE7F6', '#E0F2F1', '#FBE9E7', '#F3F3F3']

    # ===================== Accueil =====================
    ws = wb.add_worksheet('Accueil'); ws.hide_gridlines(2); ws.set_column('A:H', 16)
    ws.merge_range('A1:H2', "Formulaire de complétion automatisée des données d'inventaire — toutes espèces de France métropolitaine\n- Mode d'emploi -", f_title)
    txt = [
        ('Objectif :', "L'utilisateur renseigne le nom des espèces et le programme renvoie automatiquement les divers statuts (listes rouges UICN, protections nationale, régionale et départementale, directives européennes, ZNIEFF, PNA, avis du CNPN, conventions, réglementations, sensibilité) ainsi que l'enjeu régional de conservation."),
        ('Descriptif :', "Le classeur reprend la structure du classeur de référence BD_Statuts : « Formulaire » (saisie), « Statuts » (tous les statuts), « Tableau » (tableau prêt à coller dans un rapport Word), « Base » (répertoire des statuts issus des bases de référence de l'INPN : TAXREF et BDC-Statuts), « Calcul_Enjeu » (calcul intermédiaire de l'enjeu) et « Enjeu » (enjeux régionaux évalués par une instance officielle, à compléter si besoin).\n"
                        f"La base couvre {meta['n_taxons']:,} espèces et sous-espèces présentes en France métropolitaine, avec leurs synonymes ({len(B['noms']):,} noms reconnus).".replace(',', ' ')),
        ('Procédure :', "Dans « Formulaire », choisir la nouvelle région, puis l'ancienne région, puis le département (listes déroulantes dépendantes). Coller la liste des noms scientifiques à partir de la cellule A5 (binôme ou trinôme, avec ou sans auteur ; les synonymes TAXREF sont reconnus). Les onglets « Statuts » et « Tableau » se remplissent automatiquement. "
                        f"Le formulaire accepte jusqu'à {N} noms."),
        ('Critères :', "Dans « Statuts », les cases « OUI » au-dessus de chaque statut (colonnes K, N, Q, V, Y) permettent d'exclure un critère du calcul de l'enjeu : passer la case à « NON » dans la liste déroulante. Aucune macro n'est nécessaire."),
        ('Calcul de l’enjeu :', "Note = (protection nationale + régionale + départementale + directives) ÷ 3 + (ZNIEFF + liste rouge France + liste rouge régionale + PNA en cours) ÷ 3. Protection nationale : articles 1 à 3 = 4, autres articles = 3 ; protection régionale ou départementale = 4 ; DH annexe II ou IV = 4, II prioritaire = 5, V = 1, DO annexe I = 4 ; ZNIEFF déterminante = 1 ; listes rouges CR et CR* (présumé disparu) 5, EN 4, VU 3, NT 2 ; PNA en cours = 4. Classes : 0 très faible, ≤ 1 faible, ≤ 2,5 modéré, ≤ 4 fort, > 4 très fort."),
        ('Corrections :', "Par rapport au classeur de référence (amphibiens) : critère ZNIEFF réellement compté (il ne l'était jamais) ; Directive Oiseaux annexe I comptée ; protection nationale article 1 (flore) comptée ; liste rouge et protection régionales : nouvelle région prioritaire, sinon ancienne région (au lieu d'une concaténation) ; seuils de classe sans trou entre 1 et 1,1 ; références cassées réparées (sensibilité régionale)."),
        ('Vérifications :', "Vérifier dans « Formulaire » que tous les noms sont reconnus (colonne C). Un nom non reconnu est absent de TAXREF pour la métropole ou mal orthographié. Vérifier aussi l'enjeu au regard de la situation locale : l'enjeu calculé est un enjeu patrimonial a priori, l'« enjeu local » reste à dire d'expert."),
        ('Sources :', f"INPN / PatriNat — {meta['version_sources']} (https://inpn.mnhn.fr/donnees-outils/referentiels-BDD), données sous Licence Ouverte Etalab 2.0. Sources complémentaires officielles, prioritaires sur la BDC quand elles sont plus récentes : listes rouges régionales de Normandie (ANBDD, dont oiseaux nicheurs 2024, poissons 2025, scarabéides 2026), Liste rouge nationale des reptiles et amphibiens de France hexagonale (UICN, 2026), catégories nationales absentes de la BDC (Sérotine commune, Tarier pâtre), annexe Métropole de l'arrêté du 6 janvier 2020 (avis du CNPN). Les PNA dont la période est échue sont comptés comme terminés. Classeur généré automatiquement le {meta['construit_le']}. Non disponibles dans la BDC-Statuts actuelle : priorité d'action publique nationale, SCAP nationale et régionale (colonnes laissées vides)."),
    ]
    r = 3
    for lab, body in txt:
        ws.write(r, 0, lab, f_b); ws.merge_range(r + 1, 0, r + 1, 7, body, f_wrap); ws.set_row(r + 1, 15 * max(2, len(body) // 105 + 1 + body.count('\n'))); r += 3

    # ===================== Formulaire =====================
    wf = wb.add_worksheet('Formulaire')
    wf.set_column('A:A', 42); wf.set_column('B:B', 42); wf.set_column('C:C', 30)
    wf.write_row(0, 0, ['Nouvelle région', 'Ancienne région', 'Département'], f_h)
    wf.write_row(1, 0, ['Normandie', 'Haute-Normandie', 'Seine-Maritime'], f_in)
    wf.data_validation('A2', {'validate': 'list', 'source': '=Base!$A$3:$A$15'})
    wf.data_validation('B2', {'validate': 'list', 'source': '=INDIRECT(VLOOKUP($A$2,Base!$A$3:$B$15,2,FALSE))'})
    wf.data_validation('C2', {'validate': 'list', 'source': '=INDIRECT(VLOOKUP($B$2,Base!$A$18:$B$39,2,FALSE))'})
    wf.write_row(3, 0, ['Nom scientifique', "Le programme transcrit le nom scientifique renseigné par l'utilisateur",
                        'Le programme vérifie que le nom indiqué est reconnu et indique le CD_NOM'], f_h)
    wf.set_row(3, 45)
    for i in range(F1, FL + 1):
        A = f'A{i}'
        if i - F1 < len(a.exemple):
            wf.write_string(i - 1, 0, a.exemple[i - F1], f_txt)
        # Formule du classeur de référence (retire l'auteur et l'année)
        parse = (f'=TRIM(IF({A}<>"",IF(ISERROR(IF(OR(MID({A},SEARCH(" ",{A},SEARCH(" ",{A})+1)+1,1)="(",EXACT(MID({A},SEARCH(" ",{A},SEARCH(" ",{A})+1)+1,1),UPPER(MID({A},SEARCH(" ",{A},SEARCH(" ",{A})+1)+1,1)))),'
                 f'LEFT({A},SEARCH(" ",{A},SEARCH(" ",{A})+1)),LEFT({A},SEARCH(" ",{A},SEARCH(" ",{A},SEARCH(" ",{A})+1)+1)))),{A},IF(OR(MID({A},SEARCH(" ",{A},SEARCH(" ",{A})+1)+1,1)="(",'
                 f'EXACT(MID({A},SEARCH(" ",{A},SEARCH(" ",{A})+1)+1,1),UPPER(MID({A},SEARCH(" ",{A},SEARCH(" ",{A})+1)+1,1)))),LEFT({A},SEARCH(" ",{A},SEARCH(" ",{A})+1)-1),'
                 f'LEFT({A},SEARCH(" ",{A},SEARCH(" ",{A},SEARCH(" ",{A})+1)+1)-1))),""))')
        wf.write_formula(i - 1, 1, parse, f_txt)
        wf.write_formula(i - 1, 2, f'=IF(B{i}="","",IFERROR(VLOOKUP(B{i},Base!$L:$Q,3,FALSE),"Nom non reconnu"))', f_txt)
    wf.conditional_format(f'C{F1}:C{FL}', {'type': 'cell', 'criteria': '==', 'value': '"Nom non reconnu"', 'format': F(bg_color='#F8CBAD', font_color='#9C0006')})
    wf.freeze_panes(4, 0)

    # ===================== Statuts =====================
    st = wb.add_worksheet('Statuts')
    heads1 = {'A': 'Groupe', 'B': 'Famille', 'C': 'CD NOM', 'D': 'CD REF ', 'E': 'Nom scientifique', 'F': 'Nom vernaculaire', 'G': 'Enjeu régional', 'H': 'Enjeu local',
              'I': 'Liste rouge France', 'J': 'Liste rouge Régionale', 'K': 'Protection nationale', 'N': 'Protection régionale', 'Q': 'Protection départementale',
              'T': 'PNA en cours', 'U': 'PNA terminé', 'V': 'Directive européenne', 'Y': 'ZNIEFF', 'AB': 'CNPN', 'AC': 'Convention de Barcelonne',
              'AD': 'Convention de Berne', 'AF': 'Convention de Bonn', 'AH': 'Convention OSPAR', 'AJ': 'Liste rouge Europe', 'AK': 'Liste rouge Monde',
              'AL': 'Priorité action publique nationale\n0 : Min\n16 : Max', 'AM': 'Réglementation', 'AN': 'Autres réglementations', 'AO': 'SCAP nationale',
              'AP': 'SCAP régionale', 'AQ': 'Sensibilité nationale', 'AS': 'Sensibilité régionale', 'AU': 'Sensibilité départementale'}
    merges2 = {'K': 'M', 'N': 'P', 'Q': 'S', 'V': 'X', 'Y': 'AA', 'AD': 'AE', 'AF': 'AG', 'AH': 'AI', 'AQ': 'AR', 'AS': 'AT', 'AU': 'AV'}
    sub = {'L': 'Statut', 'M': 'Remarques / Conditions', 'O': 'Statut', 'P': 'Remarques / Conditions', 'R': 'Statut', 'S': 'Remarques / Conditions',
           'W': 'Statut', 'X': 'Remarques / Conditions', 'Z': 'Statut', 'AA': 'Remarques / Conditions', 'AD': 'Statut', 'AE': 'Remarques/ Conditions',
           'AF': 'Statut', 'AG': 'Remarques/Conditions', 'AH': 'Statut', 'AI': 'Remarques/Conditions', 'AM': 'Arrêté / Décret', 'AN': 'Arrêté / Décret',
           'AQ': 'Statut', 'AR': 'Remarques/Conditions', 'AS': 'Statut', 'AT': 'Remarques/Conditions', 'AU': 'Statut', 'AV': 'Remarques/Conditions'}
    for col, h in heads1.items():
        if col in merges2:
            st.merge_range(f'{col}1:{merges2[col]}1', h, f_h)
        elif col not in sub:
            st.merge_range(f'{col}1:{col}2', h, f_h)
        else:
            st.write(f'{col}1', h, f_h)
    for col, h in sub.items():
        st.write(f'{col}2', h, f_h2)
    for col in ['K', 'N', 'Q', 'V', 'Y']:   # ligne 2 des colonnes « OUI » : titre de la bascule
        st.write(f'{col}2', 'Critère compté', f_h2)
    st.set_row(0, 48); st.set_row(1, 30)
    widths = {'A': 14, 'B': 16, 'C': 9, 'D': 9, 'E': 28, 'F': 24, 'G': 12, 'H': 10, 'I': 9, 'J': 10, 'K': 8, 'L': 12, 'M': 18, 'N': 8, 'O': 18, 'P': 16, 'Q': 8,
              'R': 16, 'S': 16, 'T': 14, 'U': 14, 'V': 8, 'W': 22, 'X': 22, 'Y': 8, 'Z': 18, 'AA': 18, 'AB': 8}
    for col, w in widths.items():
        st.set_column(f'{col}:{col}', w)
    st.set_column('AC:AV', 14)
    CE = 'Calcul_Enjeu!'
    for i in range(S1, SL + 1):
        fi = i + 2   # ligne correspondante du Formulaire
        E = f'$E{i}'; D = f'$D{i}'
        g = lambda expr: f'=IF({E}="","",{expr})'
        row = {
            'A': g(f'IFERROR(VLOOKUP({E},Base!$L:$Q,5,FALSE),"")'), 'B': g(f'IFERROR(VLOOKUP({E},Base!$L:$Q,6,FALSE),"")'),
            'C': g(f'IFERROR(VLOOKUP({E},Base!$L:$Q,3,FALSE),"")'), 'D': g(f'IFERROR(VLOOKUP({E},Base!$L:$Q,2,FALSE),"")'),
            'E': f'=IF(Formulaire!B{fi}<>"",Formulaire!B{fi},"")', 'F': g(f'IFERROR(VLOOKUP({E},Base!$L:$Q,4,FALSE),"")'),
            # CORRIGÉ : seuils contigus
            'G': g(f'IF({CE}AD{i}="","",IF({CE}AD{i}=0,"Très faible",IF({CE}AD{i}<=1,"Faible",IF({CE}AD{i}<=2.5,"Modéré",IF({CE}AD{i}<=4,"Fort","Très fort")))))'),
            'I': g(f'IFERROR(VLOOKUP({D},Base!$S:$T,2,FALSE),"")'),
            # CORRIGÉ : nouvelle région prioritaire, sinon ancienne région (au lieu de la concaténation)
            'J': g(f'IF({CE}S{i}<>"",{CE}S{i},{CE}Q{i})'),
            'L': g(f'IFERROR(VLOOKUP({D},Base!$V:$X,2,FALSE),"")'), 'M': g(f'IFERROR(VLOOKUP({D},Base!$V:$X,3,FALSE),"")'),
            'O': g(f'IF({CE}N{i}<>"",{CE}N{i},{CE}K{i})'), 'P': g(f'IF({CE}N{i}<>"",{CE}O{i},{CE}L{i})'),
            'R': g(f'IFERROR(VLOOKUP({CE}$A{i},Base!$AY:$BC,4,FALSE),"")'), 'S': g(f'IFERROR(VLOOKUP({CE}$A{i},Base!$AY:$BC,5,FALSE),"")'),
            'T': g(f'IFERROR(VLOOKUP({D},Base!$AD:$AF,2,FALSE),"")'), 'U': g(f'IFERROR(VLOOKUP({D},Base!$AD:$AF,3,FALSE),"")'),
            'W': g(f'IFERROR(VLOOKUP({D},Base!$Z:$AB,2,FALSE),"")'), 'X': g(f'IFERROR(VLOOKUP({D},Base!$Z:$AB,3,FALSE),"")'),
            # CORRIGÉ : renvoie « Déterminante ZNIEFF », valeur testée par le calcul (le classeur renvoyait « Oui » : critère jamais compté)
            'Z': g(f'IF(OR({CE}B{i}<>0,{CE}E{i}<>0,{CE}H{i}<>0),"Déterminante ZNIEFF","")'),
            'AA': g(f'{CE}C{i}&{CE}F{i}&{CE}I{i}'),
            'AB': g(f'IFERROR(VLOOKUP({E},Base!$BE:$BF,2,FALSE),"")'),
            'AC': g(f'IFERROR(VLOOKUP({D},Base!$BH:$BI,2,FALSE),"")'),
            'AD': g(f'IFERROR(VLOOKUP({D},Base!$BK:$BM,2,FALSE),"")'), 'AE': g(f'IFERROR(VLOOKUP({D},Base!$BK:$BM,3,FALSE),"")'),
            'AF': g(f'IFERROR(VLOOKUP({D},Base!$BO:$BQ,2,FALSE),"")'), 'AG': g(f'IFERROR(VLOOKUP({D},Base!$BO:$BQ,3,FALSE),"")'),
            'AH': g(f'IFERROR(VLOOKUP({D},Base!$BS:$BU,2,FALSE),"")'), 'AI': g(f'IFERROR(VLOOKUP({D},Base!$BS:$BU,3,FALSE),"")'),
            'AJ': g(f'IFERROR(VLOOKUP({D},Base!$BW:$BX,2,FALSE),"")'), 'AK': g(f'IFERROR(VLOOKUP({D},Base!$BZ:$CA,2,FALSE),"")'),
            'AL': g(f'IFERROR(VLOOKUP({D},Base!$CC:$CD,2,FALSE),"")'),
            'AM': g(f'{CE}$AE{i}&{CE}$AF{i}&{CE}$AG{i}&{CE}$AH{i}&{CE}$AI{i}'),
            'AN': g(f'{CE}$AJ{i}&{CE}$AK{i}&{CE}$AL{i}&{CE}$AM{i}&{CE}$AN{i}'),
            'AO': g(f'IFERROR(VLOOKUP({D},Base!$CT:$CU,2,FALSE),"")'), 'AP': g(f'{CE}$AO{i}&{CE}$AP{i}'),
            'AQ': g(f'IFERROR(VLOOKUP({D},Base!$DH:$DJ,2,FALSE),"")'), 'AR': g(f'IFERROR(VLOOKUP({D},Base!$DH:$DJ,3,FALSE),"")'),
            'AS': g(f'IF({CE}$AS{i}<>"",{CE}$AS{i},{CE}$AQ{i})'), 'AT': g(f'IF({CE}$AS{i}<>"",{CE}$AT{i},{CE}$AR{i})'),
            'AU': g(f'IFERROR(VLOOKUP({CE}$A{i},Base!$DB:$DF,4,FALSE),"")'), 'AV': g(f'IFERROR(VLOOKUP({CE}$A{i},Base!$DB:$DF,5,FALSE),"")'),
        }
        for col in ['K', 'N', 'Q', 'V', 'Y']:
            row[col] = 'OUI'
        for col in sorted(row, key=c):
            v = row[col]
            if col not in ('C', 'D') and isinstance(v, str):
                v = v.replace(',FALSE),"")', ',FALSE)&"","")')   # cellule vide -> "" (et non 0)
            if v == 'OUI':
                st.write_string(f'{col}{i}', 'OUI', f_ok)
            else:
                st.write_formula(f'{col}{i}', v, f_sci if col == 'E' else f_cell)
    for col in ['K', 'N', 'Q', 'V', 'Y']:
        st.data_validation(f'{col}{S1}:{col}{SL}', {'validate': 'list', 'source': ['OUI', 'NON']})
    for t, bg, fg in [('Très fort', '#8E1B1B', '#FFFFFF'), ('Fort', '#E0662A', '#FFFFFF'), ('Modéré', '#F2C94C', '#000000'), ('Faible', '#B7D9BD', '#000000'), ('Très faible', '#E6E9E6', '#000000')]:
        st.conditional_format(f'G{S1}:G{SL}', {'type': 'cell', 'criteria': '==', 'value': f'"{t}"', 'format': F(bg_color=bg, font_color=fg, bold=True)})
    for t, bg, fg in [('CR', '#D81E05', '#FFFFFF'), ('CR*', '#D81E05', '#FFFFFF'), ('EN', '#FC7F3F', '#000000'), ('VU', '#F9E814', '#000000'), ('NT', '#CCE226', '#000000'), ('LC', '#60C659', '#000000')]:
        for rng in [f'I{S1}:J{SL}', f'AJ{S1}:AK{SL}']:
            st.conditional_format(rng, {'type': 'cell', 'criteria': '==', 'value': f'"{t}"', 'format': F(bg_color=bg, font_color=fg, bold=True)})
    st.freeze_panes(2, 6)

    # ===================== Tableau =====================
    # Mise en forme reprise du classeur de référence : Calibri 9, en-tête vert 9CE09F, couleurs UICN, enjeux, cases « Article » et « Annexe »
    tb = wb.add_worksheet('Tableau')
    TF = lambda **k: wb.add_format({'font_name': 'Calibri', 'font_size': 9, 'border': 1, 'valign': 'vcenter', **k})
    t_head = TF(bold=True, bg_color='#9CE09F', align='center', text_wrap=True)
    t_sci, t_txt, t_ctr = TF(italic=True), TF(), TF(align='center', text_wrap=True)
    th = ['Nom scientifique', 'Nom vernaculaire', 'Liste rouge nationale', None, 'Protection nationale', 'Protection régionale', 'Protection départementale',
          'Directive Habitats', 'PNA', 'Dét. ZNIEFF', 'CNPN', 'Enjeu régional de conservation', 'Enjeu local de conservation']
    for j, h in enumerate(th):
        if h is None:
            tb.write_formula(0, j, '="Liste rouge régionale"&CHAR(10)&"("&IFERROR(VLOOKUP(Formulaire!$B$2,Base!$A$42:$B$63,2,FALSE),Formulaire!$A$2)&")"', t_head)
        else:
            tb.write(0, j, h, t_head)
    tb.set_row(0, 36)
    for col, w in zip('ABCDEFGHIJKLM', [20, 22.7, 11.1, 11.1, 10, 10, 10, 10.9, 12.9, 7.9, 8.1, 12.7, 12.7]):
        tb.set_column(f'{col}:{col}', w)
    for k in range(N):
        i, s = k + 2, k + 3
        T = lambda e: f'=IF(Statuts!$E{s}="","",{e})'
        rowf = [T(f'Statuts!E{s}'), T(f'Statuts!F{s}'), T(f'Statuts!I{s}'), T(f'Statuts!J{s}'), T(f'IF(Statuts!K{s}="OUI",Statuts!L{s},"")'),
                T(f'IF(Statuts!N{s}="OUI",Statuts!O{s},"")'), T(f'IF(Statuts!Q{s}="OUI",Statuts!R{s},"")'),
                T(f'IF(Statuts!V{s}="OUI",IF(Statuts!X{s}<>"",Statuts!X{s},Statuts!W{s}),"")'),
                T(f'IF(Statuts!T{s}<>"",Statuts!T{s},Statuts!U{s})'), T(f'IF(AND(Statuts!Y{s}="OUI",Statuts!Z{s}<>""),"Oui","")'), T(f'Statuts!AB{s}'),
                # enjeu évalué par une instance (onglet Enjeu) si la région correspond, sinon enjeu calculé
                T(f'IFERROR(IF(Formulaire!$A$2=Enjeu!$B$3,VLOOKUP(A{i},Enjeu!$A$6:$B$5000,2,FALSE),Statuts!G{s}),Statuts!G{s})'), '']
        for j, v in enumerate(rowf):
            fmt_ = t_sci if j == 0 else t_txt if j == 1 else t_ctr
            if v:
                tb.write_formula(i - 1, j, v, fmt_)
            else:
                tb.write_blank(i - 1, j, None, fmt_)
    L1 = N + 1
    for t, bg, fg, b in [('RE', '#5A1963', '#FFFFFF', 1), ('CR', '#D3001B', '#FFFFFF', 1), ('CR*', '#D3001B', '#FFFFFF', 1), ('EN', '#FBBF00', '#000000', 1), ('VU', '#FFED00', '#000000', 1), ('NT', '#FBF2CA', '#000000', 0), ('LC', '#DEEDD3', '#000000', 0)]:
        tb.conditional_format(f'C2:D{L1}', {'type': 'cell', 'criteria': '==', 'value': f'"{t}"', 'format': wb.add_format({'bg_color': bg, 'font_color': fg, 'bold': b})})
    tb.conditional_format(f'E2:G{L1}', {'type': 'formula', 'criteria': '=NOT(ISERROR(SEARCH("Article",E2)))', 'format': wb.add_format({'bg_color': '#FCE4D6'})})
    tb.conditional_format(f'H2:H{L1}', {'type': 'formula', 'criteria': '=NOT(ISERROR(SEARCH("Annexe",H2)))', 'format': wb.add_format({'bg_color': '#DDEBF7'})})
    tb.conditional_format(f'J2:J{L1}', {'type': 'cell', 'criteria': '==', 'value': '"Oui"', 'format': wb.add_format({'bg_color': '#FFF2CC'})})
    for t, bg, b in [('Très fort', '#AE769F', 1), ('Fort', '#ED6565', 1), ('Modéré', '#FEBE2E', 0), ('Faible', '#FFFF79', 0), ('Très faible', '#FFFFBD', 0)]:
        tb.conditional_format(f'L2:M{L1}', {'type': 'cell', 'criteria': '==', 'value': f'"{t}"', 'format': wb.add_format({'bg_color': bg, 'bold': b})})
    tb.freeze_panes(1, 0)

    # ===================== Base =====================
    bs = wb.add_worksheet('Base')
    blocks = [  # (colonne de départ, titre, sous-titres, données)
        ('L', 'Noms, Code de référence et Groupe taxonomique', ["Nom scientifique (valide ou synonyme)\n(LB_NOM)", 'Code de référence (CD_REF)', 'Code du libellé du nom (CD_NOM)', 'Nom vernaculaire\n(NOM_VERN)', 'Groupe taxonomique\n(GROUP2_INPN)', 'Famille\n(FAMILLE)'], B['noms']),
        ('S', 'Liste rouge France', ['Code de référence\n(CD_REF)', 'Code du statut\n(CODE_STATUT)'], B['lrn']),
        ('V', 'Protection nationale', ['Code de référence\n(CD_REF)', 'Code du statut\n(article)', 'Conditions'], B['pn']),
        ('Z', 'Directive Habitats-Faune-Flore et Directive Oiseaux', ['Code de référence\n(CD_REF)', 'Code du statut\n(annexe la plus forte, pour le calcul)', 'Toutes les annexes'], B['dir']),
        ('AD', "Plan National d'Actions", ['Code de référence\n(CD_REF)', 'PNA en cours\n(PNA)', 'PNA terminé\n(exPNA)'], B['pna']),
        ('AH', "Déterminante ZNIEFF\nà l'échelle départementale ou régionale ", ['Concaténation\n"Code de référence" & "Territoire"', 'Code de référence\n(CD_REF)', "Territoire\n(Territoire d'application)", 'Code du statut', 'Conditions'], [x[:5] for x in B['znieff']]),
        ('AN', 'Liste rouge régionale\n(anciennes et nouvelles régions)', ['Concaténation\n"Code de référence" & "Territoire"', 'Code de référence\n(CD_REF)', "Territoire\n(Territoire d'application)", 'Code du statut\n(CODE_STATUT)'], [x[:4] for x in B['lrr']]),
        ('AS', 'Protection régionale\n(anciennes et nouvelles régions)', ['Concaténation\n"Code de référence" & "Territoire"', 'Code de référence\n(CD_REF)', "Territoire\n(Territoire d'application)", 'Code du statut', 'Conditions'], [x[:5] for x in B['pr']]),
        ('AY', 'Protection départementale', ['Concaténation\n"Code de référence" & "Territoire"', 'Code de référence\n(CD_REF)', "Territoire\n(Territoire d'application)", 'Code du statut', 'Conditions'], [x[:5] for x in B['pd']]),
        ('BE', "Dérogation requiert l'avis du CNPN", ['Nom scientifique\n(valide ou synonyme)', "Nécessite l'avis du CNPN\n(CNPN)"], B['cnpn']),
        ('BH', 'Convention de Barcelonne', ['Code de référence\n(CD_REF)', 'Code du statut'], [x[:2] for x in B['barc']]),
        ('BK', 'Convention de Berne', ['Code de référence\n(CD_REF)', 'Code du statut', 'Remarque sur\nle statut\n(RQ_STATUT)'], B['bern']),
        ('BO', 'Convention de Bonn', ['Code de référence\n(CD_REF)', 'Code du statut', 'Remarque sur le statut (RQ_STATUT)'], B['bonn']),
        ('BS', 'Convention OSPAR', ['Code de référence\n(CD_REF)', 'Code du statut', 'Remarque sur le statut (RQ_STATUT)'], B['ospar']),
        ('BW', 'Liste rouge Europe', ['Code de référence\n(CD_REF)', 'Code du statut\n(CODE_STATUT)'], B['lre']),
        ('BZ', 'Liste rouge Monde', ['Code de référence\n(CD_REF)', 'Code du statut\n(CODE_STATUT)'], B['lrm']),
        ('CC', 'Priorité action publique nationale\n0 : Minimum\n16 : Maximum', ['Code de référence\n(CD_REF)', 'Code du statut\n(non disponible dans la BDC-Statuts actuelle)'], []),
        ('CF', 'Réglementation', ['Concaténation\n"Code de référence" & "Territoire"', 'Code de référence\n(CD_REF)', "Territoire\n(Territoire d'application)", 'Code du statut\n(CODE_STATUT)', 'Remarque sur le statut (RQ_STATUT)', 'Citation complète\n(FULL_Citation)'], B['regl']),
        ('CM', 'Autres réglementations', ['Concaténation\n"Code de référence" & "Territoire"', 'Code de référence\n(CD_REF)', "Territoire\n(Territoire d'application)", 'Code du statut\n(CODE_STATUT)', 'Remarque sur le statut (RQ_STATUT)', 'Citation complète\n(FULL_Citation)'], B['autres']),
        ('CT', 'SCAP nationale', ['Code de référence\n(CD_REF)', 'Code du statut\n(non disponible dans la BDC-Statuts actuelle)'], []),
        ('CW', 'SCAP régionale', ['Concaténation\n"Code de référence" & "Territoire"', 'Code de référence\n(CD_REF)', "Territoire\n(Territoire d'application)", 'Code du statut'], []),
        ('DB', 'Sensibilité départementale', ['Concaténation\n"Code de référence" & "Territoire"', 'Code de référence\n(CD_REF)', "Territoire\n(Territoire d'application)", 'Code du statut\n(CODE_STATUT)', 'Remarque sur le statut (RQ_STATUT)'], [x[:5] for x in B['sensdep']]),
        ('DH', 'Sensibilité nationale', ['Code de référence\n(CD_REF)', 'Code du statut\n(CODE_STATUT)', 'Remarque sur le statut (RQ_STATUT)'], B['sensnat']),
        ('DL', 'Sensibilité régionale', ['Concaténation\n"Code de référence" & "Territoire"', 'Code de référence\n(CD_REF)', "Territoire\n(Territoire d'application)", 'Code du statut\n(CODE_STATUT)', 'Remarque sur le statut (RQ_STATUT)'], [x[:5] for x in B['sensreg']]),
    ]
    # Bloc Localités (A:J) : structure du classeur de référence
    loc = {}
    loc[0] = ['Localités']
    loc[1] = ['Nouvelle région', 'Nom de la plage de cellules', 'Anciennes régions']
    reg_anc = {}
    for code, (nom, nouv, ab) in ANCIENNES.items():
        reg_anc.setdefault(NOUVELLES[nouv], []).append(nom)
    names = {}
    r = 2
    for code, nom in NOUVELLES.items():
        rn = ascii_name('anc_reg_', nom, 14)
        ancs = sorted(reg_anc[nom]); loc[r] = [nom, rn] + ancs; names[rn] = (r, 2, 2 + len(ancs) - 1); r += 1
    r = 16
    loc[r] = ['Ancienne région', 'Nom de la plage de cellules', 'Départements']; r += 1
    anc_dep = {}
    for code, (dep, anc) in DEPARTEMENTS.items():
        anc_dep.setdefault(ANCIENNES[anc][0], []).append(dep)
    for code, (nom, nouv, ab) in ANCIENNES.items():
        rn = ascii_name('dept_', nom, 16)
        deps = sorted(anc_dep[nom]); loc[r] = [nom, rn] + deps; names[rn] = (r, 2, 2 + len(deps) - 1); r += 1
    r = 40
    loc[r] = ['Ancienne région', 'Abréviation']; r += 1
    for code, (nom, nouv, ab) in ANCIENNES.items():
        loc[r] = [nom, ab]; r += 1
    # écriture ligne par ligne (mode mémoire constante)
    maxrows = max(len(b[3]) for b in blocks) + 2
    col_fmt = {}
    for bi, (start, title, subs, data) in enumerate(blocks):
        col_fmt[c(start)] = F(bold=True, bg_color=BLOCK_COLORS[bi % len(BLOCK_COLORS)], text_wrap=True, align='center', valign='vcenter', border=1)
    for row in range(maxrows):
        if row == 0:
            bs.write_row(0, 0, loc[0], f_h)
            for start, title, subs, data in blocks:
                s0 = c(start)
                bs.merge_range(0, s0, 0, s0 + len(subs) - 1, title, col_fmt[s0]) if len(subs) > 1 else bs.write(0, s0, title, col_fmt[s0])
            continue
        if row in loc:
            bs.write_row(row, 0, loc[row], f_h2 if row in (1, 16, 40) else f_txt)
        if row == 1:
            for start, title, subs, data in blocks:
                bs.write_row(1, c(start), subs, col_fmt[c(start)])
            continue
        k = row - 2
        for start, title, subs, data in blocks:
            if k < len(data):
                vals = data[k]
                s0 = c(start)
                for j, v in enumerate(vals):
                    if v is None or v == '':
                        continue
                    if isinstance(v, (int, float)):
                        bs.write_number(row, s0 + j, v)
                    else:
                        bs.write_string(row, s0 + j, str(v))
    bs.set_row(0, 45); bs.set_row(1, 60)
    bs.set_column('A:J', 18); bs.set_column('K:K', 2); bs.set_column('L:L', 34); bs.set_column('M:Q', 14)
    for start, title, subs, data in blocks:
        s0 = c(start)
        bs.set_column(s0, s0 + len(subs) - 1, 16)
    bs.freeze_panes(2, 0)
    for nm, (rr, c0, c1) in names.items():
        wb.define_name(nm, f"=Base!${COL(c0)}${rr+1}:${COL(c1)}${rr+1}")

    # ===================== Calcul_Enjeu =====================
    ce = wb.add_worksheet('Calcul_Enjeu')
    h1 = {'A': 'ZNIEFF avec département\n(Statut intermédiaire)', 'D': 'ZNIEFF avec nouvelle région\n(Statut intermédiaire)', 'G': 'ZNIEFF avec ancienne région\n(Statut intermédiaire)',
          'J': 'Protection régionale avec ancienne région\n(Statut intermédiaire)', 'M': 'Protection régionale avec nouvelle région\n(Statut intermédiaire)',
          'P': 'Liste rouge régionale avec ancienne région\n(Statut intermédiaire)', 'R': 'Liste rouge régionale avec nouvelle région\n(Statut intermédiaire)',
          'T': 'Calcul enjeu régional', 'AE': 'Pour Calcul Réglementation', 'AJ': 'Pour Calcul Autres réglementations', 'AO': 'Pour calcul SCAP régional',
          'AQ': 'Sensibilité ancienne région', 'AS': 'Sensibilité nouvelle région'}
    spans = {'A': 'C', 'D': 'F', 'G': 'I', 'J': 'L', 'M': 'O', 'P': 'Q', 'R': 'S', 'T': 'AD', 'AE': 'AI', 'AJ': 'AN', 'AO': 'AP', 'AQ': 'AR', 'AS': 'AT'}
    for col, h in h1.items():
        ce.merge_range(f'{col}1:{spans[col]}1', h, f_h)
    h2 = ['Concaténation\n"Code de référence" & "Territoire"', 'Code du statut\n(CODE_ STATUT)', 'Conditions'] * 5 + ['Concaténation\n"Code de référence" & "Territoire"', 'Code du statut\n(CODE_ STATUT)'] * 2 + \
         ['C1. Statut de protection nationale', 'C1.1 Statut de protection régionale', 'C1.2 Statut de protection départementale', 'C2. Statut de protection européen (Natura 2000 DO + DHFF)',
          'C3. Statut déterminant ZNIEFF', 'C4. Statut liste rouge UICN France', 'C5. Statut liste rouge régionale', "C6. Espèces concernées par un plan National d'Actions",
          'Moyenne des critères de protections', 'Moyenne groupe de critères de responsabilités', 'Note1 (somme RESP + JURI)',
          NAT_ETAT, NAT_TERR, 'Région', 'Ancienne région', 'Département', NAT_ETAT, NAT_TERR, 'Région', 'Ancienne région', 'Département',
          'Ancienne région', 'Nouvelle région', 'Statut', 'conditions', 'Statut', 'conditions']
    ce.write_row(1, 0, h2, f_h2); ce.set_row(0, 40); ce.set_row(1, 75); ce.set_column('A:AT', 13)
    FO = 'Formulaire!'
    for i in range(S1, SL + 1):
        S = f'Statuts!$D{i}'
        gz = lambda e, d='""': f'=IF(Statuts!$E{i}="",{d},{e})'
        rowf = {
            'A': gz(f'{S}&"_"&{FO}$C$2'), 'B': gz(f'IFERROR(VLOOKUP(A{i},Base!$AH:$AL,4,FALSE),0)', '0'), 'C': gz(f'IFERROR(VLOOKUP(A{i},Base!$AH:$AL,5,FALSE),"")'),
            # CORRIGÉ : la Base utilise les libellés de région tels quels (plus de SUBSTITUTE espace -> tiret)
            'D': gz(f'{S}&"_"&{FO}$A$2'), 'E': gz(f'IFERROR(VLOOKUP(D{i},Base!$AH:$AL,4,FALSE),0)', '0'), 'F': gz(f'IFERROR(VLOOKUP(D{i},Base!$AH:$AL,5,FALSE),"")'),
            'G': gz(f'{S}&"_"&{FO}$B$2'), 'H': gz(f'IFERROR(VLOOKUP(G{i},Base!$AH:$AL,4,FALSE),0)', '0'), 'I': gz(f'IFERROR(VLOOKUP(G{i},Base!$AH:$AL,5,FALSE),"")'),
            'J': gz(f'{S}&"_"&{FO}$B$2'), 'K': gz(f'IFERROR(VLOOKUP(J{i},Base!$AS:$AW,4,FALSE),"")'), 'L': gz(f'IFERROR(VLOOKUP(J{i},Base!$AS:$AW,5,FALSE),"")'),
            'M': gz(f'{S}&"_"&{FO}$A$2'), 'N': gz(f'IFERROR(VLOOKUP(M{i},Base!$AS:$AW,4,FALSE),"")'), 'O': gz(f'IFERROR(VLOOKUP(M{i},Base!$AS:$AW,5,FALSE),"")'),
            'P': gz(f'{S}&"_"&{FO}$B$2'), 'Q': gz(f'IFERROR(VLOOKUP(P{i},Base!$AN:$AQ,4,FALSE),"")'),
            'R': gz(f'{S}&"_"&{FO}$A$2'), 'S': gz(f'IFERROR(VLOOKUP(R{i},Base!$AN:$AQ,4,FALSE),"")'),
            # CORRIGÉ : articles 1 à 3 = 4 (l'article 1 protège la flore), autres articles = 3
            'T': gz(f'IF(Statuts!K{i}="OUI",IF(Statuts!L{i}="",0,IF(OR(LEFT(Statuts!L{i},9)="Article 1",LEFT(Statuts!L{i},9)="Article 2",LEFT(Statuts!L{i},9)="Article 3"),4,3)),0)', '0'),
            'U': gz(f'IF(Statuts!N{i}="OUI",IF(Statuts!O{i}="",0,4),0)', '0'),
            'V': gz(f'IF(Statuts!Q{i}="OUI",IF(Statuts!R{i}="",0,4),0)', '0'),
            # CORRIGÉ : Directive Oiseaux annexe I comptée comme DH annexe II
            'W': gz(f'IF(Statuts!V{i}="OUI",IF(Statuts!W{i}="",0,IF(Statuts!W{i}="Annexe IV",4,IF(Statuts!W{i}="Annexe II",4,IF(Statuts!W{i}="Annexe II prioritaire",5,IF(Statuts!W{i}="Annexe V",1,IF(Statuts!W{i}="Annexe I (Directive Oiseaux)",4,0)))))),0)', '0'),
            'X': gz(f'IF(AND(Statuts!Y{i}="OUI",Statuts!Z{i}="Déterminante ZNIEFF"),1,0)', '0'),
            'Y': gz(f'IF(OR(Statuts!I{i}="CR",Statuts!I{i}="CR*"),5,IF(Statuts!I{i}="EN",4,IF(Statuts!I{i}="VU",3,IF(Statuts!I{i}="NT",2,0))))', '0'),
            # CORRIGÉ : 0 (et non "") quand pas de liste rouge régionale, pour ne pas casser la moyenne
            'Z': gz(f'IF(OR(Statuts!J{i}="CR",Statuts!J{i}="CR*"),5,IF(Statuts!J{i}="EN",4,IF(Statuts!J{i}="VU",3,IF(Statuts!J{i}="NT",2,0))))', '0'),
            'AA': gz(f'IF(Statuts!T{i}="",0,4)', '0'),
            'AB': gz(f'ROUND((T{i}+U{i}+V{i}+W{i})/3,2)'), 'AC': gz(f'ROUND((X{i}+Y{i}+Z{i}+AA{i})/3,2)'), 'AD': gz(f'AB{i}+AC{i}'),
            'AE': gz(f'IFERROR(VLOOKUP({S}&"_"&$AE$2,Base!$CF:$CK,6,FALSE),"")'), 'AF': gz(f'IFERROR(VLOOKUP({S}&"_"&$AF$2,Base!$CF:$CK,6,FALSE),"")'),
            'AG': gz(f'IFERROR(VLOOKUP($R{i},Base!$CF:$CK,6,FALSE),"")'), 'AH': gz(f'IFERROR(VLOOKUP($P{i},Base!$CF:$CK,6,FALSE),"")'), 'AI': gz(f'IFERROR(VLOOKUP($A{i},Base!$CF:$CK,6,FALSE),"")'),
            'AJ': gz(f'IFERROR(VLOOKUP({S}&"_"&$AJ$2,Base!$CM:$CR,6,FALSE),"")'), 'AK': gz(f'IFERROR(VLOOKUP({S}&"_"&$AK$2,Base!$CM:$CR,6,FALSE),"")'),
            'AL': gz(f'IFERROR(VLOOKUP($R{i},Base!$CM:$CR,6,FALSE),"")'), 'AM': gz(f'IFERROR(VLOOKUP($P{i},Base!$CM:$CR,6,FALSE),"")'), 'AN': gz(f'IFERROR(VLOOKUP($A{i},Base!$CM:$CR,6,FALSE),"")'),
            'AO': gz(f'IFERROR(VLOOKUP($P{i},Base!$CW:$CZ,4,FALSE),"")'), 'AP': gz(f'IFERROR(VLOOKUP($R{i},Base!$CW:$CZ,4,FALSE),"")'),
            'AQ': gz(f'IFERROR(VLOOKUP($P{i},Base!$DL:$DP,4,FALSE),"")'), 'AR': gz(f'IFERROR(VLOOKUP($P{i},Base!$DL:$DP,5,FALSE),"")'),
            # CORRIGÉ : la référence #REF! du classeur d'origine
            'AS': gz(f'IFERROR(VLOOKUP($R{i},Base!$DL:$DP,4,FALSE),"")'), 'AT': gz(f'IFERROR(VLOOKUP($R{i},Base!$DL:$DP,5,FALSE),"")'),
        }
        for col in sorted(rowf, key=c):
            v = rowf[col]
            if col not in ('B', 'E', 'H'):
                v = v.replace(',FALSE),"")', ',FALSE)&"","")')   # cellule vide -> "" (et non 0)
            ce.write_formula(f'{col}{i}', v, f_txt)

    # ===================== Enjeu =====================
    ej = wb.add_worksheet('Enjeu'); ej.set_column('A:A', 32); ej.set_column('B:C', 22)
    ej.merge_range('A1:H1', "Lorsqu'au sein de certaines régions, l'enjeu régional de conservation attribué aux espèces a été évalué par une instance (DREAL, CSRPN, etc.), "
                   "collez ici le tableau officiel (nom scientifique, enjeu). Il remplace alors l'enjeu calculé dans l'onglet « Tableau » pour la région indiquée en B3.", f_wrap)
    ej.set_row(0, 45)
    ej.write('A3', 'Région :', f_b); ej.write('B3', '', f_in); ej.data_validation('B3', {'validate': 'list', 'source': '=Base!$A$3:$A$15'})
    ej.write('A4', 'Source :', f_b); ej.write('B4', '', f_in)
    ej.write_row(4, 0, ['Nom scientifique', 'Enjeu régional', 'Signification'], f_h)

    wb.close()
    print(f'OK : {a.out} ({os.path.getsize(a.out)/1e6:.1f} Mo, {time.time()-t0:.0f} s)')


if __name__ == '__main__':
    main()
