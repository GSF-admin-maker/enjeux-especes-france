"""Prépare les sources complémentaires à la BDC-Statuts (fichiers officiels publiés hors BDC ou plus récents).

    python scripts/importer_sources.py [--db data/especes.db]

Entrées (dossier sources_complementaires/, versionnées) :
  anbdd/*.xlsx      listes rouges régionales de Normandie (ANBDD)
  uicn/lrn_reptiles_amphibiens_2026.xlsx   Liste rouge nationale reptiles et amphibiens de France hexagonale (UICN, 2026)
  corrections_lrn.csv   catégories de listes rouges nationales absentes de la BDC (une ligne = un taxon, source citée)
  cnpn/arrete_2020-01-06_metropole_aida.tsv   annexe « Métropole » de l'arrêté du 6 janvier 2020 (avis du CNPN), version consolidée
Sortie : sources_complementaires/complements.csv, lu par build_db.py.
  Colonne « remplace » : « taxon » = remplace, pour ce taxon, les statuts BDC du même type sur le même territoire ;
  « liste » = remplace toute la liste BDC de même type et même code (cas du CNPN).
La base (data/especes.db) sert seulement à retrouver les taxons par leur nom ou leur CD_NOM.
"""
import argparse, csv, os, re, sqlite3, unicodedata
import openpyxl

ICI = os.path.dirname(os.path.abspath(__file__)); RACINE = os.path.normpath(os.path.join(ICI, '..'))
SC = os.path.join(RACINE, 'sources_complementaires')
U = 'https://www.anbdd.fr/wp-content/uploads/'
ANBDD = 'ANBDD, listes rouges régionales de Normandie (https://www.anbdd.fr/biodiversite/connaissance/listes-despeces-et-listes-rouges/)'
# fichier, liste, url, ligne d'en-tête (1-based), colonne cd_nom (ou None), colonne nom, colonne catégorie
LISTES_ANBDD = [
    ('oiseaux_nicheurs_2024.xlsx', 'Oiseaux nicheurs (2024)', U + '2025/01/LR_Oiseaux_Nicheurs-_Normandie_2024_telechargement.xlsx', 1, 'CD_NOM', 'Nom scientifique', 'Catégorie 2024'),
    ('reptiles_2022.xlsx', 'Reptiles (2022)', U + '2022/06/Tableau-LR-Reptiles-Normandie-2022.xlsx', 1, 'CD_NOM (V15)', 'Nom scientifique', 'Catégorie Liste rouge Normandie (2022)'),
    ('amphibiens_2022.xlsx', 'Amphibiens (2022)', U + '2022/09/Tableau-LR-Amphibiens-Normandie-2022.xlsx', 1, 'CD_NOM (V15)', 'Nom scientifique', 'Catégorie Liste rouge Normandie (2022)'),
    ('mammiferes_2022.xlsx', 'Mammifères (2022)', U + '2022/11/Tableau_Liste_Rouge_Mammiferes_Normandie_2022-VF.xlsx', 2, 'CD_NOM', 'Nom scientifique', 'Catégorie Liste rouge Normandie'),
    ('odonates.xlsx', 'Odonates (tableau ANBDD 2022)', U + '2022/09/LR_ODONATES_tableau-de-synthese_pour_ANBDD_VF.xlsx', 1, 'CD_NOM (V15)', 'Nom scientifique taxref V15', 'LISTE ROUGE NORMANDE'),
    ('orthopteres_2022.xlsx', 'Orthoptères (2022)', U + '2023/05/Liste_Rouge_ORTHO_Normandie_ANBDD_2022.xlsx', 1, 'CD_NOM (V15)', 'Nom scientifique taxref V15', 'LISTE ROUGE NORMANDE'),
    ('rhopaloceres.xlsx', 'Rhopalocères et zygènes (tableau ANBDD 2022)', U + '2022/05/LR_RHOPALO_tableau-de-synthese_ANBDD.xlsx', 1, 'CD_NOM (V10)', 'Nom scientifique taxref V10', 'LISTE ROUGE NORMANDE'),
    ('poissons.xlsx', "Poissons d'eau douce (2025)", U + '2026/08/Tableau_LRR_poissons_VF_internet.xlsx', 3, None, 'Nom scientifique', 'Classement final LRR 2025'),
    ('scarabeides.xlsx', 'Scarabéides (2026)', U + '2026/08/LRR-Scarabeides_VF_internet.xlsx', 3, None, 'Nom scientifique', 'Catégories liste rouge'),
]
UICN_HERPETO = 'https://uicn.fr/wp-content/uploads/2026/12/Tableaux-Liste-rouge-reptiles-amphibiens-france-hexagonale.xlsx'
CATS = {'RE', 'CR', 'CR*', 'EN', 'VU', 'NT', 'LC', 'DD', 'NA', 'NE'}
CHAMPS = ['cd_nom', 'nom_source', 'type', 'code', 'niveau', 'territoire', 'remplace', 'liste', 'source', 'url']


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode()
    return re.sub(r'\s+', ' ', s).strip().lower()


