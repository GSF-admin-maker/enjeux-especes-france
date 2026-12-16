"""Tests : python -m unittest discover tests
Les tests de la base et du serveur sont ignorés si data/especes.db est absent (dépôt GitHub : la base est publiée en release)."""
import json, os, socket, subprocess, sys, time, unittest, urllib.request, urllib.error, sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, 'data', 'especes.db')
DOCS = os.path.join(ROOT, 'docs')
HAS_DB = os.path.exists(DB)


def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


@unittest.skipUnless(HAS_DB, 'data/especes.db absent')
class TestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con = sqlite3.connect(DB)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def q(self, sql, *a):
        return self.con.execute(sql, a).fetchall()

    def test_toutes_les_especes_de_metropole(self):
        n = self.q('SELECT COUNT(*) FROM taxon')[0][0]
        self.assertGreater(n, 100000)                       # ~123 000 en v18 : pas seulement les espèces à statut
        self.assertGreater(self.q('SELECT COUNT(*) FROM nom WHERE valide=0')[0][0], 100000)   # synonymes

    def test_pas_d_espece_exotique_absente(self):
        # La girafe est inscrite à la CITES mais absente de France : elle ne doit pas figurer
        self.assertEqual(self.q("SELECT COUNT(*) FROM taxon WHERE nom LIKE 'Giraffa%'")[0][0], 0)

    def test_pas_de_statut_outre_mer(self):
        self.assertEqual(self.q("SELECT COUNT(*) FROM statut WHERE territoire IN ('Guyane','Martinique','Réunion','Mayotte','Guadeloupe')")[0][0], 0)
        self.assertEqual({r[0] for r in self.q("SELECT DISTINCT territoire FROM statut WHERE type='LRN'")}, {'France métropolitaine (Territoire)'})

    def test_especes_reference(self):
        # Valeurs vérifiées dans la BDC-Statuts v18
        self.assertIn(('PN', 'Article 3'), self.q("SELECT type, libelle FROM statut WHERE cd_ref=3807"))           # Pie-grièche écorcheur
        self.assertIn(('DO', 'Annexe I (Directive Oiseaux)'), self.q("SELECT type, libelle FROM statut WHERE cd_ref=3807"))
        self.assertIn(('LRR', 'EN', 'Bretagne'), self.q("SELECT type, code, territoire FROM statut WHERE cd_ref=3807 AND type='LRR'"))
        self.assertIn(('ZDET', 'Haute-Normandie'), self.q("SELECT type, territoire FROM statut WHERE cd_ref=139 AND type='ZDET'"))  # Triton crêté

    def test_cnpn(self):
        n = self.q("SELECT COUNT(DISTINCT cd_ref) FROM statut WHERE code='CNPN1'")[0][0]
        # annexe « Métropole » de l'arrêté du 6 janvier 2020 : 458 lignes, dont 429 taxons présents en métropole selon TAXREF.
        # La BDC v18 en donnait 608 : elle attribue à la France entière les espèces listées pour un seul territoire d'outre-mer.
        self.assertTrue(400 < n < 470, n)
        self.assertTrue(self.q("SELECT 1 FROM statut WHERE cd_ref=212 AND code='CNPN1'"))   # Sonneur à ventre jaune
        self.assertFalse(self.q("SELECT 1 FROM statut WHERE cd_ref=3807 AND code='CNPN1'"))  # Pie-grièche écorcheur : pas dans l'annexe Métropole

    def test_sources_complementaires(self):
        q = lambda cd, t, terr: self.q("SELECT code FROM statut WHERE cd_ref=? AND type=? AND territoire=?", cd, t, terr)
        nat = 'France métropolitaine (Territoire)'
        self.assertEqual(q(65312, 'LRR', 'Normandie'), [('CR*',)])     # Sympetrum danae, LRR odonates Normandie
        self.assertEqual(q(79278, 'LRR', 'Normandie'), [('VU',)])      # Lézard vivipare, LRR reptiles Normandie 2022
        self.assertEqual(q(79278, 'LRN', nat), [('NT',)])              # Lézard vivipare, LRN 2026
        self.assertEqual(q(851674, 'LRN', nat), [('LC',)])             # Couleuvre helvétique, LRN 2026
        self.assertEqual(q(199425, 'LRN', nat), [('NT',)])             # Tarier pâtre, LRN oiseaux 2016
        self.assertEqual(q(60360, 'LRN', nat), [('NT',)])              # Sérotine commune, LRN mammifères 2017
        self.assertGreater(self.q("SELECT COUNT(DISTINCT cd_ref) FROM statut s JOIN taxon t USING(cd_ref) WHERE s.type='LRR' AND s.territoire='Normandie' AND t.groupe='Oiseaux'")[0][0], 150)

    def test_pna_echus(self):
        # PNA chiroptères 2016-2025 : terminé en 2026
        self.assertFalse(self.q("SELECT 1 FROM statut WHERE cd_ref=60360 AND type='PNA'"))

    def test_dh_prioritaire(self):
        self.assertTrue(self.q("SELECT 1 FROM statut WHERE type='DH' AND libelle='Annexe II prioritaire'"))

    def test_na_pas_perdu(self):
        self.assertGreater(self.q("SELECT COUNT(*) FROM statut WHERE code='NA'")[0][0], 0)

    def test_synonyme(self):
        self.assertEqual(self.q("SELECT cd_ref FROM nom WHERE nom='Rana esculenta'")[0][0], 444440)


