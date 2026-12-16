"""Mise à jour automatique des données (lancée chaque semaine par .github/workflows/mise-a-jour.yml).

    python scripts/mise_a_jour.py [--force]

1. Lit la page officielle https://inpn.mnhn.fr/donnees-outils/referentiels-BDD et y repère les liens
   « BDC Statuts » (BDC.zip) et « TaxRef ».
2. Télécharge BDC.zip et compare son empreinte (SHA-256) à celle de la dernière construction
   (data/sources.json). TAXREF n'est retéléchargé que si son lien a changé (nouvelle version).
3. Si une source a changé (ou avec --force) : reconstruit la base (build_db.py), le site statique
   (export_static.py) et le classeur Excel (build_excel.py).
4. Veille : repère les nouvelles publications sur les pages UICN France et ANBDD (listes rouges),
   qui ne sont intégrées dans la BDC qu'avec retard, pour ouvrir une alerte.

Écrit les sorties GitHub Actions (changed, version, veille) si GITHUB_OUTPUT est défini.
Bibliothèque standard + pandas + xlsxwriter.
"""
import argparse, glob, hashlib, json, os, re, subprocess, sys, tempfile, time, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
SOURCES = os.path.join(DATA, 'sources.json')
EXTRAIT = os.path.join(DATA, 'taxref_extrait.tsv.gz')          # extrait TAXREF versionné (repli si taxref.mnhn.fr refuse l'accès)
EXTRAIT_VERSION = os.path.join(DATA, 'taxref_extrait_version.txt')
VEILLE = os.path.join(DATA, 'veille.json')
PAGE_INPN = 'https://inpn.mnhn.fr/donnees-outils/referentiels-BDD'
PAGES_VEILLE = {
    'UICN France – Liste rouge nationale': ('https://uicn.fr/especes/liste-rouge-france/', r'href="(https://uicn\.fr/(?:liste-rouge|wp-content)[^"#]+)"'),
    'ANBDD – Listes rouges de Normandie': ('https://www.anbdd.fr/biodiversite/connaissance/listes-despeces-et-listes-rouges/', r'href="(https://www\.anbdd\.fr/publication/[^"#]+)"'),
}
UA = {'User-Agent': 'enjeux-especes-france (mise a jour hebdomadaire; donnees INPN Licence Ouverte)'}
# Liens directs des fichiers (serveurs de fichiers de l'INPN), utilisés si la page est inaccessible
BDC_DEFAUT = 'https://assets.patrinat.fr/files/referentiel/BDC.zip'
TAXREF_DEFAUT = 'https://taxref.mnhn.fr/api/sources/454260/download'   # TAXREF v18


def get(url, binary=False, retries=3):
    for k in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
                data = r.read()
                return data if binary else data.decode('utf-8', 'replace')
        except Exception as e:  # noqa: BLE001
            if k == retries - 1:
                raise
            print(f'  nouvel essai ({e})'); time.sleep(10 * (k + 1))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sortie(**kv):
    f = os.environ.get('GITHUB_OUTPUT')
    for k, v in kv.items():
        print(f'{k} = {v}')
        if f:
            with open(f, 'a', encoding='utf-8') as fh:
                if '\n' in str(v):
                    fh.write(f'{k}<<FIN\n{v}\nFIN\n')
                else:
                    fh.write(f'{k}={v}\n')


