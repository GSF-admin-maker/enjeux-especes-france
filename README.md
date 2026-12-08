# Enjeux espèces France

Statuts officiels et niveau d'enjeu de conservation de **toutes les espèces et sous-espèces présentes en France métropolitaine** (TAXREF, environ 123 000 taxons, synonymes compris). Les données viennent de l'INPN : BDC-Statuts et TAXREF. Le projet a trois volets :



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
