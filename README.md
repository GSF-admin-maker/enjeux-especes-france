# Enjeux espèces France

Statuts officiels et niveau d'enjeu de conservation de **toutes les espèces et sous-espèces présentes en France métropolitaine** (TAXREF, environ 123 000 taxons, synonymes compris). Les données viennent de l'INPN : BDC-Statuts et TAXREF. Le projet a trois volets :

- **une application web** : recherche, filtres par région et département, fiche complète avec les textes de référence, enjeu calculé, liste d'inventaire à coller, export CSV ;
- **un classeur Excel `BD_Statuts_France.xlsx`** au format du classeur BD_Statuts (onglets Formulaire, Statuts, Tableau, Base, Calcul_Enjeu, Enjeu) ;
- **une mise à jour automatique chaque semaine** dès que l'INPN publie une nouvelle version.

## Démarrer en local (Windows)
1. Installer Python 3.9 ou plus récent depuis https://www.python.org/downloads/ en cochant « Add python.exe to PATH ».
2. Double-cliquer sur **`lancer.bat`**. Le navigateur s'ouvre sur l'application, et le classeur Excel se télécharge depuis le lien en bas de page.

Si `data/especes.db` manque (cas d'un projet récupéré depuis GitHub), téléchargez `especes.db.zip` dans la dernière *release* du dépôt et dézippez-le dans `data/`.

## Mettre en ligne et automatiser
Pas à pas : **[DEPLOIEMENT.md](DEPLOIEMENT.md)** (GitHub Pages, gratuit, public, mise à jour chaque lundi).

## Méthode d'enjeu
C'est la méthode de l'onglet Calcul_Enjeu du classeur BD_Statuts, avec plusieurs bugs corrigés : voir `CLAUDE.md`. Le barème se modifie dans l'application, en bas de page.

## Reconstruire les données à la main
```
pip install -r requirements.txt
python scripts/mise_a_jour.py --force        # télécharge les sources INPN et reconstruit tout
```

## Tests
```
python -m unittest discover tests
node tests/scoring.test.js
```
