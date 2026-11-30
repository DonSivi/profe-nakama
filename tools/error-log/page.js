{
// Log de Errores, live: reads the failure-report sheet through the viewer's Google Sheets connector, keeps a copy of
// every row and the creator's decisions in this page's private store (db), creates issues through the GitHub
// connector when it is there, and mirrors the copy to the private repo. Built by tools/error-log/build_page.py.
const CFG = __CONFIG__;
const ICON = __ICONS__;
const AI = {Claude: ['k-claude', '__CLAUDE__', '#D97757'], Codex: ['k-codex', '__OPENAI__', '#10a37f'], Gemini: ['k-gemini', '__GEMINI__', '#4285F4']};
const LOGO_SMALL = `__LOGO_SMALL__`;
const HAND = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 11V6a2 2 0 0 1 4 0v5M11 10V4a2 2 0 0 1 4 0v6M15 10V6a2 2 0 0 1 4 0v8a7 7 0 0 1-7 7h-1a7 7 0 0 1-6-3l-2-4a2 2 0 0 1 3-2l1 1"/></svg>';
const CHEV = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>';
const ARROW = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>';
const XI = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
const REPO = `https://github.com/${CFG.code.owner}/${CFG.code.name}/commit/`, ISSUES = `https://github.com/${CFG.issues.owner}/${CFG.issues.name}/issues/`;
const MONTHS = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];
const longDate = d => { const [a, b, c] = d.split('/'); return (+a) + ' de ' + MONTHS[b - 1] + ' de ' + c; };
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const $ = id => document.getElementById(id);
const slug = t => String(t).normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60);
const cap = t => t ? t[0].toUpperCase() + t.slice(1) : t;
const PAGE = 20;
const TABS = [['nuevo','Nuevos'],['corregir','Issues'],['corregido','Corregidos'],['noaplica','No aplica'],['forzado','Forzadas'],['sospechoso','Sospechosos']];
const STATE = {nuevo: ['', 'Nuevo'], corregir: ['t-fix', 'Issue'], corregido: ['t-done', 'Corregido'], noaplica: ['t-out', 'No aplica'], forzado: ['t-forced', 'Forzada'], sospechoso: ['t-out', 'Sospechoso']};
const S = {view: 'errores', tab: 'nuevo', shown: PAGE, q: '', v: '', doc: '', open: {}};
// The chosen tile survives a reload (F5); kept only in this browser, as a convenience.
try { const t = localStorage.getItem('log-tab'); if (t && TABS.some(([id]) => id === t)) S.tab = t; } catch (e) { /* no storage: start on Nuevos */ }
let ROWS = [], DATA = [], DEC = {}, SHEET = {state: 'loading', at: null}, DB = null, MCP = null, SYNC = '', SYNC_BAD = false;

