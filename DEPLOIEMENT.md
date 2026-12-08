# Mettre l'application en ligne sur GitHub Pages (gratuit, public)

Le dossier `docs/` contient l'application en **site statique** : de simples fichiers, sans serveur à faire tourner. GitHub Pages les héberge gratuitement à une adresse du type :

**https://VOTRE-IDENTIFIANT.github.io/enjeux-especes-france/**

Comptez une vingtaine de minutes la première fois.

## Étape 1 — Créer le compte et le dépôt
1. Créez un compte sur https://github.com (gratuit) si ce n'est pas déjà fait.
2. En haut à droite, cliquez sur **+ → New repository**.
   - Repository name : `enjeux-especes-france`
   - Visibilité : **Public**. GitHub Pages est gratuit pour les dépôts publics.
   - Ne cochez rien d'autre (pas de README, de .gitignore ni de licence : le projet les a déjà).
   - Cliquez sur **Create repository**.

## Étape 2 — Envoyer le projet (deux méthodes au choix)

### A. Avec Claude Code (le plus simple si vous l'utilisez)
Ouvrez un terminal dans le dossier `enjeux-especes-france`, lancez `claude` et demandez :
> « Initialise git, fais un premier commit et pousse le projet sur https://github.com/VOTRE-IDENTIFIANT/enjeux-especes-france »

Claude Code vous guidera pour la connexion à GitHub (commande `gh auth login`).

### B. Avec GitHub Desktop (sans ligne de commande)
1. Installez https://desktop.github.com et connectez-vous avec votre compte.
2. **File → Add local repository** → choisissez le dossier `enjeux-especes-france`. GitHub Desktop propose alors de « create a repository » : acceptez.
3. Écrivez un résumé (« Première version »), cliquez sur **Commit to main**, puis sur **Publish repository**. Gardez le même nom et **décochez « Keep this code private »**.

N'utilisez pas l'envoi par glisser-déposer sur le site de GitHub : il est limité à 100 fichiers par envoi, et le projet en compte près de 300.

## Étape 3 — Autoriser la mise à jour automatique
1. Sur la page du dépôt : **Settings → Actions → General**.
2. Tout en bas, « Workflow permissions » : cochez **Read and write permissions** → **Save**.
   Sans ce réglage, la mise à jour hebdomadaire ne peut ni publier le site ni le classeur.

## Étape 4 — Activer GitHub Pages
1. Sur la page du dépôt : **Settings → Pages**.
2. Rubrique « Build and deployment » :
   - Source : **Deploy from a branch**
   - Branch : **main**, dossier **/docs** → **Save**.
3. Attendez une à deux minutes, puis rechargez la page. L'adresse du site s'affiche en haut (« Your site is live at… »).

Chaque espèce a sa propre adresse, par exemple `…/enjeux-especes-france/#t-3807` pour la Pie-grièche écorcheur.

## Étape 5 — Lancer la première mise à jour (une seule fois)
1. Onglet **Actions** → « Mise à jour hebdomadaire des données INPN » → **Run workflow**, puis cochez « force » → **Run workflow**.
2. Comptez une dizaine de minutes. Le workflow télécharge les fichiers officiels de l'INPN, reconstruit la base, le site et le classeur Excel, puis publie le tout.
3. Le classeur et la base apparaissent dans **Releases** (colonne de droite du dépôt). Le lien « Télécharger le classeur Excel » du site pointe toujours vers la dernière version.

Ensuite, tout est automatique : **chaque lundi**, le workflow vérifie si l'INPN a publié une nouvelle version de la BDC-Statuts ou de TAXREF. Si oui, il met à jour le site et le classeur. Il surveille aussi les pages des listes rouges UICN France et ANBDD (Normandie). Quand une nouvelle liste y paraît, il ouvre un ticket (onglet **Issues**), car l'INPN l'intègre avec retard. GitHub vous prévient par e-mail.

## Quand TAXREF change (environ une fois par an)
Le site de l'INPN refuse les connexions venant des serveurs de GitHub pour la page des référentiels et pour TAXREF. Le fichier BDC-Statuts, lui, reste accessible. La mise à jour hebdomadaire suit donc la BDC-Statuts automatiquement. Pour TAXREF, elle utilise un extrait gardé dans le dépôt (`data/taxref_extrait.tsv.gz`).
Quand l'INPN publie une nouvelle version de TAXREF, lancez une fois la mise à jour depuis votre ordinateur, puis poussez le résultat (ou demandez-le à Claude Code) :
```
pip install -r requirements.txt
python scripts/mise_a_jour.py --force
```

## Modifier l'application
Après une modification de l'interface (`static/`), lancez `python scripts/export_static.py`, puis commit + push. Il est plus simple de demander à Claude Code de le faire. Les tests se lancent automatiquement à chaque envoi (onglet **Actions**).

## À savoir
- Le site est **public** : toute personne qui a l'adresse peut le consulter, et les moteurs de recherche peuvent l'indexer. Les données INPN sont publiques (Licence Ouverte Etalab 2.0). La source est citée en bas de page, comme la licence l'exige.
- L'adresse contient votre identifiant GitHub. Pour une adresse personnalisée (ex. `enjeux-especes.fr`), achetez un nom de domaine (environ 10 €/an) puis déclarez-le dans Settings → Pages → Custom domain.
- Les réglages de barème et les filtres sont gardés dans le navigateur de chaque visiteur. Ils ne sont pas partagés.
- Limites de GitHub Pages : 1 Go par site et 100 Go de trafic par mois. Le site fait environ 57 Mo, compressés à l'envoi : un visiteur télécharge environ 3 Mo.
- Le fichier `data/especes.db` (93 Mo) n'est volontairement pas envoyé sur GitHub, car il dépasse la limite de 100 Mo par fichier. Il est publié dans les releases.
- Les tâches planifiées de GitHub s'arrêtent après 60 jours sans activité sur le dépôt. Le workflow enregistre donc chaque lundi la date de vérification pour rester actif.