class Taxref:
    def __init__(self, db):
        con = sqlite3.connect(db)
        self.par_nom = {}
        for nom, cd_nom, valide in con.execute('SELECT nom, cd_nom, valide FROM nom ORDER BY valide'):
            self.par_nom[norm(nom)] = cd_nom      # le nom valide l'emporte (lu en dernier)
        self.connus = {r[0] for r in con.execute('SELECT cd_nom FROM nom')}

    def cherche(self, libelle, cd=None):
        if cd not in (None, ''):
            try:
                cd = int(float(cd))
                if cd in self.connus:
                    return cd
            except ValueError:
                pass
        mots = norm(libelle).replace('(', ' ').replace(',', ' ').split()
        for n in (4, 3, 2):     # binôme, trinôme (subsp./var. compris), sans l'auteur
            if len(mots) >= n and ' '.join(mots[:n]) in self.par_nom:
                return self.par_nom[' '.join(mots[:n])]
        return None


def anbdd(T, out, manques):
    for f, liste, url, h, ccd, cnom, ccat in LISTES_ANBDD:
        ws = openpyxl.load_workbook(os.path.join(SC, 'anbdd', f), read_only=True, data_only=True).worksheets[0]
        rows = list(ws.iter_rows(values_only=True))
        tete = [str(c).strip() if c is not None else '' for c in rows[h - 1]]
        i_cd = tete.index(ccd) if ccd else None; i_nom = tete.index(cnom); i_cat = tete.index(ccat); n = 0
        for r in rows[h:]:
            if r is None or len(r) <= i_cat or not r[i_nom]:
                continue
            cat = str(r[i_cat] or '').strip().upper().replace(' ', '')
            if cat not in CATS:
                continue
            cd = T.cherche(r[i_nom], r[i_cd] if i_cd is not None else None)
            if not cd:
                manques.append(('LRR Normandie ' + liste, str(r[i_nom]).strip())); continue
            out.append(dict(cd_nom=cd, nom_source=str(r[i_nom]).strip(), type='LRR', code=cat, niveau='reg', territoire='Normandie',
                            remplace='taxon', liste='Liste rouge Normandie – ' + liste, source=ANBDD, url=url)); n += 1
        print(f'  LRR Normandie {liste:44s} {n:4d}')


