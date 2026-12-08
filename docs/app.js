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

let P = { ...DEFAULT }; try { Object.assign(P, JSON.parse(localStorage.getItem('enj-bareme-v2') || '{}')) } catch (e) {}
let META, S, TX = [], BYCD = new Map(), view = [], shown = 100, sort = { k: 'score', d: -1 }, cls = new Set([0, 1, 2, 3, 4]), flt = { prot: 0, n2k: 0, thr: 0, cnpn: 0, pna: 0, stat: 1 }, list = null, NOMS = null;
const rescore = () => { S = Scoring.make(P, META) };
const badge = c => c ? `<span class="b ${esc(c)}">${esc(c)}</span>` : '<span class="note">—</span>';
const ebadge = k => `<span class="e e${k}">${CL[k]}</span>`;

async function getJSON(u) { const r = await fetch(u); if (!r.ok) throw new Error('HTTP ' + r.status + ' sur ' + u); return r.json() }
let DOCS = null, TYPES = null;
async function detail(cd) {
  if (!STATIC) return (await getJSON('/api/taxon/' + cd)).statuts;
  const [b, docs, types] = await Promise.all([getJSON(`data/d/${cd % 256}.json`), DOCS || getJSON('data/docs.json'), TYPES || getJSON('data/types.json')]);
  DOCS = docs; TYPES = types;
  return (b[cd] || []).map(([type, libelle_complet, remarque, lieu, d, code]) => ({ type, type_lib: TYPES[type] || type, code, libelle_complet, remarque, lieu, citation: d >= 0 ? DOCS[d][0] : '', url: d >= 0 ? DOCS[d][1] : '' }));
}
async function noms() { if (!NOMS) NOMS = await getJSON(STATIC ? 'data/noms.json' : '/api/noms'); return NOMS }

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