def veille():
    old = json.load(open(VEILLE, encoding='utf-8')) if os.path.exists(VEILLE) else {}
    new, nouveautes = {}, []
    for nom, (url, motif) in PAGES_VEILLE.items():
        try:
            liens = sorted(set(re.findall(motif, get(url))))
        except Exception as e:  # noqa: BLE001
            print(f'Veille {nom} : page inaccessible ({e})'); liens = old.get(nom, [])
        new[nom] = liens
        if nom in old:
            nouveautes += [f'- {nom} : {l}' for l in liens if l not in old[nom]]
    json.dump(new, open(VEILLE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return '\n'.join(nouveautes)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--force', action='store_true'); a = ap.parse_args()
    os.makedirs(DATA, exist_ok=True)
    prev = json.load(open(SOURCES, encoding='utf-8')) if os.path.exists(SOURCES) else {}
    # La page sert seulement à repérer une nouvelle version de TAXREF ; si elle refuse l'accès (erreur 403 constatée
    # depuis GitHub Actions le 08/12/2026), on garde les derniers liens connus.
    try:
        page = get(PAGE_INPN, retries=1)
    except Exception as e:  # noqa: BLE001
        print(f'::warning::Page {PAGE_INPN} inaccessible ({e}) : derniers liens connus utilisés ; '
              'une nouvelle version de TAXREF ne sera pas détectée tant que la page reste inaccessible.')
        page = ''
    bdc_url = (re.findall(r'href="(https://[^"]+/BDC\.zip)"', page) or [prev.get('bdc_url') or BDC_DEFAUT])[0]
    tax = re.findall(r'href="(https://taxref\.mnhn\.fr/api/sources/\d+/download)"', page)
    if page and not tax:
        print('::warning::Lien TaxRef introuvable sur la page INPN (structure modifiée ?) : dernier lien connu utilisé.')
    taxref_url = tax[0] if tax else (prev.get('taxref_url') or TAXREF_DEFAUT)
    print('BDC :', bdc_url, '\nTAXREF :', taxref_url)
    try:
        bdc = get(bdc_url, binary=True)
    except Exception as e:  # noqa: BLE001
        sys.exit(f"Téléchargement de la BDC-Statuts impossible ({e}). Si les serveurs de l'INPN refusent GitHub, lancer la mise à jour "
                 "depuis un poste (python scripts/mise_a_jour.py --force) puis pousser docs/ et publier le classeur.")
    bdc_sha = sha(bdc)
    # La base n'est pas versionnée (trop lourde) : c'est sources.json qui dit ce qui a été publié en dernier.
    # Les sources complémentaires (listes rouges régionales ANBDD, LRN récentes, CNPN métropole) sont versionnées dans le dépôt :
    # leur modification déclenche aussi une reconstruction.
    comp = os.path.join(ROOT, 'sources_complementaires', 'complements.csv')
    comp_sha = sha(open(comp, 'rb').read()) if os.path.exists(comp) else ''
    changed = (a.force or not prev or bdc_sha != prev.get('bdc_sha256') or taxref_url != prev.get('taxref_url')
               or comp_sha != prev.get('complements_sha256', ''))
    nouveautes = veille()
    stamp = time.strftime('%Y-%m-%d')
    with open(os.path.join(DATA, 'derniere_verification.txt'), 'w', encoding='utf-8') as f:
        f.write(f'Dernière vérification des sources INPN : {stamp}\n')
    if not changed:
        print('Aucune nouvelle version des sources INPN.')
        sortie(changed='false', version=prev.get('version', ''), veille=nouveautes)
        return
    with tempfile.TemporaryDirectory() as tmp:
        zb = os.path.join(tmp, 'BDC.zip'); open(zb, 'wb').write(bdc)
        zipfile.ZipFile(zb).extractall(os.path.join(tmp, 'bdc'))
        # TAXREF : téléchargement direct ; si taxref.mnhn.fr refuse l'accès (403 depuis GitHub Actions, constaté le 08/12/2026),
        # on utilise l'extrait versionné data/taxref_extrait.tsv.gz (TAXREF change une fois par an).
        bdc_csv = sorted(glob.glob(os.path.join(tmp, 'bdc', '**', 'bdc_*_01.csv'), recursive=True)) or \
            sorted(glob.glob(os.path.join(tmp, 'bdc', '**', 'bdc*.csv'), recursive=True))
        if not bdc_csv:
            sys.exit('Fichier bdc_XX_01.csv introuvable dans BDC.zip.')
        vb = re.search(r'bdc_(\d+)', os.path.basename(bdc_csv[0]), re.I)
        tx_src, extrait_out, vt = None, '', None
        try:
            zt = os.path.join(tmp, 'taxref.zip'); open(zt, 'wb').write(get(taxref_url, binary=True))
            zipfile.ZipFile(zt).extractall(os.path.join(tmp, 'taxref'))
            tx_txt = sorted(f for f in glob.glob(os.path.join(tmp, 'taxref', '**', 'TAXREFv*.txt'), recursive=True) if re.search(r'TAXREFv\d+\.txt$', f))
            if tx_txt:
                tx_src, extrait_out = tx_txt[-1], EXTRAIT
                m = re.search(r'TAXREFv(\d+)', tx_src); vt = m.group(1) if m else '?'
        except Exception as e:  # noqa: BLE001
            print(f'::warning::TAXREF inaccessible ({e}) : extrait versionné utilisé.')
        if tx_src is None:
            if not os.path.exists(EXTRAIT):
                sys.exit("TAXREF inaccessible et aucun extrait data/taxref_extrait.tsv.gz : lancer la mise à jour depuis un poste.")
            tx_src = EXTRAIT
            vt = open(EXTRAIT_VERSION, encoding='utf-8').read().strip() if os.path.exists(EXTRAIT_VERSION) else '?'
        version = f"BDC-Statuts v{vb.group(1) if vb else '?'} / TAXREF v{vt}"
        py = sys.executable
        cmd = [py, os.path.join(ROOT, 'scripts', 'build_db.py'), '--bdc', bdc_csv[0], '--taxref', tx_src, '--version', version]
        if extrait_out:
            cmd += ['--extrait-taxref', extrait_out]
        subprocess.run(cmd, check=True)
        if extrait_out:
            open(EXTRAIT_VERSION, 'w', encoding='utf-8').write(vt + '\n')
    subprocess.run([py, os.path.join(ROOT, 'scripts', 'export_static.py')], check=True)
    subprocess.run([py, os.path.join(ROOT, 'scripts', 'build_excel.py')], check=True)
    json.dump({'bdc_url': bdc_url, 'bdc_sha256': bdc_sha, 'taxref_url': taxref_url, 'complements_sha256': comp_sha, 'version': version, 'construit_le': stamp},
              open(SOURCES, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sortie(changed='true', version=version, veille=nouveautes)


if __name__ == '__main__':
    main()
