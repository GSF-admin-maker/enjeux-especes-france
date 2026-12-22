# CLAUDE.md — Enjeux espèces France

Contexte pour Claude Code. Projet issu d'une discussion sur claude.ai (7-8 déc. 2026) avec Guillaume, responsable QSE / HSE en Normandie. Historique complet : `notes/HISTORIQUE.md`.

## Ce que fait le projet
Pour **toutes les espèces et sous-espèces présentes en France métropolitaine** (TAXREF, ~123 000 taxons, ~392 000 noms avec synonymes), le projet produit :
1. une **application web** (`static/`), publiée sur GitHub Pages depuis `docs/` : recherche, filtres région et département, fiche complète, enjeu, liste d'inventaire, export ;
2. un **classeur Excel `BD_Statuts_France.xlsx`** au format exact du classeur de référence de l'utilisateur (`BD_Statuts_Amphibiens.xlsm`), étendu à toutes les espèces ;
3. une **mise à jour automatique hebdomadaire** (GitHub Actions) à partir des fichiers officiels de l'INPN.

Usage visé : volet faune-flore d'études d'impact, de diagnostics écologiques et de dossiers ICPE.

## Lancer
- Windows : `lancer.bat`. Sinon : `python server.py` → http://127.0.0.1:8765. Nécessite `data/especes.db`.
- La base n'est pas versionnée (93 Mo). Deux façons de l'obtenir :
  - la reconstruire : `python scripts/build_db.py --bdc <bdc_XX_01.csv> --taxref <TAXREFvXX.txt>` ;
  - prendre `especes.db.zip` dans la dernière release GitHub.
- Tests : `python -m unittest discover tests` et `node tests/scoring.test.js`.
- Chaîne complète (comme la CI) : `python scripts/mise_a_jour.py --force`.

## Architecture
```
scripts/territoires.py   référentiel métropole : 13 régions, 22 anciennes régions, 96 départements (libellés du classeur de référence)
scripts/build_db.py      TAXREF + BDC-Statuts → data/especes.db (tables taxon, nom, statut, document, territoire, meta)
scripts/build_excel.py   base → data/BD_Statuts_France.xlsx (xlsxwriter, mode mémoire constante)
scripts/export_static.py base → docs/ (site statique GitHub Pages)
scripts/mise_a_jour.py   chaîne hebdomadaire : détecte une nouvelle version INPN, reconstruit tout, veille UICN/ANBDD
server.py                serveur local (bibliothèque standard) : /api/taxa, /api/taxon/<cd>, /api/noms, /BD_Statuts_France.xlsx
static/scoring.js        MÉTHODE D'ENJEU : source unique de vérité (navigateur + tests Node)
static/app.js            interface ; mode statique si <html data-static="1"> (ajouté par l'export)
docs/                    site publié, entièrement régénéré par export_static.py (ne rien y ranger d'autre)
.github/workflows/mise-a-jour.yml   chaque lundi : vérification INPN, rebuild, commit docs/, release (xlsx + base), issue de veille
.github/workflows/tests.yml         tests à chaque push
```
Format compact d'un taxon (`/api/taxa`, `docs/data/taxa.json`) : il est décrit en tête de `static/scoring.js`. Les statuts territoriaux y sont aplatis en triplets (territoire, sorte, valeur).

## Données : sources officielles uniquement
- **BDC-Statuts** (INPN/PatriNat) : https://assets.patrinat.fr/files/referentiel/BDC.zip
- **TAXREF** : lien « TaxRef » sur https://inpn.mnhn.fr/donnees-outils/referentiels-BDD. L'identifiant `/api/sources/<id>/download` change à chaque version : `mise_a_jour.py` le relit sur la page.
- La BDC compile déjà les sources citées par l'utilisateur :
  - listes rouges UICN France et régionales ;
  - arrêtés de protection, avec leur territoire d'application ;
  - directives (EUR-Lex) ;
  - ZNIEFF déterminantes (listes DREAL) ;
  - PNA ;
  - **avis CNPN** : code `CNPN1` du type `REGLSO`, arrêté du 6 janvier 2020, 608 taxons présents en métropole.
