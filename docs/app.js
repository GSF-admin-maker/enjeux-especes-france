/* Interface « Enjeux espèces France ».
   Mode local : API de server.py. Mode statique (GitHub Pages, <html data-static="1">) : fichiers data/*.json. */
{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim();
const fmt = n => n.toLocaleString('fr-FR');
const num = n => n.toLocaleString('fr-FR', { maximumFractionDigits: 2 });
const STATIC = document.documentElement.dataset.static === '1';
const { DEFAULT, CLASSES: CL, isThr } = Scoring;
const LAB = { PN123: 'Protection nationale art. 1-3', PN4: 'Protection nationale art. 4', PNX: 'Protection nationale autre art.', PR: 'Protection régionale', PD: 'Protection départementale',
  DH2P: 'DH annexe II prioritaire', DH2: 'DH annexe II', DH4: 'DH annexe IV', DH5: 'DH annexe V', DO1: 'DO annexe I', ZDET: 'Déterminante ZNIEFF', CR: 'Liste rouge CR', EN: 'Liste rouge EN', VU: 'Liste rouge VU', NT: 'Liste rouge NT', PNA: 'PNA en cours', DIV: 'Diviseur des moyennes' };
const SLAB = { S1: 'Faible jusqu’à', S2: 'Modéré jusqu’à', S3: 'Fort jusqu’à (au-delà : Très fort)' };

// Barème : modifiable par chacun pendant sa visite, jamais enregistré. Chaque ouverture ou rechargement de la page repart du barème de base.
let P = { ...DEFAULT }; try { localStorage.removeItem('enj-bareme-v2') } catch (e) {}   // efface un barème enregistré par une version antérieure
const baremeModifie = () => Object.keys(DEFAULT).filter(k => P[k] !== DEFAULT[k]);
let META, S, TX = [], BYCD = new Map(), view = [], shown = 100, sort = { k: 'score', d: -1 }, cls = new Set([0, 1, 2, 3, 4]), flt = { prot: 0, n2k: 0, thr: 0, cnpn: 0, pna: 0, stat: 1 }, list = null, NOMS = null;
const rescore = () => { S = Scoring.make(P, META) };
const badge = c => c ? `<span class="b ${esc(c.replace('*', ''))}" title="${c === 'CR*' ? 'CR* : en danger critique, présumé disparu' : ''}">${esc(c)}</span>` : '<span class="note">—</span>';
const ebadge = k => `<span class="e e${k}">${CL[k]}</span>`;

async function getJSON(u) { const r = await fetch(u); if (!r.ok) throw new Error('HTTP ' + r.status + ' sur ' + u); return r.json() }
let DOCS = null, TYPES = null;
async function detail(cd) {
  if (!STATIC) return (await getJSON('/api/taxon/' + cd)).statuts;
  const [b, docs, types] = await Promise.all([getJSON(`data/d/${cd % 256}.json`), DOCS || getJSON('data/docs.json'), TYPES || getJSON('data/types.json')]);
  DOCS = docs; TYPES = types;
  return (b[cd] || []).map(([type, libelle_complet, remarque, lieu, d, code]) => ({ type, type_lib: TYPES[type] || type, code, libelle_complet, remarque, lieu, citation: d >= 0 ? DOCS[d][0] : '', url: d >= 0 ? DOCS[d][1] : '' }));
}
async function noms() {
  if (!NOMS) { NOMS = await getJSON(STATIC ? 'data/noms.json' : '/api/noms'); SYN = NOMS.map(([n, cd]) => [norm(n), cd]) }
  return NOMS;
}

const ctx = () => { const r = $('#reg').value, d = $('#dep').value; return { reg: r === '' ? null : +r, dep: d === '' ? null : +d } };
const ctxName = () => { const c = ctx(); return c.reg == null ? 'France métropolitaine (enjeu national)' : META.territoires[c.reg][0] + (c.dep != null ? ' · ' + META.territoires[c.dep][0] : '') };

async function load() {
  const arr = await getJSON(STATIC ? 'data/taxa.json' : '/api/taxa'); META = arr[0]; TX = arr.slice(1); rescore();
  for (const t of TX) { t.k = norm(t[0] + ' ' + t[1] + ' ' + t[3] + ' ' + t[5]); BYCD.set(t[0], t) }
  $('#sub').textContent = `${fmt(TX.length)} espèces et sous-espèces présentes en France métropolitaine · statuts officiels INPN (${META.version_sources}) · base du ${META.construit_le}.`;
  $('#reg').innerHTML = '<option value="">France métropolitaine — enjeu national</option>' + META.territoires.map((t, i) => t[1] === 'reg' ? `<option value="${i}">${esc(t[0])}</option>` : '').join('');
  $('#grp').innerHTML += META.groups.map((g, i) => `<option value="${i}">${esc(g)}</option>`).join('');
  try { const s = JSON.parse(localStorage.getItem('enj-ui-v2') || '{}'); if (s.reg != null) $('#reg').value = s.reg; fillDep(); if (s.dep != null) $('#dep').value = s.dep; if (s.grp != null) $('#grp').value = s.grp } catch (e) { fillDep() }
  buildBareme(); run(); route();
}
function fillDep() {
  const r = $('#reg').value;
  $('#dep').disabled = r === '';
  $('#dep').innerHTML = '<option value="">' + (r === '' ? 'Département (choisir une région)' : 'Tous les départements de la région') + '</option>' +
    (r === '' ? '' : META.territoires.map((t, i) => t[1] === 'dep' && t[2] === +r ? [t[0], i] : null).filter(Boolean).sort((a, b) => a[0].localeCompare(b[0])).map(([n, i]) => `<option value="${i}">${esc(n)}</option>`).join(''));
}

function dirMatch(t, d) {
  if (!d) return true;
  if (d === 'DO I') return t[13] === 'I' || t[13].startsWith('I,');
  return (', ' + t[12] + ',').includes(', ' + d.slice(3) + ',');
}
const hasStatus = t => t[7] || t[8] || t[9] || t[10] || t[12] || t[13] || t[14] || t[15] || t[16] || t[17] || t[18].length;

// Recherche multiple : « pigeon et cigogne », « pigeon, cigogne », « pigeon; cigogne »… -> plusieurs termes (OU)
function termes(raw) {
  const parts = String(raw || '').split(/\s+(?:et|ou|and|\+)\s+|[,;\/\n|]+/i).map(norm).filter(Boolean);
  return [...new Set(parts)];
}
let SYN = null;   // index des synonymes (chargé à la demande) : [[nom normalisé, cd_ref], ...]
function synHits(term) {
  const out = new Set(); if (!SYN) return out;
  for (const [n, cd] of SYN) if (n.includes(term)) out.add(cd);
  return out;
}
let lastMiss = [];   // termes sans aucune correspondance (recherche ou liste collée)

function run() {
  const g = $('#grp').value, d = $('#dir').value, c = ctx(), reg = c.reg != null;
  let T = termes($('#q').value), splitWords = false;
  // un seul terme de plusieurs mots sans résultat (« pigeon cigogne ») : on retente mot par mot
  if (T.length === 1 && T[0].includes(' ') && !TX.some(t => t.k.includes(T[0])) && !synHits(T[0]).size) { T = T[0].split(' ').filter(w => w.length > 2); splitWords = true }
  const syn = T.map(synHits), hits = T.map(() => 0);
  const out = [], cnt = [0, 0, 0, 0, 0];
  for (const t of TX) {
    if (T.length) {
      let any = false;
      for (let i = 0; i < T.length; i++) if (t.k.includes(T[i]) || syn[i].has(t[0])) { hits[i]++; any = true }
      if (!any) continue;
    }
    if (g !== '' && t[4] != +g) continue;
    if (list && !list.has(t[0])) continue;
    if (flt.stat && !list && !T.length && !hasStatus(t)) continue;
    if (!dirMatch(t, d)) continue;
    if (flt.cnpn && !t[15]) continue;
    if (flt.pna && t[14] !== 1) continue;
    const r = S.score(t, c);
    if (flt.prot && !(t[10] || r.terr.pr || r.terr.pd)) continue;
    if (flt.n2k && !(r.C.dir >= Math.min(P.DH2, P.DO1))) continue;
    if (flt.thr && !(isThr(t[9]) || isThr(r.terr.lrr))) continue;
    const k = S.klass(r.s); cnt[k]++;
    if (!cls.has(k)) continue;
    out.push({ t, r, s: r.s, k });
  }
  const missTerms = T.filter((_, i) => !hits[i]);
  showMiss(missTerms, listMiss, splitWords ? T : null);
  if (T.length && !SYN && missTerms.length) noms().then(() => run()).catch(() => {});   // vérifier aussi les synonymes
  const lrk = c => (P[c === 'CR*' ? 'CR' : c] || 0) + (c ? .01 : 0);
  const K = { nom: o => o.t[1], grp: o => META.groups[o.t[4]], lrn: o => lrk(o.t[9]), lrr: o => lrk(o.r.terr.lrr), score: o => o.s };
  const f = K[sort.k];
  out.sort((a, b) => { const x = f(a), y = f(b); return (x < y ? -1 : x > y ? 1 : 0) * sort.d || a.t[1].localeCompare(b.t[1]) });
  view = out; shown = 100;
  const tot = cnt.reduce((a, b) => a + b, 0);
  $('#title').textContent = `${fmt(view.length)} taxon${view.length > 1 ? 's' : ''} · ${ctxName()}`;
  $('#bar').innerHTML = [4, 3, 2, 1, 0].map(k => `<button class="e${k}" data-k="${k}" aria-pressed="${cls.has(k)}" style="flex-grow:${Math.max(cnt[k], tot * .05)}" title="${CL[k]} : ${cnt[k]}">${cnt[k] ? CL[k] + ' · ' + fmt(cnt[k]) : ''}</button>`).join('');
  $('#legend').innerHTML = `<span>Cliquez sur une classe pour l'afficher ou la masquer.</span>` + (T.length > 1 ? `<span>${T.length} recherches combinées : ${T.map(x => '« ' + esc(x) + ' »').join(', ')}.</span>` : '') + (flt.stat && !list && !T.length ? `<span>Espèces sans aucun statut masquées (elles restent trouvables par la recherche).</span>` : '') + (reg && c.dep == null ? `<span>Choisissez un département pour compter la protection départementale et affiner ZNIEFF et listes rouges des anciennes régions.</span>` : '');
  $('#thLrr').hidden = !reg;
  try { localStorage.setItem('enj-ui-v2', JSON.stringify({ reg: $('#reg').value, dep: $('#dep').value, grp: $('#grp').value })) } catch (e) {}
  render();
}

const protTxt = o => [o.t[10] ? 'Nat. ' + o.t[10].replace('Article ', 'art. ') : '', o.r.terr.pr ? 'Rég.' : '', o.r.terr.pd ? 'Dép.' : ''].filter(Boolean).join(', ');
const dirTxt = t => [t[12] ? 'DH ' + t[12] : '', t[13] ? 'DO ' + t[13] : ''].filter(Boolean).join(' · ');
function render() {
  const reg = ctx().reg != null;
  $('#tb').innerHTML = view.slice(0, shown).map((o, i) => `<tr data-i="${i}"><td><span class="sci">${esc(o.t[1])}</span><span class="v">${esc(o.t[3])}</span></td><td>${esc(META.groups[o.t[4]])}</td><td>${badge(o.t[9])}</td>${reg ? `<td>${badge(o.r.terr.lrr)}</td>` : ''}<td>${esc(protTxt(o)) || '<span class="note">—</span>'}</td><td>${esc(dirTxt(o.t)) || '<span class="note">—</span>'}</td><td>${[o.t[15] ? 'CNPN' : '', o.t[14] === 1 ? 'PNA' : '', o.r.terr.z ? 'ZNIEFF' : ''].filter(Boolean).join(' · ') || '<span class="note">—</span>'}</td><td class="n">${num(o.s)}</td><td>${ebadge(o.k)}</td></tr>`).join('');
  $('#empty').hidden = view.length > 0; $('#more').hidden = shown >= view.length;
  $('#more').textContent = `Afficher 100 de plus (${fmt(view.length - shown)} restants)`;
}

async function fiche(cd) {
  const t = BYCD.get(cd); if (!t) return;
  const c = ctx(), r = S.score(t, c), rn = S.score(t, { reg: null, dep: null });
  $('#dhT').innerHTML = `<h2 class="sci">${esc(t[1])}</h2><div class="note">${esc(t[2])}${t[3] ? ' · ' + esc(t[3]) : ''}</div>`;
  const kv = [['Groupe · famille', esc(META.groups[t[4]]) + ' · ' + esc(t[5])], ['Présence en métropole (TAXREF)', esc(t[6]) || '—'],
    ['Liste rouge monde · Europe · France', `${badge(t[7])} ${badge(t[8])} ${badge(t[9])}`],
    ['Protection nationale', esc(t[10]) || '—'], ['Directive Habitats', t[12] ? 'Annexe(s) ' + esc(t[12]) + (t[11].includes('prioritaire') ? ' (espèce prioritaire)' : '') : '—'], ['Directive Oiseaux', t[13] ? 'Annexe(s) ' + esc(t[13]) : '—'],
    ['Plan national d’actions', t[14] === 1 ? 'PNA en cours' : t[14] === 2 ? 'PNA terminé' : '—'], ['Dérogation : avis du CNPN', t[15] ? 'Oui (arrêté du 6 janvier 2020)' : 'Non (CSRPN)'],
    ['Conventions de Berne · Bonn', (t[16] ? 'Berne ' + esc(t[16]) : '—') + ' · ' + (t[17] ? 'Bonn ' + esc(t[17]) : '—')],
    ['Enjeu national', `${num(rn.s)} · ${ebadge(S.klass(rn.s))}`]];
  if (c.reg != null) kv.push([`Enjeu · ${esc(ctxName())}`, `${num(r.s)} · ${ebadge(S.klass(r.s))}<span class="v">LR régionale ${badge(r.terr.lrr)} ${esc(r.terr.lrrSrc)} · protection régionale ${esc(r.terr.pr) || 'non'} · départementale ${esc(r.terr.pd) || (c.dep == null ? 'département non choisi' : 'non')} · ZNIEFF ${esc(r.terr.z) || 'non'}</span>`]);
  const det = c.reg != null ? r : rn;
  const crit = [['C1 Protection nationale', det.C.pn], ['C1.1 Protection régionale', det.C.pr], ['C1.2 Protection départementale', det.C.pd], ['C2 Directives', det.C.dir], ['= moyenne protection', det.prot],
    ['C3 ZNIEFF', det.C.z], ['C4 Liste rouge France', det.C.lrn], ['C5 Liste rouge régionale', det.C.lrr], ['C6 PNA en cours', det.C.pna], ['= moyenne responsabilité', det.resp], ['Note (somme)', det.s]];
  const regs = META.territoires.map((tt, i) => tt[1] === 'reg' ? i : -1).filter(i => i >= 0).map(i => { const x = S.score(t, { reg: i, dep: null }); return [META.territoires[i][0], x] });
  $('#dB').innerHTML = `<dl class="kv">${kv.map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('')}</dl>
  <h3>Détail du calcul</h3><div class="scroll"><table class="stack"><thead><tr><th>Critère</th><th>Points</th></tr></thead><tbody>${crit.map(([a, b]) => `<tr><td>${a}</td><td class="n">${num(b)}</td></tr>`).join('')}</tbody></table></div>
  <h3>Enjeu par région</h3><div class="scroll"><table class="stack"><thead><tr><th>Région</th><th>LR régionale</th><th>Prot. rég.</th><th>ZNIEFF</th><th>Note</th><th>Enjeu</th></tr></thead><tbody>${regs.map(([n, x]) => `<tr><td>${esc(n)}</td><td>${badge(x.terr.lrr)}</td><td>${x.terr.pr ? 'Oui' : '—'}</td><td>${x.terr.z ? 'Oui' : '—'}</td><td class="n">${num(x.s)}</td><td>${ebadge(S.klass(x.s))}</td></tr>`).join('')}</tbody></table></div>
  <h3>Tous les statuts et textes de référence</h3><div id="det" class="note">Chargement…</div>
  <p class="note">CD_REF ${t[0]} · <a href="https://inpn.mnhn.fr/espece/cd_nom/${t[0]}" target="_blank" rel="noopener">fiche INPN</a></p>`;
  if (!$('#dlg').open) $('#dlg').showModal();
  if (location.hash !== '#t-' + cd) history.replaceState(null, '', '#t-' + cd);
  try {
    const statuts = await detail(cd);
    const groups = {}; for (const s of statuts) (groups[s.type_lib] ||= []).push(s);
    $('#det').innerHTML = Object.entries(groups).map(([lib, arr]) => `<details${arr.length <= 8 ? ' open' : ''}><summary><b>${esc(lib)}</b> (${arr.length})</summary><ul class="stl">${arr.map(s => `<li><b>${esc(s.lieu)}</b> · ${s.type.startsWith('LR') ? badge(s.code) + ' ' : ''}${esc(s.libelle_complet)}${s.remarque ? ' <i>(' + esc(s.remarque) + ')</i>' : ''}${s.citation ? `<br><span class="note">${esc(s.citation)}${s.url ? ` · <a href="${esc(s.url)}" target="_blank" rel="noopener">texte</a>` : ''}</span>` : ''}</li>`).join('')}</ul></details>`).join('') || 'Aucun statut pour ce taxon.';
  } catch (e) { $('#det').textContent = 'Impossible de charger le détail : ' + e.message }
}
function route() { const m = location.hash.match(/^#t-(\d+)$/); if (m) fiche(+m[1]); else if ($('#dlg').open) $('#dlg').close() }

function buildBareme() {
  const mk = (o, id) => { $(id).innerHTML = Object.entries(o).map(([k, l]) => `<label for="p-${k}">${l}<input id="p-${k}" data-p="${k}" type="number" step="0.5" inputmode="decimal" value="${P[k]}"></label>`).join('') };
  mk(LAB, '#bgP'); mk(SLAB, '#bgS');
}

// ---------- Noms sans correspondance + suggestions ----------
let listMiss = [], CAND = null;
function candidats() {   // noms valides, synonymes et noms vernaculaires, normalisés
  if (CAND) return CAND;
  CAND = []; const seen = new Set();
  const add = (n, cd, shown) => { const k = norm(n); if (k && !seen.has(k)) { seen.add(k); CAND.push([k, cd, shown]) } };
  for (const t of TX) { add(t[1], t[0], t[1]); for (const v of String(t[3] || '').replace(/\([^)]*\)/g, '').split(',')) add(v, t[0], v.trim()) }
  if (NOMS) for (const [n, cd] of NOMS) add(n, cd, n);
  return CAND;
}
function lev(a, b, max) {   // distance d'édition bornée
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i]; let best = i;
    for (let j = 1; j <= b.length; j++) { cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)); if (cur[j] < best) best = cur[j] }
    if (best > max) return max + 1; prev = cur;
  }
  return prev[b.length];
}
function suggestions(term, n = 3) {
  const q = norm(term); if (q.length < 3) return [];
  const max = Math.max(2, Math.floor(q.length / 4)), res = [];
  for (const [k, cd, shown] of candidats()) {
    const kk = k.length > q.length + 3 ? k.slice(0, q.length + 1) : k;      // compare aussi le début des noms longs (auteur, sous-espèce)
    const d = Math.min(lev(q, k, max), lev(q, kk, max));
    if (d <= max) res.push([d, shown, cd]);
  }
  res.sort((x, y) => x[0] - y[0] || x[1].length - y[1].length);
  const out = [], vus = new Set();
  for (const [, shown, cd] of res) { if (!vus.has(cd) && BYCD.has(cd)) { vus.add(cd); out.push([shown, cd]) } if (out.length >= n) break }
  return out;
}
function showMiss(termsMiss, namesMiss, split) {
  const all = [...termsMiss.map(x => ['recherche', x]), ...namesMiss.map(x => ['liste', x])];
  lastMiss = all.map(x => x[1]);
  const box = $('#noMatch');
  if (!all.length) { box.hidden = true; box.innerHTML = ''; return }
  box.hidden = false;
  box.innerHTML = `<b>${all.length} nom${all.length > 1 ? 's' : ''} sans aucune correspondance</b> (ni nom scientifique, ni synonyme TAXREF, ni nom vernaculaire d'une espèce présente en métropole)` +
    (split ? `<div class="note">Recherche faite mot par mot : ${split.map(esc).join(', ')}.</div>` : '') +
    `<ul>${all.slice(0, 60).map(([src, x]) => { const sg = suggestions(x); return `<li><b>${esc(x)}</b>${src === 'liste' ? ' <span class="note">(liste collée)</span>' : ''}${sg.length ? ' — vouliez-vous dire : ' + sg.map(([n, cd]) => `<button class="lien" data-cd="${cd}" data-src="${src}" data-old="${esc(x)}">${esc(n)}</button>`).join(', ') + ' ?' : ' — aucune suggestion proche'}</li>` }).join('')}</ul>` +
    (all.length > 60 ? `<div class="note">… et ${all.length - 60} autre(s), tous repris dans l'export Excel (onglet « Noms non reconnus »).</div>` : '<div class="note">Ils sont aussi repris dans l’export Excel (onglet « Noms non reconnus »).</div>');
}