/* ---------- versions and validation ---------- */
const VERS = CFG.versions;
const vKey = v => String(v || '').toLowerCase() === 'beta' ? 'Beta' : String(v || '');
const vIdx = v => VERS.indexOf(vKey(v));
const parseTs = t => { const m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?/.exec(t || ''); return m ? new Date(+m[3], m[2] - 1, +m[1], +m[4], +m[5], +(m[6] || 0)) : null; };
const pad = n => String(n).padStart(2, '0');
const dmy = d => `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;

function readRows(values) {
  return (values || []).slice(1).filter(r => r && r[0]).map(r => ({
    ts: r[0], at: parseTs(r[0]), ia: String(r[1] || '').toLowerCase(), version: r[2] || '', kind: r[3] || '',
    control: r[4] || '', intentos: r[5] || '', prefs: r[6] || '', forzado: r[7] || '', id: r[0] + '|' + String(r[4] || '').slice(0, 80)}));
}

// One report row may carry one record (JSON, from 1.0 on) or several control counts (older «Grupo: n; …»).
function recordsOf(row) {
  const why = [];
  if (!['claude', 'codex', 'gemini'].includes(row.ia)) why.push('IA desconocida');
  if (vIdx(row.version) < 0) why.push('versión que no existe');
  if (!CFG.docs[row.kind]) why.push('documento desconocido');
  if (!row.at) why.push('fecha ilegible');
  const n = Number(row.intentos);
  if (!Number.isInteger(n) || n < 0 || n > 3) why.push('intentos imposibles');
  let recs = [];
  if (row.control.trim().startsWith('{')) {
    try {
      const r = JSON.parse(row.control);
      const okKey = typeof r.clave === 'string' && (r.clave.startsWith(row.kind + '/') || r.clave.startsWith('forzado/')) && /^[a-z0-9/-]+$/.test(r.clave);
      if (r.v !== 1 || !okKey || !['plugin', 'ia', 'forzado'].includes(r.causa)) why.push('datos que el plugin no manda');
      recs = [r];
    } catch (e) { why.push('datos ilegibles'); }
  } else {
    const parts = row.control.split(';').map(x => x.trim()).filter(Boolean);
    recs = parts.map(p => { const m = /^(.+?):\s*(\d+)$/.exec(p); return m ? {v: 0, clave: row.kind + '/' + slug(m[1]), control: m[1], causa: 'plugin', count: +m[2], legacy: true} : null; });
    if (!recs.length || recs.some(x => !x)) { why.push('datos ilegibles'); recs = recs.filter(Boolean); }
  }
  return {recs, why};
}

// More than 20 rows inside one minute is a burst: someone filling the form by hand or with a script.
function bursts(rows) {
  const out = new Set(), at = rows.filter(r => r.at).sort((a, b) => a.at - b.at);
  for (let i = 0, j = 0; i < at.length; i++) {
    while (at[i].at - at[j].at > 60000) j++;
    if (i - j + 1 > 20) for (let k = j; k <= i; k++) out.add(at[k].id);
  }
  return out;
}

/* ---------- cards ---------- */
const placeVals = h => [h.donde, (h.valores || []).join(', ')].filter(Boolean).join(': ');
function stepsOf(rec, row) {
  if (rec.legacy) return [['Aviso', String(rec.count), rec.count === 1 ? 'hallazgo' : 'hallazgos', 'Versión anterior: sin detalle de intentos'], ['Resultado', 'Entregado', '', 'Con la falla', 'end']];
  if (rec.causa === 'forzado') return [['Preferencia', 'Forzado', '', rec.alcance === 'todos los materiales' ? 'Todos los materiales' : 'Este material'], ['Resultado', 'Sin avisos', '', rec.resultado || '', 'end']];
  const list = (rec.intentos || []).map(a => {
    const h = (a.hallazgos || [])[0] || {}, v = (h.valores || [])[0] || '';
    const m = /^(\S+)\s+(.+)$/.exec(v);
    return ['Intento ' + a.n, m ? m[1] : String((a.hallazgos || []).length), m ? m[2] : ((a.hallazgos || []).length === 1 ? 'hallazgo' : 'hallazgos'), (a.hallazgos || []).map(x => x.donde).filter(Boolean).slice(0, 3).join(', ')];
  });
  for (let n = list.length + 1; n <= 3; n++) list.push(['Intento ' + n, 'No se hizo', '', '', 'skip']);
  const last = list.filter(x => x[4] !== 'skip').pop() || ['', '0', 'hallazgos'];
  list.push(['Resultado', last[1], last[2], rec.resultado || 'Entregado con la falla', 'end']);
  return list;
}
function build() {
  const bad = bursts(ROWS), groups = {}, susp = [];
  for (const row of ROWS) {
    const {recs, why} = recordsOf(row);
    if (bad.has(row.id)) why.push('llegó en una ráfaga');
    for (const rec of recs) {
      const at = row.at || new Date(0), ia = cap(row.ia);
      const last = rec.intentos && rec.intentos.length ? rec.intentos[rec.intentos.length - 1] : null;
      const r = {fecha: dmy(at), at, version: vKey(row.version), ia, rec, row,
        found: rec.legacy ? `${rec.count} ${rec.count === 1 ? 'hallazgo' : 'hallazgos'}` : rec.causa === 'forzado' ? 'Preferencia: ' + (rec.preferencia || '') : (last && last.hallazgos.length ? last.hallazgos.slice(0, 2).map(placeVals).join('; ') : 'Sin detalle'),
        end: rec.resultado || 'Entregado con la falla',
        where: rec.legacy ? 'Aviso de una versión anterior, sin lugares.' : [...new Set((rec.intentos || []).flatMap(a => a.hallazgos.map(h => h.donde)).filter(Boolean))].slice(0, 6).join(', ') || '',
        steps: stepsOf(rec, row)};
      if (why.length) { susp.push({id: 's' + susp.length, why: [...new Set(why)], r, row}); continue; }
      (groups[rec.clave] = groups[rec.clave] || []).push(r);
    }
  }
  DATA = Object.entries(groups).map(([key, recs]) => {
    recs.sort((a, b) => b.at - a.at);
    const rec = recs[0].rec, kind = key.split('/')[0] === 'forzado' ? recs[0].row.kind : key.split('/')[0];
    const [skill, doc] = CFG.docs[kind] || ['', kind];
    const info = CFG.controls[slug(rec.control)] || {};
    const p = {id: key, key, skill, doc, kind, control: info.titulo || rec.control, title: info.titulo || rec.control, what: info.explica || '',
      cause: rec.causa, ia: recs[0].ia, recs, pref: rec.preferencia, scope: rec.alcance};
    const tries = (rec.intentos || []).length;
    p.why = rec.legacy ? 'Aviso de una versión anterior: no trae los intentos ni quién falló.' :
      rec.causa === 'ia' ? (tries < 3 ? `${p.ia} entregó con ${tries} de 3 intentos, sin agotar la salida.` : `${p.ia} repitió un intento sin cambiar el documento.`) :
      'La salida se probó en los 3 intentos y el control siguió fallando.';
    const d = DEC[key] || {};
    p.fixes = (d.fixes || []).slice().sort((a, b) => vIdx(a.fixed) - vIdx(b.fixed));
    if (p.fixes.length) p.again = p.fixes[p.fixes.length - 1];
    const fresh = p.again ? recs.filter(r => vIdx(r.version) > vIdx(p.again.fixed)) : recs;
    p.issue = d.issue; p.reqDate = d.fecha; p.reqNote = d.motivo; p.pending = d.pendiente;
    if (p.cause === 'forzado') p.status = 'forzado';
    else if (p.again && !fresh.length) { p.status = 'corregido'; p.fix = p.again; p.issue = p.again.issue; }
    else if (d.estado === 'noaplica' && (!p.again || d.vuelta === p.fixes.length)) p.status = 'noaplica';
    else if (d.estado === 'issue' && (!p.again || d.vuelta === p.fixes.length)) p.status = 'corregir';
    else p.status = 'nuevo';
    p.isAgain = !!p.again && p.status !== 'corregido';
    return p;
  });
  DATA.push(...susp.map(x => ({id: x.id, key: x.id, skill: (CFG.docs[x.row.kind] || ['?'])[0], doc: (CFG.docs[x.row.kind] || ['', x.row.kind || 'Documento desconocido'])[1],
    kind: x.row.kind, control: x.r.rec.control || 'Datos sospechosos', title: x.r.rec.control || 'Datos sospechosos', what: 'No entra al log ni a los gráficos: ' + x.why.join(', ') + '.',
    cause: 'sospechoso', ia: x.r.ia, recs: [x.r], status: 'sospechoso', fixes: []})));
}

/* ---------- filters and rendering ---------- */
const docOf = p => p.skill + ' · ' + p.doc;
const recsOf = p => p.recs.filter(r => !S.v || r.version === S.v);
const pass = p => recsOf(p).length && (!S.doc || docOf(p) === S.doc);
const lastAt = p => recsOf(p).reduce((m, r) => Math.max(m, +r.at), 0);
const split = p => {
  const rs = recsOf(p);
  if (!p.fixes || !p.fixes.length) return {now: rs, rounds: []};
  const rounds = p.fixes.map((f, i) => ({f, recs: rs.filter(r => vIdx(r.version) <= vIdx(f.fixed) && (!i || vIdx(r.version) > vIdx(p.fixes[i - 1].fixed)))}));
  return {now: rs.filter(r => vIdx(r.version) > vIdx(p.again.fixed)), rounds};
};
const roundOf = (p, r) => p.fixes && p.fixes.find((f, i) => vIdx(r.version) <= vIdx(f.fixed) && (!i || vIdx(r.version) > vIdx(p.fixes[i - 1].fixed)));
const aiSq = ia => AI[ia] ? `<span class="csq k-ai ${AI[ia][0]}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${AI[ia][1]}"/></svg></span>` : '';
const skillSq = p => `<span class="sq"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ICON[p.skill] || ''}"/></svg></span>`;
const okBox = (issue, f) => `<div class="ok"><div class="l">${issue ? `<a href="${ISSUES}${esc(issue)}">Issue #${esc(issue)}</a>` : '<b>Corregido</b>'}<span>${esc(f.what)}</span></div><dl><dt>Versión</dt><dd>${esc(f.fixed || f.version)}</dd><dt>Fecha</dt><dd>${longDate(f.date)}</dd><dt>Commit</dt><dd><a href="${REPO + esc(f.commit)}">${esc(f.commit)}</a></dd></dl></div>`;
function causeBox(p) {
  if (p.cause === 'sospechoso') return `<div class="box forced"><span class="csq k-forced">${HAND}</span><span><b>Sospechoso.</b> ${esc(p.what)}</span></div>`;
  if (p.cause === 'forzado') return `<div class="box forced"><span class="csq k-forced">${HAND}</span><span><b>Forzado.</b> Preferencia guardada: «${esc(p.pref)}», para ${esc(p.scope || 'este material')}.</span></div>`;
  if (p.cause === 'plugin') return `<div class="box cause"><span class="csq k-plugin">${LOGO_SMALL}</span><span><b>Error del plugin.</b> ${esc(p.why)}</span></div>`;
  return `<div class="box cause">${aiSq(p.ia)}<span><b>Error de ${esc(p.ia)}.</b> ${esc(p.why)}</span></div>`;
}
function bottom(p) {
  if (p.status === 'nuevo') return `<div class="acts"><button type="button" class="btn solid" data-ask="req" data-id="${esc(p.id)}">Crear Issue</button><button type="button" class="btn" data-ask="out" data-id="${esc(p.id)}">No aplica</button></div>`;
  if (p.status === 'noaplica') return `<button type="button" class="btn" data-restore="${esc(p.id)}">Volver a Nuevos</button>`;
  return '';
}
const head = p => `<thead><tr><th>Fecha</th><th>Versión</th><th>IA</th><th>${p.cause === 'forzado' ? 'Qué pidió' : 'Qué encontró'}</th><th>Cómo terminó</th><th><span hidden>Bitácora</span></th></tr></thead>`;
const rows = (p, list) => list.map(r => `<tr><td class="nowrap">${esc(r.fecha)}</td><td>${esc(r.version)}</td><td>${esc(r.ia)}</td><td>${esc(r.found)}</td><td>${esc(r.end)}</td><td><button type="button" class="btn hist" data-hist="${esc(p.id)}::${p.recs.indexOf(r)}">Bitácora${ARROW}</button></td></tr>`).join('');
function drawer(p) {
  const sp = split(p);
  if (p.fixes && p.fixes.length) return `<div class="drawer rounds">${sp.now.length ? `<p class="rh">Desde la corrección</p><table>${head(p)}<tbody>${rows(p, sp.now)}</tbody></table>` : ''}${sp.rounds.slice().reverse().filter(x => x.recs.length).map(x => `<details><summary class="fixedby">${x.recs.length === 1 ? 'Corregido 1 registro' : 'Corregidos ' + x.recs.length + ' registros'} por el ${x.f.issue ? `<a href="${ISSUES}${esc(x.f.issue)}">issue #${esc(x.f.issue)}</a>` : 'plugin'}, ${longDate(x.f.date)}${CHEV}</summary><table>${head(p)}<tbody>${rows(p, x.recs)}</tbody></table></details>`).join('')}</div>`;
  return `<div class="drawer"><table>${head(p)}<tbody>${rows(p, recsOf(p))}</tbody></table></div>`;
}
const label = (p, open) => { const n = split(p).now.length || recsOf(p).length; return (open ? 'Ocultar los registros' : (n === 1 ? 'Ver el registro' : 'Ver los ' + n + ' registros')) + CHEV; };
function card(p, i) {
  const open = !!S.open[p.id];
  return `<article class="card" style="animation-delay:${Math.min(i, 8) * 70}ms">
 <div class="top"><div class="who">${skillSq(p)}<span><strong>${esc(p.skill)}</strong><small>${esc(p.doc)}</small></span></div>
 ${p.isAgain && p.status === 'nuevo' ? '<span class="tag t-again">Volvió a pasar</span>' : ''}<span class="tag ${STATE[p.status][0]}">${STATE[p.status][1]}</span></div>
 <h2>${esc(p.title)}</h2>${p.what && p.cause !== 'sospechoso' ? `<p class="what">${esc(p.what)}</p>` : ''}${causeBox(p)}
 ${p.status === 'corregir' ? `<div class="box issue"><span>${p.issue ? `<a href="${ISSUES}${esc(p.issue)}">Issue #${esc(p.issue)}</a>` : '<b>Issue pendiente de crear en GitHub</b>'}: ${esc(p.reqNote || 'sin descripción.')}</span><span class="when">${esc(p.reqDate)}</span></div>` : ''}
 ${p.status === 'noaplica' && p.reqNote ? `<p class="where">Por qué no aplica: ${esc(p.reqNote)}</p>` : ''}
 ${p.status === 'corregido' && p.fix ? okBox(p.issue, p.fix) : ''}
 <div class="foot"><button type="button" class="btn" data-toggle="${esc(p.id)}" aria-expanded="${open}">${label(p, open)}</button>${bottom(p)}</div>
 ${open ? drawer(p) : ''}
 </article>`;
}
function tiles() {
  $('tiles').innerHTML = TABS.map(([id, l]) => `<button type="button" class="tile" data-tab="${id}" aria-pressed="${S.tab === id}"><b>${DATA.filter(p => pass(p) && p.status === id).length}</b><span>${l}</span></button>`).join('');
}
function list() {
  const q = S.q.toLowerCase();
  const all = DATA.filter(p => pass(p) && p.status === S.tab && (!q || (p.title + ' ' + p.what + ' ' + p.skill + ' ' + p.doc + ' ' + (p.pref || '')).toLowerCase().includes(q))).sort((a, b) => lastAt(b) - lastAt(a));
  const items = all.slice(0, S.shown), rest = all.length - items.length, m = $('more');
  m.hidden = rest <= 0; m.textContent = 'Ver ' + Math.min(PAGE, rest) + ' más';
  const empty = SHEET.state === 'loading' && !ROWS.length ? 'Leyendo la planilla…' : {nuevo: 'No hay errores nuevos.', corregir: 'No hay issues abiertos.', corregido: 'Todavía no hay correcciones.', noaplica: 'No hay errores descartados.', forzado: 'Ningún usuario forzó un documento.', sospechoso: 'No llegó nada sospechoso.'}[S.tab];
  $('list').innerHTML = items.length ? items.map(card).join('') : `<div class="empty">${q ? 'Ningún error coincide con la búsqueda.' : empty}</div>`;
}