def uicn_herpeto(T, out, manques):
    wb = openpyxl.load_workbook(os.path.join(SC, 'uicn', 'lrn_reptiles_amphibiens_2026.xlsx'), read_only=True, data_only=True)
    n = 0
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        h = next((i for i, r in enumerate(rows[:6]) if r and 'CD_NOM' in [str(c).strip() if c else '' for c in r]), None)
        if h is None:
            continue
        tete = [str(c).strip() if c else '' for c in rows[h]]
        i_cd = tete.index('CD_NOM'); i_nom = tete.index('Nom scientifique'); i_cat = tete.index('Catégorie Liste rouge France')
        i_pop = next((i for i, x in enumerate(tete) if x.startswith('Sous-espèce') or x.startswith('Population')), None)
        for r in rows[h + 1:]:
            if not r or not r[i_nom] or str(r[i_cat] or '').strip() not in CATS:
                continue
            pop = str(r[i_pop] or '').strip() if i_pop is not None else ''
            if pop.startswith('pop.'):
                continue        # une population n'est pas un taxon TAXREF : on ne l'applique pas à l'espèce entière
            cd = T.cherche(r[i_nom], r[i_cd])
            if not cd:
                manques.append(('LRN herpéto 2026', str(r[i_nom]))); continue
            out.append(dict(cd_nom=cd, nom_source=(str(r[i_nom]) + (' ' + pop if pop else '')).strip(), type='LRN', code=str(r[i_cat]).strip(),
                            niveau='nat', territoire='France métropolitaine (Territoire)', remplace='taxon',
                            liste='Liste rouge nationale – Reptiles et amphibiens de France hexagonale (2026)',
                            source='UICN Comité français & PatriNat (2026). La Liste rouge des espèces menacées en France – Reptiles et amphibiens de France hexagonale',
                            url=UICN_HERPETO)); n += 1
    print(f'  LRN reptiles et amphibiens 2026 {n:4d}')


def corrections(T, out, manques):
    n = 0
    for r in csv.DictReader(open(os.path.join(SC, 'corrections_lrn.csv'), encoding='utf-8')):
        cd = T.cherche(r['nom'])
        if not cd:
            manques.append(('corrections LRN', r['nom'])); continue
        out.append(dict(cd_nom=cd, nom_source=r['nom'], type='LRN', code=r['code'], niveau='nat', territoire='France métropolitaine (Territoire)',
                        remplace='taxon', liste=r['liste'], source=r['source'], url=r['url'])); n += 1
    print(f'  corrections LRN {n:4d}')


def cnpn(T, out, manques):
    n = 0
    for r in csv.DictReader(open(os.path.join(SC, 'cnpn', 'arrete_2020-01-06_metropole_aida.tsv'), encoding='utf-8'), delimiter='\t'):
        cd = T.cherche(r['nom_scientifique'])
        if not cd:
            manques.append(('CNPN métropole', r['nom_scientifique'])); continue
        out.append(dict(cd_nom=cd, nom_source=r['nom_scientifique'], type='REGLSO', code='CNPN1', niveau='nat', territoire='France métropolitaine (Territoire)',
                        remplace='liste', liste="Arrêté du 6 janvier 2020 (modifié) – espèces dont la dérogation requiert l'avis du CNPN : métropole",
                        source="Arrêté du 6 janvier 2020 fixant la liste des espèces animales et végétales à la protection desquelles il ne peut être dérogé qu'après avis du CNPN, annexe Métropole (version consolidée, AIDA-INERIS)",
                        url='https://www.legifrance.gouv.fr/loda/id/JORFTEXT000041462046')); n += 1
    print(f'  CNPN métropole {n:4d}')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--db', default=os.path.join(RACINE, 'data', 'especes.db')); a = ap.parse_args()
    T = Taxref(a.db); out, manques = [], []
    anbdd(T, out, manques); uicn_herpeto(T, out, manques); corrections(T, out, manques); cnpn(T, out, manques)
    with open(os.path.join(SC, 'complements.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=CHAMPS); w.writeheader(); w.writerows(out)
    print(f'{len(out)} lignes -> sources_complementaires/complements.csv ; {len(manques)} noms absents de TAXREF métropole :')
    for m in manques:
        print('   ', m)


if __name__ == '__main__':
    main()