// ---------- Export au format de l'onglet « Tableau » du classeur BD_Statuts ----------
const ABREV = { 'Auvergne': 'Auvergne', 'Rhône-Alpes': 'Rh.-Alpes', 'Bourgogne': 'Bourgogne', 'Franche-Comté': 'Fr.-Comté', 'Bretagne (anc. région)': 'Bretagne', 'Centre': 'Centre', 'Corse (anc. région)': 'Corse', 'Alsace': 'Alsace', 'Champagne-Ardenne': 'Ch.-Ardenne', 'Lorraine': 'Lorraine', 'Nord-Pas-de-Calais': 'NPDC', 'Picardie': 'Picardie', 'Ile-de-France (anc. région)': 'IDF', 'Basse-Normandie': 'Basse-Norm.', 'Haute-Normandie': 'Hte.-Norm.', 'Aquitaine': 'Aquitaine', 'Limousin': 'Limousin', 'Poitou-Charentes': 'Poitou-Ch.', 'Languedoc-Roussillon': 'LR', 'Midi-Pyrénées': 'Midi-Pyr.', 'Pays de la Loire (anc. région)': 'PDL', "Provence-Alpes-Côte d'Azur (anc. région)": 'PACA' };
function dirTexte(t) {
  const out = [];
  if (t[12]) { const ann = t[12].split(', ').map(a => a === 'II' && t[11] === 'Annexe II prioritaire' ? 'II prioritaire' : a); out.push((ann.length > 1 ? 'Annexes ' + ann.slice(0, -1).join(', ') + ' et ' + ann[ann.length - 1] : 'Annexe ' + ann[0])) }
  if (t[13]) out.push('DO Annexe ' + t[13]);
  return out.join(' / ');
}
function tableau() {
  const c = ctx(), reg = c.reg != null, T = META.territoires;
  const lrrLab = reg ? (c.dep != null ? ABREV[T[T[c.dep][3]][0]] || T[T[c.dep][3]][0] : T[c.reg][0]) : 'non choisie';
  const head = ['Nom scientifique', 'Nom vernaculaire', 'Liste rouge nationale', `Liste rouge régionale\n(${lrrLab})`, 'Protection nationale', 'Protection régionale', 'Protection départementale', 'Directive Habitats', 'PNA', 'Dét. ZNIEFF', 'CNPN', reg ? 'Enjeu régional de conservation' : 'Enjeu national de conservation', 'Enjeu local de conservation'];
  const rows = view.map(o => { const t = o.t, s = o.r.terr; return [t[1], (t[3] || '').split(',')[0].replace(/\s*\((?:Le|La|Les|L'|L’)\)/g, '').trim(), t[9], s.lrr, t[10], (s.pr || '').replace(/ \(.*\)$/, ''), s.pd, dirTexte(t), t[19] || '', s.z ? 'Oui' : '', t[15] ? 'CNPN' : '', CL[o.k], ''] });
  return { head, rows };
}
function rowsOut() {   // CSV / copier : tableau + colonnes complémentaires
  const { head, rows } = tableau();
  return [[...head.map(h => h.replace('\n', ' ')), 'CD_REF', 'Groupe', 'Note', 'Territoire'], ...rows.map((r, i) => [...r, view[i].t[0], META.groups[view[i].t[4]], String(view[i].s).replace('.', ','), ctxName()])];
}
let EXCELJS = null;
function loadExcelJS() {
  if (window.ExcelJS) return Promise.resolve(window.ExcelJS);
  return EXCELJS ||= new Promise((ok, ko) => { const sc = document.createElement('script'); sc.src = 'https://cdn.jsdelivr.net/npm/exceljs@4.4.0/dist/exceljs.min.js'; sc.onload = () => ok(window.ExcelJS); sc.onerror = () => { EXCELJS = null; ko(new Error('bibliothèque Excel non chargée (connexion internet ?)')) }; document.head.appendChild(sc) });
}
// Couleurs reprises du classeur BD_Statuts (mises en forme conditionnelles de l'onglet Tableau)
const XL = {
  head: 'FF9CE09F', article: 'FFFCE4D6', annexe: 'FFDDEBF7', oui: 'FFFFF2CC',
  lr: { RE: ['FF5A1963', 'FFFFFFFF', 1], CR: ['FFD3001B', 'FFFFFFFF', 1], 'CR*': ['FFD3001B', 'FFFFFFFF', 1], EN: ['FFFBBF00', 'FF000000', 1], VU: ['FFFFED00', 'FF000000', 1], NT: ['FFFBF2CA', 'FF000000', 0], LC: ['FFDEEDD3', 'FF000000', 0] },
  enjeu: { 'Très fort': ['FFAE769F', 1], 'Fort': ['FFED6565', 1], 'Modéré': ['FFFEBE2E', 0], 'Faible': ['FFFFFF79', 0], 'Très faible': ['FFFFFFBD', 0] },
};
async function exportExcel(btn) {
  const lab = btn.textContent; btn.textContent = 'Préparation…'; btn.disabled = true;
  try {
    const ExcelJS = await loadExcelJS();
    const { head, rows } = tableau();
    const wb = new ExcelJS.Workbook(); wb.creator = 'Enjeux espèces France';
    const ws = wb.addWorksheet('Tableau', { views: [{ state: 'frozen', ySplit: 1 }] });
    ws.columns = [20, 22.7, 11.1, 11.1, 10, 10, 10, 10.9, 12.9, 7.9, 8.1, 12.7, 12.7].map(w => ({ width: w }));
    const thin = { style: 'thin', color: { argb: 'FF000000' } }, border = { top: thin, left: thin, bottom: thin, right: thin };
    const fill = c => ({ type: 'pattern', pattern: 'solid', fgColor: { argb: c } });
    const hr = ws.addRow(head); hr.height = 36;
    hr.eachCell(cell => { cell.font = { name: 'Calibri', size: 9, bold: true }; cell.fill = fill(XL.head); cell.alignment = { horizontal: 'center', vertical: 'middle', wrapText: true }; cell.border = border });
    const nRows = Math.max(rows.length, 5);
    for (let i = 0; i < nRows; i++) {
      const r = ws.addRow(rows[i] || head.map(() => ''));
      r.eachCell({ includeEmpty: true }, (cell, col) => {
        cell.font = { name: 'Calibri', size: 9, italic: col === 1 }; cell.border = border;
        cell.alignment = { horizontal: col <= 2 ? 'left' : 'center', vertical: 'middle', wrapText: col === 9 };
        const v = String(cell.value || '');
        if ((col === 3 || col === 4) && XL.lr[v]) { const [bg, fg, b] = XL.lr[v]; cell.fill = fill(bg); cell.font = { ...cell.font, color: { argb: fg }, bold: !!b } }
        else if (col >= 5 && col <= 7 && v) cell.fill = fill(XL.article);
        else if (col === 8 && v) cell.fill = fill(XL.annexe);
        else if (col === 10 && v) cell.fill = fill(XL.oui);
        else if (col === 12 && XL.enjeu[v]) { const [bg, b] = XL.enjeu[v]; cell.fill = fill(bg); cell.font = { ...cell.font, bold: !!b } }
      });
    }
    if (lastMiss.length) {
      const wm = wb.addWorksheet('Noms non reconnus'); wm.columns = [{ width: 40 }, { width: 60 }];
      wm.addRow(['Nom saisi', 'Suggestions (noms proches présents en métropole)']).eachCell(c => { c.font = { bold: true }; c.fill = fill(XL.head) });
      for (const x of lastMiss) wm.addRow([x, suggestions(x).map(s => s[0]).join(' ; ')]);
    }
    const wi = wb.addWorksheet('Informations'); wi.columns = [{ width: 28 }, { width: 100 }];
    [['Territoire', ctxName()], ['Nombre d’espèces', rows.length], ['Sources', `INPN / PatriNat — ${META.version_sources} (base du ${META.construit_le}), Licence Ouverte Etalab 2.0`],
     ['Méthode', 'Note = (protection nationale + régionale + départementale + directives) ÷ 3 + (ZNIEFF + liste rouge France + liste rouge régionale + PNA en cours) ÷ 3 ; classes : 0 très faible, ≤ 1 faible, ≤ 2,5 modéré, ≤ 4 fort, > 4 très fort.'],
     ['Barème', baremeModifie().length ? 'MODIFIÉ par l’utilisateur pour cet export : ' + baremeModifie().map(k => `${k} = ${P[k]} (base ${DEFAULT[k]})`).join(' ; ') : 'Barème de base'],
     ['Avertissement', 'Enjeu patrimonial a priori. L’enjeu local de conservation reste à apprécier à dire d’expert (effectifs, reproduction, fonctionnalité du site).'],
     ['Exporté le', new Date().toLocaleDateString('fr-FR')]].forEach(r => { const row = wi.addRow(r); row.getCell(1).font = { bold: true }; row.getCell(2).alignment = { wrapText: true, vertical: 'top' } });
    const buf = await wb.xlsx.writeBuffer();
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([buf], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }));
    a.download = `Tableau_enjeux_${norm(ctxName()).replace(/ /g, '_')}.xlsx`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    btn.textContent = `Exporté : ${fmt(rows.length)} espèces`; setTimeout(() => btn.textContent = lab, 2500);
  } catch (e) { btn.textContent = 'Échec : ' + e.message; setTimeout(() => btn.textContent = lab, 4000) }
  finally { btn.disabled = false }
}
function flash(btn, txt, orig) { btn.textContent = txt; setTimeout(() => btn.textContent = orig, 2500) }

document.addEventListener('input', e => { const k = e.target.dataset.p; if (!k) return; const v = parseFloat(e.target.value); if (isNaN(v) || (k === 'DIV' && v <= 0)) return; P[k] = v; majBaremeEtat(); rescore(); run() });
function majBaremeEtat() { const m = baremeModifie(), e = $('#bEtat'); if (e) e.textContent = m.length ? `Barème modifié pour cette visite (${m.length} valeur${m.length > 1 ? 's' : ''}) : il reviendra au barème de base à la prochaine ouverture de la page.` : '' }
$('#bReset').onclick = () => { P = { ...DEFAULT }; majBaremeEtat(); rescore(); buildBareme(); run() };
let to; $('#q').addEventListener('input', () => { clearTimeout(to); to = setTimeout(run, 150) });
$('#reg').onchange = () => { fillDep(); run() }; $('#dep').onchange = run; $('#grp').onchange = run; $('#dir').onchange = run;
document.querySelectorAll('[data-f]').forEach(b => b.onclick = () => { flt[b.dataset.f] ^= 1; b.setAttribute('aria-pressed', !!flt[b.dataset.f]); run() });
$('#bar').onclick = e => { const b = e.target.closest('button'); if (!b) return; const k = +b.dataset.k; cls.has(k) ? cls.delete(k) : cls.add(k); if (!cls.size) cls = new Set([0, 1, 2, 3, 4]); run() };
document.querySelectorAll('th[data-s]').forEach(th => th.onclick = () => { const k = th.dataset.s; sort = { k, d: sort.k === k ? -sort.d : (k === 'nom' || k === 'grp' ? 1 : -1) }; document.querySelectorAll('th').forEach(x => x.removeAttribute('aria-sort')); th.setAttribute('aria-sort', sort.d > 0 ? 'ascending' : 'descending'); run() });
$('#more').onclick = () => { shown += 100; render() };
$('#tb').onclick = e => { const tr = e.target.closest('tr'); if (tr) fiche(view[+tr.dataset.i].t[0]) };
$('#dX').onclick = () => $('#dlg').close();
$('#dlg').addEventListener('close', () => { if (location.hash) history.replaceState(null, '', location.pathname + location.search) });
$('#dPrint').onclick = () => window.print();
window.addEventListener('hashchange', route);
$('#lX').onclick = () => $('#dlgL').close();
$('#bList').onclick = () => $('#dlgL').showModal();
$('#lGo').onclick = async () => {
  $('#lGo').textContent = 'Recherche des noms…';
  let all = []; try { all = await noms() } catch (e) {}
  const idx = new Map();
  for (const [n, cd] of all) { const k = norm(n); if (!idx.has(k)) idx.set(k, cd) }           // noms valides d'abord, puis synonymes
  for (const t of TX) { idx.set(String(t[0]), t[0]); for (const v of String(t[3] || '').replace(/\([^)]*\)/g, '').split(',')) { const n = norm(v); if (n && !idx.has(n)) idx.set(n, t[0]) } }
  const ids = new Set(), miss = [];
  for (const raw of $('#ta').value.split(/\r?\n/)) {
    const cell = raw.split('\t')[0].trim(); if (!cell) continue; const n = norm(cell), w = n.split(' ');
    const id = idx.get(n) ?? idx.get(w.slice(0, 4).join(' ')) ?? idx.get(w.slice(0, 3).join(' ')) ?? idx.get(w.slice(0, 2).join(' '));
    id != null && BYCD.has(id) ? ids.add(id) : miss.push(cell);
  }
  $('#lGo').textContent = 'Filtrer sur cette liste';
  list = ids.size ? ids : null; listMiss = miss; $('#dlgL').close();
  $('#listInfo').innerHTML = list ? `Filtre « ma liste » : ${fmt(ids.size)} taxon(s) reconnu(s), synonymes compris${miss.length ? `, ${fmt(miss.length)} sans correspondance (détail ci-dessous)` : ', tous les noms ont été reconnus'}. <button class="chip" id="lOff" style="border-color:var(--line);height:30px">Retirer la liste</button>` : (miss.length ? 'Aucun nom de la liste n’a été reconnu (détail ci-dessous).' : '');
  const off = $('#lOff'); if (off) off.onclick = () => { list = null; listMiss = []; $('#listInfo').textContent = ''; run() };
  run();
};
$('#bClear').onclick = () => { $('#q').value = ''; $('#grp').value = ''; $('#dir').value = ''; flt = { prot: 0, n2k: 0, thr: 0, cnpn: 0, pna: 0, stat: 1 }; document.querySelectorAll('[data-f]').forEach(b => b.setAttribute('aria-pressed', b.dataset.f === 'stat' ? 'true' : 'false')); cls = new Set([0, 1, 2, 3, 4]); list = null; listMiss = []; $('#listInfo').textContent = ''; run() };
$('#bCopy').onclick = async () => {
  const txt = rowsOut().map(r => r.map(v => String(v ?? '').replace(/[\t\n]/g, ' ')).join('\t')).join('\n');
  try { await navigator.clipboard.writeText(txt); flash($('#bCopy'), `Copié : ${fmt(view.length)} lignes`, 'Copier pour Excel') } catch (e) { flash($('#bCopy'), 'Copie refusée', 'Copier pour Excel') }
};
$('#bXlsx').onclick = () => exportExcel($('#bXlsx'));
$('#noMatch').onclick = e => {   // clic sur une suggestion : remplace le terme dans la recherche, ou ajoute l'espèce à la liste
  const b = e.target.closest('button.lien'); if (!b) return;
  const cd = +b.dataset.cd, t = BYCD.get(cd); if (!t) return;
  if (b.dataset.src === 'liste' && list) { list.add(cd); listMiss = listMiss.filter(x => x !== b.dataset.old); run(); return }
  const T = termes($('#q').value).filter(x => x !== norm(b.dataset.old)); T.push(norm(t[1])); $('#q').value = T.join(', '); run();
};
$('#bCsv').onclick = () => {
  const csv = '﻿' + rowsOut().map(r => r.map(v => { const s = String(v ?? ''); return /[;"\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s }).join(';')).join('\r\n');
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  a.download = `enjeux_${norm(ctxName()).replace(/ /g, '_')}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
load().catch(e => { $('#sub').textContent = 'Impossible de charger les données : ' + e.message + (STATIC ? '' : '. Le serveur est-il lancé (python server.py) ?') });
}
