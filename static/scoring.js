/* Calcul de l'enjeu de conservation — méthode du fichier de référence BD_Statuts (onglet Calcul_Enjeu).
   Source unique de vérité pour l'application (navigateur) et les tests (Node).

   Enjeu = moyenne « protection » + moyenne « responsabilité » :
     protection     = (C1 protection nationale + C1.1 régionale + C1.2 départementale + C2 directives) / DIV
     responsabilité = (C3 ZNIEFF + C4 liste rouge France + C5 liste rouge régionale + C6 PNA en cours) / DIV
   Classes : 0 = Très faible ; ≤ 1 Faible ; ≤ 2,5 Modéré ; ≤ 4 Fort ; > 4 Très fort.

   Écarts volontaires par rapport au classeur amphibiens (voir CLAUDE.md) :
   - Directive Oiseaux annexe I comptée comme DH II (le classeur ne testait que les annexes DH) ;
   - protection nationale « Article 1 » (flore, arrêté du 20/01/1982) comptée comme les articles 2-3 ;
   - LR régionale : liste de la nouvelle région prioritaire, sinon ancienne région (le classeur concaténait les deux) ;
   - seuils de classe contigus (le classeur laissait un trou entre 1 et 1,1).

   Format d'un taxon (tableau, voir server.py build_cache) :
   0 cd_ref, 1 nom, 2 auteur, 3 vern, 4 groupe(index), 5 famille, 6 présence métropole,
   7 LR monde, 8 LR Europe, 9 LR France, 10 protection nationale (meilleur article, ex. "Article 3"),
   11 DH (meilleure annexe, ex. "Annexe II prioritaire"), 12 DH (toutes annexes, ex. "II, IV"), 13 DO (ex. "I, II/2"),
   14 PNA (1 en cours, 2 terminé, 0), 15 CNPN (1/0), 16 Berne, 17 Bonn,
   18 statuts territoriaux à plat : [iTerritoire, sorte, valeur, iTerritoire, sorte, valeur, ...]
      sorte 0 = LR régionale (valeur = code), 1 = protection régionale (valeur = article), 2 = protection départementale, 3 = ZNIEFF déterminante
   Territoires (meta.territoires) : [nom, niveau ('reg'|'anc'|'dep'), index nouvelle région, index ancienne région]
*/
(function (root) {
  const DEFAULT = {
    PN123: 4, PN4: 3, PNX: 3, PR: 4, PD: 4, DH2P: 5, DH2: 4, DH4: 4, DH5: 1, DO1: 4,
    ZDET: 1, CR: 5, EN: 4, VU: 3, NT: 2, PNA: 4, DIV: 3,
    S1: 1, S2: 2.5, S3: 4,
  };
  const CLASSES = ['Très faible', 'Faible', 'Modéré', 'Fort', 'Très fort'];
  const LR_ORDER = { CR: 5, 'CR*': 5, EN: 4, VU: 3, NT: 2, LC: 1, DD: 0.5, NA: 0.2, NE: 0.1, RE: 0.3 };
  const isThr = c => c === 'CR' || c === 'CR*' || c === 'EN' || c === 'VU';
  const worse = (a, b) => (LR_ORDER[b] || 0) > (LR_ORDER[a] || 0) ? b : a;
  const lrP = (P, c) => P[c === 'CR*' ? 'CR' : c] || 0;   // CR* (présumé disparu) se compte comme CR
  const r2 = x => Math.round(x * 100) / 100;

  /* ctx : { reg: index | null, dep: index | null } (index dans meta.territoires) — null/null = enjeu national */
  function make(P, meta) {
    const T = meta.territoires;
    function pnP(t) {
      const a = t[10]; if (!a) return 0;
      return /^Article [123]\b/.test(a) ? P.PN123 : /^Article 4\b/.test(a) ? P.PN4 : P.PNX;
    }
    function dirP(t) {
      let p = 0; const d = t[11];
      if (d === 'Annexe II prioritaire') p = P.DH2P; else if (d === 'Annexe II') p = P.DH2; else if (d === 'Annexe IV') p = P.DH4; else if (d === 'Annexe V') p = P.DH5;
      if (t[13] === 'I' || (t[13] || '').startsWith('I,')) p = Math.max(p, P.DO1);
      return p;
    }
    // Statuts territoriaux pertinents pour un contexte
    function terr(t, ctx) {
      const out = { lrr: '', lrrSrc: '', pr: '', pd: '', z: '' };
      if (ctx.reg == null) return out;
      const ancDep = ctx.dep != null ? T[ctx.dep][3] : null;
      const f = t[18]; let lrNew = '', lrAnc = '';
      for (let i = 0; i < f.length; i += 3) {
        const ti = f[i], k = f[i + 1], v = f[i + 2], tt = T[ti];
        const inReg = ti === ctx.reg || (tt[1] === 'anc' && tt[2] === ctx.reg) || (tt[1] === 'dep' && tt[2] === ctx.reg);
        if (!inReg) continue;
        const isAnc = tt[1] === 'anc', isDep = tt[1] === 'dep';
        const ancOk = ancDep == null || ti === ancDep;          // département choisi : seulement son ancienne région
        if (k === 0) { if (ti === ctx.reg) lrNew = worse(lrNew, v); else if (isAnc && ancOk) lrAnc = worse(lrAnc, v) }
        else if (k === 1) { if (ti === ctx.reg || (isAnc && ancOk)) out.pr = out.pr || (v + ' (' + tt[0] + ')') }
        else if (k === 2) { if (isDep && ctx.dep === ti) out.pd = out.pd || v }
        else if (k === 3) { if (ti === ctx.reg || (isAnc && ancOk) || (isDep && (ctx.dep == null || ctx.dep === ti))) out.z = out.z || tt[0] }
      }
      if (lrNew) { out.lrr = lrNew; out.lrrSrc = T[ctx.reg][0] } else if (lrAnc) { out.lrr = lrAnc; out.lrrSrc = 'ancienne région' }
      return out;
    }
    function score(t, ctx) {
      const s = terr(t, ctx);
      const C = {
        pn: pnP(t), pr: s.pr ? P.PR : 0, pd: s.pd ? P.PD : 0, dir: dirP(t),
        z: s.z ? P.ZDET : 0, lrn: lrP(P, t[9]), lrr: lrP(P, s.lrr), pna: t[14] === 1 ? P.PNA : 0,
      };
      const prot = r2((C.pn + C.pr + C.pd + C.dir) / P.DIV), resp = r2((C.z + C.lrn + C.lrr + C.pna) / P.DIV);
      return { s: r2(prot + resp), prot, resp, C, terr: s };
    }
    const klass = s => s <= 0 ? 0 : s <= P.S1 ? 1 : s <= P.S2 ? 2 : s <= P.S3 ? 3 : 4;
    return { score, klass, terr, pnP, dirP };
  }
  const api = { DEFAULT, CLASSES, isThr, make, LR_ORDER };
  if (typeof module !== 'undefined') module.exports = api; else root.Scoring = api;
})(this);