/* ---------- charts ---------- */
const pct = (a, b) => b ? Math.round(a / b * 100) : 0;
function charts() {
  const ps = DATA.filter(p => pass(p) && p.status !== 'sospechoso'), recs = ps.flatMap(p => recsOf(p).map(r => ({p, r}))), total = recs.length;
  if (!total) { $('charts').innerHTML = '<div class="empty chart wide">No hay registros con estos filtros.</div>'; return; }
  const sc = TABS.slice(0, 5).map(([id, l], i) => ({l, n: ps.filter(p => p.status === id).length, c: ['var(--ink)', 'var(--warn)', 'var(--ok)', 'var(--ink3)', 'var(--bad)'][i]}));
  const open = sc[0].n + sc[1].n;
  const c1 = `<article class="chart wide"><h2>Errores según estado</h2><p class="cap">Errores distintos, ${open} todavía abiertos.</p><div class="stack">${sc.filter(x => x.n).map(x => `<i style="flex-grow:${x.n};background:${x.c}" title="${esc(x.l)}: ${x.n}"></i>`).join('')}</div><div class="legend">${sc.map(x => `<span><i style="background:${x.c}"></i>${esc(x.l)} <b>${x.n}</b></span>`).join('')}</div></article>`;
  const kOf = x => x.p.cause === 'plugin' ? 'profe-nakama' : x.p.cause === 'forzado' ? 'Forzado' : x.r.ia;
  const col = k => k === 'profe-nakama' ? 'var(--ink)' : k === 'Forzado' ? 'var(--bad)' : (AI[k] ? AI[k][2] : 'var(--ink3)');
  const who = {}; recs.forEach(x => { who[kOf(x)] = (who[kOf(x)] || 0) + 1; });
  const ws = Object.entries(who).sort((a, b) => b[1] - a[1]);
  let acc = 0; const R0 = 80, C = 2 * Math.PI * R0;
  const arcs = ws.map(([k, n]) => { const len = n / total * C, o = `<circle r="${R0}" cx="100" cy="100" fill="none" stroke="${col(k)}" stroke-width="34" stroke-dasharray="${len} ${C - len}" stroke-dashoffset="${-acc}" transform="rotate(-90 100 100)"><title>${esc(k)}: ${n}</title></circle>`; acc += len; return o; }).join('');
  const c2 = `<article class="chart"><h2>Distribución de errores</h2><p class="cap">Registros según quién falló.</p><div class="donut"><svg viewBox="0 0 200 200" role="img" aria-label="Registros según quién falló">${arcs}<text x="100" y="96" text-anchor="middle" style="font-family:'Dela Gothic One';font-size:34px;fill:var(--ink)">${total}</text><text x="100" y="120" text-anchor="middle" style="font-size:14px;fill:var(--ink2)">registros</text></svg><div class="legend" style="flex-direction:column">${ws.map(([k, n]) => `<span><i style="background:${col(k)}"></i>${esc(k)} <b>${n}</b> (${pct(n, total)}%)</span>`).join('')}</div></div></article>`;
  const KEYS = [['profe-nakama', 'var(--ink)'], ['Claude', '#D97757'], ['Codex', '#10a37f'], ['Gemini', '#4285F4'], ['Forzado', 'var(--bad)']];
  const vv = VERS.map(v => { const rs = recs.filter(x => x.r.version === v); const by = {}; rs.forEach(x => { by[kOf(x)] = (by[kOf(x)] || 0) + 1; }); return {v, by, n: rs.length}; }).filter(x => x.n);
  const vmax = Math.max(1, ...vv.map(x => x.n));
  const c3 = `<article class="chart"><h2>Errores por versión</h2><p class="cap">Registros por versión, según quién falló.</p><div class="cols">${vv.map(x => `<div class="col"><em style="bottom:calc(${x.n / vmax * 100}% + 4px)">${x.n}</em>${KEYS.slice().reverse().map(([k, c]) => x.by[k] ? `<i style="height:${x.by[k] / vmax * 100}%;background:${c}" title="${esc(k)}: ${x.by[k]}"></i>` : '').join('')}</div>`).join('')}</div><div class="colx">${vv.map(x => `<span>${esc(x.v)}</span>`).join('')}</div><div class="legend">${KEYS.map(([k, c]) => `<span><i style="background:${c}"></i>${esc(k)}</span>`).join('')}</div></article>`;
  const bd = {}; recs.filter(x => x.p.cause !== 'forzado').forEach(({p}) => { const k = docOf(p); bd[k] = bd[k] || {p, n: 0}; bd[k].n++; });
  const ds = Object.values(bd).sort((a, b) => b.n - a.n), dmax = ds.length ? ds[0].n : 1;
  const c4 = `<article class="chart"><h2>Errores por documento</h2><p class="cap">Registros de errores, sin contar los forzados.</p><div class="rows">${ds.map((d, i) => `<div class="row"><span class="rl"><span><b style="display:block;font-size:16px;line-height:1.2">${esc(d.p.skill)}</b><small style="font-size:14px;color:var(--ink2)">${esc(d.p.doc)}</small></span></span><span class="bar"><i class="${i ? '' : 'hi'}" style="width:${d.n / dmax * 100}%"></i></span><b>${d.n}</b></div>`).join('')}</div></article>`;
  const bc = {}; recs.filter(x => x.p.cause !== 'forzado').forEach(({p}) => { bc[p.control] = (bc[p.control] || 0) + 1; });
  const cs = Object.entries(bc).sort((a, b) => b[1] - a[1]).slice(0, 10), cmax = cs.length ? cs[0][1] : 1;
  const c5 = `<article class="chart"><h2>Controles que más fallan</h2><p class="cap">Registros por control, de mayor a menor.</p><div class="lolli">${cs.map(([k, n]) => `<div class="lol"><span class="t">${esc(k)}<span class="ln"><i style="width:${n / cmax * 100}%"></i><b style="left:${n / cmax * 100}%"></b></span></span><b>${n}</b></div>`).join('')}</div></article>`;
  const bf = {}; recs.filter(x => x.p.cause === 'forzado').forEach(({p}) => { const k = p.pref || p.control; bf[k] = (bf[k] || 0) + 1; });
  const fs = Object.entries(bf).sort((a, b) => b[1] - a[1]), fmax = fs.length ? fs[0][1] : 1;
  const c6 = `<article class="chart"><h2>Controles forzados</h2><p class="cap">Usuarios que forzaron con cada preferencia. Si algo se fuerza mucho, quizá su regla está mal calibrada.</p>${fs.length ? `<div class="rows">${fs.map(([k, n]) => `<div class="row"><span>${esc(k)}</span><span class="bar"><i style="width:${n / fmax * 100}%;background:var(--bad)"></i></span><b>${n}</b></div>`).join('')}</div>` : '<p class="cap" style="margin:0">Nadie forzó todavía.</p>'}</article>`;
  const pos = v => VERS.length > 1 ? vIdx(v) / (VERS.length - 1) * 100 : 50;
  const ag = ps.filter(p => p.isAgain).map(p => { const after = split(p).now; const back = after.reduce((m, r) => vIdx(r.version) > vIdx(m) ? r.version : m, p.again.fixed); return {p, after: after.length, back}; }).filter(x => x.after).sort((a, b) => b.after - a.after);
  const c7 = `<article class="chart"><h2>Errores que volvieron a pasar</h2><p class="cap">Se corrigieron en una versión y se registraron otra vez en una posterior.</p>${ag.length ? `<div class="again">${ag.map(x => `<div class="ag"><span><b style="display:block;font-size:16px;line-height:1.2">${esc(x.p.skill)}</b><small style="font-size:14px;color:var(--ink2)">${esc(x.p.title)}</small></span><span class="trk"><i class="seg" style="left:${pos(x.p.again.fixed)}%;width:${pos(x.back) - pos(x.p.again.fixed)}%"></i><i class="dot" style="left:${pos(x.p.again.fixed)}%" title="Corregido en ${esc(x.p.again.fixed)}"></i><i class="dot back" style="left:${pos(x.back)}%" title="Volvió en ${esc(x.back)}"></i></span><b>${x.after}</b></div>`).join('')}<div class="agx"><span></span><span class="vs">${VERS.map(v => `<span style="left:${pos(v)}%">${esc(v)}</span>`).join('')}</span><span></span></div></div><div class="legend"><span><i style="background:var(--panel)"></i>Se corrigió</span><span><i style="background:var(--red);border-color:var(--red)"></i>Volvió a pasar</span></div>` : '<p class="cap" style="margin:0">Ningún error corregido volvió a pasar.</p>'}</article>`;
  $('charts').innerHTML = c1 + c2 + c3 + c4 + c5 + c6 + c7;
}