- **La CITES n'est pas une source de protection nationale.** C'est le règlement du commerce international (exemple de la girafe). Elle figure dans le bloc « Réglementation » (codes CCA, CCB… du règlement UE).
- Hors BDC, non disponibles, colonnes laissées vides : priorité d'action publique nationale, SCAP nationale et régionale.
- Décalage connu : la BDC intègre les nouvelles listes avec retard (exemples : LR nationale reptiles-amphibiens 2026, LR Normandie oiseaux nicheurs 2025, poissons 2026). La veille hebdomadaire ouvre une issue GitHub dès qu'une publication apparaît sur les pages UICN ou ANBDD. L'intégration d'une liste publiée seulement en PDF reste manuelle.

### Sources complémentaires (hors BDC ou plus récentes) — `sources_complementaires/`
Préparées par `python scripts/importer_sources.py` (à relancer quand on ajoute ou met à jour un fichier) → `complements.csv`, fusionné par `build_db.py` :
- `anbdd/*.xlsx` : 9 listes rouges régionales de Normandie (ANBDD) ; remplacent la LRR Normandie de la BDC pour les taxons cités (oiseaux nicheurs 2024 absents de la BDC v18) ;
- `uicn/lrn_reptiles_amphibiens_2026.xlsx` : LRN reptiles et amphibiens de France hexagonale 2026 (UICN), prioritaire sur la LRN 2015 de la BDC ; les lignes « pop. » sont ignorées ;
- `corrections_lrn.csv` : catégories LRN manquantes dans la BDC v18, une ligne par taxon avec la source (Sérotine commune NT 2017, Tarier pâtre NT 2016) ;
- `cnpn/arrete_2020-01-06_metropole_aida.tsv` : **annexe Métropole** de l'arrêté CNPN (version consolidée AIDA-INERIS ; Légifrance refuse les robots). Elle **remplace** le code `CNPN1` de la BDC, qui attribue à « France (État) » des espèces listées pour un seul territoire d'outre-mer (608 taxons au lieu de 429).
Colonne `remplace` : `taxon` (même taxon, type, territoire) ou `liste` (toute la liste BDC de même type et code). Une modification de `complements.csv` déclenche la reconstruction hebdomadaire (empreinte dans `data/sources.json`).
- **PNA échus** : un PNA « en cours » dont la période se termine avant l'année en cours (« 2016-2025 ») est reclassé « terminé » par `build_db.py`.
- **CR\*** (présumé disparu) : affiché tel quel, compté comme CR (5 points) dans l'application et le classeur.

### Pièges connus
- Lire avec `keep_default_na=False` : sinon le code liste rouge « NA » devient une valeur manquante.
- `CR*` (présumé disparu) se classe comme CR.
- Plusieurs listes pour un même lieu (oiseaux nicheurs, hivernants, de passage) : on garde le pire statut.
- Les territoires BDC sont des codes INSEE (`INSEER<nn>`, `INSEED<dd>`). Une ancienne et une nouvelle région peuvent partager un code (Bretagne 53, PDL 52, PACA 93, Corse 94, IDF 11) : on les distingue par `NIVEAU_ADMIN`.
- Périmètre : statut de présence TAXREF `FR` ∈ {P, E, S, C, I, J, M, B} et rang espèce ou infraspécifique. Les statuts d'outre-mer sont exclus.

## Méthode d'enjeu : celle du classeur de référence (onglet Calcul_Enjeu)
Note = (C1 protection nationale + C1.1 régionale + C1.2 départementale + C2 directives) ÷ 3 + (C3 ZNIEFF + C4 LR France + C5 LR régionale + C6 PNA en cours) ÷ 3.

Points :
- protection nationale : articles 1 à 3 = 4, autres articles = 3 ;
- protection régionale ou départementale = 4 ;
- DH : II = 4, IV = 4, II prioritaire = 5, V = 1 ; DO annexe I = 4 ;
- ZNIEFF = 1 ;
- listes rouges : CR 5, EN 4, VU 3, NT 2 ;
- PNA en cours = 4.

Classes : 0 très faible, ≤ 1 faible, ≤ 2,5 modéré, ≤ 4 fort, > 4 très fort.