function run() {
  const q = norm($('#q').value), g = $('#grp').value, d = $('#dir').value, c = ctx(), reg = c.reg != null;
  const out = [], cnt = [0, 0, 0, 0, 0];
  for (const t of TX) {
    if (g !== '' && t[4] != +g) continue;
    if (list && !list.has(t[0])) continue;
    if (q && !t.k.includes(q)) continue;
    if (flt.stat && !list && !q && !hasStatus(t)) continue;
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
  const lrk = c => (P[c] || 0) + (c ? .01 : 0);
  const K = { nom: o => o.t[1], grp: o => META.groups[o.t[4]], lrn: o => lrk(o.t[9]), lrr: o => lrk(o.r.terr.lrr), score: o => o.s };
  const f = K[sort.k];
  out.sort((a, b) => { const x = f(a), y = f(b); return (x < y ? -1 : x > y ? 1 : 0) * sort.d || a.t[1].localeCompare(b.t[1]) });
  view = out; shown = 100;
  const tot = cnt.reduce((a, b) => a + b, 0);
  $('#title').textContent = `${fmt(view.length)} taxon${view.length > 1 ? 's' : ''} · ${ctxName()}`;
  $('#bar').innerHTML = [4, 3, 2, 1, 0].map(k => `<button class="e${k}" data-k="${k}" aria-pressed="${cls.has(k)}" style="flex-grow:${Math.max(cnt[k], tot * .05)}" title="${CL[k]} : ${cnt[k]}">${cnt[k] ? CL[k] + ' · ' + fmt(cnt[k]) : ''}</button>`).join('');
  $('#legend').innerHTML = `<span>Cliquez sur une classe pour l'afficher ou la masquer.</span>` + (flt.stat && !list && !q ? `<span>Espèces sans aucun statut masquées (elles restent trouvables par la recherche).</span>` : '') + (reg && c.dep == null ? `<span>Choisissez un département pour compter la protection départementale et affiner ZNIEFF et listes rouges des anciennes régions.</span>` : '');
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

// Export au format de l'onglet « Tableau » du classeur BD_Statuts
function rowsOut() {
  const c = ctx(), reg = c.reg != null;
  const head = ['CD_REF', 'Nom scientifique', 'Nom vernaculaire', 'Groupe', 'Famille', 'Liste rouge nationale', `Liste rouge régionale${reg ? ' (' + META.territoires[c.reg][0] + ')' : ''}`, 'Protection nationale', 'Protection régionale', 'Protection départementale', 'Directive Habitats', 'Directive Oiseaux', 'PNA', 'Dét. ZNIEFF', 'CNPN', 'Liste rouge Europe', 'Liste rouge Monde', 'Territoire', 'Note', reg ? 'Enjeu régional de conservation' : 'Enjeu national'];
  return [head, ...view.map(o => { const t = o.t, s = o.r.terr; return [t[0], t[1], t[3], META.groups[t[4]], t[5], t[9], s.lrr, t[10], s.pr, s.pd, t[12] ? 'Annexe ' + t[12] : '', t[13] ? 'Annexe ' + t[13] : '', t[14] === 1 ? 'PNA en cours' : t[14] === 2 ? 'PNA terminé' : '', s.z ? 'Déterminante ZNIEFF' : '', t[15] ? 'CNPN' : '', t[8], t[7], ctxName(), String(o.s).replace('.', ','), CL[o.k]] })];
}
function flash(btn, txt, orig) { btn.textContent = txt; setTimeout(() => btn.textContent = orig, 2500) }

document.addEventListener('input', e => { const k = e.target.dataset.p; if (!k) return; const v = parseFloat(e.target.value); if (isNaN(v) || (k === 'DIV' && v <= 0)) return; P[k] = v; try { localStorage.setItem('enj-bareme-v2', JSON.stringify(P)) } catch (_) {} rescore(); run() });
$('#bReset').onclick = () => { P = { ...DEFAULT }; try { localStorage.removeItem('enj-bareme-v2') } catch (_) {} rescore(); buildBareme(); run() };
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
  list = ids.size ? ids : null; $('#dlgL').close();
  $('#listInfo').innerHTML = list ? `Filtre « ma liste » : ${fmt(ids.size)} taxon(s) reconnu(s), synonymes compris.` + (miss.length ? ` ${fmt(miss.length)} non trouvé(s) (absent de TAXREF en métropole ou orthographe différente) : <i>${esc(miss.slice(0, 40).join(', '))}${miss.length > 40 ? '…' : ''}</i>` : '') + ' <button class="chip" id="lOff" style="border-color:var(--line);height:30px">Retirer la liste</button>' : (miss.length ? 'Aucun nom de la liste n’a été reconnu.' : '');
  const off = $('#lOff'); if (off) off.onclick = () => { list = null; $('#listInfo').textContent = ''; run() };
  run();
};
$('#bClear').onclick = () => { $('#q').value = ''; $('#grp').value = ''; $('#dir').value = ''; flt = { prot: 0, n2k: 0, thr: 0, cnpn: 0, pna: 0, stat: 1 }; document.querySelectorAll('[data-f]').forEach(b => b.setAttribute('aria-pressed', b.dataset.f === 'stat' ? 'true' : 'false')); cls = new Set([0, 1, 2, 3, 4]); list = null; $('#listInfo').textContent = ''; run() };
$('#bCopy').onclick = async () => {
  const txt = rowsOut().map(r => r.map(v => String(v ?? '').replace(/[\t\n]/g, ' ')).join('\t')).join('\n');
  try { await navigator.clipboard.writeText(txt); flash($('#bCopy'), `Copié : ${fmt(view.length)} lignes`, 'Copier pour Excel') } catch (e) { flash($('#bCopy'), 'Copie refusée', 'Copier pour Excel') }
};
$('#bCsv').onclick = () => {
  const csv = '﻿' + rowsOut().map(r => r.map(v => { const s = String(v ?? ''); return /[;"\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s }).join(';')).join('\r\n');
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  a.download = `enjeux_${norm(ctxName()).replace(/ /g, '_')}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
load().catch(e => { $('#sub').textContent = 'Impossible de charger les données : ' + e.message + (STATIC ? '' : '. Le serveur est-il lancé (python server.py) ?') });
}