@unittest.skipUnless(HAS_DB, 'data/especes.db absent')
class TestServeur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        cls.p = subprocess.Popen([sys.executable, os.path.join(ROOT, 'server.py'), '--no-browser', '--port', str(cls.port)],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(150):
            try:
                urllib.request.urlopen(f'http://127.0.0.1:{cls.port}/api/meta'); break
            except Exception:
                time.sleep(0.2)

    @classmethod
    def tearDownClass(cls):
        cls.p.terminate(); cls.p.wait()

    def get(self, path):
        with urllib.request.urlopen(f'http://127.0.0.1:{self.port}{path}') as r:
            return r.status, r.read()

    def test_taxa(self):
        data = json.loads(self.get('/api/taxa')[1])
        self.assertEqual(len(data) - 1, data[0]['n_taxons'])
        t = next(x for x in data[1:] if x[0] == 3807)
        self.assertEqual((t[9], t[10], t[13]), ('NT', 'Article 3', 'I'))

    def test_fiche(self):
        d = json.loads(self.get('/api/taxon/3807')[1])
        self.assertEqual(d['taxon']['nom'], 'Lanius collurio')
        self.assertTrue(any(s['type'] == 'DO' for s in d['statuts']))

    def test_noms(self):
        noms = json.loads(self.get('/api/noms')[1])
        self.assertIn(['Rana esculenta', 444440], noms)

    def test_introuvable(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get('/api/taxon/1')
        self.assertEqual(e.exception.code, 404)


@unittest.skipUnless(os.path.exists(os.path.join(DOCS, 'index.html')), 'docs/ absent : lancer scripts/export_static.py')
class TestSiteStatique(unittest.TestCase):
    def test_export(self):
        taxa = json.load(open(os.path.join(DOCS, 'data', 'taxa.json'), encoding='utf-8'))
        self.assertEqual(len(taxa) - 1, taxa[0]['n_taxons'])
        self.assertEqual(len(taxa[0]['territoires']), 13 + 22 + 96)
        b = json.load(open(os.path.join(DOCS, 'data', 'd', f'{3807 % 256}.json'), encoding='utf-8'))
        self.assertIn('3807', b)
        self.assertIn('data-static="1"', open(os.path.join(DOCS, 'index.html'), encoding='utf-8').read())


if __name__ == '__main__':
    unittest.main()
