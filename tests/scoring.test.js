// node tests/scoring.test.js — méthode d'enjeu du classeur BD_Statuts (barème par défaut).
// Les valeurs attendues ont été recalculées dans le classeur Excel généré (Normandie / Haute-Normandie / Seine-Maritime).
const assert = require('assert');
const S = require('../static/scoring.js');
// territoires : [nom, niveau, index nouvelle région, index ancienne région]
const meta = { territoires: [['Normandie', 'reg', 0, null], ['Haute-Normandie', 'anc', 0, 1], ['Basse-Normandie', 'anc', 0, 2], ['Seine-Maritime', 'dep', 0, 1], ['Calvados', 'dep', 0, 2], ['Bretagne', 'reg', 5, null]] };
const s = S.make(S.DEFAULT, meta);
const NORM76 = { reg: 0, dep: 3 }, NAT = { reg: null, dep: null };
// [cd, nom, aut, vern, g, fam, pres, LRM, LRE, LRN, PN, DH best, DH all, DO, PNA, CNPN, Berne, Bonn, terr]
const triton = [139, 'Triturus cristatus', '', '', 0, '', '', 'LC', 'LC', 'NT', 'Article 2', 'Annexe II', 'II, IV', '', 0, 0, '2', '', [0, 0, 'VU', 1, 3, 1]];
const pieGrieche = [3807, 'Lanius collurio', '', '', 0, '', '', 'LC', '', 'NT', 'Article 3', '', '', 'I', 0, 0, '2', '', [1, 3, 1, 5, 0, 'EN']];
const mesange = [3764, 'Parus major', '', '', 0, '', '', 'LC', '', 'LC', 'Article 3', '', '', '', 0, 0, '2', '', []];
const rhino = [60295, 'Rhinolophus ferrumequinum', '', '', 0, '', '', 'LC', 'NT', 'LC', 'Article 2', 'Annexe II', 'II, IV', '', 1, 0, '2', '', [0, 0, 'LC', 1, 3, 1]];
const liparis = [106353, 'Liparis loeselii', '', '', 0, '', '', '', '', 'NT', 'Article 1', 'Annexe II', 'II, IV', '', 2, 0, '1', '', [1, 0, 'CR', 1, 3, 1]];
const grenouille = [444440, 'Pelophylax kl. esculentus', '', '', 0, '', '', 'LC', 'LC', 'NT', 'Article 4', 'Annexe V', 'V', '', 0, 0, '3', '', [0, 0, 'NT']];
const vide = [1, 'X', '', '', 0, '', '', '', '', '', '', '', '', '', 0, 0, '', '', []];

const eq = (t, ctx, note, classe) => { const r = s.score(t, ctx); assert.strictEqual(r.s, note, t[1] + ' ' + JSON.stringify(r)); assert.strictEqual(S.CLASSES[s.klass(r.s)], classe, t[1]) };
eq(triton, NORM76, 4.67, 'Très fort');      // (4+0+0+4)/3 + (1+2+3+0)/3
eq(triton, NAT, 3.34, 'Fort');
eq(pieGrieche, NORM76, 3.67, 'Fort');       // DO I compté comme DH II ; pas de LR régionale normande pour les oiseaux en v18
eq(mesange, NORM76, 1.33, 'Modéré');        // espèce commune protégée : modéré avec cette méthode
eq(rhino, NORM76, 4.34, 'Très fort');       // PNA en cours = 4
eq(liparis, NORM76, 5.34, 'Très fort');     // flore : protection nationale article 1 ; LR de l'ancienne région (CR)
eq(grenouille, NORM76, 2.66, 'Fort');       // article 4 = 3, DH V = 1
eq(vide, NORM76, 0, 'Très faible');
// Le département oriente l'ancienne région : en Calvados (Basse-Normandie), la LR de Haute-Normandie ne compte plus
assert.strictEqual(s.score(liparis, { reg: 0, dep: 4 }).terr.lrr, '');
// Bretagne : la Pie-grièche y est EN sur la liste rouge régionale
assert.strictEqual(s.score(pieGrieche, { reg: 5, dep: null }).terr.lrr, 'EN');
// Seuils
assert.deepStrictEqual([0, 0.5, 1, 1.05, 2.5, 2.51, 4, 4.01].map(x => S.CLASSES[s.klass(x)]), ['Très faible', 'Faible', 'Faible', 'Modéré', 'Modéré', 'Fort', 'Fort', 'Très fort']);
console.log('scoring : tous les tests passent');

// CR* (présumé disparu) : compté comme CR (5 points) — Sympetrum danae, LRR Normandie CR*, LRN VU, ZNIEFF, PNA en cours
{
  const sd = [65312, 'Sympetrum danae', '', '', 0, '', 'Présent', '', '', 'VU', '', '', '', '', 1, 0, '', '', [0, 0, 'CR*', 1, 3, 'Oui'], ''];
  const r = s.score(sd, { reg: 0, dep: null });
  assert.strictEqual(r.terr.lrr, 'CR*');
  assert.strictEqual(r.C.lrr, 5);
  assert.strictEqual(r.s, 4.33);
  assert.strictEqual(S.CLASSES[s.klass(r.s)], 'Très fort');
}
console.log('CR* : OK');