/* ---------- status line, views, dialogs ---------- */
function status() {
  const t = SHEET.at ? new Date(SHEET.at) : null, when = t ? `${dmy(t)} ${pad(t.getHours())}:${pad(t.getMinutes())}` : '';
  const msg = {loading: 'Leyendo la planilla…', live: `Datos de la planilla al ${when}.`, copy: 'No se pudo leer la planilla: se muestra la copia guardada.' + (SHEET.why ? ' ' + SHEET.why : ''), none: 'Esta página lee los datos solo abierta en claude.ai.'}[SHEET.state];
  // «GitHub» in the copy message links to the private repo, with its mark, whether the copy worked or not.
  const gh = `<a class="gh" href="https://github.com/${CFG.repo.owner}/${CFG.repo.name}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${GH_ICON}"/></svg>GitHub</a>`;
  $('status').innerHTML = esc(msg) + (SYNC ? ' ' + esc(SYNC).replace('GitHub', gh) : '');
  $('status').classList.toggle('warn', SHEET.state === 'copy' || SHEET.state === 'none' || SYNC_BAD);
}
function render() { status(); if (S.view === 'graficos') charts(); else if (S.view === 'errores') { tiles(); list(); } }
function view() {
  S.view = location.hash === '#graficos' ? 'graficos' : location.hash === '#ayuda' ? 'ayuda' : 'errores';
  $('v-errores').hidden = S.view !== 'errores'; $('v-graficos').hidden = S.view !== 'graficos'; $('v-ayuda').hidden = S.view !== 'ayuda';
  $('qf').hidden = S.view !== 'errores'; document.querySelector('.filters').hidden = S.view === 'ayuda';
  document.querySelectorAll('.tabs a').forEach(a => { if (a.dataset.view === S.view) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
  render();
}
let back = null;
function show(html, opener) { back = opener; document.body.classList.add('lock'); $('layer').innerHTML = `<div class="ov" data-close="1">${html}</div>`; const f = $('layer').querySelector('textarea,.x'); f && f.focus(); }
function hide() { $('layer').innerHTML = ''; document.body.classList.remove('lock'); back && back.focus && back.focus(); back = null; }
const find = id => DATA.find(q => q.id === id);
function history(id, j, opener) {
  const p = find(id), r = p.recs[j];
  const steps = r.steps.map((s, i) => `<div class="step ${s[4] || ''}" style="animation-delay:${i * 80}ms"><small>${esc(s[0])}</small><b class="${String(s[1]).length > 4 ? 'long' : ''}">${esc(s[1])}</b><span>${esc(s[2]) || '&nbsp;'}</span><p>${s[3] ? esc(s[3]) : '&nbsp;'}</p></div>`).join('');
  const f = roundOf(p, r);
  show(`<div class="dlg" role="dialog" aria-modal="true" aria-labelledby="dt"><div class="dhead"><div class="ttl"><div class="who">${skillSq(p)}<span><strong>${esc(p.skill)}</strong><small>${esc(p.doc)}</small></span></div>
 <h2 class="disp" id="dt">${esc(p.title)}</h2><div class="meta"><span>${longDate(r.fecha)}</span><span>Versión ${esc(r.version)}</span><span class="aim">${aiSq(r.ia)}${esc(r.ia)}</span></div></div>
 <button type="button" class="btn x" data-close="1" aria-label="Cerrar">${XI}</button></div>
 ${r.where ? `<p class="where">${esc(r.where)}</p>` : ''}<div class="steps">${steps}</div>${f ? okBox(f.issue, f) : ''}</div>`, opener);
}
function ask(kind, id, opener) {
  const p = find(id), req = kind === 'req';
  show(`<form class="dlg small" role="dialog" aria-modal="true" aria-labelledby="ct" id="cf" data-kind="${kind}" data-id="${esc(id)}"><div class="dhead"><div class="ttl"><h2 class="disp" id="ct">${req ? 'Crear Issue' : 'Descartar el error'}</h2><div class="meta"><span>${esc(p.title)}</span>${req && p.again ? `<span>Volvió a pasar después del #${esc(p.again.issue)}</span>` : ''}</div></div>
 <button type="button" class="btn x" data-close="1" aria-label="Cerrar">${XI}</button></div>
 <label class="lbl" for="cnote">${req ? 'Qué hay que corregir (opcional)' : 'Por qué no aplica (opcional)'}</label><textarea id="cnote"></textarea>
 <p class="where" id="cerr" hidden></p>
 <div class="dacts"><button type="button" class="btn" data-close="1">Cancelar</button><button type="submit" class="btn ${req ? 'solid' : 'red'}">${req ? 'Crear Issue' : 'Descartar'}</button></div></form>`, opener);
}
function bubble(n, show) {
  document.querySelectorAll('.fresh').forEach(e => e.remove());
  const b = document.createElement('div'); b.className = 'fresh'; b.setAttribute('role', 'status');
  b.innerHTML = `<span>${n === 1 ? '1 aviso nuevo' : n + ' avisos nuevos'}</span><button type="button">Ver</button>`; document.body.appendChild(b);
  b.querySelector('button').onclick = () => { b.remove(); show(); };
}
function toast(msg, undo) {
  document.querySelectorAll('.toast').forEach(e => e.remove());
  const t = document.createElement('div'); t.className = 'toast'; t.innerHTML = `<span>${esc(msg)}</span>${undo ? '<button type="button">Deshacer</button>' : ''}`; document.body.appendChild(t);
  if (undo) t.querySelector('button').onclick = () => { t.remove(); undo(); };
  setTimeout(() => t.remove(), 6000);
}
function toggle(b) {
  const id = b.dataset.toggle, p = find(id), card = b.closest('.card'), open = !S.open[id]; S.open[id] = open;
  b.setAttribute('aria-expanded', open); b.innerHTML = label(p, open);
  const d = card.querySelector('.drawer');
  if (open) { if (!d) card.insertAdjacentHTML('beforeend', drawer(p)); }
  else if (d) { if (matchMedia('(prefers-reduced-motion: reduce)').matches) d.remove(); else { d.classList.add('out'); d.addEventListener('animationend', () => d.remove(), {once: true}); } }
}

/* ---------- storage: decisions and the copy of the rows (this page's private store) ---------- */
const decId = key => key.replace(/\//g, '__');
async function saveDecision(key, data) {
  if (!DB) throw new Error('sin almacenamiento');
  await DB.collection('decisiones').doc(decId(key)).set(Object.assign({clave: key}, data));
}
async function keepCopy(rows) {
  if (!DB || !rows.length) return;
  const byMonth = {};
  rows.forEach(r => { const k = r.at ? `${r.at.getFullYear()}-${pad(r.at.getMonth() + 1)}` : 'sin-fecha'; (byMonth[k] = byMonth[k] || []).push(r); });
  for (const [month, list] of Object.entries(byMonth)) {
    const ref = DB.collection('copia').doc(month), snap = await ref.get(), have = snap.exists ? (snap.data().filas || []) : [];
    const ids = new Set(have.map(x => x.id)), fresh = list.filter(r => !ids.has(r.id));
    if (fresh.length) await ref.set({filas: have.concat(fresh.map(r => ({id: r.id, valores: [r.ts, r.ia, r.version, r.kind, r.control, r.intentos, r.prefs, r.forzado]})))});
  }
}
async function readCopy() {
  if (!DB) return [];
  const snap = await DB.collection('copia').get();
  return snap.docs.flatMap(d => (d.data().filas || []).map(f => f.valores));
}

/* ---------- GitHub: issues and the mirror in the private repo (only when the connector offers the tools) ---------- */
let GH_ASKED = null;
const GH_ICON = 'M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12';
function ghAllow() {
  // describeTool answers only after the viewer allowed the connector for this page, and describing never asks: ask once.
  if (!GH_ASKED) GH_ASKED = (async () => {
    const perms = window.claude && window.claude.use ? await window.claude.use('permissions').catch(() => null) : null;
    if (!perms) return true;
    const r = await perms.request(['mcp:GitHub']).catch(() => ({}));
    return r['mcp:GitHub'] !== 'denied';
  })();
  return GH_ASKED;
}
async function ghTools() {
  if (!MCP || !(await ghAllow())) return {};
  try { const l = await MCP.listTools('GitHub'); const s = l.servers[0]; return s ? Object.fromEntries(s.tools.map(t => [t.name, t])) : {}; } catch (e) { return {}; }
}
async function ghInput(tool, base) {
  // Only members the tool's schema names; never guessed.
  const d = await MCP.describeTool('GitHub', tool).catch(() => null), props = d && d.inputSchema && d.inputSchema.properties;
  return props ? Object.fromEntries(Object.entries(base).filter(([k]) => k in props)) : base;
}
async function createIssue(p, note) {
  const tools = await ghTools(), name = ['create_issue', 'issue_write'].find(t => tools[t]);
  if (!name) return null;
  const sp = split(p), recent = sp.now.length ? sp.now : recsOf(p);
  const body = [`**${p.title}** (${p.skill}, ${p.doc})`, '', p.what, '', `Quién falló: ${p.cause === 'plugin' ? 'el plugin' : p.ia}. Registros: ${recent.length}.`,
    ...recent.slice(0, 5).map(r => `- ${r.fecha}, versión ${r.version}, ${r.ia}: ${r.found}. ${r.end}.`), '', note ? 'Qué hay que corregir: ' + note : '',
    p.again ? `Volvió a pasar después del #${p.again.issue}.` : '', '', `Clave del Log de Errores: \`${p.key}\``].filter(x => x !== undefined).join('\n');
  const input = await ghInput(name, {owner: CFG.issues.owner, repo: CFG.issues.name, title: '[Log] ' + p.title, body, method: 'create'});
  const res = await MCP.callTool('GitHub', name, input), pl = res.payload || {};
  return pl.number || (pl.issue && pl.issue.number) || (String(pl.html_url || pl.url || '').match(/issues\/(\d+)/) || [])[1] || null;
}
async function pending() {
  // An issue saved while the GitHub connector was missing is created as soon as the page can reach it.
  for (const p of DATA.filter(p => p.status === 'corregir' && !p.issue)) {
    const prev = DEC[p.key];
    try {
      const n = await createIssue(p, p.reqNote);
      if (!n) return;
      const data = Object.assign({}, prev, {issue: n, pendiente: false});
      DEC[p.key] = data; await saveDecision(p.key, data); build(); render(); toast(`Issue #${n} creado`);
    } catch (e) { return; }
  }
}
function fileOf(res) {
  // The GitHub connector answers get_file_contents either as JSON ({sha, content in base64}) or as a text line
  // «… (SHA: <sha>)» plus the file as an embedded resource; read both.
  const pl = res.payload, blocks = res.content || [];
  const texts = blocks.map(b => b.text || (b.resource && b.resource.text) || '').concat(typeof pl === 'string' ? [pl] : []);
  const sha = (pl && pl.sha) || (texts.join(' ').match(/SHA:\s*([0-9a-f]{40})/i) || [])[1];
  let text = (blocks.find(b => b.resource && typeof b.resource.text === 'string') || {}).resource;
  text = text ? text.text : null;
  if (text === null && pl && typeof pl.content === 'string') { try { text = decodeURIComponent(escape(atob(pl.content.replace(/\s/g, '')))); } catch (e) { text = null; } }
  return {sha, text};
}
async function mirror() {
  // Copy the rows and the decisions to the private repo, so the data never depends on Google or on this page.
  const tools = await ghTools();
  if (!tools.create_or_update_file || !tools.get_file_contents) { SYNC = 'Copia en GitHub: el conector de GitHub no está disponible.'; SYNC_BAD = true; status(); return; }
  try {
    for (const [path, data] of [['data/registros.json', ROWS.map(r => [r.ts, r.ia, r.version, r.kind, r.control, r.intentos, r.prefs, r.forzado])], ['data/decisiones.json', DEC]]) {
      const text = JSON.stringify(data, null, 1);
      let sha;
      try { const got = await MCP.callTool('GitHub', 'get_file_contents', await ghInput('get_file_contents', {owner: CFG.repo.owner, repo: CFG.repo.name, path})); const f = fileOf(got); sha = f.sha; if (f.text === text) continue; } catch (e) { /* first copy */ }
      await MCP.callTool('GitHub', 'create_or_update_file', await ghInput('create_or_update_file', {owner: CFG.repo.owner, repo: CFG.repo.name, path, content: text, message: 'data: copia del Log de Errores', branch: 'main', sha}));
    }
    SYNC = 'Copia en GitHub al día.'; SYNC_BAD = false;
  } catch (e) { SYNC = 'Copia en GitHub: no se pudo actualizar (' + (e.code || 'error') + (e.message ? ': ' + String(e.message).slice(0, 160) : '') + ').'; SYNC_BAD = true; }
  status();
}

/* ---------- events ---------- */
document.addEventListener('click', e => {
  const b = e.target.closest('button,.ov'); if (!b) return;
  if (b.dataset.close && (b.classList.contains('ov') ? e.target === b : true)) { hide(); return; }
  if (b.dataset.tab) { S.tab = b.dataset.tab; S.shown = PAGE; try { localStorage.setItem('log-tab', S.tab); } catch (e) { /* not kept */ } render(); return; }
  if (b.id === 'more') { S.shown += PAGE; list(); return; }
  if (b.id === 'copy-script') { navigator.clipboard.writeText(CFG.formScript).then(() => toast('Script copiado. Pegalo en script.google.com.'), () => toast('No se pudo copiar: seleccioná el texto de abajo.')); return; }
  if (b.dataset.toggle) { toggle(b); return; }
  if (b.dataset.hist) { const [id, j] = b.dataset.hist.split('::'); history(id, +j, b); return; }
  if (b.dataset.ask) { ask(b.dataset.ask, b.dataset.id, b); return; }
  if (b.dataset.restore) { const p = find(b.dataset.restore), prev = DEC[p.key]; setDecision(p.key, Object.assign({}, prev, {estado: 'nuevo'}), prev, 'Volvió a Nuevos'); }
});
async function setDecision(key, data, prev, msg) {
  DEC[key] = data; build(); render();
  try { await saveDecision(key, data); toast(msg, async () => { DEC[key] = prev; build(); render(); try { await saveDecision(key, prev || {estado: 'nuevo'}); } catch (e) { toast('No se pudo deshacer.'); } }); mirror(); }
  catch (e) { DEC[key] = prev; build(); render(); toast('No se pudo guardar la decisión. Probá de nuevo.'); }
}
document.addEventListener('submit', async e => {
  if (e.target.id !== 'cf') return; e.preventDefault();
  const f = e.target, p = find(f.dataset.id), req = f.dataset.kind === 'req', note = $('cnote').value.trim(), prev = DEC[p.key];
  const now = new Date(), data = Object.assign({}, prev, {estado: req ? 'issue' : 'noaplica', motivo: note, fecha: dmy(now), vuelta: (p.fixes || []).length});
  if (req) {
    f.querySelector('[type=submit]').disabled = true;
    try { data.issue = await createIssue(p, note); data.pendiente = !data.issue; }
    catch (err) { data.issue = null; data.pendiente = true; }
  }
  back = null; hide();
  setDecision(p.key, data, prev, req ? (data.issue ? `Issue #${data.issue} creado` : 'Guardado. El issue se crea en GitHub apenas la página pueda llegar a GitHub.') : 'Descartado');
});
document.addEventListener('keydown', e => { if (e.key === 'Escape' && $('layer').innerHTML) hide(); });
let timer = null;
$('q').addEventListener('input', e => { clearTimeout(timer); timer = setTimeout(() => { S.q = e.target.value.trim(); S.shown = PAGE; list(); }, 300); });
function filters() {
  const fill = (el, vals, first) => { const cur = el.value; el.innerHTML = `<option value="">${first}</option>` + vals.map(v => `<option value="${esc(v)}">${esc(v)}</option>`).join(''); el.value = vals.includes(cur) ? cur : ''; };
  fill($('fv'), VERS.filter(v => DATA.some(p => p.recs.some(r => r.version === v))), 'Todas las versiones');
  fill($('fd'), [...new Set(DATA.filter(p => p.status !== 'sospechoso').map(docOf))], 'Todos los documentos');
}
$('fv').addEventListener('change', e => { S.v = e.target.value; S.shown = PAGE; render(); });
$('fd').addEventListener('change', e => { S.doc = e.target.value; S.shown = PAGE; render(); });
window.addEventListener('hashchange', view);
$('script-text').textContent = CFG.formScript;

/* ---------- start ---------- */
function apply(values, state, at) { ROWS = readRows(values); SHEET = {state, at}; build(); filters(); render(); }
view();
(async () => {
  const use = window.claude && window.claude.use ? window.claude.use.bind(window.claude) : null;
  [MCP, DB] = use ? await Promise.all([use('mcp').catch(() => null), use('db').catch(() => null)]) : [null, null];
  if (DB) DB.collection('decisiones').onSnapshot(snap => { DEC = {}; snap.docs.forEach(d => { const v = d.data(); if (v && v.clave) DEC[v.clave] = v; }); build(); filters(); render(); }, () => {});
  if (!MCP) {
    const copy = await readCopy().catch(() => []);
    if (copy.length) apply([[]].concat(copy), 'copy', null); else { SHEET = {state: 'none'}; render(); }
    return;
  }
  let first = true, stale = false, mirrored = false;
  MCP.watchTool('Google Sheets', 'get_values', {spreadsheetId: CFG.sheet.id, range: CFG.sheet.range}, async ev => {
    if (ev.type === 'data') {
      // A cached answer may be older than the sheet (rows deleted since): show it, but never copy it, and let the
      // first fresh read replace it without waiting behind the bubble.
      const values = (ev.result.payload || {}).values || [], cached = !!ev.result.cache, at = cached ? ev.result.cache.storedAt : Date.now();
      if (first || stale) { apply(values, 'live', at); stale = cached; }
      else {
        // Never redraw under the creator: new reports wait behind a bubble until they choose to see them.
        const seen = new Set(ROWS.map(r => r.id)), fresh = readRows(values).filter(r => !seen.has(r.id));
        SHEET.at = at; status();
        if (fresh.length) bubble(fresh.length, () => apply(values, 'live', at));
      }
      if (cached) { first = false; return; }
      try { await keepCopy(readRows(values)); } catch (e) { /* the copy is kept on the next read */ }
      if (!mirrored) { mirrored = true; first = false; await pending(); mirror(); }
    } else {
      const copy = await readCopy().catch(() => []);
      const why = {needs_reauth: 'Volvé a conectar Google Sheets en claude.ai, Configuración, Conectores.', server_not_connected: 'Agregá el conector de Google Sheets en claude.ai, Configuración, Conectores.', tool_error: 'La planilla no existe o cambió: mirá la pestaña Ayuda.', not_in_manifest: 'Le negaste a esta página el acceso a Google Sheets.'}[ev.error.code] || '';
      if (copy.length && !ROWS.length) apply([[]].concat(copy), 'copy', null); else { SHEET = Object.assign({}, SHEET, {state: ROWS.length ? 'copy' : 'copy', why}); render(); }
      SHEET.why = why; status();
    }
  }, {refetchInterval: 300000});
})();
}