Contexte :
- sans région, seuls les critères nationaux comptent ;
- avec une région, la LR et la protection régionales viennent de la nouvelle région en priorité, sinon de l'ancienne région du département choisi (sans département : la pire des anciennes régions) ;
- la protection départementale ne compte que si un département est choisi ;
- ZNIEFF compte si l'espèce est déterminante dans le département, l'ancienne région ou la région.

**Bugs du classeur de référence, corrigés.** Ils ont été vérifiés en recalculant le classeur d'origine avec 12 espèces sur Normandie / Haute-Normandie / Seine-Maritime :
1. le critère ZNIEFF n'était **jamais compté** : Statuts!Z renvoyait « Oui », alors que Calcul_Enjeu!X testait « Déterminante ZNIEFF » ;
2. une espèce en DH II **et** IV (libellé « Annexes II et IV ») avait **0 point** de directive : Triton crêté 3,00 au lieu de 4,67, Sonneur 4,00 au lieu de 5,67 ;
3. la Directive Oiseaux n'était pas comptée ;
4. la protection nationale « Article 1 » (flore) n'était pas comptée ;
5. la LR régionale concaténait l'ancienne et la nouvelle région (« VUEN » → 0 point) ;
6. il y avait un trou entre les seuils 1 et 1,1 ;
7. une référence `#REF!` cassait la sensibilité régionale ;
8. une cellule vide renvoyée par une recherche valait 0, ce qui faisait compter un PNA inexistant. **Constaté dans Excel par l'utilisateur** : le Pélobate brun (PNA *terminé*) sortait « Très fort » (5,33) au lieu de « Fort » (4,00).

Après correction, les espèces non touchées donnent le même résultat qu'avec le classeur d'origine : Salamandre 2,33, Alyte 3,67.

**Conséquence de la méthode, à garder en tête** : toute espèce protégée au niveau national a au moins 4 ÷ 3 = 1,33, donc au moins « Modéré », même une espèce commune comme la Mésange charbonnière. C'est voulu par la méthode, pas un bug.

Toute modification du calcul passe par `static/scoring.js` **et** par `scripts/build_excel.py` (formules de Calcul_Enjeu), en gardant `tests/scoring.test.js` au vert. Les valeurs attendues des tests viennent du classeur recalculé.

## Classeur Excel (build_excel.py)
- Mêmes onglets et mêmes colonnes que la référence : Accueil, Formulaire, Statuts (A:AV), Tableau, Base (blocs A:J localités, L:Q noms, S:T LRN, V:X PN, Z:AB directives, AD:AF PNA, AH:AL ZNIEFF, AN:AQ LRR, AS:AW PR, AY:BC PD, BE:BF CNPN, BH…DP conventions, LR Europe et monde, réglementations, sensibilités), Calcul_Enjeu (A:AT), Enjeu.
- Écarts :
  - pas de VBA : les macros d'origine ne faisaient que remettre « OUI » ou étaient des enregistrements parasites. Les bascules OUI/NON passent par des listes déroulantes ;
  - le bloc noms contient aussi les synonymes, donc les anciens noms sont reconnus ;
  - les recherches sont neutralisées quand la ligne est vide (performances).
- 500 lignes de saisie (option `--lignes`). Le fichier fait environ 22 Mo.
- Vérifier une modification : `python scripts/build_excel.py --out /tmp/t.xlsx --lignes 20 --exemple "Triturus cristatus" …`, puis recalculer avec LibreOffice et lire les valeurs.

## Recherche et export (application)
- **Barème modifiable** : chacun peut le modifier pendant sa visite, mais il n'est **jamais enregistré** (pas de localStorage). Chaque ouverture ou rechargement de la page repart du barème de base (`DEFAULT` de scoring.js) ; un barème laissé par une ancienne version est effacé au chargement. Un barème modifié est signalé sous le bouton et dans l'onglet « Informations » de l'export.
- La recherche accepte plusieurs espèces : « pigeon et cigogne », « pigeon, cigogne », « Triturus; Bufo » (séparateurs : et, ou, virgule, point-virgule, barre oblique). Un groupe de mots sans résultat est retenté mot par mot.
- Les synonymes TAXREF sont cherchés aussi (noms.json chargé à la demande).
- Les noms sans aucune correspondance (recherche ou liste collée) s'affichent dans un encadré, avec des suggestions par distance d'édition. Un clic sur une suggestion la remplace dans la recherche.
- « Exporter le tableau Excel » : ExcelJS 4.4.0 (jsdelivr), chargé au clic. L'onglet Tableau reproduit la mise en forme de l'onglet Tableau du classeur de référence : Calibri 9, en-tête 9CE09F, couleurs UICN (RE 5A1963, CR D3001B, EN FBBF00, VU FFED00, NT FBF2CA, LC DEEDD3), « Article » FCE4D6, « Annexe » DDEBF7, enjeux (Très fort AE769F, Fort ED6565, Modéré FEBE2E, Faible FFFF79, Très faible FFFFBD). L'export ajoute les onglets « Noms non reconnus » et « Informations ».

