# Historique de la discussion (claude.ai, 7–8 décembre 2026)

Résumé de la conversation d'origine, pour reprendre le travail dans Claude Code.

1. **Demande initiale.** Un tableau des espèces avec nom scientifique, liste rouge nationale, listes rouges régionales, niveau de protection, directives, CNPN ou autres, plus un calcul de niveau d'enjeu. Toutes les infos devaient venir de sites officiels.
   - Précisions de Guillaume : « toutes les espèces présentes en France », niveau national décliné sur toutes les régions, grille standard pondérée.

2. **Récupération des données.** Le bac à sable de Claude n'avait pas accès aux sites de l'INPN. Avec l'accord de Guillaume, Claude a téléchargé **BDC.zip** (BDC-Statuts v18) puis **TAXREF_v18_2025.zip** depuis https://inpn.mnhn.fr/donnees-outils/referentiels-BDD, avec le navigateur intégré de l'application. Les fichiers sont dans le dossier Téléchargements de Guillaume.
   - Remarque : l'ancienne URL `inpn.mnhn.fr/telechargement/referentielEspece/bdc-statuts-especes` renvoyait une erreur 500. Le site INPN a été refondu et les fichiers sont désormais sur `assets.patrinat.fr`.

3. **Premier livrable.** *Enjeux especes France - BDC Statuts v18.xlsx* : 33 828 taxons, onglets national et régional, 833 000 formules modifiables.
   - Retour de Guillaume : **« imbuvable »**.

4. **Optimisation.** Réduction aux 13 916 taxons patrimoniaux présents en France (−59 %). Deux livrables :
   - un **explorateur web** (artifact claude.ai « Enjeux espèces France ») : recherche, filtres, fiche, liste d'inventaire, barème modifiable ;
   - un **Excel allégé** : valeurs sans formules, une colonne par région.

5. **Page de recherche dans Excel.** Demande d'une « macro de recherche ». Livré *Enjeux especes France - recherche.xlsx* : une feuille Recherche par formules (sans VBA), avec 7 critères, 100 résultats et une fiche complète avec le détail par région.

6. **Ce projet.** Demande d'exporter la discussion vers Claude Code et de réaliser une application. Projet livré :
   - application locale Python + SQLite + interface web ;
   - fiche détaillée avec les textes de référence ;
   - export CSV, impression, liens `#t-<cd_ref>` ;
   - tests.

7. **Hébergement.** Question : « est-il accessible par d'autres ? ». Réponse : non, le serveur local n'écoute que 127.0.0.1. Guillaume veut un hébergement. Choix : **public, gratuit, GitHub**.
   - Ajouts : export en site statique (`scripts/export_static.py` → `docs/`), GitHub Pages, CI de tests, procédure dans DEPLOIEMENT.md.

8. **Toutes les espèces, format BD_Statuts, mise à jour hebdomadaire** (08/12/2026). Guillaume a fourni son classeur de référence `BD_Statuts_Amphibiens.xlsm`. Il a demandé :
   - que la base contienne **toutes** les espèces des fichiers INPN/TAXREF ;
   - qu'elle reprenne la **structure** du classeur ;
   - qu'elle se mette à jour **chaque semaine** et s'intègre directement dans l'application.

   Il citait aussi ses sources : UICN France, ANBDD Normandie, DREAL pour les ZNIEFF, CITES pour la protection, Natura 2000, PNA et CNPN au cas par cas.

   Réponse :
   - la BDC-Statuts compile déjà ces sources, CNPN compris (arrêté du 06/01/2020) ;
   - **la CITES ne sert pas à la protection nationale** (commerce international) ;
   - périmètre : présence en métropole d'après TAXREF ;
   - 122 781 taxons et 392 080 noms ;
   - méthode d'enjeu du classeur reprise, avec **8 bugs corrigés et vérifiés** en recalculant son classeur (voir CLAUDE.md) ;
   - GitHub Actions chaque lundi, plus une veille UICN/ANBDD.

9. **Mise en ligne et retours (08/12/2026)**. Le dépôt GSF-admin-maker/enjeux-especes-france a été poussé par Claude. Guillaume a activé Pages et lancé la mise à jour, qui a échoué : la page INPN répondait 403 depuis GitHub. Sans release, le lien du classeur menait à une erreur 404. Ses demandes :
   - export Excel identique à l'onglet Tableau (capture fournie) ;
   - noms sans correspondance signalés ;
   - recherche de plusieurs espèces au clavier (« pigeon et cigogne ») ;
   - correction du 404.

   Tout a été fait. Le « Très fort » du Pélobate sur sa capture s'explique par le bug n°8 de son classeur : le bon résultat est « Fort ».

## Décisions et points ouverts
- **CNPN** : ce n'est pas un statut d'espèce mais l'instance qui donne son avis sur les dérogations espèces protégées. La liste CNPN/CSRPN (arrêté du 06/01/2020) n'est pas dans la BDC : piste d'évolution.
- **Barème** : abandon de la grille provisoire (points 0-4) au profit de la méthode du classeur BD_Statuts (moyennes protection et responsabilité).
- **Listes publiées hors BDC** (PDF ANBDD, chapitres UICN récents) : la veille les signale, mais leur intégration reste manuelle.
- **Enjeu calculé** = enjeu patrimonial a priori. Sur site, il reste à ajuster (effectifs, reproduction, fonctionnalité).

## 16/12/2026 — retours de l'utilisateur sur les statuts
- LRR Normandie : intégration des 9 tableaux officiels ANBDD (oiseaux nicheurs 2024 manquaient dans la BDC v18).
- LRN : liste rouge reptiles et amphibiens de France hexagonale 2026 (UICN) ; Couleuvre helvétique LC, Lézard vivipare NT (LC en 2015). Corrections sourcées : Sérotine commune NT (2017), Tarier pâtre NT (2016), absents de la BDC v18.
- Lézard vivipare, LRR Normandie : VU dans la BDC **et** dans le tableau ANBDD 2022 ; c'est la LRN qui changeait (NT en 2026). À confirmer avec l'utilisateur.
- Sympetrum danae : CR* bien présent en LRR Normandie mais ignoré par le calcul (CR* absent de l'ordre des catégories) ; corrigé partout.
- PNA échus (ex. chiroptères 2016-2025) : reclassés « terminé ».
- CNPN : la BDC attribue à toute la France les espèces listées pour l'outre-mer ; remplacée par l'annexe Métropole (429 taxons au lieu de 608). Légifrance (lien de l'utilisateur) refuse les robots : texte consolidé lu sur AIDA-INERIS ; l'arrêté du 9 juin 2026 n'a retiré que 3 plantes corses.
- Sérotine commune : la fiche et le tableau s'affichaient correctement sur le site ; ce qui manquait était la LRN (NT) et la LRR Normandie.
- Flore ZH / EEE : non fait, le fichier « BD statut flore » annoncé n'était pas joint.

## 22/12/2026 — barème
- Demande : barème modifiable par tous, mais retour au calcul de base à chaque nouvelle connexion. Le barème n'est plus enregistré dans le navigateur ; l'export Excel indique s'il a été modifié.