## Hébergement et automatisation
- Site public gratuit sur GitHub Pages (branche `main`, dossier `/docs`). Procédure dans `DEPLOIEMENT.md`.
- Mise à jour chaque lundi par `mise-a-jour.yml`.
  - Si l'empreinte de BDC.zip ou le lien TAXREF a changé, on reconstruit tout, on commite `docs/` et on publie une release (classeur + base).
  - Sinon, on commite seulement `data/derniere_verification.txt` : ce commit hebdomadaire évite que GitHub désactive la tâche planifiée après 60 jours sans activité.
- Le lien de téléchargement Excel du site pointe vers `releases/latest/download/BD_Statuts_France.xlsx`. Il faut une première exécution manuelle (Actions → Run workflow, « force »).
- **Accès à l'INPN depuis GitHub Actions** : la page inpn.mnhn.fr/donnees-outils/referentiels-BDD a répondu 403 au premier lancement (08/12/2026), car son pare-feu refuse les robots. Décision : **ne pas contourner ce pare-feu** (pas d'usurpation de navigateur). La page devient facultative : en cas de refus, on télécharge directement les fichiers sur assets.patrinat.fr et taxref.mnhn.fr avec les derniers liens connus. Une nouvelle version de TAXREF n'est alors pas détectée tant que la page reste fermée. Si les serveurs de fichiers refusent aussi, il faut lancer la mise à jour depuis un poste. Le workflow Tests affiche un diagnostic d'accès. Diagnostic du 08/12/2026 depuis GitHub : page INPN 403, **BDC.zip accessible**, **TAXREF 403**.
- **Extrait TAXREF versionné** : `data/taxref_extrait.tsv.gz` (7,9 Mo ; taxons de métropole et synonymes, mêmes colonnes que TAXREF) et `data/taxref_extrait_version.txt`. Quand TAXREF est inaccessible, la reconstruction l'utilise ; on a vérifié que la base obtenue est identique à celle construite avec le TAXREF complet. Une mise à jour lancée depuis un poste qui accède à TAXREF régénère l'extrait (`build_db.py --extrait-taxref`), qu'il faut ensuite pousser. C'est la seule étape manuelle, environ une fois par an, quand une nouvelle version de TAXREF sort.
- Le dépôt doit autoriser l'écriture aux workflows : Settings → Actions → General → Workflow permissions → Read and write.
- Données INPN sous Licence Ouverte Etalab 2.0 : citer la source et ne jamais présenter l'application comme un service officiel de l'INPN.

## Préférences de l'utilisateur
- Tout en français. Il veut un interlocuteur exigeant : signaler les limites, les hypothèses et les erreurs, y compris dans ses propres sources ou son classeur.
- Il veut toutes les espèces, des sources officielles, une structure identique à son classeur de référence, et une mise à jour automatique.
- Poste Windows.

## Pistes d'évolution
- Flore : colonnes ZH (arrêté du 24 juin 2008, annexe II table A, sous-espèces comprises) et EEE (avérée / potentielle) — en attente du classeur « BD statut flore » de l'utilisateur pour la source EEE et la mise en page.
- Autres listes rouges nationales récentes publiées hors BDC (à ajouter dans `sources_complementaires/`).
- Enjeux régionaux officiels (ex. DREAL Occitanie) à charger dans l'onglet Enjeu et dans l'application.
- Priorité d'action publique et SCAP : chercher une source INPN téléchargeable.
- Enjeu local (stationnel) à dire d'expert, avec saisie dans l'application.
