(() => {
'use strict';
// ---------- data ----------
const S = window.THVScore;
// Served by the classroom server, the page carries no answers; the evidence arrives after a call is locked.
const PUBLIC = !!BANK.public;
const SOURCE = BANK.sources;
const isLive = s => s && s.verification && s.verification.status !== 'quarantined';
// Scored play uses only challenges whose every source passed the audit.
const ALL = BANK.challenges.filter(c => !c.classOnly && c.sources.every(id => isLive(SOURCE[id])));   // a class poll (classOnly) runs only in a live class: never in the library, a path or a solo round
const BY_ID = Object.fromEntries(BANK.challenges.map(c => [c.id, c]));
const TRACKS = ['AI × Business', 'Business', 'Culture & Society', 'Judgment'];
const TRACK_NOTE = {
  'AI × Business': 'Adoption, delegation, trust in algorithms',
  'Business': 'Defaults, framing, pricing, hiring',
  'Culture & Society': 'Norms, polarization, contagion',
  'Judgment': 'Forecasts, anchors, confidence'
};
const FORMAT_NAME = { choice: 'Pick one', causal: 'Find the cause', multi: 'Pick two', estimate: 'Estimate', forecast: 'Forecast', rank: 'Rank', allocate: 'Allocate', delegate: 'Delegate', poll: 'Class poll' };

// ---------- helpers ----------
const qs = s => document.querySelector(s);
const qa = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pct = x => Math.round(x * 100);
const sbar = v0 => { const v = Math.max(-100, Math.min(100, v0)); return v < 0 ? `left:${50 + v / 2}%;width:${-v / 2}%` : `left:50%;width:${v / 2}%` };   // scores run from -100 to 100 around a zero line
const mn = v => String(v).replace(/^-/, '\u2212');   // a true minus sign in displayed numbers
function hash(str) { let h = 2166136261; for (let i = 0; i < str.length; i++) h = Math.imul(h ^ str.charCodeAt(i), 16777619); return h >>> 0 }
function rng(seed) { let x = seed >>> 0; return () => { x += 0x6D2B79F5; let t = x; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296 } }
function shuffle(a, r) { a = [...a]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1));[a[i], a[j]] = [a[j], a[i]] } return a }
const store = {
  get(k, d) { try { const v = JSON.parse(localStorage.getItem(k)); return v ?? d } catch { return d } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)) } catch { } },
  del(k) { try { localStorage.removeItem(k) } catch { } }
};
async function ensureFull(id) {
  const c = BY_ID[id]; if (!PUBLIC || !c || c.answerTitle) return true;
  try { const r = await fetch('/api/reveal/' + encodeURIComponent(id), { headers: { 'X-Client-Id': clientId() } }); const d = await r.json(); if (!r.ok) { if (d.class_lock) CLASS_LOCK = true; notice(d.error || 'The evidence could not be loaded.'); return false } mergeFull(c, d); return true }
  catch { notice('The evidence could not be loaded. Check your connection and lock again.'); return false }
}
// Source takeaways and notes state findings, so the server sends them with the evidence.
function mergeFull(c, d) {
  const notes = d.sourceNotes || {}; delete d.sourceNotes; Object.assign(c, d);
  for (const [sid, n] of Object.entries(notes)) if (SOURCE[sid]) { const { note, ...rest } = n; Object.assign(SOURCE[sid], rest); if (note) SOURCE[sid].verification = { ...SOURCE[sid].verification, note } }
}
let libraryLoaded = !PUBLIC;
async function loadLibrary() {
  if (libraryLoaded) return; libraryLoaded = true;
  try { const r = await fetch('/api/library', { headers: { 'X-Client-Id': clientId() } }); const d = await r.json(); for (const x of d.challenges || []) if (BY_ID[x.id]) mergeFull(BY_ID[x.id], x); if (d.themes && d.themes.length) BANK.themes = d.themes; render() } catch { libraryLoaded = false }
}
function cite(id) { const s = SOURCE[id]; return s ? `${s.authors} (${s.year})` : id }
function srcStatus(s) { const v = s.verification || {}; return v.status === 'verified_full_text' ? ['Checked against the published full text', ''] : v.status === 'verified_accepted_manuscript' ? ['Checked against the authors’ accepted manuscript', ''] : v.status === 'verified_published_excerpts' ? ['Checked against the publisher’s abstract and figure legends', ''] : ['Checked against the published abstract', 'abstract'] }

// ---------- state ----------
const PARAM = new URLSearchParams(location.search);
// A class edition (?edition=cambridge, or a live room run from a session sequence) shows only that session: its join screen and the live class.
let EDITION = null;
function setEdition(name) { const p = (BANK.presets || []).find(x => name && x.edition === name); if (!p) return; EDITION = p; document.body.classList.add('edition') }
setEdition(PARAM.get('edition'));
const REC_KEY = 'thv:v2:records', NOTE_KEY = 'thv:v1:notes';
let records = store.get(REC_KEY, null);
if (!Array.isArray(records)) { // migrate v1 records (binary correct + confidence) once
  records = (store.get('thv:v1:results', []) || []).filter(r => r && BY_ID[r.id] && typeof r.correct === 'boolean').map(r => ({ id: r.id, format: BY_ID[r.id].format, score: r.correct ? 1 : 0, correct: r.correct, confidence: r.confidence, at: r.at, seed: r.seed }));
  store.set(REC_KEY, records);
}
records = records.filter(r => r && typeof r.id === 'string' && BY_ID[r.id]).slice(-3000);
let notes = store.get(NOTE_KEY, {}); if (!notes || typeof notes !== 'object' || Array.isArray(notes)) notes = {};

const st = {
  view: 'home', track: TRACKS.includes(PARAM.get('track')) ? PARAM.get('track') : 'Mixed', length: [5, 8, 12].includes(+PARAM.get('n')) ? +PARAM.get('n') : 8,
  seed: (Number(PARAM.get('seed')) || Math.floor(Math.random() * 2147483647)) >>> 0,
  deck: [], i: 0, phase: 'predict', resp: null, touched: false, conf: 60, confTouched: false, session: [], polls: [],
  atlasTrack: 'All', atlasQuery: '', atlasFormat: 'All', tutor: { busy: false, text: '', cites: [] }, menu: false,
  hero: { value: null, done: false }, room: null
};
const card = () => st.deck[st.i];

// ---------- deck ----------
// Cases (multi-step scenarios) stay together and in order.
function buildDeck(pool, n, seed) {
  const units = []; const seen = new Set();
  for (const c of pool) {
    if (c.case) { if (seen.has(c.case.id)) continue; seen.add(c.case.id); units.push(pool.filter(x => x.case && x.case.id === c.case.id).sort((a, b) => a.case.step - b.case.step)) }
    else units.push([c]);
  }
  const out = [];
  for (const u of shuffle(units, rng(seed))) { if (out.length >= n) break; out.push(...u) }
  return out;
}
let CLASS_LOCK = false;
function refreshLock() { if (!PUBLIC) return; fetch('/api/health').then(r => r.ok ? r.json() : null).then(d => { const was = CLASS_LOCK; CLASS_LOCK = !!(d && d.class_lock); if (was !== CLASS_LOCK && st.view === 'play') render() }).catch(() => { }) }
function start(pool, n) {
  refreshLock();
  st.deck = buildDeck(pool, n, st.seed); st.i = 0; st.session = []; resetCard(); st.view = 'play'; render(true);
}
function freshRound(n = 10) {   // "Start playing": a new mix every time, decisions not yet played first, spread over areas and formats (owner, 2026-11-19)
  const R = rng(st.seed), last = new Map(records.map(r => [r.id, r.at || '']));
  const rank = c => last.has(c.id) ? 1 : 0, pool = shuffle(ALL.filter(c => c.id !== (st.hero || {}).id), R).sort((a, b) => rank(a) - rank(b) || (last.get(a.id) || '').localeCompare(last.get(b.id) || ''));
  const pick = [], tr = {}, fm = {}, cs = new Set();
  while (pick.length < n && pool.length) {
    let best = 0, bs = 1e9; for (let k = 0; k < Math.min(pool.length, 24); k++) { const c = pool[k], s = rank(c) * 100 + (tr[c.track] || 0) * 3 + (fm[c.format] || 0) * 2 + (c.case && cs.has(c.case.id) ? 50 : 0); if (s < bs) { bs = s; best = k } }
    const c = pool.splice(best, 1)[0]; pick.push(c); tr[c.track] = (tr[c.track] || 0) + 1; fm[c.format] = (fm[c.format] || 0) + 1; if (c.case) cs.add(c.case.id)
  }
  st.track = 'Mixed'; start([...new Set(pick.flatMap(c => c.case ? ALL.filter(x => x.case && x.case.id === c.case.id) : [c]))], n);   // a multi-step case always comes whole
}
function startTrack() { const pool = st.track === 'Mixed' ? ALL : ALL.filter(c => c.track === st.track); start(pool.length ? pool : ALL, st.length) }
function resetCard() {
  const c = card(); st.tab = 'questions'; st.phase = 'predict'; st.touched = false; st.guess = null; st.tf = null; st.fcSure = 75; st.fcTouched = false; st.conf = 60; st.confTouched = false; st.tutor = { busy: false, text: '', cites: [] };
  if (!c) { st.resp = null; return }
  st.resp = c.format === 'multi' ? [] : c.format === 'rank' ? (st.room && Array.isArray(c.rankStart) && c.rankStart.length === c.options.length ? c.rankStart.slice() : shuffle(c.options.map((_, i) => i), rng(hash(c.id + st.seed)))) :   // in a live class the server names the start order, which is never the study's (the phone has no answer to test against)
    c.format === 'allocate' ? evenSplit(c) : c.format === 'delegate' ? c.delegate.tasks.map(() => null) :
      c.format === 'forecast' ? 50 : c.format === 'estimate' ? null : null;
  if (c.format === 'rank' && c.rankAnswer) { const R = rng(hash(c.id + st.seed + 'r')); for (let k = 0; k < 20 && S.score(c, st.resp).correct; k++) st.resp = shuffle(st.resp, R) }   // never start on the answer; a fresh shuffle, so the start order carries no hint
}
function evenSplit(c) { const k = c.options.length, t = c.allocate.total, step = c.allocate.step || 10; const base = Math.floor(t / k / step) * step; const a = Array(k).fill(base); let rest = t - base * k; const ord = optionOrder(c).map(o => o.i); for (let j = 0; rest > 0; j = (j + 1) % k) { a[ord[j]] += step; rest -= step } return a }   // any remainder follows the shuffled display order
function optionOrder(c) { if (c.format === 'poll') return c.options.map((t, i) => ({ t, i }));   // a poll asked twice keeps one order, so before and after read alike
  return shuffle(c.options.map((t, i) => ({ t, i })), rng(hash(c.id + '-' + st.seed))) }

const okRoute = (t, m) => m === t.answer || (t.also || []).includes(m);
function needsTouch(c) { return ['forecast', 'allocate', 'rank'].includes(c.format) }   // a ranking opens on a fixed starting order, so it is locked only after at least one arrow has been pressed (loop 8)
// No format asks "how sure are you" apart from the forecast, where the probability is the answer itself. The confidence slider fed only a side statistic and was never part of the score (owner, 2026-11-19).
const noConf = c => true;
function fcSync() { st.touched = st.tf != null && st.fcTouched; st.resp = st.tf == null ? 50 : st.tf ? st.fcSure : 100 - st.fcSure }
function lockReady(c) { return S.ready(c, st.resp) && (!needsTouch(c) || st.touched) && (noConf(c) || st.confTouched) && (!c.mirror || !st.room || st.guess != null) }
function lockHint(c) {
  if (c.own && st.room) return !S.ready(c, st.resp) ? 'Name your fix and choose a question.' : (st.room.note || '').trim() ? '' : 'Name your fix, then lock.';
  if (c.mirror && st.room) return !S.ready(c, st.resp) ? 'Two answers, not scored.' : st.guess == null ? 'Now guess the room.' : '';
  if (c.format === 'poll') return EDITION ? (S.ready(c, st.resp) ? '' : 'This poll is not scored.') : 'Not scored. Your honest view.';   // a class poll has no answer key: say so on the bar that holds the Lock button (council loop 5)
  if (!S.ready(c, st.resp) || (needsTouch(c) && !st.touched)) return c.format === 'forecast' ? (st.tf == null ? 'True or false?' : 'Now say how sure you are') : c.format === 'rank' ? 'Move at least one item with the arrows' : c.format === 'allocate' ? 'Split the budget your way' : c.format === 'estimate' ? 'Move the slider to answer' : c.format === 'multi' ? ((c.pick || (c.multiAnswers || []).length || 2) - (st.resp || []).length === 1 && (st.resp || []).length ? 'Choose one more' : 'Choose two') : 'Choose an answer';
  return '';
}
function syncLock() { const c = card(); const b = qs('#lock-btn'); if (!c || !b) return; b.disabled = !lockReady(c); const h = qs('.actionbar .kicker'); if (h) h.textContent = lockHint(c) }
let locking = false;
async function lock() {
  const c = card(); if (!c || !lockReady(c) || locking) return;
  if (st.room) {  // the server holds the evidence until the instructor reveals it
    st.pending = { response: st.resp, confidence: c.mirror ? st.guess : noConf(c) ? null : st.conf };
    st.room.answers = st.room.answers || {}; st.room.answers[c.id] = st.resp;   // kept for the before-and-after line: the first poll is never revealed, so its answer is not filed as a record
    st.phase = 'reveal'; render(true); roomSubmit(c, st.pending); return;
  }
  locking = true; const b = qs('#lock-btn'); if (b) { b.disabled = true; b.textContent = PUBLIC ? 'Checking the evidence' : 'Locked' }
  qs('.focus-card')?.classList.add('is-locked');
  const okFull = await ensureFull(c.id);
  if (!okFull) { locking = false; syncLock(); if (b) b.textContent = CLASS_LOCK ? 'Results open after the class reveal' : 'Try again';
    if (CLASS_LOCK && !qs('#skip-locked')) b?.insertAdjacentHTML('beforebegin', '<button class="btn btn-quiet" id="skip-locked" data-act="skip-locked">Next decision</button>'); qs('.focus-card')?.classList.remove('is-locked'); return }
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) await new Promise(z => setTimeout(z, 420));
  locking = false;
  finalize(c, st.resp, noConf(c) ? null : st.conf);
  st.phase = 'reveal'; render(true);
}
function finalize(c, response, confidence, room) {
  const res = S.score(c, response);
  const rec = { id: c.id, format: c.format, score: Math.round(res.score * 1000) / 1000, correct: res.correct, confidence, response, at: new Date().toISOString(), seed: st.seed, detail: res.detail, title: c.title, answerTitle: c.answerTitle, implication: c.implication };
  if (room) rec.room = room;   // set before saving, so a reloaded laptop still finds its own answers
  if (c.format === 'forecast') rec.outcome = c.forecast.truth ? 1 : 0;
  { const w = answerWords(c, response); if (w) { rec.said = w.said; rec.found = w.found; rec.dist = w.dist } }
  rec.base = S.baseline(c);   // computed while the evidence is loaded
  if (c.format === 'allocate' && Array.isArray(response)) { const cr = S.toCalibrationRecord(c, { format: 'allocate', response, correct: res.correct }); if (cr) rec.topBest = cr.outcome === 1 }   // stored now: the served bank has no answers after a reload
  if (c.format === 'poll') { rec.poll = true; st.polls.push(rec); return rec }   // the room's own choice: no score, never in the record, the round or calibration
  st.session.push(rec); records.push(rec); records = records.slice(-3000); store.set(REC_KEY, records);
  return rec;
}
const answered = () => st.session.concat(st.polls);   // this page's answers, class polls included (they stay out of the round and the record)
function next() { if (st.i >= st.deck.length - 1) { st.view = 'record'; st.deck = []; render(true); return } st.i++; resetCard(); render(true) }

// ---------- views ----------
const glyph = `<svg class="brand-glyph" viewBox="0 0 26 26" aria-hidden="true"><rect x="1" y="1" width="24" height="24" rx="7" fill="#14203a"/><line x1="6" y1="17" x2="20" y2="17" stroke="#cbd3dd" stroke-width="1.5"/><circle cx="9.5" cy="17" r="3" fill="#2f54eb"/><circle cx="16.5" cy="17" r="3" fill="#e0a01c"/><path d="M9.5 12.5V8.5M16.5 12.5V8.5" stroke="#fff" stroke-width="1.5" stroke-linecap="round"/></svg>`;

// One tick per decision in the path, filled once played: the path's length and your progress, and nothing else.
function pathStrip(p, done) {
  const k = p.items.length, w = 3, g = 3;   // a word-sized graphic beside the count
  return `<svg class="strip" viewBox="0 0 ${k * (w + g) - g} 12" width="${k * (w + g) - g}" height="12" aria-hidden="true">${p.items.map((id, i) => `<rect x="${i * (w + g)}" y="0" width="${w}" height="12" class="${done.has(id) ? 'on' : ''}"/>`).join('')}</svg>`;
}
// The home page's one bold element: the game in a single gesture, on a measuring scale the width of the page.
// Ticks every point, labels every ten; after the lock the study's value, its band and the gap are drawn on the same scale.
function ruler(min, max, you, ev, band, unit = '%', step = 1) {
  const pos = v => (v - min) / (max - min) * 100, ticks = [], span = max - min;
  const on = (v, m) => Math.abs(v / m - Math.round(v / m)) < 1e-6, MAJ = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000];
  const major = MAJ.find(m => span / m <= 8 && on(min, m) && on(max, m)) || MAJ.find(m => span / m <= 8) || span;   // labels land on both ends when a round step allows it
  const minor = [major / 10, major / 5, major / 2, major].find(m => span / m <= 120 && m >= step - 1e-9 && on(m, step) && Number.isInteger(m * 1000)) || major;   // never finer than the slider's own step
  const mid = on(major / 2, minor) ? major / 2 : major / 5;   // the medium tick that survives on phones
  const grid = []; for (let v = Math.ceil(min / minor - 1e-9) * minor; v <= max + 1e-9; v += minor) grid.push(+v.toFixed(6));
  if (Math.abs(grid[0] - min) > 1e-9) grid.unshift(min); if (Math.abs(grid[grid.length - 1] - max) > 1e-9) grid.push(max);   // both ends always get a tick and a label, even off the grid (audit 37)
  for (const vv of grid) { const lab = on(vv, major) && Math.min(vv - min, max - vv) >= major * .7 || Math.abs(vv - min) < 1e-9 || Math.abs(vv - max) < 1e-9; const end = Math.abs(vv - min) < 1e-9 || Math.abs(vv - max) < 1e-9, show = lab && (ev === null || ev === undefined || end && Math.abs(pos(vv) - pos(ev)) >= 16); ticks.push(`<i class="${on(vv, major) || lab ? 'l' : on(vv, mid) ? 'm' : ''}" style="left:${pos(vv)}%"></i>${show ? `<em class="${Math.abs(vv - min) < 1e-9 ? 'e0' : Math.abs(vv - max) < 1e-9 ? 'e1' : `${Math.abs(Math.round(vv / major)) % 2 ? 'alt' : ''}${Math.min(vv - min, max - vv) < major - 1e-9 ? ' near' : ''}`}" style="left:${pos(vv)}%">${esc(mn(vv + unit))}</em>` : ''}`) }   // both ends always labelled; a round value too close to an end gives way
  const has = x => x !== null && x !== undefined;
  const lo = has(ev) && has(band) ? Math.max(min, ev - band) : null, hi = has(ev) && has(band) ? Math.min(max, ev + band) : null;
  const gap = has(you) && has(ev) ? Math.abs(you - ev) : null, a = has(gap) ? Math.min(you, ev) : 0, b = has(gap) ? Math.max(you, ev) : 0;
  return `<div class="ruler-scale" aria-hidden="true">${ticks.join('')}${has(lo) ? `<span class="r-band" style="left:${pos(lo)}%;width:${pos(hi) - pos(lo)}%"></span>` : ''}${has(gap) && gap > 0 ? `<span class="r-gap" style="left:${pos(a)}%;width:${pos(b) - pos(a)}%"><b>${+gap.toFixed(2)}${unit === '%' ? (gap === 1 ? ' point' : ' points') : ' ' + unit}</b></span>` : ''}${has(you) && has(ev) ? `<span class="r-mark you" style="left:${pos(you)}%"><b>You ${esc(mn(you + unit))}</b></span>` : ''}${has(ev) ? `<span class="r-mark ev" style="left:${pos(ev)}%"></span><em class="ev-lab ${pos(ev) < 12 ? 'e0' : pos(ev) > 88 ? 'e1' : ''}" style="left:${pos(ev)}%">Study ${esc(mn(ev + unit))}</em>` : ''}</div>`;   // once the study value is shown it takes the axis row (ends stay unless it sits on one), so it never collides with the player's label above
}
function heroPool() { return ALL.filter(c => c.format === 'estimate' && c.estimate.min >= 0 && (!c.estimate.unit || c.estimate.unit === '%') && (c.scene + ' ' + c.question).length <= 210 && isLive(SOURCE[c.sources[0]])) }   // short, percent-scale estimates; the sample is one of them (owner, 2026-11-12: "different studies at random, not always the same")
function heroPick() {   // random on each visit, never the one shown last time; ?hero=<id> fixes it (tests, links)
  const pool = heroPool(); if (!pool.length) return null;
  let c = pool.find(x => x.id === PARAM.get('hero'));
  if (!c) { const last = store.get('hero-last', null), rest = pool.filter(x => x.id !== last); const from = rest.length ? rest : pool; c = from[Math.floor(Math.random() * from.length)] }
  store.set('hero-last', c.id); return c.id;
}
function heroTry() {
  if (!st.hero.id) st.hero.id = heroPick();
  const c = BY_ID[st.hero.id]; if (!c || !isLive(SOURCE[c.sources[0]])) return '';
  const h = st.hero, e = c.estimate, v = h.value, src = SOURCE[c.sources[0]];
  const gap = v === null ? 0 : Math.round(Math.abs(v - e.target) * 10) / 10;
  return `<section class="try-ruler" aria-labelledby="try-q" data-pool="${heroPool().map(x => x.id).join(',')}">
    <div class="row-head"><h2>Try one now</h2></div>
    <div class="tr-head"><div class="tr-text"><p class="tr-scene">${esc(c.scene)}</p><p class="tr-q" id="try-q">${esc(c.question)}</p><p class="try-src">${h.done && src.url ? `<a href="${esc(src.url)}" target="_blank" rel="noopener noreferrer">${esc(src.authors)}, ${esc(src.venue)} ${src.year}</a>` : `${esc(src.authors)}, ${esc(src.venue)} ${src.year}`}</p></div>
    <p class="tr-read ${h.done ? 'ev' : ''}"><b class="num ${v === null ? 'empty' : ''}" id="hero-read">${h.done ? e.target + '%' : v === null ? '00%' : v + '%'}</b><span class="hero-unit">${h.done ? 'the study found' : v === null ? '' : 'your call'}</span></p></div>
    <div class="ruler ${h.done ? 'done' : ''}">${h.done ? ruler(e.min, e.max, v, e.target, e.tolerance) : `${ruler(e.min, e.max, null, null, null)}${v === null ? '<span class="r-hint" aria-hidden="true">Slide to answer</span>' : ''}<label class="sr-only" for="hero-range">Your estimate, in percent. ${esc(c.question)}</label>
    <input id="hero-range" type="range" min="${e.min}" max="${e.max}" step="1" value="${v ?? Math.round((e.min + e.max) / 2)}" class="${v === null ? 'untouched' : ''}" style="--fill:${v === null ? 0 : (v - e.min) / (e.max - e.min) * 100}%">`}</div>
    <div class="tr-foot"><p class="try-result" aria-live="polite">${h.done ? `${gap === 0 ? 'You were exactly right.' : `You were ${gap} ${gap === 1 ? 'point' : 'points'} off.`}` : ''}</p>${h.done ? `<button class="btn btn-solid" data-act="start-quick">Play five more</button>` : `<button class="btn btn-you" data-act="hero-lock" ${v === null ? 'disabled' : ''}>Lock my estimate</button>`}</div>
  </section>`;
}



function home() {
  if (EDITION) return editionHome();
  const nSrc = Object.values(SOURCE).filter(isLive).length;
  const dimant = Object.values(SOURCE).filter(s => isLive(s) && /Dimant/.test(s.authors_full || s.authors));
  const paths = (BANK.paths || []).map(p => ({ ...p, items: p.ids.filter(id => ALL.some(c => c.id === id)) })).filter(p => p.items.length);
  const done = new Set(records.map(r => r.id));
  const resume = paths.find(p => { const n = p.items.filter(id => done.has(id)).length; return n > 0 && n < p.items.length });
  const credit = `<div class="credit wrap"><span>Original concept by <a class="by-name" href="mailto:edimant@sas.upenn.edu" title="Email Eugen Dimant"><strong>Dr. Eugen Dimant</strong></a>, University of Pennsylvania</span><a href="https://eugendimant.github.io" target="_blank" rel="noopener">eugendimant.github.io</a></div>`;
  return `${credit}${resume && store.get('thv:resume-off', '') !== resume.id ? `<div class="resume wrap"><span>Continue <strong>${esc(resume.title)}</strong>: ${resume.items.filter(id => done.has(id)).length} of ${resume.items.length} played.</span><span class="resume-r"><button class="btn btn-quiet" data-path="${esc(resume.id)}" data-resume="1">Continue</button><button class="resume-x" data-act="resume-off" data-id="${esc(resume.id)}" aria-label="Hide this reminder">&times;</button></span></div>` : ''}<section class="hero wrap"><div class="hero-grid"><div class="intro"><div class="intro-main"><h1><span class="nw">How well can</span> <span class="nw">you predict</span> <span class="nw">people’s actions?</span></h1>
    <p class="hero-lede"><span class="ph">Each round presents a real-life situation,</span> <span class="ph">from a published research study,</span> <span class="ph">that you are asked to predict.</span> <span class="ph">Once you have made your prediction,</span> <span class="ph">you will then be shown</span> <span class="ph">what the researchers actually found.</span></p>
    <div class="hero-actions"><button class="btn btn-solid btn-lg" data-act="go-start">Start playing</button><button class="btn btn-solid btn-lg" data-act="join">Join a class</button></div></div></div>
    <div class="try-wrap">${heroTry()}</div></div></section>
  <section class="section wrap" id="start" aria-labelledby="paths-h"><div class="row-head"><h2 id="paths-h">Choose a path</h2><button class="link-btn" data-act="toggle-custom" aria-expanded="${st.custom ? 'true' : 'false'}">${st.custom ? 'Hide custom round' : 'Or build a custom round'}</button></div>
    ${st.custom ? customRound() : ''}
    <div class="paths">${paths.map((p, pi) => { const n = p.items.filter(id => done.has(id)).length; return `<button class="path" data-path="${esc(p.id)}" data-kind="${['leading-ai', 'ai-customers', 'trust-algo', 'truth'].includes(p.id) ? 'ai' : 'bx'}"><strong>${esc(p.title)}</strong><span>${esc(p.blurb)}</span><small>${p.items.length} decisions${n ? `, ${n} played` : ''}</small></button>` }).join('')}</div>
  </section>
  ${dimant.length ? `<section class="section wrap dimant-band"><div class="dimant"><div><h2>Research by Eugen Dimant</h2><p class="dimant-stat">${ALL.filter(c => c.sources.some(id => dimant.some(d => d.id === id))).length} decisions in the game draw on ${dimant.length} of his published papers, in Management Science, PNAS Nexus, Scientific Reports and other journals.</p><button class="btn btn-line" data-path="dimant-lab">Play this path</button></div>
    <div>${(rows => `<ul class="paper-list">${rows.slice(0, 3).join('')}</ul>${rows.length > 3 ? `<details class="paper-more"><summary>Show all ${rows.length} papers</summary><ul class="paper-list">${rows.slice(3).join('')}</ul></details>` : ''}`)(((BANK.bandPapers && BANK.bandPapers.length) ? BANK.bandPapers : dimant.slice().sort((a, b) => b.year - a.year)).map(s => `<li><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer"><strong>${esc(s.title || '')}</strong><small>${s.authors ? `${esc(s.authors)} (${s.year}), ${esc(s.venue)}` : esc(s.year)}</small></a></li>`))}</div></div></section>` : ''}`;
}
function editionHome() {   // the class's own front page: the session's title, what it covers, and the way in
  const p = EDITION, here = p.ids.map(id => BANK.challenges.find(c => c.id === id)).filter(c => c && !c.own && !c.mirror), polls = here.filter(c => c.format === 'poll' || c.classOnly).length, n = here.length - polls;
  return `<section class="section wrap ed-home" aria-labelledby="ed-h"><h1 id="ed-h">${esc(p.title)}</h1><p class="hero-lede">${esc(p.blurb)}</p>
    <form data-form="join" class="ed-join"><label for="join-code">Session code, from the screen at the front</label><input id="join-code" class="ed-field ed-code" maxlength="8" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="K7QPM">
    <label for="join-name">Your name, optional. It shows on the room’s scoreboard.</label><input id="join-name" class="ed-field" autocomplete="off" spellcheck="false" placeholder="Optional">
    <button class="btn btn-solid btn-lg">Join a class</button></form>
    <p class="ed-note">${esc(p.audience || '')}${p.audience ? '. ' : ''}There are ${NUMWORD[n] || n} decisions, each from a published study${polls ? `, and ${NUMWORD[polls] || polls} class ${polls === 1 ? 'poll' : 'polls'} with no right answer` : ''}. You answer each one, the room’s answers appear next to the evidence, and the session closes with the room’s results.</p><p class="ed-note">${esc(scoreRule())}</p></section>`;
}
function customRound() {
  const counts = Object.fromEntries(TRACKS.map(t => [t, ALL.filter(c => c.track === t).length]));
  return `<div class="custom panel"><div class="custom-row" role="group" aria-label="Area"><span class="kicker">Area</span>${['Mixed', ...TRACKS].map(t => `<button class="seg" data-track="${esc(t)}" aria-pressed="${st.track === t}">${esc(t === 'Mixed' ? 'All areas' : t)}${t === 'Mixed' ? '' : ` <small>${counts[t]}</small>`}</button>`).join('')}</div>
    <div class="custom-row" role="group" aria-label="Length"><span class="kicker">Length</span>${[[5, '5 decisions'], [8, '8 decisions'], [12, '12 decisions']].map(([n, l]) => `<button class="seg" data-length="${n}" aria-pressed="${st.length === n}">${l}</button>`).join('')}<button class="btn btn-solid" data-act="start">Start</button></div></div>`;
}
// ----- play -----
function instrument(c) {
  const r = st.resp, rev = st.phase === 'reveal';
  if (c.format === 'choice' || c.format === 'causal' || c.format === 'multi' || c.format === 'poll') {
    const isEv = i => c.format === 'poll' ? false : c.format === 'multi' ? c.multiAnswers.includes(i) : i === c.answer;
    const picked = i => Array.isArray(r) ? r.includes(i) : r === i;
    return `${c.format === 'causal' && c.dag ? dag(c.dag, rev) + (rev ? '' : '<p class="hint dag-hint">The factors in play. The reveal draws the links the study found.</p>') : ''}<div class="opts" role="group" aria-label="Answer options">${optionOrder(c).map((o, j) => `<button class="opt ${rev && isEv(o.i) ? 'is-ev' : ''}" data-choice="${o.i}" aria-pressed="${picked(o.i)}" ${rev ? 'disabled' : ''}><span class="k" aria-hidden="true">${j + 1}</span><span>${esc(o.t)}</span>${rev && (isEv(o.i) || picked(o.i)) ? `<span class="mark">${EDITION && picked(o.i) && isEv(o.i) ? '<span class="k-ev">Your answer and the study</span>' : `${picked(o.i) ? '<span class="k-you">Your answer</span>' : ''}${isEv(o.i) ? `<span class="k-ev">${EDITION ? 'The study' : 'Evidence'}</span>` : ''}`}</span>` : ''}</button>`).join('')}</div>${c.mirror && st.room ? `<div class="conf-row mir-row"><label for="guess">${esc(c.mirror.label)}</label><input type="range" id="guess" min="0" max="100" step="1" value="${st.guess ?? 50}" aria-valuetext="${st.guess == null ? 'not chosen yet' : st.guess + ' per cent'}" class="${st.guess == null ? 'untouched' : ''}" style="--fill:${st.guess ?? 0}%" ${rev ? 'disabled' : ''}><output id="guess-read" class="num ${st.guess == null ? 'empty' : ''}" for="guess">${st.guess == null ? '' : st.guess + '%'}</output></div><div class="axis fc-axis"><span>0%</span><span>100%</span></div>` : ''}`;
  }
  if (c.format === 'estimate') {
    const e = c.estimate, v = r ?? Math.round((e.min + e.max) / 2);
    return `<div class="meter est-meter"><div class="meter-read"><span class="est-label" id="est-label">${esc(e.label)}</span><b class="${r === null ? 'empty' : ''}" id="est-read">${r === null ? '00%' : esc(mn(r + (e.unit ?? '%')))}</b></div>
      <div class="ruler">${ruler(e.min, e.max, null, null, null, e.unit ?? '%', e.step || 1)}<input type="range" id="est" aria-labelledby="est-label" min="${e.min}" max="${e.max}" step="${e.step || 1}" value="${v}" class="${r === null ? 'untouched' : ''}" style="--fill:${r === null ? 0 : (v - e.min) / (e.max - e.min) * 100}%" ${rev ? 'disabled' : ''}></div>${st.room && !rev ? `<p class="hint est-rule">Your score: 100 if exact, 50 if ${mn(e.tolerance)} away, 0 if ${mn(2 * e.tolerance)} or more away.</p>` : ''}</div>`;   // the scoring rule stands under the slider before anyone locks (loop 19); the same measuring scale as the home page (redesign, round 36)
  }
  if (c.format === 'forecast') {
    const tf = st.tf, sure = st.fcSure;   // the stored answer stays a probability: sure% if True, 100 - sure% if False
    return `<div class="opts tf" role="group" aria-label="True or false">${[[1, 'True'], [0, 'False']].map(([v, l], k) => `<button class="opt" data-tf="${v}" aria-pressed="${tf === v}" ${rev ? 'disabled' : ''}><span class="k" aria-hidden="true">${k + 1}</span><span>${l}</span><span class="mark"></span></button>`).join('')}</div>
      <div class="conf-row"><label for="fc">How sure are you? Move the slider.</label><input type="range" id="fc" min="50" max="100" step="5" value="${sure}" aria-valuetext="${st.fcTouched ? sure + ' per cent sure' : 'not chosen yet'}" class="${st.fcTouched ? '' : 'untouched'}" style="--fill:${st.fcTouched ? (sure - 50) * 2 : 0}%" ${rev ? 'disabled' : ''}><output id="fc-read" class="num ${st.fcTouched ? '' : 'empty'}" for="fc">${st.fcTouched ? sure + '%' : ''}</output></div>
      <div class="axis fc-axis"><span>50%: a coin flip</span><span>100%: certain</span></div>${EDITION && !rev ? '<p class="hint est-rule">The surer you are of a wrong answer, the less you score.</p>' : ''}`;
  }
  if (c.format === 'rank') {
    return `${EDITION ? '' : '<p class="hint">First place goes at the top. Use the arrows to reorder.</p>'}<ol class="rank-list">${r.map((oi, k) => `<li class="rank-item"><span class="pos">${k + 1}</span><span>${esc(c.options[oi])}</span><span class="rank-move"><button data-rank="${k}" data-dir="-1" aria-label="Move ${esc(c.options[oi])} up" ${k === 0 || rev ? 'disabled' : ''}>↑</button><button data-rank="${k}" data-dir="1" aria-label="Move ${esc(c.options[oi])} down" ${k === r.length - 1 || rev ? 'disabled' : ''}>↓</button></span></li>`).join('')}</ol>`;
  }
  if (c.format === 'allocate') {
    const a = c.allocate, sum = r.reduce((x, y) => x + y, 0);
    return `<div class="alloc">${optionOrder(c).map(({ t: o, i: k }) => `<div class="alloc-row"><label for="al${k}">${esc(o)}</label><input type="range" id="al${k}" data-alloc="${k}" min="0" max="${a.total}" step="${a.step || 10}" value="${r[k]}" style="--fill:${r[k] / a.total * 100}%" ${rev ? 'disabled' : ''}><output for="al${k}" class="num">${a.prefix || ''}${r[k]}${a.suffix || ''}</output></div>`).join('')}
      <p class="hint">Moving one slider shifts points from the others, so the total stays at ${a.total}.</p><div class="alloc-total ${sum === a.total ? 'ok' : ''}" aria-live="polite"><span>${esc(a.label)}</span><span class="num">${a.prefix || ''}${sum}${a.suffix || ''} of ${a.prefix || ''}${a.total}${a.suffix || ''}${sum === a.total ? '' : sum > a.total ? ', too many' : ', still to place'}</span></div></div>`;
  }
  if (c.format === 'delegate') {
    return `<div class="deleg">${c.delegate.tasks.map((t, k) => `<div class="deleg-row" role="group" aria-label="${esc(t.text)}"><p>${esc(t.text)}</p><div class="deleg-opts">${c.delegate.choices.map((ch, m) => `<button data-deleg="${k}" data-pick="${m}" aria-pressed="${r[k] === m}" aria-label="${esc(short(t.text, 60))}: ${esc(ch)}" class="${rev && okRoute(t, m) ? 'is-ev' : ''}" ${rev ? 'disabled' : ''}>${esc(ch)}</button>`).join('')}</div>${rev ? `<p class="deleg-why">${okRoute(t, r[k]) ? 'Matches the evidence. ' : 'Evidence points to ' + [t.answer, ...(t.also || [])].map(i => esc(c.delegate.choices[i])).join(' or ') + '. '}${esc(t.why)}</p>` : ''}</div>`).join('')}</div>`;
  }
  return '';
}

// Before the reveal, the accessible description lists boxes and arrows only; the written explanation (d.alt) states the answer.
function dagAlt(d) {
  const lab = n => n.mask ? 'an unknown factor' : n.label, by = Object.fromEntries(d.nodes.map(n => [n.id, n]));
  return `Causal diagram. Factors in play: ${d.nodes.map(lab).join(', ')}. The links appear after your call.`;
}
const DAG_DRAWN = new WeakSet();   // the arrows animate once per reveal, not on every re-render
function dag(d, rev) {
  const fresh = rev && !DAG_DRAWN.has(d); if (rev) DAG_DRAWN.add(d);
  // The stored layout is stretched to a 700-wide canvas and 1.5 times taller, so every link runs at least about 100 units between pills (review 29, m1)
  const narrow = innerWidth < 640, xs = d.nodes.map(n => n.x), ys = d.nodes.map(n => n.y), x0 = Math.min(...xs), x1s = Math.max(...xs), y0 = Math.min(...ys), y1s = Math.max(...ys), W = narrow ? 360 : 700, SY = 1.5;
  const cols = [...new Set(xs)].sort((a, b) => a - b);   // on a phone the diagram runs top to bottom: each stored column becomes a row (review 30, m5)
  const nodes = d.nodes.map(n => narrow ? { ...n, x: n.px ?? (y1s > y0 ? 70 + (n.y - y0) * (W - 140) / (y1s - y0) : W / 2), y: 40 + ((n.py ?? 40 + cols.indexOf(n.x) * 125) - 40) * (rev ? 1 : .56) }   // before the call there are no links to draw, so the rows sit close and the options stay near the question (review 37, m9)
    : { ...n, x: x1s > x0 ? 70 + (n.x - x0) * (W - 140) / (x1s - x0) : W / 2, y: 40 + (n.y - y0) * SY });
  const H = Math.max(...nodes.map(n => n.y)) + 40;
  const node = Object.fromEntries(nodes.map(n => [n.id, n]));
  const edge = ([a, b, style0], i) => { const style = rev ? style0 : ''; const A = node[a], B = node[b]; const dx = B.x - A.x, dy = B.y - A.y, L = Math.hypot(dx, dy), ux = dx / L, uy = dy / L; const t = Math.min(Math.abs(ux) > 1e-9 ? 76 / Math.abs(ux) : 1e9, Math.abs(uy) > 1e-9 ? 34 / Math.abs(uy) : 1e9); const x1 = A.x + ux * t, y1 = A.y + uy * t, x2 = B.x - ux * t, y2 = B.y - uy * t;   // each end stops at its pill's edge
    // Before the reveal the diagram shows which factors are in play, not which way the arrows run.
    // Before the reveal the diagram shows only the factors in play; links would narrow the options. The reveal draws them one by one.
    if (!rev) return '';
    return `<line ${fresh ? 'class="ed"' : ''} x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${style === 'q' ? '#e0a01c' : '#14203a'}" stroke-width="${style === 'q' ? 4 : 2}" ${style === 'q' ? 'stroke-dasharray="7 5"' : ''} marker-end="url(#${style === 'q' ? 'ahq' : 'ah'})"/>` };
  return `<svg class="dag" viewBox="-6 0 ${W + 12} ${H}" role="img" aria-label="${esc(rev ? d.alt : dagAlt(d))}"><defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#14203a"/></marker><marker id="ahq" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="#e0a01c"/></marker></defs>${d.edges.map(edge).join('')}${nodes.map(n0 => { const n = !rev && n0.mask ? { ...n0, label: '?', hidden: true } : n0; return `<g>${(() => { const lab = dagLabel(n, 17), hh = lab.includes('data-two') ? 30 : 24; return `<rect x="${n.x - 70}" y="${n.y - hh}" width="140" height="${2 * hh}" rx="24" fill="${n.hidden ? '#fff' : '#14203a'}" stroke="#14203a" stroke-width="1.5" ${n.hidden ? 'stroke-dasharray="4 4"' : ''}/>${lab}` })()}</g>` }).join('')}</svg>`;
}

// A node label fits its 140-wide pill: one line if it fits, else two balanced lines, shrunk only as far as needed (review 27: bz12 at 390 px)
// Width of a label in the node font, measured once per string and size (falls back to an average glyph width)
const TW = {}; let TWC = null;
function textWidth(t, f) { const k = f + '|' + t; if (k in TW) return TW[k]; try { TWC = TWC || document.createElement('canvas').getContext('2d'); TWC.font = `650 ${f}px "Schibsted Grotesk", system-ui, sans-serif`; return (TW[k] = TWC.measureText(String(t)).width) } catch { return String(t).length * f * .58 } }
function dagLabel(n, base) {
  const fill = n.hidden ? '#14203a' : '#fff', wid = (t, f) => textWidth(t, f), words = String(n.label).split(' ');
  const attrs = f => `text-anchor="middle" font-size="${f}" font-weight="650" font-family="Schibsted Grotesk,system-ui" fill="${fill}"`;
  if (wid(n.label, base) <= 128 || words.length < 2) { const f = Math.min(base, Math.floor(base * 128 / wid(n.label, base))); return `<text x="${n.x}" y="${n.y + f * .3}" ${attrs(f)}>${esc(n.label)}</text>` }
  let best = null; for (let k = 1; k < words.length; k++) { const a = words.slice(0, k).join(' '), b = words.slice(k).join(' '), m = Math.max(wid(a, base), wid(b, base)); if (!best || m < best.m) best = { a, b, m } }
  const f = Math.min(base, Math.floor(base * 128 / best.m));   // a two-line label gets a taller pill (60 high) rather than smaller type
  return `<text data-two="1" x="${n.x}" y="${n.y - f * .42}" ${attrs(f)}>${esc(best.a)}</text><text x="${n.x}" y="${n.y + f * .8}" ${attrs(f)}>${esc(best.b)}</text>`;
}

// The gap: player's call (blue) and the evidence (amber) on one axis.
function gapAxis({ min, max, unit = '%', you, ev, band, evLabel = 'Evidence', id = 'g', fmt: fmt0 = x => x + unit, evText = null, bare = false }) {   // bare: the numerals above the axis carry the values, so the marks are named only (review 37, m5)
  const fmt = x => mn(fmt0(x));   // every number on the plate takes a true minus (review 26, I12)
  const narrow = innerWidth < 640, W = narrow ? 360 : 640, fs = narrow ? 14 : 19, L = 18, R = W - 18, y = 52, sx = v => L + (v - min) / (max - min) * (R - L);
  const has = v => v !== null && v !== undefined;
  const anchor = x => x < L + (narrow ? 40 : 60) ? 'start' : x > R - (narrow ? 40 : 60) ? 'end' : 'middle';
  const lab = (x, txt, color, up) => `<text x="${Math.min(R, Math.max(L, x))}" y="${up ? y - 22 : y + 36}" text-anchor="${anchor(x)}" font-size="${fs}" font-weight="750" class="${color}" font-family="Schibsted Grotesk,system-ui">${esc(txt)}</text>`;
  return `<svg class="axis-svg" viewBox="0 0 ${W} 118" role="img" aria-label="${has(you) ? 'Your answer ' + fmt(you) : 'No answer yet'}${has(ev) ? ', evidence ' + fmt(ev) : ''}${has(band) && has(ev) ? ', answers from ' + fmt(+(Math.max(min, ev - band)).toFixed(1)) + ' to ' + fmt(+(Math.min(max, ev + band)).toFixed(1)) + ' count as a match' : ''}">
    <line x1="${L}" y1="${y}" x2="${R}" y2="${y}" class="ax-track" stroke-width="2"/>${(() => { const span = max - min, major = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500].find(m => span / m <= 8) || span, minor = major / (major % 5 === 0 ? 5 : 2), out = []; for (let v = Math.ceil(min / minor) * minor; v <= max + 1e-9; v += minor) { const isM = Math.abs(v / major - Math.round(v / major)) < 1e-9; out.push(`<line x1="${sx(v)}" y1="${y - (isM ? 9 : 5)}" x2="${sx(v)}" y2="${y + (isM ? 9 : 5)}" class="ax-tickm${isM ? ' maj' : ''}"/>`) } return out.join('') })()}
    ${has(band) && has(ev) ? `<rect x="${sx(Math.max(min, ev - band))}" y="${y - 9}" width="${sx(Math.min(max, ev + band)) - sx(Math.max(min, ev - band))}" height="18" rx="4" class="ax-band" stroke-width="1.2"/>` : ''}
    ${has(you) && has(ev) ? `<line x1="${sx(you)}" y1="${y}" x2="${sx(ev)}" y2="${y}" class="ax-gap" stroke-width="2.5" stroke-dasharray="3 4"/>` : ''}
    ${has(you) ? `<circle cx="${sx(you)}" cy="${y}" r="12" fill="#2f54eb" stroke="#fff" stroke-width="3"/>${lab(sx(you), bare ? 'You' : 'You ' + fmt(you), 'ax-you', true)}` : ''}
    ${has(ev) ? `<g class="ev-mark" id="${id}-ev" data-from="${has(you) ? sx(you) - sx(ev) : 0}"><circle cx="${sx(ev)}" cy="${y}" r="12" fill="#e0a01c" stroke="#fff" stroke-width="3"/>${lab(sx(ev), evText ?? (bare ? evLabel : evLabel + ' ' + fmt(ev)), 'ax-ev', false)}</g>` : ''}
    ${has(band) && has(ev) ? (() => { const m = narrow ? 134 : 140, bx = Math.min(R - m, Math.max(L + m, sx(ev))); return `<text x="${bx}" y="114" font-size="${narrow ? 15 : 17}" text-anchor="middle" class="ax-band-lab" font-family="Schibsted Grotesk,system-ui">match within ±${esc(String(band))}</text>` })() : ''}
    <text x="${L}" y="114" font-size="${narrow ? 14 : 16}" class="ax-tick" font-family="Schibsted Grotesk,system-ui">${esc(fmt(min))}</text><text x="${R}" y="114" font-size="${narrow ? 14 : 16}" class="ax-tick" text-anchor="end" font-family="Schibsted Grotesk,system-ui">${esc(fmt(max))}</text></svg>`;
}

function rankPairNote(c, rec) {
  // One plain sentence that says why a ranking scored what it did: the score is the share of pairs in the study's order.
  const truth = c.rankAnswer, order = rec.response, ties = c.rankTies || [];
  if (!Array.isArray(order) || order.length !== truth.length) return '';
  const pos = new Map(order.map((v, i) => [v, i])), tied = (a, b) => ties.some(g => g.includes(a) && g.includes(b)), wrong = [];
  for (let i = 0; i < truth.length; i++) for (let j = i + 1; j < truth.length; j++) if (!tied(truth[i], truth[j]) && pos.get(truth[i]) > pos.get(truth[j])) wrong.push([truth[i], truth[j]]);
  const tot = rec.detail.total, ok = tot - wrong.length, lab = k => String(c.options[k] ?? '');
  const one = wrong.length === 1 ? ` Wrong way round: ${esc(lab(wrong[0][0]))} against ${esc(lab(wrong[0][1]))}.` : wrong.length === 2 ? ` Wrong way round: ${wrong.map(w => `${esc(lab(w[0]))} against ${esc(lab(w[1]))}`).join(', ').replace(/, ([^,]*)$/, ' and $1')}.` : '';
  if (EDITION) return ok && wrong.length ? `You put ${ok} of ${tot} pairs in the study’s order.` : '';
  return `You put ${ok} of ${tot} pairs in the study’s order. That share is your score.${one}`;
}
function gapFigure(c, rec) {
  if (EDITION && c.stage && c.chart && c.format !== 'rank') c = { ...c, chart: null };   // the study's chart is on the projector at the same moment, the laptop keeps the answer (loop 22)
  const r = rec.response; let body = '', cap = '';
  if (c.format === 'estimate') { const e = c.estimate; const u = (e.unit ?? '%') === '%' ? ' points' : e.unit, f = x => mn(x + (e.unit ?? '%')); body = (e.label ? `<p class="plate-h">${esc(e.label)}</p>` : '') + gapHead(f(r), f(e.target), EDITION ? (r === e.target ? 'Exactly right' : rec.detail.gap <= e.tolerance ? 'Close enough to match' : '') : rec.detail.gap <= e.tolerance ? 'Inside the band' : `${rec.detail.gap}${u} off`.replace(/ /g, '\u00a0')) + (EDITION ? '' : gapAxis({ min: e.min, max: e.max, unit: e.unit ?? '%', you: r, ev: e.target, band: e.tolerance, evLabel: 'Study', bare: true })); cap = c.chart ? '' : srcLine(c) }
  else if (c.format === 'forecast') { body = (EDITION ? `<p class="gap-claim">“${esc(c.forecast.claim)}”</p>` : '') + gapHead(r === 50 ? 'Unsure' : r > 50 ? 'True' : 'False', c.forecast.truth ? 'True' : 'False', EDITION ? '' : r === 50 ? 'You sat at 50%' : `You were ${Math.max(r, 100 - r)}% sure`, EDITION ? `You said, ${Math.max(r, 100 - r)}% sure` : 'You said', 'The claim is') + (EDITION ? '' : `<p class="gap-claim">“${esc(c.forecast.claim)}”</p>`) + (EDITION ? '' : gapAxis({ min: 0, max: 100, you: r, ev: c.forecast.truth ? 100 : 0, evText: c.forecast.truth ? 'Claim true' : 'Claim false', fmt: x => x === 0 ? 'False' : x === 100 ? 'True' : '', bare: true })); cap = c.chart ? '' : srcLine(c) }   // the scoring rule lives in the record's "How scoring works", not on every forecast (review 37, m6)
  else if (c.format === 'rank') {
    const truth = c.rankAnswer, ties = c.rankTies || [];
    const tied = (a, b) => ties.some(t => t.includes(a) && t.includes(b));
    // Items the study did not separate share a rank, shown as "2=".
    // A pair the study did not separate is marked on the lower row; its order is not scored.
    const tieUp = t => t > 0 && tied(truth[t - 1], truth[t]);
    const rkPlace = t => { let k = t; while (k > 0 && tieUp(k)) k--; return k };   // a tied row shares the place of the first row in its group
    const pctVals = !EDITION && c.rankValues && c.rankValues.every(v => /^[\u2212-]?\d+(\.\d+)?%$/.test(v)) ? c.rankValues.map(v => parseFloat(v.replace('\u2212', '-'))) : null;   // percentages share one 0 to 100 axis: plot them (review 26)
    body = `${pctVals && c.chart && c.chart.note ? `<p class="plate-h">${esc(c.chart.note.replace(/\.$/, ''))}, 0 to 100%</p>` : ''}<div class="rc-cols" aria-hidden="true"><span>${EDITION ? 'Most often reported first' : esc(c.rankLabel ? 'Order by ' + c.rankLabel.charAt(0).toLowerCase() + c.rankLabel.slice(1) : 'Measured order') + ', top first'}</span><span class="k-ev">Study</span><span class="k-you">You</span></div><ol class="rank-cmp">${truth.map((oi, t) => { const k = r.indexOf(oi); return `<li class="${tieUp(t) ? 'tie' : ''}"><span class="rc-name">${esc(c.options[oi])}${pctVals ? `<span class="rc-dot${rkPlace(t) === 0 ? ' top' : ''}" style="--v:${pctVals[oi]}%"><i aria-hidden="true" style="left:${pctVals[oi]}%"></i><b style="left:${pctVals[oi]}%">${esc(mn(c.rankValues[oi]))}</b>${t === truth.length - 1 ? '<em class="rc-e0" aria-hidden="true">0%</em><em class="rc-e1" aria-hidden="true">100%</em>' : ''}</span>` : c.rankValues && !EDITION ? `<small>${esc(c.rankValues[oi])}</small>` : ''}</span><span class="rc-badge ${rkPlace(t) === 0 ? 'ev' : 'evn'}" title="Measured rank">${rkPlace(t) + 1}${tieUp(t) || tieUp(t + 1) ? '=' : ''}</span><span class="rc-badge you ${k === t || (tieUp(t) && k === t - 1) || (tieUp(t + 1) && k === t + 1) ? 'same' : ''}" title="Your rank">${k + 1}</span></li>` }).join('')}</ol>`;   // column heads over the numbers: no colour key
    cap = `${ties.length ? 'Places marked = were not told apart by the study, so their order is not scored.' : ''}${c.chart && !c.rankValues ? '' : (ties.length ? ' ' : '') + srcLine(c)}`
  }
  else if (c.format === 'allocate') {
    const a = c.allocate, tot = r.reduce((x, y) => x + y, 0) || 1, hi = Math.max(...a.values), evNum = k => { const m = String(a.valueLabels ? a.valueLabels[k] : a.values[k]).replace('−', '-').match(/-?\d+(\.\d+)?/); return m ? Math.max(0, parseFloat(m[0])) : 0 }, evNs = k => /n\.s\.|not significant|non-significant/i.test(String(a.valueLabels ? a.valueLabels[k] : '')), evSigned = k => { const m = String(a.valueLabels ? a.valueLabels[k] : a.values[k]).replace('−', '-').match(/-?\d+(\.\d+)?/); return m ? parseFloat(m[0]) : 0 }, rnd = m => { const k = Math.pow(10, Math.floor(Math.log10(m))); return [1, 2, 2.5, 5, 10].map(f => f * k).find(x => x >= m - 1e-9) }, evLo0 = Math.min(0, ...c.options.map((_, k) => evSigned(k))), evHi0 = Math.max(0, ...c.options.map((_, k) => evSigned(k))), evLo = evLo0 < 0 ? -rnd(-evLo0) : 0, evHi = evHi0 > 0 ? rnd(evHi0) : 1,   /* the effect track ends on round numbers, like every other chart (review 40) */ evSpan = evHi - evLo, evZero = -evLo / evSpan * 100, evMax = Math.max(1, ...c.options.map((_, k) => evNum(k))), isBest = k => a.best ? a.best.includes(k) : a.values[k] === hi;
    body = `${a.valueName ? `<p class="plate-h alloc-h"><span>${(v => v.charAt(0).toUpperCase() + v.slice(1))(esc(a.valueName.replace(/ \(non-significant[^)]*\)/, ''))).replace(/\b(\w+-\w+)\b/g, '<span class="nw">$1</span>')}</span><span>Your points</span></p>` : ''}<div class="hbars alloc-cmp" role="img" aria-label="Your points per option. The option that worked best is marked">${optionOrder(c).map(({ t: o, i: k }, pos) => `<div class="hb-row two"><span class="hb-label">${esc(o)}${isBest(k) ? ' <em class="ev-note">worked best</em>' : ''}</span><b class="num you">${pct(r[k] / tot)}</b><span class="hb-track efx">${evLo < 0 ? `<b class="zero" style="left:${evZero}%"></b>` : ''}<i class="dotv${isBest(k) ? ' ev' : ''}${evNs(k) ? ' ns' : ''}" style="left:${(evSigned(k) - evLo) / evSpan * 100}%"></i>${(x => `<b class="num ev dv${evNs(k) ? ' ns' : ''}${x > 62 ? ' dv-r' : x < 22 ? ' dv-l' : ''}" style="left:${x}%">${esc(a.valueLabels ? a.valueLabels[k] : a.values[k])}</b>`)((evSigned(k) - evLo) / evSpan * 100)}</span></div>`).join('')}${(() => { const u = String((a.valueLabels || a.values).find(v => /\d/.test(String(v))) || '').match(/%|pp|points?/) || [''], f = v => mn((Math.round(v * 10) / 10) + (u[0] === '%' ? '%' : u[0] ? ' ' + u[0] : '')); return `<div class="hb-row hb-ends" aria-hidden="true"><span class="hb-scale" style="grid-area:t">${evLo < 0 && evZero <= 9 ? '<em></em>' : `<em>${f(evLo)}</em>`}${evLo < 0 && evHi > 0 ? `<em class="${evZero < 13 || evZero > 87 ? 'z-near' : ''}" style="left:${evZero}%">0</em>` : ''}${evLo < 0 && evZero >= 91 ? '<em></em>' : `<em>${f(evHi)}</em>`}</span></div>` })()}</div>`;   // the effect track's scale, at both ends (review 28)   // your points over the study's measured result, per option
    cap = srcLine(c)   // the scoring rule lives in the record's "How scoring works" (review 38, I-6)
  }
  else if (c.format === 'delegate') { body = `<p class="plate-h">Each task, routed as the evidence suggests. You matched ${rec.detail.right} of ${rec.detail.total}</p><ul class="deleg-cmp">${c.delegate.tasks.map((t, k) => `<li class="${okRoute(t, r[k]) ? 'ok' : ''}"><span>${esc(short(t.text, 70))}${t.why ? `<small class="deleg-why">${esc(t.why)}</small>` : ''}</span><span class="chip-row"><span class="chip you">You: ${esc(c.delegate.choices[r[k]] ?? '–')}</span>${okRoute(t, r[k]) ? '' : `<span class="chip ev">Evidence: ${[t.answer, ...(t.also || [])].map(i => esc(c.delegate.choices[i])).join(' or ')}</span>`}</span></li>`).join('')}</ul>`; cap = '' }
  else if (c.chart) { body = bars(c.chart); cap = srcLine(c) }
  else { body = `<p class="big-stat">${rec.correct ? 'Match' : rec.score > 0 ? 'Partial' : 'Miss'}</p>`; cap = '' }
  if (c.chart && ['forecast', 'rank', 'estimate', 'delegate', 'allocate'].includes(c.format) && !(c.format === 'rank' && c.rankValues)) { body += `<div class="plate-more"><p class="plate-h">${esc((c.chart.note || '').replace(/\.$/, ''))}</p>${bars(c.chart)}<p class="small">${srcHtml(c)}</p></div>` }   // the paper's own figure under the format's gap view
  const opt = ['choice', 'causal', 'multi'].includes(c.format), plate = !(opt && !c.chart);   // the evidence sits on a dark plate; a plain option list stays light
  const legend = opt && c.chart ? `<p class="plate-h">${esc((c.chart.note || '').replace(/\.$/, ''))}</p>` : '';   // no colour keys: every mark is labelled where it sits
  const main = opt && !c.chart ? instrument(c) : body, caption = opt && !c.chart || !cap ? (EDITION && opt ? `<p class="gap-caption">${srcHtml(c)}</p>` : '') : `<p class="gap-caption">${cap === srcLine(c) ? srcHtml(c) : esc(cap)}</p>`;
  return `<figure class="gap${plate ? ' has-plate' : ''}" aria-labelledby="gap-h"><figcaption class="sr-only" id="gap-h">Your answer against the evidence</figcaption>${plate ? `<div class="plate">${legend}${main}${caption}</div>` : `${legend}${main}${caption}`}${opt && c.chart ? `<div class="opts-recap">${instrument(c)}</div>` : ''}${shortFig(c) ? themeStrip(c, rec) : ''}</figure>`;   // the study card and the principle strip sit under the finding (review 32, m9)
}
// The signature moment of a numeric reveal: your number against the study's, large, with the gap between them.
function gapHead(you, ev, gap, youLab = 'Your answer', evLab = 'The study') {
  return `<div class="gap-head"><div class="gh-cell"><span>${esc(youLab)}</span><b class="num gh-you">${esc(you)}</b></div><div class="gh-cell"><span>${esc(evLab)}</span><b class="num gh-ev">${esc(ev)}</b></div>${gap ? `<p class="gh-gap">${esc(gap)}</p>` : ''}</div>`;
}
// The study at a glance, under the evidence: who, how, where it was published and how it was checked.
// Wide reveals: this call beside your other calls on the same principle, on one skill scale (review 25 to 27: the empty right column; Tufte: a second comparison at the same scale)
const SHORT_FIG = new Set(['estimate', 'forecast', 'delegate']);
const shortFig = c => SHORT_FIG.has(c.format) && !(c.chart && c.format !== 'estimate') && c.format !== 'delegate';   // a figure that also carries a chart or task list is tall already: its strip goes to the text column (review 39)   // short evidence figures keep the principle strip beside them; tall ones send it to the left column (audit 43)
function themeStrip(c, rec) {
  const th = (BANK.themes || []).find(t => t.id === c.theme); if (!th) return '';
  const sk = r => { const b = typeof r.base === 'number' ? r.base : S.baseline(BY_ID[r.id]); return Math.max(-1, Math.min(1, b >= 1 ? 0 : (r.score - b) / (1 - b))) };
  const others = firstTries().filter(r => r.id !== c.id && BY_ID[r.id] && BY_ID[r.id].theme === c.theme);
  if (others.length < 4) return '';
  const W = 520, L = 16, R = W - 16, y = 40, sx = v => L + (v + 1) / 2 * (R - L), me = sx(sk(rec));
  const key = v => Math.round(v * 20), groups = {}; others.forEach(r => { const k = key(sk(r)); (groups[k] = groups[k] || []).push(r) });   // calls within 5 skill points share a column
  const mine = key(sk(rec)), dots = Object.entries(groups).map(([k, rs]) => { const x = sx(+k / 20), start = +k === mine ? 1 : 0, n = rs.length, shown = Math.min(n, 3 - start);
    return Array.from({ length: shown }, (_, i) => `<circle cx="${x}" cy="${y + (start + i) * 13}" r="6" class="ts-o"/>`).join('') + (n > shown ? `<text x="${x > R - 40 ? x - 10 : x + 10}" y="${y + (start + shown - 1) * 13 + 5}"${x > R - 40 ? ' text-anchor="end"' : ''} class="ts-tick">+${n - shown}</text>` : '') }).join('');   // ties stack under this call; past three, a count   // calls with the same skill stack instead of hiding each other
  return `<div class="theme-strip"><p class="plate-h">Your answers on the principle “${esc(th.title)}”, as skill points versus guessing</p><svg viewBox="0 0 ${W} 104" role="img" aria-label="${esc(`This answer ${mn(Math.round(sk(rec) * 100))}; your ${others.length} other answers on this principle: ${others.map(r => mn(Math.round(sk(r) * 100))).join(', ')}`)}"><line x1="${L}" y1="${y}" x2="${R}" y2="${y}" class="ts-ax"/><line x1="${sx(0)}" y1="${y - 14}" x2="${sx(0)}" y2="${y + 14}" class="ts-zero"/>${dots}<circle cx="${me}" cy="${y}" r="8" class="ts-me"/><text x="${Math.min(R - 40, Math.max(L + 40, me))}" y="${y - 16}" text-anchor="middle" class="ts-lab">this answer</text><text x="${L}" y="${y + 56}" class="ts-tick">\u2212100</text><text x="${sx(0)}" y="${y + 56}" text-anchor="middle" class="ts-tick">0, guessing</text><text x="${R}" y="${y + 56}" text-anchor="end" class="ts-tick">100</text></svg><p class="small ts-cap">${(() => { const avg = others.reduce((t, r) => t + sk(r), 0) / others.length, d = Math.round((sk(rec) - avg) * 100); return `The small dots are your ${others.length} other answers on this principle. This answer is ${Math.abs(d) < 5 ? 'close to their average' : `${Math.abs(d)} points ${d > 0 ? 'above' : 'below'} their average`}.` })()}</p></div>`;   // the marks explained in words, no colour key (review 28)
}
function studyCard(c, checked = true) {
  const d = c.study || {}, s = SOURCE[c.sources[0]] || {}, rows = [['Design', d.design], ['Sample', sampleLine(c)], ['Published', s.venue ? `${s.venue}, ${s.year}` : ''], ['Checked', checked ? srcStatus(s)[0] : ''], ['Covers', checked ? c.boundary : '']].filter(r => r[1]), link = k => k === 'Published' && s.url;
  return `<dl class="study-card">${rows.map(([k, v]) => `<div${k === 'Covers' ? ' class="wide"' : ''}><dt>${k}</dt><dd>${link(k) ? `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(v)}</a>` : esc(v)}</dd></div>`).join('')}</dl>`;
}
function tutorParas(t) {   // the offline and the served tutor give the same words; paragraphs are made here from the labels, so both look the same (review 46, m-2; review 48)
  return String(t).replace(/\s*\n\n\s*/g, ' ').replace(/([.!?”’)])[ \t]+(?=(?:Who was studied|Design|Sample|What the study covers|What the study measured|What it covers|What a manager (?:does|can do) with it|In practice|The study itself|The finding itself|Why):)/g, '$1\n\n');
}
function durationOk(c) {   // the decision has a follow-up that asks outright whether or how long the effect lasted (review 47, m-I2)
  return (c.follow || []).some(x => /^(did the effect (last|fade|persist)|how long did the effect last)/i.test(x.q));
}
function tutorChips(c, all) {   // up to seven suggestions, each one checked against the offline tutor so a tap always gets a real answer (owner, 2026-11-12). Without a model the list is the whole menu and nothing can be typed, so no question can miss (owner, 2026-11-16)
  const cand = [/AI/.test(c.track || '') ? 'Would this hold with AI tools today?' : 'What does the study cover?', 'How would I test this in my company?', 'Who took part in the study?', 'How long did the effect last?', 'Was the study preregistered?', 'Has it been replicated?', 'Who wrote the paper?', 'Is this cause or correlation?', 'What should a manager do with this?', 'Who funded the study?'];
  const ok = q => { try { const a = curated(q, c).text || ''; return a && !/does not record|could not match|outside what this lab covers|does not say/i.test(a) } catch (e) { return false } };
  const base = cand.filter(q => ok(q) && (!/How long did the effect last/.test(q) || durationOk(c)));   // the duration chip only where the study answers it (review 46, m-3; review 47, m-I2)
  return all ? base : base.slice(0, 7);   // the decision's own questions are already open as the list beside it, each with its stored answer
}
function srcHtml(c, link = !(EDITION && st.room)) { const s = SOURCE[c.sources[0]] || {}; if (!link) return esc(srcLine(c)); return s.authors ? `Source: <a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.authors)} (${s.year}), ${esc(s.venue)}</a>.` : '' }   // every study opens at its DOI (owner, 2026-11-12). During the class it is plain text, so nobody leaves the class by a click; the page to keep has the links
function srcLine(c) { const s = SOURCE[c.sources[0]] || {}; return s.authors ? `Source: ${s.authors} (${s.year}), ${s.venue}.` : '' }
function short(s, n) { s = String(s); return s.length > n ? s.slice(0, n - 1) + '…' : s }
function fmtU(v, u) { u = u || ''; return /^[$€£]/.test(u) ? u + v : v + u }   // currency before the number
function bars(ch) {
  const share = ch.unit === '%' && ch.values.every(v => v >= 0 && v <= 100) && Math.max(...ch.values) >= 20;   // shares read on a 0 to 100 scale
  const nice = m => { if (m <= 0) return 1; const k = Math.pow(10, Math.floor(Math.log10(m))); return [1, 2, 2.5, 5, 10].map(f => f * k).find(x => x >= m - 1e-9) };   // the track ends on a round number, so the largest bar does not fill it by construction (review 39)
  const ax = ch.axis, mnv = Math.min(0, ...ch.values), lo = ax ? ax[0] : mnv < 0 ? -nice(-mnv) : 0, hi = ax ? ax[1] : share ? 100 : ch.max || nice(Math.max(0, ...ch.values)), span = (hi - lo) || 1, zero = -lo / span * 100;   // signed values get a zero line; losses run left
  const lab = v => mn(fmtU(ch.decimals !== undefined ? Number(v).toFixed(ch.decimals) : v, ch.unit)), hl = i => [].concat(ch.highlight).includes(i);
  return `<div class="hbars${ax ? ' dots' : ''}" role="img" aria-label="${esc(ch.labels.map((l, i) => l + ' ' + lab(ch.values[i])).join(', '))}">${ch.values.map((v, i) => `<div class="hb-row"><span class="hb-label">${esc(ch.labels[i])}</span>${ax ? `<span class="hb-track efx"><i class="dotv${hl(i) ? ' ev' : ''}" style="left:${(v - lo) / span * 100}%"></i></span>` : `<span class="hb-track">${lo < 0 ? `<b class="zero" style="left:${zero}%"></b>` : ''}<i class="grow ${hl(i) ? 'ev' : ''}${(ch.ns || []).includes(i) ? ' ns' : ''}${v < 0 ? ' neg' : ''}" style="left:${(Math.min(v, 0) - lo) / span * 100}%;width:${Math.max(1.5, Math.abs(v) / span * 100)}%"></i></span>`}<b class="num">${esc(lab(v))}</b></div>`).join('')}<div class="hb-row hb-ends" aria-hidden="true"><span class="hb-scale" style="grid-area:t"><em>${esc(mn(fmtU(+lo.toFixed(4), ch.unit)))}</em><em>${esc(mn(fmtU(+hi.toFixed(4), ch.unit)))}</em></span></div></div>`;   // every chart states the two ends of its scale, without the values' decimals (review 40, I-6)
}


function sampleLine(c) {   // the sample on the question screen; never a number inside an estimate's scoring band (audit 37, invariant I4)
  const n = (c.study || {}).n || '';
  if (!n || /^(none|not (stated|confirmed)|multiple studies|studies\b)/i.test(n)) return '';
  if (c.format === 'estimate' && (n.replace(/,/g, '').match(/-?\d+(?:\.\d+)?/g) || []).some(m => Math.abs(+m - c.estimate.target) <= c.estimate.tolerance)) return '';
  return n;
}
function play() {
  const c = card();
  if (st.room && (!c || st.room.challenge !== c.id || st.room.phase === 'lobby' || st.room.phase === 'results')) return roomWait();
  if (!c) { st.view = 'home'; return home() }
  if (st.room && ((st.phase === 'reveal' && st.room.phase !== 'revealed') || (st.phase === 'predict' && st.room.phase === 'closed' && !st.pending))) return roomLocked(c);   // a phone that has not answered when answers stop has no live controls (review 53, m-3)
  if (st.room && st.room.phase === 'revealed' && !answered().some(r => r.id === c.id && r.room === st.room.code) && c.answerTitle) { st.phase = 'reveal' }
  const rev = st.phase === 'reveal', rec = answered().filter(r => r.id === c.id).slice(-1)[0] || { score: 0, correct: false, confidence: null, response: null, detail: {}, missed: true };
  const seqAt = st.room && EDITION && c ? Math.max(...BANK.presets.filter(x => x.edition === EDITION.edition).map(x => x.ids.indexOf(c.id))) : -1;   // in a class the bar counts the session's own decisions
  const steps = seqAt >= 0 ? EDITION.ids.map((_, k) => `<i class="${k < seqAt || (k === seqAt && rev) ? 'done' : k === seqAt ? 'now' : ''}"></i>`).join('') : st.deck.map((_, k) => `<i class="${k < st.i || (k === st.i && rev) ? 'done' : k === st.i ? 'now' : ''}"></i>`).join('');
  const top = EDITION && st.room ? `<div class="focus-top"><span class="count" id="room-conn" aria-live="polite">${st.room.misses ? 'Reconnecting…' : ''}</span></div>` : `<div class="focus-top"><button class="x" data-act="leave" aria-label="${st.room ? 'Leave the room' : 'Leave the round'}"><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M1 1l12 12M13 1L1 13" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button><div class="steps" aria-hidden="true">${steps}</div>${st.room ? `<span class="count" id="room-conn" aria-live="polite">${st.room.misses ? 'Reconnecting…' : EDITION ? '' : `Room ${esc(st.room.code || '')}`}</span>` : `<span class="count num" aria-live="polite">${st.i + 1} of ${st.deck.length}</span>`}</div>`;
  const label = c.case ? `<p class="case-line">${esc(c.case.title)}, step ${c.case.step} of ${c.case.of}</p>` : '';
  if (!rev) {
    const ready = lockReady(c);
    const verb = { estimate: 'estimate', allocate: 'split', rank: 'ranking', delegate: 'routing' }[c.format] || 'answer';
    return `<section class="focus">${top}<article class="focus-card" aria-labelledby="q-h">${CLASS_LOCK && !st.room && !BY_ID[c.id].answerTitle ? '<p class="lock-note" role="note">A live class is running on this server, so results for decisions it has not reached open after it reveals them. You can still answer it now.</p>' : ''}
      <div class="q-col"><p class="scene">${esc(c.scene)}</p>${c.message ? `<blockquote class="claim pull">${esc(c.message)}</blockquote>` : ''}
      ${c.format === 'forecast' ? `<h1 class="q q-claim" id="q-h" tabindex="-1">“${esc(c.forecast.claim)}”</h1>${EDITION ? '' : '<p class="hint fc-ask">Is this what the study found? Choose true or false, then how sure you are.</p>'}` : `<h1 class="q" id="q-h" tabindex="-1">${esc(c.question)}</h1>`}${c.own ? '' : `<p class="study-line">${c.case ? `${esc(c.case.title)}, step ${c.case.step} of ${c.case.of}. ` : ''}${esc([(c.study || {}).design, sampleLine(c), `${SOURCE[c.sources[0]].venue} ${SOURCE[c.sources[0]].year}`].filter(Boolean).map(x => x.replace(/\.$/, '')).join('. '))}.</p>`}${c.format === 'multi' && !EDITION ? '<p class="hint">Choose two.</p>' : c.format === 'allocate' ? `<p class="hint">Spread ${(c.allocate && c.allocate.total) || 100} points by how likely each option is to be the one that worked best.</p>` : ''}
      ${c.own && st.room ? `<p class="own-note"><label for="own-note">Your fix in a few words. You may be asked about it.</label><input id="own-note" maxlength="40" autocomplete="off" value="${esc(st.room.note || '')}"></p>` : ''}</div><div class="a-col">${instrument(c)}</div></article>
      <div class="actionbar"><div class="actionbar-in"><span class="kicker">${lockHint(c)}</span><button class="btn btn-you btn-lg" data-act="lock" id="lock-btn" ${ready ? '' : 'disabled'}>Lock my ${verb}</button></div></div></section>`;
  }
  const tabs = st.room ? [['questions', 'Questions']] : [['questions', 'Questions'], ['note', 'Your note']];   // in a live class the note tab and the tutor chips are off: the gaps between decisions are short and the instructor is speaking (loop 9)
     // Scope moved into the study card and Source is the card's Published link (round 1 cut, 2026-11-16)
  const tab = st.tab === 'note' && !st.room ? 'note' : 'questions';
  const src = SOURCE[c.sources[0]], [stLabel, stCls] = srcStatus(src);
  const panel = tab === 'questions' ? `<div class="follow">${c.follow.map(f => `<details><summary><span>${esc(f.q)}</span></summary><p>${esc(f.a)}</p></details>`).join('')}</div>${st.room ? '' : tutorPanel(c)}`
    : `<div class="note-box"><label for="note">Which decision in your work would you revisit, and what would you measure first?</label><textarea id="note" maxlength="480">${esc(notes[c.id] || '')}</textarea><button class="btn btn-quiet" data-act="save-note">Save on this device</button></div>`;
  const nextLabel = st.i >= st.deck.length - 1 ? 'See how you did' : c.case && c.case.step < c.case.of ? 'Next step' : 'Next decision';
  const say = EDITION && c.stage && c.stage.brief != null ? c.stage.brief : c.explain;   // the laptop adds what the projector does not show (loop 24)
  const own = EDITION && c.format === 'poll' && !rec.missed, was = own && c.compare && st.room && st.room.answers ? st.room.answers[c.compare] : null, opt = i => esc(c.options[i] ?? '');   // after a poll the person's own answer is the headline (loop 24)
  const said = rec.correct ? 'Your answer matched the study.' : EDITION && c.format === 'multi' && rec.score === .5 ? 'One of your two picks was right.' : (['multi', 'delegate'].includes(c.format) ? rec.score > 0 && rec.score > (typeof rec.base === 'number' ? rec.base : S.baseline(c)) : c.format !== 'forecast' && rec.score >= (c.format === 'estimate' ? .2 : .5) && rec.score > (typeof rec.base === 'number' ? rec.base : S.baseline(c))) ? 'Your answer was partly right.' : ['multi', 'delegate'].includes(c.format) && rec.score > 0 ? 'Your answer was partly right, no better than guessing.' : c.format === 'forecast' && rec.response === 50 ? 'You sat on the fence.' : 'Your answer did not match the study.';
  if (c.own && st.room) return `<section class="focus">${top}<article class="focus-card reveal lap-own" aria-labelledby="r-h"><h1 class="reveal-title" id="r-h" tabindex="-1">${esc(c.implication)}</h1>${ownNote() ? `<p class="own-said">Your fix: <b>${esc(ownNote())}</b></p>` : ''}<ol class="own-four">${c.options.map((o, i) => `<li${i === rec.response && !rec.missed ? ' class="mine"' : ''}><span>${esc(o)}</span>${c.stage && c.stage.reminders ? `<small>${esc(c.stage.reminders[i])}</small>` : ''}</li>`).join('')}</ol>${records.some(r => r.room === st.room.code) || !rec.missed ? '<p class="own-save"><button class="btn btn-solid" data-act="save-class">Save my answers and the findings</button> <button class="btn btn-quiet" data-act="remind-class">Remind me in four weeks</button></p>' : ''}</article></section>`;   // the closing question: all four to take home, the person's own pick marked
  if (EDITION && st.room && st.room.phase === 'revealed' && c.mirror && st.room.agg && st.room.agg.mirror) return mirrorReveal(c, rec, top);
  if (EDITION && st.room && st.room.phase === 'revealed' && (c.format !== 'poll' || (!rec.missed && c.compare && st.room.answers && st.room.answers[c.compare] != null))) return lapReveal(c, rec, top);
  const mine = EDITION && st.room && !own;   // a class laptop leads with the person's own result, the finding is the projector's headline (loop 32)
  return `<section class="focus">${top}<article class="focus-card reveal" aria-labelledby="r-h">
      <h1 class="reveal-title" id="r-h" tabindex="-1">${own ? was == null ? `Your answer: ${opt(rec.response)}.` : was === rec.response ? 'You kept your answer.' : 'You changed your answer.' : mine ? (rec.missed ? 'You did not answer this one.' : said) : esc(c.answerTitle)}</h1>
      ${own ? was == null || was === rec.response ? '' : `<p class="reveal-body">After the message you chose: ${opt(rec.response)}.</p>` : mine ? (rec.missed ? `<p class="reveal-body">${st.room.lockClosed === c.id ? CLOSED_LOCK + ' ' : ''}${esc(c.answerTitle)}.</p>` : `<p class="verdict"><span class="num">Score ${mn(pct(rec.score))} out of 100</span></p>`) : `<p class="verdict">${rec.missed ? `<strong>You did not answer this one.</strong>${st.room && st.room.lockClosed === c.id ? ' ' + CLOSED_LOCK : ''}` : c.format === 'poll' ? `${c.compare && st.room && st.room.answers && st.room.answers[c.compare] != null ? `<strong>${st.room.answers[c.compare] === rec.response ? 'You kept your answer.' : `Before the message you chose ${esc(c.options[st.room.answers[c.compare]] ?? '')}. After it you chose ${esc(c.options[rec.response] ?? '')}.`}</strong> ` : ''}<strong>Your answer: ${esc(c.options[rec.response] ?? '')}.</strong> <span class="num">Not scored</span>` : `<strong class="${rec.correct ? 'v-ok' : ''}">${said}</strong> <span class="num">Score ${mn(pct(rec.score))}${st.room || EDITION ? ' out of 100' : ''}</span>${rec.confidence !== null ? `<span class="conf-in">${rec.confidence}% sure</span>` : ''}`}</p>`}${c.format === 'rank' && !rec.missed ? `<p class="rank-why">${rankPairNote(c, rec)}</p>` : ''}${!rec.missed && c.format !== 'poll' && c.format !== 'rank' && (EDITION ? !['multi', 'choice'].includes(c.format) : st.room) ? `<p class="score-how${rec.score > 0 && rec.score < 1 && !(c.format === 'forecast' && rec.score > .5) ? '' : ' how-plain'}">${esc(scoreHow(c))}</p>` : ''}${c.case ? label : ''}
      ${EDITION && c.format === 'poll' ? '' : st.room && st.room.agg ? `<div class="rv-side">${rec.missed || c.format === 'poll' ? '' : gapFigure(c, rec)}${EDITION && !rec.missed ? '' : classPanel(c, st.room.agg)}</div>` : rec.missed || c.format === 'poll' ? '' : gapFigure(c, rec)}
      ${say ? `<p class="reveal-body">${esc(say)}</p>` : ''}
      <p class="action-note"><strong>For a manager:</strong> ${esc(c.implication)}</p>
      <div class="rev-meta">${studyCard(c)}${rec.missed || shortFig(c) || st.room || EDITION ? '' : themeStrip(c, rec)}</div>
      <div class="deep">${st.room ? '' : `<div class="tabs" role="tablist" aria-label="Go deeper">${tabs.map(([k, l]) => `<button role="tab" id="tab-${k}" aria-selected="${tab === k}" aria-controls="tabpanel" data-tab="${k}" tabindex="${tab === k ? 0 : -1}">${l}</button>`).join('')}</div>`}<div class="tabpanel" id="tabpanel"${st.room ? '' : ` role="tabpanel" aria-labelledby="tab-${tab}"`}>${panel}</div></div>
    </article>
    ${st.room ? `<p class="room-next" role="status">Room ${esc(st.room.code)}. Look to the front for what comes next.</p>` : `<div class="actionbar"><div class="actionbar-in"><span class="kicker">${st.session.filter(r => r.correct).length} of ${st.session.length} matched the study, average score ${st.session.length ? mn(pct(st.session.reduce((a, r) => a + r.score, 0) / st.session.length)) : 0}</span><button class="btn btn-solid btn-lg" data-act="next" id="next-btn">${nextLabel}</button></div></div>`}</section>`;   // a live class has no button in the bar, so its line sits in the page and never covers the class picture (Cambridge build, item 3)
}
// ----- tutor -----
let TUTOR_REMOTE = null; // the server endpoint, when the page is served
let TUTOR_AI = false;   // true only when the server reports a configured model
function tutorPanel(c) {
  const t = st.tutor, menu = !TUTOR_AI, qs0 = tutorChips(c, menu);   // no model: a menu of checked questions, no typing, so no question can get a wrong answer (owner, 2026-11-16)
  const chips = (list, cls) => `<div class="tutor-chips${cls ? ' ' + cls : ''}">${list.map(q => `<button data-ask="${esc(q)}"${menu && t.asked === q ? ' aria-pressed="true"' : ''}>${esc(q)}</button>`).join('')}</div>`;
  return `<div class="tutor" role="region" aria-labelledby="tutor-h"><h2 id="tutor-h">${menu ? 'Questions about this study' : 'Ask your own question'}</h2>
    ${menu ? '' : `<form class="tutor-line" data-form="tutor"><label class="sr-only" for="tutor-in">Your question about this study</label><input id="tutor-in" maxlength="300" placeholder="For example: would this hold in a sales team?" autocomplete="off"><button class="btn btn-quiet" ${t.busy ? 'disabled' : ''}>${t.busy ? 'Thinking' : 'Ask'}</button></form>`}
    ${menu || !(t.suggest && t.suggest.length) ? chips(qs0) : ''}
    ${t.text ? `<div class="tutor-answer" aria-live="polite">${esc(tutorParas(t.text))}${t.cites.length ? '\n\n' + t.cites.map(x => { const u = (Object.values(SOURCE).find(z => cite(z.id) === x) || {}).url; return `<cite>${u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(x)}</a>` : esc(x)}</cite>` }).join(' ') : ''}</div>` : ''}
    ${!menu && t.suggest && t.suggest.length ? chips(t.suggest, 'tutor-suggest') : ''}
    <p class="small">${TUTOR_AI ? 'AI answers use only the lab’s checked sources. Check details in the source.' : 'Each answer comes from the lab’s checked summary of the study.'}</p></div>`;
}
// Offline tutor. The same routing table and order as server/tutor.py curated (BANK.tutorRoutes), so both tutors agree.
const TR = BANK.tutorRoutes || { stop: [], generic: [], suffixes: [], syn: {}, routes: [], subgroupFollow: '^who\\b' };
let TR_COMPW_ = null; const compw = () => TR_COMPW_ || (TR_COMPW_ = new Set(trTokens('better worse outperform outperforms outperformed beat beats accurate smarter good effective useful fast faster more less fewer than')));
const trPapers = c => c.sources.map(id => SOURCE[id] ? `${SOURCE[id].authors} (${SOURCE[id].year}), ${SOURCE[id].venue}` : '').filter(Boolean).join('; ');
const trSents = c => [...(c.follow || []).map(f => stripYN(f.a)), c.explain, c.boundary, (c.study || {}).design || ''].flatMap(p => String(p).replace(/([.!?])\s+(?=[A-Z0-9])/g, '$1\n').split('\n')).map(x => x.trim()).filter(Boolean);
const stripYN = a => { const m = String(a).match(/^(Yes|No)[.,]\s*([\s\S]*)$/); return m && /^[A-Z0-9]/.test(m[2]) ? m[2] : a };   // audit 31: keep "Yes, partly"
const TR_STOP = new Set(TR.stop), TR_SYN = {}; for (const [k, ws] of Object.entries(TR.syn)) for (const w of ws.split(' ')) TR_SYN[w] = k.split(' ');
function trStem(w) { for (const s of TR.suffixes) if (w.endsWith(s) && w.length - s.length >= 4) return w.slice(0, -s.length); return w }
function trTokens(s) {
  const out = (String(s).replace(/[\u2018\u2019]/g, "'").replace(/polaris/gi, m => m.slice(0, -1) + 'z').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().match(/[a-z0-9]+(?:'[a-z]+)?/g) || []).filter(w => !TR_STOP.has(w) && (w.length > 2 || /^\d+$/.test(w) || w === 'ai')).map(trStem);
  return out.concat(out.flatMap(w => TR_SYN[w] || []));
}
const TR_GENERIC = new Set(TR.generic.map(trStem)), TR_COMMON = new Set(TR.common || []);
const trNorm = s => (String(s).toLowerCase().match(/[a-z0-9]+/g) || []).join(' ');
function trNames(q, x, srcs) {   // whole surnames, unstemmed: "bill" must not match "Biller-Andorno"
  const words = s => (String(s).normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().match(/[a-z]{4,}/g) || []).filter(w => !TR_STOP.has(w) && w !== 'with' && w !== 'others');
  const rest = q.trim().includes(' ') ? q.trim().slice(q.trim().indexOf(' ') + 1) : ''; const qw = new Set(words(q).filter(w => { const W = w[0].toUpperCase() + w.slice(1); return !(TR.wordSurnames || []).includes(w) || new RegExp('\\b' + W + '\\b').test(rest) || new RegExp('^' + W + "(\\s+et al|['’]s\\b|\\s+and\\s+[A-Z]|\\s*\\()").test(q.trim()) })); const short = a => (String(a).normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().match(/[a-z]+/g) || []).filter(w => w.length === 3).map(w => w[0].toUpperCase() + w.slice(1)); return (srcs || x.sources).some(id => SOURCE[id] && (words(SOURCE[id].authors).some(a => qw.has(a)) || short(SOURCE[id].authors).some(w => new RegExp('\\b' + w + '\\b').test(rest) || new RegExp('^' + w + "(\\s+et al|['’]s\\b|\\s+and\\s+[A-Z]|\\s*\\()").test(q.trim())))) }
function trBody(x) { return new Set(trTokens([x.title, x.scene, x.question, x.answerTitle, x.explain, x.implication, x.boundary, ...(x.follow || []).map(f => f.q + ' ' + f.a)].join(' '))) }
const TR_FILL = '((so|and|okay|ok|but|also|hmm|well|quick question:?)[,\\s]+)*';
function isOpen(ql) { const q = ql.trim(); if (new RegExp('^' + TR_FILL + '((can|could|would|will) you )?(tell|list|describe|explain)\\b').test(q)) return true; return /\b(what|which|who|whom|whose|how|why|when|where)\b/.test(q) && !new RegExp('^' + TR_FILL + '(is|are|was|were|do|does|did|can|could|will|would|has|have|had|should|shall|may|might|must)\\b').test(q) }
function curated(q, c) {
  const qt = new Set(trTokens(q)), topic = [...qt].filter(w => !TR_GENERIC.has(w)), ql = q.toLowerCase(); let fol = c.follow || [];
  const cs = x => [cite(x.sources[0])], off = { text: 'That is outside what this lab covers. Ask about this study: how it was run, how big the effect was, or how to test it in your organisation.', cites: [] };
  if (/\bcan (i|we) (trust|rely on|count on|use)\b.*\b(our|my|a|the|this) (\w+ )?(vendor|supplier|tool|provider|system|model)s?\b|\bshould (my|our|we|i)\b (?!(believe|buy|take|worry|care|be (worried|concerned|afraid))\b)\w+|\bdoes (this|that|it) mean (that )?(we|i|my|our|managers?|companies|firms|organi[sz]ations?|doctors|clinicians|hospitals|teams?|employers|leaders)\b.{0,40}\bshould\b(?! (hold|generali[sz]e|apply|work|be trusted))/.test(ql) && !/\b(is|would|be) (this|it|that)( be)? (really |even |actually )?(ethic\w*|fair|moral\w*|right|wrong|ok|okay|allowed|legal)\b|\bit'?s (really )?(fair|ok|okay|allowed|legal)\b|\bare we allowed\b|\bthe right thing\b|\bunethical\b|\b(ethic\w*|unfair\w*|immoral\w*|legal(?!\s+(team|department|counsel|staff|work))(ity)?)\b|\b(fire[ds]?|lay(ing)? off|cut (jobs|staff|headcount)|replace (our |my )?(staff|workers|people|writers|agents|analysts|reps))\b|\bhire (fewer|less)\b|\bfewer (staff|people|workers|agents|employees|consultants|writers|hires|humans|jobs|reps|analysts)\b/.test(ql)) return { text: `${c.implication}\n\nWhy: ${c.explain}\n\nWhat the study covers: ${c.boundary}`, cites: cs(c) };   // a recommendation question goes to the manager's action
  const bare = ql.trim().replace(new RegExp('^' + TR_FILL), ''); const exact = fol.find(f => trNorm(f.q) === trNorm(q) || trNorm(f.q) === trNorm(bare)); if (exact) return { text: exact.a, cites: cs(c) };
  const gm = bare.match(/^(?:what(?:.?s| is| are| does| do)|define|explain) (an? |the )?(?:term |word )?['"\u201c\u201d\u2018\u2019]?(.+?)['"\u201c\u201d\u2018\u2019]?( means?| stands? for)?(?: to me| for me| please| in plain (?:english|words))?[?.]?$/);   // a method word gets its plain definition; "what is the p-value?" asks about this study (review 40)
  let late = null;
  if (gm && (gm[3] || gm[1] !== 'the ' || new RegExp('^(?:' + (TR.glossaryThe || '(?!)') + ')$').test(gm[2]))) { const gd = (TR.glossary || []).find(([rx]) => new RegExp('^(?:' + rx + ')$').test(gm[2])); if (gd && !(new RegExp('^(?:' + (TR.glossaryThe || '(?!)') + ')$').test(gm[2]) && (c.follow || []).some(f => gm[2].split(' ').every(w => f.q.toLowerCase().includes(w.slice(0, 6)))))) return { text: gd[1], cites: [] }; if (gd) late = gd[1] }
  if (/\b(ethic\w*|unethical|moral\w*|fair to|unfair\w*|allowed|legal(?!\s+(team|department|counsel|staff|work))\w*)\b|\bis (it|this|that) (really )?(fair|right|wrong|ok|okay)\b/.test(ql)) { const jq = f => { const ft = new Set(trTokens(f.q)); return [...ft].filter(w => qt.has(w)).length / Math.max(1, new Set([...ft, ...qt]).size) }; const fe = fol.find(f => /\b(ethic\w*|unethical|moral\w*|fair|unfair\w*|allowed|legal\w*)\b/i.test(f.q) && jq(f) >= 0.3); if (fe) return { text: fe.a, cites: cs(c) } }
  if (/\b(ethic\w*|unethical|moral\w*|fair to|unfair\w*|allowed|legal(?!\s+(team|department|counsel|staff|work))\w*)\b|\bis (it|this|that) (really )?(fair|right|wrong|ok|okay)\b/.test(ql)) return { text: `The study records what happened. What is right is your call. What it covers: ${c.boundary}\n\nWhat a manager can do with it: ${c.implication}`, cites: cs(c) };
  if (isOpen(ql)) fol = fol.filter(f => !/^(Yes|No)\b/.test(f.a));
  const jac = f => { const ft = new Set(trTokens(f.q)); const inter = [...ft].filter(w => qt.has(w)).length; return inter / Math.max(1, new Set([...ft, ...qt]).size) };
  const near = fol.slice().sort((a, b) => jac(b) - jac(a))[0]; const ynSkip = new Set(trTokens(TR.filler.join(' '))); const yn = f => stripYN(f.a);   /* only the stored question, word for word, keeps its Yes or No: "did it last?" is not "did it fade?" (review 41, m1) */ if (near && jac(near) >= 0.6) return { text: yn(near), cites: cs(c) };
  const has = w => [...qt].some(x => w === x || (Math.min(w.length, x.length) >= 3 && (w.startsWith(x) || x.startsWith(w)))); const sub = fol.filter(f => { const ft = trTokens(f.q); return new Set(ft).size >= 2 && ft.every(has) }).sort((a, b) => trTokens(b.q).length - trTokens(a.q).length)[0]; if (sub) return { text: yn(sub), cites: cs(c) };
  let named = ALL.filter(x => x.explain && !x.sources.some(s => c.sources.includes(s)) && trNames(q, x));
  if (trNames(q, c)) { const au0 = new Set(trTokens([c, ...named].flatMap(x => x.sources.map(id => (SOURCE[id] || {}).authors || '')).join(' '))), b0 = trBody(c), own = topic.filter(w => !TR_COMMON.has(w) && !au0.has(w) && !b0.has(w)); named = named.filter(x => { const bx = trBody(x); return own.some(w => bx.has(w)) }) }   // the author on screen: stay, unless a distinctive word sits only in that author's other paper (review 40)
  if (named.length) { const ov = x => topic.filter(w => trTokens([x.title || '', x.answerTitle, x.explain, x.question, x.scene || ''].join(' ')).includes(w)).length; const qn = new Set(q.toLowerCase().match(/[a-z]+/g) || []), prim = x => trNames(q, x, x.sources.slice(0, 1)) ? (((SOURCE[x.sources[0]] || {}).authors || '').toLowerCase().match(/[a-z]{4,}/g) || []).filter((w, i, a) => qn.has(w) && a.indexOf(w) === i).length : 0; const au = new Set(trTokens(named.flatMap(x => x.sources.map(id => (SOURCE[id] || {}).authors || '')).join(' '))), tov = x => { const ts = new Set(trTokens([x.title || '', x.answerTitle, x.explain, x.question, x.scene || ''].join(' '))); return topic.filter(w => !au.has(w) && ts.has(w)).length }; const b = named.sort((a, z) => (tov(z) > 0) - (tov(a) > 0) || prim(z) - prim(a) || ov(z) - ov(a))[0]; const s0 = SOURCE[b.sources.find(id => trNames(q, b, [id])) || b.sources[0]] || {}; return { text: `From ${s0.authors || 'another study'} (${s0.year || ''}): ${b.explain}\n\n${b.implication}`, cites: cs(b) } }
  const st0 = c.study || {}, rare = topic.filter(w => !TR_COMMON.has(w)), hits = (s, ws) => { const ts = new Set(trTokens(s)); return ws.filter(w => ts.has(w)).length };
  if (c.delegate) { const ov = tk => trTokens(tk.text).filter((w, i, a) => qt.has(w) && a.indexOf(w) === i).length; const tk = c.delegate.tasks.slice().sort((a, b) => ov(b) - ov(a))[0]; if (tk && tk.why && (ov(tk) >= 2 || (ov(tk) >= 1 && /\bwhy\b/.test(ql)))) return { text: tk.why, cites: cs(c) } }   // a question about one task gets that task's evidence
  let whyq = false, defq = false;
  const qla = ql.normalize('NFKD').replace(/[\u0300-\u036f]/g, '');   // JavaScript's \b treats é as a boundary; Python's does not (audit 39: "write me a résumé")
  for (const [name, rx] of TR.routes) {
    if (!new RegExp(rx, 'i').test(ql) && !new RegExp(rx, 'i').test(qla)) continue;
    if (name === 'offtopic') return off;
    const item = new Set(trTokens([c.question, c.scene || '', c.answerTitle, c.explain, ...(c.follow || []).map(f => f.q + ' ' + f.a)].join(' ')));
    if (name === 'compare' && !/\bor not\b/.test(ql) && rare.some(w => !compw().has(w) && !item.has(w) && !(TR_SYN[w] || []).some(x => item.has(x)))) return { text: `I could not match that exact comparison to this study’s summary. Here is what the study found: ${c.answerTitle}. ${c.explain}`, cites: cs(c) };   // audit 31c, M1   // audit 31, M2
    if (name === 'compare') { const ovq = f => hits(f.q + ' ' + f.a, [...qt]); const fc = fol.find(f => /\b(than|higher|lower|better|worse|outperform\w*|beat)\b/.test(f.a) && hits(f.q, rare) > 0) || fol.filter(f => ovq(f) >= 3 && hits(f.q, rare) > 0).sort((a, b) => ovq(b) - ovq(a))[0]; return { text: `${c.answerTitle}. ${c.explain}${fc ? ' ' + stripYN(fc.a) : ''}`, cites: cs(c) } }   // review 26 M1, audit 31 M1
    if (name === 'control') { const fcg = (c.follow || []).find(f => /\bcontrol\b/i.test(f.q)); if (fcg) return { text: /\b(is|was|were) there\b|\bhave an? control\b|\bany control\b/.test(ql) ? fcg.a : stripYN(fcg.a), cites: cs(c) }; continue }
    if (name === 'whatif') return { text: `The study's design: ${st0.design || 'see the paper'}. What it covers: ${c.boundary} The finding: ${c.explain}`, cites: cs(c) };   // audit 31b, M1
    if (name === 'foresight') { const fp = fol.find(f => /\b(predict\w*|expect\w*|forecast\w*|experts?|anticipat\w*)/i.test(f.q + ' ' + f.a)); if (fp) return { text: fp.a, cites: cs(c) }; continue }
    if (name === 'detect') { const fd = fol.find(f => /\b(tell|detect\w*|spot|notice[ds]?|identif(y|ied)|recogni\w*)\b/i.test(f.q)); if (fd) return { text: fd.a, cites: cs(c) }; continue }
    if (name === 'signif') return { text: c.explain, cites: cs(c) };   // the main contrast first
    if (name === 'task') return { text: `${c.scene || ''}\n\nDesign: ${st0.design || 'see the paper'}.`, cites: cs(c) };
    if (name === 'meaning') { const m = ql.match(/mean(?:t)? by ['"]?(\w+)|does (?:the )?(?:word |term )?['"]?(\w+)['"]? mean/), w = m ? (m[1] || m[2] || '') : ''; const sw = w ? trStem(w) : ''; const pre = s => !!sw && trTokens(s).some(x => x.startsWith(sw)); const fm = fol.find(f => pre(f.q)); if (fm) return { text: fm.a, cites: cs(c) }; if (pre(c.answerTitle + ' ' + c.explain + ' ' + (c.scene || ''))) return { text: `In this study: ${c.scene || ''}\n\n${c.answerTitle}. ${c.explain}`, cites: cs(c) }; continue }
    if (name === 'define') { const m = ql.match(/^what(?:.s| is) (?:an? |the )?(\w+)\??$/), w = m ? m[1] : '', sw = w ? trStem(w) : ''; const fdq = sw && !TR_GENERIC.has(sw) && fol.find(f => /\bmean\b|^what (is|are) (an? |the )?\w+\??$|^why call/.test(f.q.toLowerCase()) && trTokens(f.q).some(x => x.startsWith(sw))); if (fdq) return { text: fdq.a, cites: cs(c) }; if (sw && !TR_GENERIC.has(sw) && trTokens(c.answerTitle + ' ' + c.explain + ' ' + (c.scene || '')).some(x => x.startsWith(sw))) return { text: `In this study: ${c.scene || ''}\n\n${c.answerTitle}. ${c.explain}`, cites: cs(c) }; defq = true; continue }
    if (name === 'contest') { const fd = fol.find(f => /\b(design|differ|contrast|both)/i.test(f.q + ' ' + f.a)); return { text: `${c.explain}${fd ? '\n\n' + fd.a : ''}\n\n${c.implication}`, cites: cs(c) } }   // both sides of a contested finding
    if (name === 'why') { const has2 = s => trTokens(s).some(w => rare.includes(w)), whys = fol.filter(f => /^why/i.test(f.q)); const fw = whys.find(f => has2(f.q + ' ' + f.a)) || (whys.length === 1 && /\b(didn.?t|did not|fail)/.test(ql) && /\b(not|no|never|fail\w*|n't|miss\w*|hid\w*|mask\w*|appear\w*)\b/.test(whys[0].a) ? whys[0] : null) || fol.find(f => /\b(because|read (this|it)? ?as|reason|motive|concern|suggest)/i.test(f.a) && has2(f.a)); if (fw) return { text: fw.a, cites: cs(c) }; whyq = true; continue }
    if (name === 'setting') return { text: `From the summary: ${c.scene || ''} ${c.boundary} The paper gives the full setting. The paper: ${trPapers(c)}.`, cites: cs(c) };
    if (name === 'funding') return { text: `The lab's summary does not record who funded the study. The paper's acknowledgements do. The paper: ${trPapers(c)}.`, cites: cs(c) };
    if (name === 'raters') { const fr = (c.follow || []).find(f => /\b(rat(ed|ers?)|evaluat\w*|judg\w*|coders?|graded)\b/i.test(f.q)); const rw = /\b(rat(ed|ers?|ings?)|evaluat\w*|judg\w*|coders?|graded|review(ed|ers?))\b/i; const rs = String(c.scene || '').replace(/([.!?])\s+(?=[A-Z0-9])/g, '$1\n').split('\n').find(x => rw.test(x)); if (!fr && rs) return { text: `From the study’s setup: ${rs.trim()}`, cites: cs(c) }; return { text: fr ? stripYN(fr.a) : `${rw.test(c.boundary + ' ' + (st0.design || '')) ? '' : 'The lab’s summary does not record who rated the outcome. The paper’s methods section does. '}What the study covers: ${c.boundary}${st0.design ? ` Design: ${st0.design}.` : ''}`, cites: cs(c) } }
    if (name === 'scope') return { text: `What the study covers: ${c.boundary}${st0.n ? ` Sample: ${st0.n}.` : ''}`, cites: cs(c) };
    if (name === 'replicated') { const ps = trSents(c).find(x => /replicat/i.test(x) && x.split(/\s+/).length >= 5); return { text: ps ? `From this study’s summary: ${ps.replace(/\.$/, '')}.` : `The lab's summary does not record whether the study has been replicated. What it covers: ${c.boundary} The paper: ${trPapers(c)}.`, cites: cs(c) } }
    if (name === 'prereg') { const ps = trSents(c).find(x => /pre-?regist/i.test(x)); return { text: ps ? `From this study’s summary: ${ps.replace(/\.$/, '')}.` : `The lab's summary does not record whether the study was preregistered. The paper states it. The paper: ${trPapers(c)}.`, cites: cs(c) } }
    if (name === 'peer') return { text: `Published: ${trPapers(c)}.`, cites: cs(c) };
    if (name === 'causal') return { text: `${st0.design ? `Design: ${st0.design}. ` : ''}What the study covers: ${c.boundary}`, cites: cs(c) };
    if (name === 'authors') return { text: `${c.sources.map(id => SOURCE[id] ? `${SOURCE[id].authors} (${SOURCE[id].year}), ${SOURCE[id].venue}` : '').filter(Boolean).join('; ')}. Design: ${st0.design || 'see the paper'}.`, cites: cs(c) };
    if (name === 'voluntary') return { text: `Design: ${st0.design || 'see the paper'}.${st0.n ? ` Sample: ${st0.n}.` : ''}\n\nSetting: ${c.scene}\n\nWhat the study covers: ${c.boundary}`, cites: cs(c) };
    if (name === 'stakes') { const fm = fol.find(f => /(\$|\bmoney\b|\bpaid\b|\bbonus|\bincentiv)/i.test(f.q + ' ' + f.a)); if (fm) return { text: fm.a, cites: cs(c) } }
    if (name === 'stakes') return { text: `Design: ${st0.design || 'see the paper'}.${st0.n ? ` Sample: ${st0.n}.` : ''}\n\nWhat the study covers: ${c.boundary}`, cites: cs(c) };
    if (name === 'population') return { text: `What the study covers: ${c.boundary}${st0.n ? ` Sample: ${st0.n}.` : ''} Whether it holds elsewhere is a question to test locally.`, cites: cs(c) };
    if (name === 'action') return { text: `${c.implication}\n\nWhy: ${c.explain}\n\nWhat the study covers: ${c.boundary}`, cites: cs(c) };
    if (name === 'models') { const fm = fol.find(f => /\b(GPT|Claude|Llama|Gemini|ChatGPT|Bing|DALL|Midjourney)/.test(f.a)) || fol.find(f => /\b(models?|tools?)\b/i.test(f.q)); if (fm) return { text: fm.a, cites: cs(c) }; continue }
    if (name === 'numbers') { if (/\d/.test(c.explain)) return { text: c.explain, cites: cs(c) }; continue }
    if (name === 'who') return { text: `Who was studied: ${st0.n || 'see the paper'}. Design: ${st0.design || 'see the paper'}.\n\nWhat the study covers: ${c.boundary}`, cites: cs(c) };
    if (name === 'catch') { const fd = fol.find(f => /\b(downside|backfire|risk|cost|worse|harm|limit|fail)/i.test(f.q + ' ' + f.a)); return { text: `What the study covers: ${c.boundary}${fd ? '\n\n' + fd.a : ''}\n\nThe finding itself: ${c.explain}`, cites: cs(c) } }
    if (name === 'summary') return { text: `${c.answerTitle}. ${c.explain}\n\nWhat a manager does with it: ${c.implication}`, cites: cs(c) };
    if (name === 'duration') { const fl = fol.find(f => /\b(long|last|later|weeks?|months?|years?|fade|persist|after)\b/i.test(f.q + ' ' + f.a)); const fy = (c.follow || []).find(f => /\b(last|long|persist\w*|fade\w*)\b/i.test(f.q)); if (!fl && fy) return { text: stripYN(fy.a), cites: cs(c) }; return { text: fl ? stripYN(fl.a) : `${/\b(\d+|one|two|three|four|five|six|nine|ten|twelve)[- ](days?|weeks?|months?|years?)\b|\b\d+ (days?|weeks?|months?|years?)\b/i.test((st0.design || '') + ' ' + (st0.n || '') + ' ' + c.boundary) ? '' : 'The lab’s summary does not record how long the effect lasted. '}Design: ${st0.design || 'see the paper'}.${st0.n ? ` Sample: ${st0.n}.` : ''}\n\nWhat the study covers: ${c.boundary}`, cites: cs(c) } }
    if (name === 'ethics') return { text: `The study records what happened. What is right is your call. What it covers: ${c.boundary}\n\nWhat a manager can do with it: ${c.implication}`, cites: cs(c) };
    if (name === 'subgroup') { const fh = fol.find(f => new RegExp(TR.subgroupFollow, 'i').test(f.q)); if (fh) return { text: fh.a, cites: cs(c) }; if (new RegExp(TR.routes.find(r => r[0] === 'numbers')[1], 'i').test(ql) && /\d/.test(c.explain)) return { text: c.explain, cites: cs(c) }; return { text: `The lab's summary of this study does not break results down that way. What it covers: ${c.boundary}`, cites: cs(c) } }
    if (name === 'design' && !/\b(my|our)\b/.test(ql)) return { text: `Design: ${st0.design || 'see the paper'}.${st0.n ? ` Sample: ${st0.n}.` : ''}\n\n${c.explain}`, cites: cs(c) };
    if (name === 'pilot') return { text: `Run a small randomized pilot: give the change to some teams or customers and not to others, fix one outcome metric in advance, and compare after a set period. For this finding: ${c.implication}\n\nWhat the study measured: ${c.explain}`, cites: cs(c) };
    if (name === 'size') return { text: `${c.explain}\n\nIn practice: ${c.implication}`, cites: cs(c) };
    if (name === 'transfer') return { text: `${c.boundary}\n\nThe study itself: ${c.explain}`, cites: cs(c) };
  }
  const QTY = /^(how (large|big|much|many|fast|long|often|high|low)|what (size|share|percent\w*|amount))\b/;
  const fillT = new Set(trTokens(TR.filler.join(' '))), core = rare.filter(w => !fillT.has(w)), shared = f => { const ft = trTokens(f.q); return core.filter(w => ft.includes(w) || (TR_SYN[w] || []).some(x => ft.includes(x))).length }; const fq = defq ? null : fol.filter(f => (shared(f) >= 2 || (shared(f) > 0 && 3 * shared(f) >= 2 * core.length)) && !(whyq && QTY.test(f.q.toLowerCase()))).sort((a, b) => (hits(b.q, rare) - hits(a.q, rare)) || (hits(b.q, [...qt]) - hits(a.q, [...qt])))[0]; if (fq) return { text: yn(fq), cites: cs(c) };   // a follow-up is borrowed only when its own question shares two distinctive words
  if (whyq) return { text: `${c.explain} What a manager does with it: ${c.implication}`, cites: cs(c) };
  if (!whyq && !defq && !/\bwho\b/.test(ql) && core.length >= 2) { const sh = x => { const ts = new Set(trTokens(x)); return core.filter(w => ts.has(w)).length }; const near = trSents(c).reduce((b, x) => sh(x) > sh(b) ? x : b, ''); if (near && sh(near) >= 2 && 3 * sh(near) >= 2 * core.length) return { text: `The closest line in this study’s summary: ${near}`, cites: cs(c) } }   // review 37, m7: same rule as server/tutor.py
  if (late) return { text: late, cites: cs(c) };
  if (rare.length) return { text: `I could not match that question to this study’s summary. Here is what the study found: ${c.answerTitle}. ${c.explain} Its summary answers the questions below.`, cites: cs(c), suggest: (c.follow || []).map((f, i) => ({ f, i, o: trTokens(f.q + ' ' + f.a).filter((w, j, arr) => qt.has(w) && arr.indexOf(w) === j).length })).sort((a, b) => b.o - a.o || a.i - b.i).map(x => x.f.q).slice(0, 3) };   // closest first (audit 33)   // a weak match is not an answer (review 27)
  return { text: `${c.answerTitle}. ${c.explain}\n\nWhat a manager does with it: ${c.implication}`, cites: cs(c) };
}
async function ask(q) {
  q = String(q || '').trim().slice(0, 300); const c = card(); if (!c || st.tutor.busy) return;
  if (q.length < 4) { notice('Type a question of at least four characters.'); return }
  st.tutor = { busy: true, text: '', cites: [] }; render();
  if (TUTOR_REMOTE) {
    try {
      const ctl = new AbortController(), to = setTimeout(() => ctl.abort(), 15000);
      const res = await fetch(TUTOR_REMOTE, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Client-Id': clientId() }, body: JSON.stringify({ question: q, challenge: c.id, client: clientId() }), signal: ctl.signal });
      clearTimeout(to); const d = await res.json();
      if (res.ok && typeof d.answer === 'string' && d.answer.trim()) { st.tutor = { busy: false, text: d.answer.slice(0, 1600), cites: (d.citations || []).map(x => x.label).slice(0, 4), suggest: Array.isArray(d.suggest) ? d.suggest.slice(0, 3).map(String) : null }; render(); return }
    } catch { }
  }
  const a = curated(q, c); st.tutor = { busy: false, text: a.text, cites: a.cites, suggest: a.suggest || null, asked: q }; render();
}
function clientId() { let id = store.get('thv:client', null); if (!id) { id = Math.random().toString(36).slice(2, 12); store.set('thv:client', id) } return id }

// ----- atlas -----
function atlas() {
  const q = st.atlasQuery.trim().toLowerCase();
  const m = ALL.filter(c => (st.atlasTrack === 'All' || c.track === st.atlasTrack) && (st.atlasFormat === 'All' || FORMAT_NAME[c.format] === st.atlasFormat) && (!q || [c.title, c.scene, c.question, c.concept, c.explain, cite(c.sources[0])].join(' ').toLowerCase().replace(/[\u2018\u2019]/g, "'").includes(q.replace(/[\u2018\u2019]/g, "'"))));
  return `<section class="atlas-head wrap">${libHead()}
    <div class="atlas-tools"><label class="search"><span aria-hidden="true">⌕</span><span class="sr-only">Search</span><input id="atlas-q" type="search" value="${esc(st.atlasQuery)}" placeholder="Try defaults, Dimant, algorithm, norms" autocomplete="off"></label>
    <label class="sr-only" for="atlas-track">Area</label><select id="atlas-track" class="seg">${['All', ...TRACKS].map(t => `<option value="${esc(t)}" ${st.atlasTrack === t ? 'selected' : ''}>${t === 'All' ? 'All areas' : esc(t)}</option>`).join('')}</select>
    <label class="sr-only" for="atlas-format">Format</label><select id="atlas-format" class="seg">${['All', ...new Set(Object.keys(FORMAT_NAME).filter(k => ALL.some(c => c.format === k)).map(k => FORMAT_NAME[k]))].map(t => `<option value="${esc(t)}" ${st.atlasFormat === t ? 'selected' : ''}>${t === 'All' ? 'All formats' : esc(t)}</option>`).join('')}</select></div>
    <p class="kicker" aria-live="polite" id="atlas-count">${m.length} of ${ALL.length} decisions</p></section>
    <section class="wrap"><div class="atlas-grid" id="atlas-grid">${m.length ? m.map(c => { const best = records.filter(r => r.id === c.id).reduce((a, r) => Math.max(a, r.score), -1); return `<button class="entry" data-play="${esc(c.id)}"><span class="entry-title">${esc(c.title)}</span><span class="entry-best num">${best >= 0 ? `Your best: ${mn(pct(best))}` : ''}</span><span class="entry-q">${esc(c.format === 'forecast' && c.forecast && c.forecast.claim ? c.forecast.claim : c.question)}</span><span class="entry-meta">${FORMAT_NAME[c.format]}, ${esc(c.track)}. ${esc(cite(c.sources[0]))}, ${esc(SOURCE[c.sources[0]].venue)}</span></button>` }).join('') : `<div class="empty-state">No decision matches “${esc(st.atlasQuery)}”. Clear the search or try an author’s name.</div>`}</div></section>`;
}


// ----- library: principles (almanac) and all decisions (atlas) -----
function libHead() {
  return `<h1>Library</h1><div class="lib-tabs" role="tablist" aria-label="Library"><button role="tab" aria-selected="${st.view === 'almanac'}" data-nav="almanac">Principles</button><button role="tab" aria-selected="${st.view === 'atlas'}" data-nav="atlas">All decisions</button></div>`;
}
function almanac() {
  const themes = BANK.themes || [], played = new Set(records.map(r => r.id));
  return `<section class="atlas-head wrap">${libHead()}
</section>
    <section class="wrap" style="padding-bottom:64px">${(() => {
      const first = firstTries(), rows = themes.map(t => ({ t, cs: ALL.filter(c => c.theme === t.id) })).filter(x => x.cs.length).map(x => ({ ...x, seen: x.cs.filter(c => played.has(c.id)).length }));
      const opened = rows.filter(x => x.seen), closed = rows.filter(x => !x.seen);
      // an opened principle leads with the player's own result on it (review 26: no block repeated ten times)
      const full = ({ t, cs, seen }) => { const sk = pooledSkill(first.filter(r => cs.some(c => c.id === r.id))), line = !t.principle ? (libraryLoaded ? 'Held back while a live class is running on this server.' : 'Loading…') : esc(t.principle);
        return `<article class="theme" id="theme-${esc(t.id)}"><div class="theme-head"><h2>${esc(t.title)}</h2><p class="theme-you">${seen >= 3 ? `You: <b class="num">${sk === null ? 'none yet' : mn(sk)}</b> skill points versus guessing on ${seen} of ${cs.length}` : `${seen} of ${cs.length} played`}${seen < cs.length ? ` <button class="link-btn" data-theme-round="${esc(t.id)}">Play the other ${cs.length - seen}</button>` : ''}</p><p>${line}<small class="theme-count">${pathStrip({ items: cs.map(c => c.id) }, played)}</small></p></div>
      <details class="theme-more"><summary>The decisions behind it</summary><ul class="findings">${cs.map(c => `<li><div>${played.has(c.id) && c.explain ? `<strong>${esc(c.answerTitle)}.</strong> ${esc(c.explain)}<br><small>${esc(cite(c.sources[0]))}, ${esc(SOURCE[c.sources[0]].venue)}. ${esc(c.boundary)}</small>` : `<strong>${esc(c.title)}</strong><br><small>${esc(cite(c.sources[0]))}, ${esc(SOURCE[c.sources[0]].venue)}. The finding opens after you answer.</small>`}</div><button class="btn btn-quiet" data-play="${esc(c.id)}">Play</button></li>`).join('')}</ul></details>
      </article>` };
      // an unopened principle is one line: its name, its size, and the way in
      const one = ({ t, cs }) => `<li class="theme-row" id="theme-${esc(t.id)}"><h2>${esc(t.title)}</h2><span class="theme-n">${cs.length} decisions</span><button class="btn btn-line" data-theme-round="${esc(t.id)}">Play these ${cs.length}</button></li>`;
      return (opened.some(x => x.seen < 3) ? '<p class="lib-note">Your score on a principle appears after three calls on it, as in your record.</p>' : '') + opened.map(full).join('') + (closed.length ? `<section class="theme-closed"><h2 class="theme-closed-h">${opened.length ? 'Not opened yet' : 'Principles open after your first call on them'}</h2><ul class="theme-rows">${closed.map(one).join('')}</ul></section>` : '');
    })()}</section>`;
}

// Pooled skill above guessing: (mean score - mean chance level) / (1 - mean chance level), on first tries only.
function pooledSkill(xs) { if (!xs.length) return null; const raw = xs.reduce((a, r) => a + r.score, 0) / xs.length, base = xs.reduce((a, r) => a + (typeof r.base === 'number' ? r.base : S.baseline(BY_ID[r.id])), 0) / xs.length; return Math.max(-100, pct(base >= 1 ? 0 : (raw - base) / (1 - base))) }   // never below the per-call floor of −100, so the headline stays on the scale of the list (review 56, m-7)
const firstTries = () => { const seen = new Set(); return records.filter(r => BY_ID[r.id] && !seen.has(r.id) && seen.add(r.id)) };

// ----- record -----
function record() {
  // Lifetime figures count the first try at each decision only, so replays with the answer known do not inflate them.
  const seen = new Set(), all = records.filter(r => BY_ID[r.id] && !seen.has(r.id) && seen.add(r.id)), last = st.session.length ? st.session : records.filter(r => BY_ID[r.id]).slice(-12);
  const cal = S.calibration(all.map(r => S.toCalibrationRecord(BY_ID[r.id], r)));
  // Headline figures are skill above guessing, so formats with different chance levels compare fairly.
  // Pooled: (mean score - mean chance level) / (1 - mean chance level), so one confident miss cannot swamp a set of good calls.
  const avg = pooledSkill;
  const meanScore = avg(all);
  // How the headline moved, call by call (pooled skill over the calls so far), so the big number has a history.
  const series = all.slice(-40).map((_, k, xs) => avg(xs.slice(0, k + 1)));
  const spark = series.length < 3 ? '' : (() => { const W = 220, H = 56, lo = Math.min(-100, ...series), hi = 100, x = k => 4 + k * (W - 8) / (series.length - 1), y = v => 4 + (hi - v) / (hi - lo) * (H - 8);
    return `<svg class="spark" viewBox="0 0 ${W + 58} ${H}" role="img" aria-label="Skill after each of your last ${series.length} calls, from ${series[0]} to ${series[series.length - 1]}"><line x1="4" x2="${W - 4}" y1="${y(0)}" y2="${y(0)}" stroke="#9aa6b6" stroke-dasharray="3 4"/><text x="${W + 2}" y="${y(0) + (Math.abs(series[series.length - 1]) < 25 ? 16 : 4)}" font-size="12" fill="#56617a">guessing</text><polyline fill="none" stroke="#2f54eb" stroke-width="2.5" stroke-linejoin="round" points="${series.map((v, k) => x(k) + ',' + y(v)).join(' ')}"/><circle cx="${x(series.length - 1)}" cy="${y(series[series.length - 1])}" r="4.5" fill="#2f54eb"/></svg>` })();
  const sess = st.session.length ? avg(st.session.filter(r => BY_ID[r.id])) : null;
  const byTrack = TRACKS.map(t => { const x = all.filter(r => BY_ID[r.id].track === t); return [t, x.length, avg(x)] });
  let summary = '';
  if (st.session.length) {
    const worst = st.session.reduce((a, r) => r.score < a.score ? r : a), best = st.session.reduce((a, r) => r.score > a.score ? r : a);
    const sc = S.calibration(st.session.map(r => S.toCalibrationRecord(BY_ID[r.id], r)));
    summary = `<div class="summary">${best.score > worst.score ? `<div class="panel lesson-card"><h2 class="card-h">Best call: ${esc(best.title || BY_ID[best.id].title)}</h2><p>${esc(best.answerTitle || BY_ID[best.id].answerTitle)}. Score ${mn(pct(best.score))}.</p></div>` : ''}<div class="panel lesson-card"><h2 class="card-h">Biggest surprise: ${esc(worst.title || BY_ID[worst.id].title)}</h2><p>${esc(worst.answerTitle || BY_ID[worst.id].answerTitle)}. ${esc(worst.implication || BY_ID[worst.id].implication)}</p><button class="link-btn" data-play="${esc(worst.id)}">Play it again</button></div></div>`;
  }
  const played = byTrack.filter(t => t[1]);
  const weakRows = byTrack.filter(t => t[1] >= 2 && ALL.some(c => c.track === t[0])), weak = weakRows.length >= 2 ? weakRows.reduce((a, b) => b[2] < a[2] ? b : a)[0] : '';   // round 4: the next round can aim at the area where skill is lowest, with two calls or more there and at least one other area to compare against
  const gapLine = cal.overconfidence === null ? '' : cal.overconfidence > 3 ? `${Math.round(cal.overconfidence)} points more confident than accurate` : cal.overconfidence < -3 ? `${Math.round(-cal.overconfidence)} points less confident than accurate` : 'Confidence matches accuracy';
  if (!all.length && !st.session.length) return `<section class="rec-head wrap"><h1>Your record</h1><p class="hero-lede">Nothing here yet. Your skill score, your calibration and every call you make appear after your first decision.</p><div class="tools"><button class="btn btn-solid btn-lg" data-act="replay">Play a round</button></div></section>`;
  return `<section class="rec-head wrap"><h1>${st.session.length ? 'Round complete' : 'Your record'}</h1>
    <div class="score-strip"><div class="score-big"><div class="score-row"><b class="num">${typeof (sess ?? meanScore) === 'number' ? mn(sess ?? meanScore).replace(/^\u2212/, '<span class="neg">\u2212</span>') : '–'}</b><span class="score-unit">skill points<br>versus guessing</span>${sess === null ? spark : ''}</div><span>${sess !== null ? `Skill this round, ${st.session.length} call${st.session.length === 1 ? '' : 's'}` : `Skill over ${all.length} call${all.length === 1 ? '' : 's'}`}${(sess !== null ? st.session.length : all.length) < 5 ? ' (a few calls swing it widely)' : ''}: 0 is guessing, 100 is perfect, and a confident miss can fall below 0, down to −100.</span></div>
${sess !== null ? `<dl class="score-meta"><div><dt>Decisions played on this device</dt><dd class="num">${all.length}</dd></div></dl>` : ''}</div>
    ${summary}</section>
    <section class="wrap"><div class="rec-grid${all.length < 8 ? ' rec-stack' : ''}">
      <div class="rec-col">${cal.n >= 3 ? `<div class="panel rec-panel"><h2>${gapLine ? (/^\d/.test(gapLine) ? 'You were ' + gapLine : gapLine) : 'Calibration'}</h2><p>How sure you said you were on forecasts and splits, against how often you were right. Dots on the diagonal mean your confidence can be trusted.</p>${calPlot(cal)}</div>` : ''}${played.length > 1 ? `<div class="panel rec-panel"><h2>By area</h2><ul class="hist">${played.map(([t, n, sc]) => `<li><span>${esc(t)}<br><small>${n} call${n === 1 ? '' : 's'}</small></span><span class="num">${n < 3 ? '<small>Score shows after 3 calls</small>' : `${mn(sc)}<span class="bar-score"><b class="zero"></b><i style="${sbar(sc)}"></i></span>`}</span></li>`).join('')}</ul></div>` : ''}</div>
      <div class="rec-col"><div class="panel rec-panel"><h2>${st.session.length ? 'This round' : 'Recent calls'}</h2><p class="small">Scores per decision. The big number above subtracts what guessing earns.</p><ul class="hist">${last.length ? last.slice().reverse().map(r => { const c = BY_ID[r.id]; return `<li><span><button class="link-quiet" data-play="${esc(r.id)}">${esc(c.title)}</button><br><small>${FORMAT_NAME[r.format]}, ${esc(c.track)}</small></span><span class="num">${mn(pct(r.score))}<span class="bar-score"><b class="zero"></b><i style="${sbar(pct(r.score))}"></i></span></span></li>` }).join('') : '<li><span>No calls yet. Play a path to start your record.</span></li>'}</ul></div></div>
    </div>
    <details class="how"><summary>How scoring works</summary><p>The headline is skill above guessing: each score is rescaled so that what a no-information strategy earns on that format (a 50% forecast, a random order, an even split, a random pick, the best blind estimating strategy across all estimates, such as always answering the same number) counts as 0 and a perfect call as 100. Below it, each decision's own score works as follows. Every decision scores 0 to 100 with partial credit. An estimate earns 100 at the study's value, 50 at the edge of the shaded band and 0 at twice the band's half-width, with the credit falling evenly in between. Landing inside the band still counts as matching the study in your record and calibration. Ranks score the share of pairs in the measured order. Point splits use the same kind of rule: all points on the option that worked best earn 100, all points on a wrong option earn 0, and spreading points pays when you are unsure. Forecasts use a proper scoring rule built on the Brier score, the standard in forecasting tournaments: a confident correct call earns 100, saying 50% earns 50, and a very confident wrong call earns 0, so stating your true belief pays best. Your stated confidence does not change a decision's score. The calibration plot compares it with how often you were right (for forecasts, the probability is the statement). This is a learning record and makes no claim to be a validated assessment.</p></details>
    <div class="tools"><button class="btn btn-solid btn-lg" data-act="replay">Play another round</button>${weak ? `<button class="btn btn-quiet btn-lg" data-act="weak" data-area="${esc(weak)}">Practise ${esc(weak)}, your&nbsp;weakest&nbsp;area</button>` : ''}<span class="tool-links"><button class="link-btn" data-act="csv">Export CSV</button><button class="link-btn" data-act="json">Export JSON</button><button class="link-btn" data-act="erase">Erase this device’s record</button></span></div></section>`;
}
// Each dot's call count goes on the first side (right, left, above, below) where it touches no dot and no other label (review 27, rule 31).
function calLabels(pts, sx, sy, P, W) {
  const rad = b => 5 + Math.min(10, Math.sqrt(b.n) * 2), dots = pts.map(b => ({ x: sx(b.meanP), y: sy(b.hitRate), r: rad(b) })), placed = [];
  const hitsBox = (bx, d) => { const cx = Math.max(bx.x0, Math.min(d.x, bx.x1)), cy = Math.max(bx.y0, Math.min(d.y, bx.y1)); return (cx - d.x) ** 2 + (cy - d.y) ** 2 < (d.r + 2) ** 2 };
  const over = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
  return pts.slice().sort((a, b) => b.n - a.n).map(b => { const x = sx(b.meanP), y = sy(b.hitRate), r = rad(b), txt = `${b.n} call${b.n === 1 ? '' : 's'}`, w = txt.length * 6.6, h = 13;
    const opts = [[x + r + 4, y + 4, 'start'], [x - r - 4, y + 4, 'end'], [x, y - r - 5, 'middle'], [x, y + r + 13, 'middle']].map(([tx, ty, a]) => ({ tx, ty, a, bx: { x0: a === 'start' ? tx : a === 'end' ? tx - w : tx - w / 2, x1: a === 'start' ? tx + w : a === 'end' ? tx : tx + w / 2, y0: ty - h + 2, y1: ty + 2 } }));
    const diag = bx => [0, .25, .5, .75, 1].some(t => { const X = bx.x0 + (bx.x1 - bx.x0) * t, Y = sy((X - sx(0)) / (sx(100) - sx(0)) * 100); return Y > bx.y0 - 2 && Y < bx.y1 + 2 });   // the diagonal is an obstacle too (review 31, m7)
    const cost = o => (o.bx.x0 > P + 2 && o.bx.x1 < W - 2 && o.bx.y0 > 2 && o.bx.y1 < W - P - 2 ? 0 : 100) + 10 * dots.filter(d => hitsBox(o.bx, d)).length + 5 * placed.filter(q => over(q, o.bx)).length + 4 * diag(o.bx);
    const o = opts.reduce((m, x) => cost(x) < cost(m) ? x : m); placed.push(o.bx);
    return `<text x="${o.tx}" y="${o.ty}" font-size="12" fill="#36425e" text-anchor="${o.a}">${txt}</text>` }).join('');
}
function calPlot(cal) {
  const W = 320, P = 34, M = 16, sx = v => P + M + v / 100 * (W - P - 22 - M), sy = v => W - P - M - v / 100 * (W - P - 22 - M);   // M keeps the largest dot off the axis labels
  const pts = cal.bins.filter(b => b.n);
  return `<svg viewBox="0 0 ${W} ${W}" role="img" aria-label="Calibration plot: ${pts.map(b => `stated ${Math.round(b.meanP)}%, right ${Math.round(b.hitRate)}% over ${b.n} calls`).join('. ') || 'no data yet'}" style="max-width:420px;width:100%;display:block;margin:0 auto">
    <path d="M${P} 22 V${W - P} H${W - 22}" fill="none" stroke="#cbd3dd"/>
    ${[0, 25, 50, 75, 100].map(v => `<text x="${sx(v)}" y="${W - P + 15}" font-size="12" text-anchor="middle" fill="#56617a">${v}</text><text x="${P - 6}" y="${sy(v) + 3}" font-size="12" text-anchor="end" fill="#56617a">${v}</text>`).join('')}
    <line x1="${sx(0)}" y1="${sy(0)}" x2="${sx(100)}" y2="${sy(100)}" stroke="#9aa6b6" stroke-dasharray="4 4"/><text x="${sx(8)}" y="${sy(8) - 7}" font-size="12" fill="#56617a" text-anchor="start" stroke="#eceff3" stroke-width="4" paint-order="stroke" transform="rotate(-45 ${sx(8)} ${sy(8) - 7})">as sure as right</text>
    ${pts.map(b => { const r = 5 + Math.min(10, Math.sqrt(b.n) * 2); return `<circle cx="${sx(b.meanP)}" cy="${sy(b.hitRate)}" r="${r}" fill="#2f54eb" fill-opacity=".85" stroke="#fff" stroke-width="2"/>` }).join('')}${calLabels(pts, sx, sy, P, W)}
    <text x="${(W + P) / 2}" y="${W - 4}" font-size="12" text-anchor="middle" fill="#36425e">Stated confidence (%)</text>
    <text x="10" y="${(W - P) / 2}" font-size="12" text-anchor="middle" fill="#36425e" transform="rotate(-90 10 ${(W - P) / 2})">Share right (%)</text></svg><p class="small cal-cap">${pts.length ? '' : 'Points appear after your first calls.'}</p>`;
}

// ----- modals -----
let lastFocus = null;
function modal(html, label) {
  lastFocus = document.activeElement;
  qs('#overlay').innerHTML = `<div class="modal-back" data-close="1"><div class="modal" role="dialog" aria-modal="true" aria-label="${esc(label)}"><button class="close" data-close="1" aria-label="Close">×</button>${html}</div></div>`;
  qs('#overlay .close').focus();
}
function closeModal() { if (!qs('#overlay').innerHTML) return; qs('#overlay').innerHTML = ''; lastFocus && lastFocus.focus && lastFocus.focus() }
// A paper's title often states its finding, so it shows once every decision built on the paper has been played.
function paperTitle(s) { const used = ALL.filter(c => c.sources.includes(s.id)); return s.title && used.every(c => records.some(r => r.id === c.id)) ? s.title : null }
function sourceModal(id) {
  const s = SOURCE[id]; if (!s) return; const v = s.verification || {}; const used = ALL.filter(c => c.sources.includes(id));
  modal(`<h2>${esc(paperTitle(s) || `${s.authors} (${s.year})`)}</h2>${paperTitle(s) ? '' : '<p class="small">The paper’s title appears once you have played every decision built on it, because titles often state the finding.</p>'}<p><strong>${esc(s.authors)}</strong> (${s.year}). <i>${esc(s.venue)}</i>${s.volume ? `, ${esc(s.volume)}` : ''}${s.pages ? `, ${esc(s.pages)}` : ''}.</p>
    ${s.takeaway && used.every(c => records.some(r => r.id === c.id)) ? `<p><strong>What the lab uses.</strong> ${esc(s.takeaway)}</p>` : `<p>The paper’s finding appears here once you have played ${used.length > 1 ? 'every decision' : 'the decision'} built on it.</p>`}
    <p><strong>How it was checked.</strong> ${esc(srcStatus(s)[0])}${v.checked ? ' on ' + esc(v.checked) : ''}. Metadata matched against the DOI registry.${v.note ? ' ' + esc(v.note) : ''}</p>
    ${used.length ? `<p><strong>Decisions built on it:</strong> ${used.map(c => `<button class="link-btn" data-play="${esc(c.id)}">${esc(c.title)}</button>`).join(', ')}.</p>` : ''}
    ${s.url ? `<p><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">Open the article (DOI ${esc(s.doi)})</a></p>` : '<p class="small">The link to the article appears once you have played the decision.</p>'}`, 'Source details');
}
function methodsModal() {
  const live = Object.values(SOURCE).filter(isLive), q = Object.values(SOURCE).filter(s => !isLive(s));
  modal(`<h2>Research standard</h2>
    <p>Scored answers come only from peer-reviewed journal articles or scholarly books. Each source was matched against the DOI registry, and every number used in a decision was checked against the published abstract or full text. ${live.length} sources passed${q.length ? `. ${q.length} are held back until their claims can be checked` : ''}.</p>
    <p>Scenarios are teaching adaptations written for managers. They describe the study design accurately but do not replicate it. Charts appear only where the study reported the values shown.</p>
    <p>A single study is evidence about one population, task and time. Each decision states the population, task and setting the evidence comes from.</p>
    <p>Original concept by Dr. Eugen Dimant, University of Pennsylvania (<a href="https://eugendimant.github.io" target="_blank" rel="noopener">eugendimant.github.io</a>, <a href="mailto:edimant@sas.upenn.edu">edimant@sas.upenn.edu</a>). A teaching tool that makes no claim to be a validated assessment.</p>`, 'Research standard');
}

// ----- export -----
async function download(name, text, mime) {   // inside a claude.ai page the viewer's own save dialog; elsewhere a plain browser download
  try { const d = window.claude && window.claude.use ? await window.claude.use('downloads') : null; if (d) { try { await d.save({ filename: name, data: text }) } catch (e) { if (e && e.code !== 'declined') notice('That file cannot be saved here.') } return } } catch { }
  const b = new Blob([text], { type: mime }); const u = URL.createObjectURL(b); const a = document.createElement('a'); a.href = u; a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 4000) }
// One page to keep from a class: the four closing questions, and each finding beside the person's own answer, with a link to the paper
function classSaid(r) {   // a wrong call on a claim names the claim, since the finding above it is worded the other way round
  const claim = ((BY_ID[r.id] || {}).forecast || {}).claim, t = x => String(x).replace(/[.\s]+$/, '');
  return r.correct ? 'You had it right.' : !r.said ? '' : claim ? r.response === 50 ? 'You were unsure.' : `You said ${r.response > 50 ? 'true' : 'false'}: “${esc(claim)}”` : `You said: ${esc(t(r.said))}.`;
}
const ownNote = () => String((st.room || {}).note || '').replace(/\s+/g, ' ').trim();
function classPage() {
  const mine = [...new Map(records.filter(r => r.room === (st.room || {}).code).map(r => [r.id, r])).values()], own = BANK.challenges.find(c => c.own), pick = ((st.room || {}).answers || {})[own.id], keep = own.keep || {};
  const all = (st.room || {}).mine || {}, mir = all.mirror, had = r => { const x = (all.right || {})[r.id]; return x && x[1] ? ` ${x[0]} of ${x[1]} in the room had it right.` : '' };
  const use = r => { const c = BY_ID[r.id] || {}; return (c.stage || {}).takeaway || (typeof c.keep === 'string' ? c.keep : '') };
  return `<!doctype html><html lang="en-GB"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>What a fix tells people shapes what they do</title>
<style>body{margin:0 auto;padding:44px 24px;max-width:1040px;font:17px/1.45 Arial,sans-serif;color:#111}h1{font-size:32px;line-height:1.2;margin:0 0 6px}h2{font-size:21px;line-height:1.25;margin:32px 0 10px}p{margin:0 0 10px}.in{display:inline}strong,span,small{text-wrap:balance}ol,ul{margin:0;padding:0;list-style:none}ol,.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:18px;counter-reset:q}ol li{border-top:3px solid #111;padding-top:8px;counter-increment:q}ol li::before{content:counter(q);display:block;font-size:30px;line-height:1.2;font-weight:700}ol strong{display:block}ol li.mine{border-color:#c98a00}ol li.mine::before{color:#a06d00}.two{grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}.two strong{display:block}.two>*{border-top:1px solid #ccc;padding-top:10px;margin:0}ul{border-bottom:1px solid #ccc}ul li{border-top:1px solid #ccc;padding:10px 0;break-inside:avoid;display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:2px 18px}small{display:block;font-size:14px;color:#555}a{color:inherit}@media print{body{padding:0;font-size:11.5px}h1{font-size:22px}h2{font-size:14px;margin:14px 0 5px}ol{grid-template-columns:repeat(4,1fr)}.two,ul li{grid-template-columns:1fr 1fr}ol li::before{font-size:18px}ul li{padding:5px 0}.two>*{padding-top:5px}small{font-size:9.5px}}</style>
<h1>What a fix tells people shapes what they do</h1><p><a href="https://eugendimant.github.io/">Dr. Eugen Dimant</a>, <a href="mailto:edimant@sas.upenn.edu">edimant@sas.upenn.edu</a></p>
<h2>${esc(own.implication)}</h2>${ownNote() ? `<p>Your fix: <strong>${esc(ownNote())}</strong></p>` : ''}<ol>${own.options.map((o, i) => `<li${i === pick ? ' class="mine"' : ''}><strong>${esc(o)}</strong><small>${esc((keep.notes || [])[i] || '')}${i === pick ? ' You chose to ask this one first.' : ''}</small></li>`).join('')}</ol>
${mir && BY_ID[mir.id] ? `<h2>This room about itself</h2><p>${esc(BY_ID[mir.id].question)} <strong class="in">${mir.yes}% of the room said yes.</strong>${mir.guess == null ? '' : ` You guessed ${mir.guess}%.`}</p>` : ''}
${keep.design ? `<h2>In your intervention design</h2><div class="two">${keep.design.map(([k, t]) => `<p><strong>${esc(k)}</strong><span>${esc(t)}</span></p>`).join('')}</div>` : ''}
${mine.length ? `<h2>The findings and your answers</h2><ul>${mine.map(r => `<li><span><strong>${esc(r.answerTitle || r.title)}</strong><small>${srcHtml(BY_ID[r.id] || { sources: [] }, true).replace('Source: ', '')}</small></span><span>${esc(use(r))}<small>${classSaid(r)}${had(r)}</small></span></li>`).join('')}</ul>` : ''}
${keep.read ? `<h2>Read next</h2><div class="two">${keep.read.map(([t, who, u]) => `<p><strong><a href="${esc(u)}">${esc(t)}</a></strong><small>${esc(who)}</small></p>`).join('')}</div>` : ''}</html>`;
}
// The same questions once more in four weeks: a calendar entry with the person's own fix and the question they picked
function classReminder() {
  const own = BANK.challenges.find(c => c.own), pick = ((st.room || {}).answers || {})[own.id], day = k => { const d = new Date(); d.setDate(d.getDate() + k); return `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, '0')}${String(d.getDate()).padStart(2, '0')}` };
  const t = x => String(x).replace(/[\\;,]/g, '\\$&').replace(/\n/g, '\\n'), fold = l => { const out = []; let s = '', n = 0; for (const ch of l) { const b = new TextEncoder().encode(ch).length; if (n + b > 73) { out.push(s); s = ' '; n = 1 } s += ch; n += b } return [...out, s].join('\r\n') };
  const text = [ownNote() ? 'Your fix: ' + ownNote() : '', pick == null ? '' : 'You will ask first: ' + own.options[pick], own.implication, ...own.options.map((o, i) => `${i + 1}. ${o}`), 'https://eugendimant.github.io/'].filter(Boolean).join('\n');
  return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//The Human Variable//EN', 'BEGIN:VEVENT', `UID:${Date.now()}-${Math.random().toString(36).slice(2)}@human-variable`, `DTSTAMP:${new Date().toISOString().replace(/[-:]|\.\d+/g, '')}`, `DTSTART;VALUE=DATE:${day(28)}`, `DTEND;VALUE=DATE:${day(29)}`, 'SUMMARY:' + t(ownNote() ? `What does it tell people? ${ownNote()}` : 'What does your next fix tell people?'), 'DESCRIPTION:' + t(text), 'TRANSP:TRANSPARENT', 'BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:' + t('What does it tell people?'), 'TRIGGER:PT9H', 'END:VALARM', 'END:VEVENT', 'END:VCALENDAR'].map(fold).join('\r\n') + '\r\n';
}
function csvCell(x) { const s = String(x ?? '').replace(/^[=+@\-\t\r]/, m => "'" + m); return '"' + s.replace(/"/g, '""') + '"' }
function exportCSV() { const head = ['decision_id', 'title', 'area', 'format', 'score_0_100', 'correct', 'confidence', 'response', 'utc_time', 'seed', 'field_note']; const rows = records.map(r => [r.id, BY_ID[r.id].title, BY_ID[r.id].track, r.format, pct(r.score), r.correct ? 1 : 0, r.confidence ?? '', JSON.stringify(r.response), r.at, r.seed, notes[r.id] || ''].map(csvCell).join(',')); download('human-variable-record.csv', [head.join(','), ...rows].join('\n'), 'text/csv;charset=utf-8') }


// ----- live class (room mode) -----
function roomHeaders(json) { const h = { 'X-Client-Id': clientId() }; if (json) h['Content-Type'] = 'application/json'; if (st.room && st.room.token && !json) h['X-Room-Token'] = st.room.token; return h }   // the poll carries the participant's token so the results can hand back their own average, computed on the server
// The class has two public addresses. After two polls without an answer the page asks the class at the next one and stays there; nothing on the screen changes
const roomURL = path => ((st.room && st.room.base) || '') + '/api/rooms/' + path;
function roomNext(R) {   // every second try goes to the newest address, however many old ones the page knows
  const L = R.links || [], at = R.base || location.origin; if (!L.length) return;
  if (R.best && at !== R.best) { R.turn = at; R.base = R.best } else R.base = L[(L.indexOf(R.best ? R.turn || at : at) + 1) % L.length];
  if (R.base === location.origin) R.base = '';
}
// The laptop at the front was restarted: every known address is dead. The new one will lie under the class code on the board where the short address looks too (shortlink.py, launcher/go.html), so the page finds it by itself and stays the same participant.
// The page asks once and keeps the line open, so the new address arrives the moment it exists. The board takes 60 requests at once and then one every five seconds from a whole campus: a full room asking again and again would lock itself out
async function roomWatch(R) {
  const stop = R.watch = new AbortController(), enc = new TextEncoder(); let quiet, buf = '';
  try {
    const k = new Uint8Array(await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: enc.encode('thv-go-1'), iterations: 100000 }, await crypto.subtle.importKey('raw', enc.encode(R.code), 'PBKDF2', false, ['deriveBits']), 768));
    const key = b => crypto.subtle.importKey('raw', b, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']), sign = async (q, d) => new Uint8Array(await crypto.subtle.sign('HMAC', q, d)), seal = await key(k.slice(32, 64)), mac = await key(k.slice(64));
    const open = async line => {
      let raw; try { raw = Uint8Array.from(atob(JSON.parse(line).message.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0)) } catch { return [] }
      const want = await sign(mac, raw.slice(16)); if (raw.length < 33 || raw.slice(0, 16).some((b, i) => b !== want[i])) return [];
      const body = raw.slice(32); for (let i = 0; i * 32 < body.length; i++) { const pad = await sign(seal, new Uint8Array([...raw.slice(16, 32), i])); for (let j = 0; j < 32 && i * 32 + j < body.length; j++) body[i * 32 + j] ^= pad[j] }
      return new TextDecoder().decode(body).split(' ').filter(h => /^[a-z0-9-]+\.trycloudflare\.com$/.test(h)).map(h => 'https://' + h);
    };
    const alive = () => { clearTimeout(quiet); quiet = setTimeout(() => stop.abort(), 100000) }; alive();   // the board says every 45 seconds that the line still stands
    const r = await fetch('https://ntfy.sh/thv' + [...k.slice(0, 16)].map(x => x.toString(16).padStart(2, '0')).join('') + '/json?since=12h' + (R.full ? '&poll=1' : ''), { cache: 'no-store', signal: stop.signal });
    R.full = r.status === 429; if (!r.ok) throw Error('board ' + r.status);   // 30 open lines for one campus: whoever finds them taken asks now and then instead
    for (const rd = r.body.getReader(), dec = new TextDecoder(); ;) {
      const { value, done } = await rd.read(); alive(); if (st.room !== R) { stop.abort(); break } buf += done ? '\n' : dec.decode(value, { stream: true });
      const lines = buf.split('\n'); buf = lines.pop();
      for (const l of lines.reverse()) {   // the newest message counts
        const L = await open(l); if (!L.length) continue;
        if (st.room === R && R.misses && L[0] !== R.best) { R.links = [...new Set([...L, ...(R.links || [])])].slice(0, 6); R.base = R.best = L[0]; if (!R.busy) { clearTimeout(R.timer); R.timer = setTimeout(roomPoll, 1500 * Math.random()) } }
        break;
      }
      if (done) break;
    }
  } catch { }
  clearTimeout(quiet); if (R.watch === stop) R.watch = null; R.ask = Date.now() + 20000 + 15000 * Math.random();
}
function roomLost(R) {   // never by the whole room in the same second, and not for a short hiccup
  if (!R.links || R.watch || Date.now() < (R.ask || 0)) return;
  if (!R.ask) { R.ask = Date.now() + 4000 + 8000 * Math.random(); return }
  roomWatch(R);
}
async function roomName(name) {   // set or clear the name on the room's results; the server cleans it (length, control characters)
  const R = st.room; if (!R) return;
  try { const r = await fetch(roomURL(`${R.code}/name`), { method: 'POST', headers: roomHeaders(true), body: JSON.stringify({ token: R.token, name: String(name || '').slice(0, 64) }) }); const d = await r.json(); if (!r.ok) throw Error(d.error || 'The name was not saved.');
    R.name = d.name; sessionStorage.setItem('thv:room:' + R.code + ':name', d.name); render(); notice(d.name ? `Saved. The room’s results show you as ${d.name}.` : 'Saved. The room’s results show your participant number.') }
  catch (e) { notice(e.message || 'The name was not saved. Try again.') }
}
// A laptop that closed its tab and opens the link again is the same participant (loop 9). The live tab writes its token and a last-seen time to this browser
// at every poll. A tab that finds no token of its own adopts that record when the room code matches and either the tab that wrote it has said it is closing
// (pagehide sets `closed`, loop 13: a quick reopen is then the same person at once and no ghost participant is left behind) or the writer has been silent for
// 20 seconds. A second tab opened beside a live one finds no `closed` flag and a fresh time, so it still joins as its own participant, and a stale record never outlives six hours.
const ROOM_REJOIN_QUIET_MS = 20000, ROOM_REJOIN_MAX_MS = 6 * 3600 * 1000;
function roomSeen(R) { if (R && R.token) store.set('room-last', { code: R.code, token: R.token, number: R.number, name: R.name || '', seen: Date.now() }) }
function roomAdopt(code) {
  const m = store.get('room-last', null), age = m ? Date.now() - m.seen : 0;
  if (!m || m.code !== code || typeof m.token !== 'string' || !((m.closed || age > ROOM_REJOIN_QUIET_MS) && age < ROOM_REJOIN_MAX_MS)) return null;
  try { sessionStorage.setItem('thv:room:' + code, m.token); sessionStorage.setItem('thv:room:' + code + ':n', m.number ?? ''); sessionStorage.setItem('thv:room:' + code + ':name', m.name || '') } catch { }
  store.set('room-last', { code: m.code, token: m.token, number: m.number, name: m.name || '', seen: Date.now() })   // taken: a second tab opened a moment later is a new participant, not a second copy of this one
  return m.token;
}
addEventListener('pagehide', () => {   // this tab is going away: its participant can be taken over at once. A reload keeps its own token in sessionStorage, so it never reads this flag
  const R = st.room; if (!R || !R.token) return;
  const m = store.get('room-last', null); if (m && m.code === R.code && m.token === R.token) store.set('room-last', { ...m, closed: true });
});
addEventListener('pageshow', e => { if (e.persisted && st.room) roomSeen(st.room) });   // a page restored from the back-forward cache is live again
async function roomJoin(code, name = '') {
  code = String(code || '').trim().toUpperCase().replace(/[^A-Z2-9]/g, '').slice(0, 8);
  if (code.length < 4) { notice('Enter the code shown on the instructor screen.'); return }
  if (!location.protocol.startsWith('http')) { notice('Live classes need the hosted version of the lab. Ask your instructor for the link.'); return }
  try {
    let tok = sessionStorage.getItem('thv:room:' + code) || roomAdopt(code);
    if (!tok) {
      let r, d;
      for (let i = 0; i < 6; i++) {   // a whole class joining at once: wait and retry when the server asks
        r = await fetch(`/api/rooms/${code}/join`, { method: 'POST', headers: roomHeaders(true), body: JSON.stringify({ name: String(name || '').slice(0, 64) }) }); d = await r.json();
        if (r.status !== 429) break; await new Promise(res => setTimeout(res, 1500 + Math.random() * 2000));
      }
      if (!r.ok) throw Error(d.error || 'Could not join'); tok = d.token; sessionStorage.setItem('thv:room:' + code, tok); sessionStorage.setItem('thv:room:' + code + ':n', d.number); sessionStorage.setItem('thv:room:' + code + ':name', d.name || ''); setEdition(d.edition);
    }
    st.seed = hash(code) >>> 0;
    st.room = { code, token: tok, number: sessionStorage.getItem('thv:room:' + code + ':n'), name: sessionStorage.getItem('thv:room:' + code + ':name') || '', phase: 'lobby', challenge: null, etag: '', agg: null, misses: 0 };
    st.view = 'play'; st.deck = []; closeModal(); render(true); roomPoll();
    if (name && String(name).trim() && !st.room.name) roomName(name);   // rejoining from this tab with a name typed: set it on the stored participant
  } catch (e) { modal(`<h2>You are not in the room yet</h2><p>${esc(e.message)}</p><p>Ask your instructor to reopen joining or check the code, then open the room link again.</p><button class="btn btn-solid" data-close="1">Close</button>`, 'Could not join the room') }   // stays until closed, unlike a toast
}
async function roomPoll() {
  if (!st.room) return; const R = st.room, asked = R.base || ''; let moved = false; R.busy = true;
  try {
    const r = await fetch(roomURL(`${R.code}?v=${encodeURIComponent(R.etag)}`), { headers: roomHeaders(), signal: AbortSignal.timeout ? AbortSignal.timeout(8000) : undefined });
    if (r.status === 404 && /json/.test(r.headers.get('content-type') || '')) { st.room = null; st.view = 'home'; render(true); modal('<h2>This live session has ended</h2><p>Your instructor ended the session. Your answers stay in your record on this device.</p><button class="btn btn-solid" data-close="1">Close</button>', 'Session ended'); return }   // a dialog, so the end is not missed
    if (!r.ok) throw Error('poll ' + r.status);   // a 429 or error body is not class state: keep the current card and answer
    const d = await r.json(); roomSeen(R); if (R.misses) { const rc = qs('#room-conn'); if (rc) rc.textContent = EDITION ? '' : 'Room ' + R.code; R.misses = 0; const live = qs('#room-live'); if (live) live.textContent = roomLine() } R.misses = 0; R.ask = 0; R.best = ''; if (R.watch) R.watch.abort();   // the question screen says when the phone lost the class (review 35, m10)
    if (d.links) R.links = d.links;
    if (!d.same && d.phase) {
      const changed = d.challenge !== R.challenge, phaseChanged = d.phase !== R.phase;
      const newEdition = !!(d.edition && !EDITION); if (newEdition) setEdition(d.edition);
      R.mine = d.mine || R.mine || null;
      R.etag = d.etag; R.phase = d.phase; R.agg = d.aggregate || null; R.participants = d.participants; R.responses = d.responses; R.title = d.title;
      if (d.evidence && BY_ID[d.evidence.id]) Object.assign(BY_ID[d.evidence.id], d.evidence);
      if (changed && d.challenge && BY_ID[d.challenge]) { R.challenge = d.challenge; st.view = 'play'; st.deck = [BY_ID[d.challenge]]; st.i = 0; st.pending = null; resetCard(); render(true) }
      else if (phaseChanged || d.phase === 'revealed') {
        R.challenge = d.challenge; st.view = 'play';
        const c = card();
        if (d.phase === 'revealed' && c && st.pending && c.answerTitle && !answered().some(r => r.id === c.id && r.room === R.code)) { finalize(c, st.pending.response, st.pending.confidence, R.code); st.pending = null }
        render(phaseChanged);
      }
      else if (newEdition && st.view === 'play') render();   // a reloaded phone learns the edition on its first poll: the scoring line is written again (council loop 4)
      else { const live = qs('#room-live'); if (live) live.textContent = roomLine() }
    }
    adoptStored(d, R);
    const f = R.failed;   // a stranded answer: checked on every good poll, including an unchanged room (audit 49, M2)
    if (f && (R.challenge !== f.cid || R.phase === 'revealed')) { R.failed = null; if (st.view === 'play') render() }   // the class moved on: never file it under another decision (audit 49, M1)
    else if (f && !R.resending && R.phase === 'open' && Date.now() >= f.next && f.tries < 10) { R.resending = true; roomSubmit(f.c, f.rec, true).finally(() => { if (st.room) st.room.resending = false }) }
  } catch { R.misses++; if (R.misses > 1) { moved = (R.base || '') !== asked; if (!moved) roomNext(R); roomLost(R) } if (R.misses === 1) { const live = qs('#room-live'); if (live) live.textContent = 'Reconnecting…'; const rc = qs('#room-conn'); if (rc) rc.textContent = 'Reconnecting…' } }   // announced once, not on every failed poll (audit 49, m3)
  R.busy = false; clearTimeout(R.timer); R.timer = setTimeout(roomPoll, moved ? 300 : document.hidden ? 6000 : Math.min(8000, 2000 * (1 + R.misses)));
}
function roomHead() { const m = st.room.mine; return m && m.answered ? `You got <span class="nw"><b>${m.matched}</b> of ${m.answered}</span> right.` : 'The room’s results are on the screen at the front.' }
function roomMine() {   // the participant's own record in this room: the average the server computed once from the raw totals, the same integer the screen at the front shows (council loop 4)
  const R = st.room, mine = [...new Map(records.filter(r => r.room === R.code).map(r => [r.id, r])).values()], m = R.mine;   // from the saved record, one per decision, so a reload keeps the list
  const n = m ? m.answered : mine.length, partial = !!m && mine.length < n;   // the rows and the biggest miss come from records saved in this browser: with fewer of them than the server counted, the list and the miss would be drawn from part of the answers, so they are left out (loop 15)
  if (!n) return '<p class="scene"></p>';
  const avg = m ? m.average : Math.round(mine.reduce((a, r) => a + pct(r.score), 0) / mine.length), hits = m ? m.matched : mine.filter(r => r.correct).length;
  const s = EDITION && m && m.sure, times = k => k === 1 ? 'once' : k === 2 ? 'twice' : k + ' times', [n0, k0, from] = s || [];   // the insight that the screen at the front shows for the room, for this person alone
  const felt = n0 ? `<p class="scene felt">You felt at least ${from}% sure <b>${times(n0)}</b> and were <b>${n0 === 1 ? k0 ? 'right' : 'wrong' : k0 === n0 ? 'right every time' : k0 ? 'right ' + times(k0) : 'wrong every time'}</b>.</p>` : '';
  return `${felt}<p class="scene">Your average score was <strong class="num">${avg}</strong> out of 100.${m && m.room != null ? ` The room’s was ${m.room}.` : ''}${m ? '' : ` You matched the study on ${hits} of ${n}.`}</p>${partial || felt ? '' : biggestMiss(mine)}
    ${partial ? '' : EDITION ? `<ul class="hist room-mine rm-found">${mine.map(r => `<li${r.correct ? ' class="hit"' : ''}><strong>${esc(r.answerTitle || r.title)}</strong><span>${classSaid(r)}</span></li>`).join('')}</ul>` : `<ul class="hist room-mine">${mine.map(r => `<li${r.correct ? ' class="hit"' : ''}><span>${esc(r.title || (BY_ID[r.id] || {}).title || r.id)}</span><span class="num">${pct(r.score)}</span></li>`).join('')}</ul>`}`;
}
// What a person answered and what the study found, in words, for the "biggest miss" line. Taken while the evidence is loaded (at reveal) and stored on the record, because the served bank carries no answers before.
function answerWords(c, r) {
  const o = i => c.options && c.options[i], list = xs => xs.length > 1 ? xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1] : xs[0];
  switch (c.format) {
    case 'estimate': { const u = c.estimate.unit ?? '%'; return typeof r === 'number' ? { said: `${mn(r)}${u}`, found: `${mn(c.estimate.target)}${u}`, dist: Math.abs(r - c.estimate.target) / Math.max(1e-9, c.estimate.max - c.estimate.min) } : null }
    case 'forecast': return typeof r === 'number' ? { said: r === 50 ? '50%, unsure' : `${r > 50 ? 'True' : 'False'}, ${Math.max(r, 100 - r)}% sure`, found: c.forecast.truth ? 'True' : 'False', dist: Math.abs(r - (c.forecast.truth ? 100 : 0)) / 100 } : null;
    case 'choice': case 'causal': return Number.isInteger(r) && o(r) ? { said: o(r), found: o(c.answer), dist: 1 } : null;
    case 'multi': return Array.isArray(r) && r.every(i => o(i)) ? { said: list(r.map(o)), found: list(c.multiAnswers.map(o)), dist: 1 - S.score(c, r).score } : null;
    case 'rank': return Array.isArray(r) && r.every(i => o(i)) ? { ...(r[0] === c.rankAnswer[0] ? { said: r.map(o).join(', then '), found: c.rankAnswer.map(o).join(', then ') } : { said: `${o(r[0])} first`, found: `${o(c.rankAnswer[0])} first` }), dist: 1 - S.score(c, r).score } : null;
    case 'allocate': { if (!Array.isArray(r) || !c.allocate) return null; const top = r.indexOf(Math.max(...r)), best = c.allocate.best || [c.allocate.values.indexOf(Math.max(...c.allocate.values))]; return { said: `most points on ${o(top)}`, found: `${list(best.map(o))} worked best`, dist: 1 - S.score(c, r).score } }
    default: return null;
  }
}
// One personal line above the list, from the person's own lowest score: what they said and what the study found (council loop 5). Nothing when their lowest score still matched the evidence.
function biggestMiss(recs) {
  let low = null;
  for (const r of recs) if (r.said && r.found && !r.correct && (!low || r.score < low.score || (r.score === low.score && (r.dist || 0) > (low.dist || 0)))) low = r;   // equal scores (several at 0): the largest miss by distance, never just the first zero (loop 14)
  if (!low) return '';
  const end = t => String(t).replace(/[.\s]+$/, ''), title = String(low.title || (BY_ID[low.id] || {}).title || '');
  const put = t => (end(t).match(/^(.+) first$/) || [])[1], [a, b] = [put(low.said), put(low.found)];   // a ranking: what stood first (loop 25)
  return `<p class="scene miss-line"><strong>Your biggest miss:</strong> ${esc(title)}${/[?!.]$/.test(title) ? '' : '.'} ${a && b ? `You put “${esc(a)}” first. In the study, “${esc(b)}” came first.` : `You said ${esc(end(low.said))}. The study found ${esc(end(low.found))}.`}</p>`;
}
// "N of M changed their answer" in plain words for zero, one and many
const CANCEL_NOTE = 'Some people moved the other way, so the totals change by less than the number who changed.';
function cancels(m) { const net = (m.bothAfter || []).reduce((t, v, i) => t + Math.max(0, v - m.bothBefore[i]), 0); return m.moved > net }
function changedLine(moved, both) {
  if (both === 1) return moved ? 'The one person changed their answer.' : 'The one person kept their answer.';
  return moved === 0 ? `None of the ${both} changed their answer.` : `${moved} of the ${both} changed their answer.`;
}
function roomLine() { const R = st.room; if (R.misses) return 'Reconnecting…';   // also in the lobby, and kept across re-renders (review 37, m11)
  return `${R.participants ?? 0} joined. ${R.phase === 'open' ? (R.responses ?? 0) + ' answered so far.' : ''}` }
function adoptStored(d, R) {   // a reloaded laptop: the room already holds an answer from this person, so show "Your answer is in" with that answer, never a live Lock button (council loop 6, M-5)
  const a = d.my_answer && d.my_answer.answer;
  if (a == null || st.room !== R || R.challenge !== d.challenge || st.pending || R.failed) return;
  const c = card(); if (!c || c.id !== d.challenge || answered().some(r => r.id === c.id && r.room === R.code)) return;
  if (d.my_answer.note) R.note = d.my_answer.note;
  st.pending = { response: a, confidence: c.mirror ? d.my_answer.guess ?? null : null }; R.answers = R.answers || {}; R.answers[c.id] = a; R.sent = true; R.sentMsg = 'Your answer is in.'; st.phase = 'reveal';
  if (d.phase === 'revealed' && c.answerTitle) { finalize(c, a, st.pending.confidence, R.code); st.pending = null }
  if (st.view === 'play') render(true);
}
const CLOSED_LOCK = 'Answers closed before yours arrived, so it is not counted.';
function dropRoomAnswer(c, R) {   // a lock the server refused: no pending answer, no stored echo, no record scored at reveal, so this phone agrees with the room
  st.pending = null; if (R.answers) delete R.answers[c.id];
  const mine = r => r.id === c.id && r.room === R.code;
  if (st.session.some(mine) || st.polls.some(mine)) { st.session = st.session.filter(r => !mine(r)); st.polls = st.polls.filter(r => !mine(r)); records = records.filter(r => !mine(r)); store.set(REC_KEY, records) }
}
async function roomSubmit(c, rec, auto = false) {
  const R = st.room, prev = R.failed;
  if (!auto) { R.sent = false; R.failed = null; render(); roomFocus() }
  let wait = 800, busy = false;
  for (let k = 0; k < (auto ? 1 : 6); k++) {   // about 20 s in all, honouring Retry-After (review 28); one quiet try per poll once stranded
    if (st.room !== R || R.challenge !== c.id) return;   // the instructor moved on: the answer belongs to its own decision only
    try {
      const r = await fetch(roomURL(`${R.code}/responses`), { method: 'POST', headers: roomHeaders(true), body: JSON.stringify({ token: R.token, challenge: c.id, answer: rec.response, confidence: rec.confidence, ...(c.own && R.note ? { note: R.note } : {}) }) });
      const ra = +r.headers.get('Retry-After') || 2, st0 = r.status; let d = {}; try { d = await r.json() } catch { }
      if (r.ok && typeof d.accepted !== 'boolean') throw Error('not the class server')   // a captive portal or proxy page is not a receipt (review 36, m2)
      if (r.ok && d.accepted === false && d.answer != null) { rec.response = d.answer; if (st.pending) st.pending.response = d.answer; st.room.answers = st.room.answers || {}; st.room.answers[c.id] = d.answer }   // the room holds the first answer: the screen shows that one, never the second (council loop 6, M-5)
      if (r.ok) { R.failed = null; R.sent = true; R.sentMsg = 'Your answer is in.'; render(); roomFocus(); clearTimeout(R.timer); roomPoll(); return }   // refresh the room count now, not at the next poll
      if (r.status === 409) { R.failed = null; R.sent = true; R.sentMsg = CLOSED_LOCK; R.lockClosed = c.id; dropRoomAnswer(c, R); render(); roomFocus(); return }   // the server refused it after Reveal or Stop: nothing of it stays on this phone (loop 14, D-M1)
      if (r.status === 400 || r.status === 403) { R.failed = null; R.sent = true; R.sentMsg = d.error; render(); roomFocus(); return }
      wait = st0 === 429 ? Math.max(800, 1000 * ra) : 800 * (k + 1); busy = st0 === 429;
    } catch { wait = 800 * (k + 1); busy = false }
    if (!auto && k < 5) await new Promise(z => setTimeout(z, wait + Math.random() * 400));
  }
  const tries = auto && prev ? prev.tries + 1 : 0;
  R.failed = { c, rec, cid: c.id, tries, next: Date.now() + 1000 * [5, 10, 20, 40, 60][Math.min(tries, 4)] };   // its own decision, with backoff, then the button alone (audit 49, M1 and m1)
  const msg = busy ? 'The server is busy. Your answer is kept on this page and goes out again on its own, or send it now.' : 'Your answer did not reach the room. It is kept on this page and goes out again on its own when the connection returns, or send it now.';
  if (!auto || R.sentMsg !== msg || !prev) { R.sentMsg = msg; R.sent = true; render() }   // a quiet retry that fails again changes nothing on screen
}
function roomFocus() { const h = qs('.room-wait h1'); if (h && (document.activeElement === document.body || !document.activeElement || !document.contains(document.activeElement))) h.focus() }   // focus stays in the card after a re-render (audit 49, m2)
function roomWait() {
  const R = st.room;
  return `<section class="play wrap"><div class="panel card room-wait" aria-live="polite">
    <h1 class="q" tabindex="-1">${R.phase === 'results' ? roomHead() : R.phase === 'lobby' || !R.challenge ? (EDITION ? 'You are in. The first decision opens shortly.' : 'You are in. The first decision appears when your instructor opens it.') : 'Waiting for the next decision.'}</h1>${EDITION ? R.phase === 'results' && !R.name && R.number ? `<p class="room-id room-who">On the scoreboard you are ${esc(R.name || 'participant ' + R.number)}.</p>` : '' : `<p class="room-id">Room ${esc(R.code)}${R.number ? ', you are participant ' + esc(R.number) : ''}${R.name ? ', shown as ' + esc(R.name) : ''}.</p>`}
    ${R.phase === 'results' ? roomMine() : `${EDITION ? '' : '<p class="scene">Keep this page open.</p>'}${!EDITION && (R.phase === 'lobby' || !R.challenge) ? `<p class="scene score-rule">${esc(scoreRule())}</p>` : ''}
    <form data-form="room-name" class="room-name"><label for="room-name-in">${EDITION && R.number ? 'Your name for the scoreboard (optional)' : 'Your name, optional. It shows on the room’s scoreboard.'}</label><span class="tutor-line"><input id="room-name-in" autocomplete="off" spellcheck="false" value="${esc(R.name || '')}"><button class="btn ${EDITION && !R.name ? 'btn-solid' : 'btn-quiet'}">${R.name ? 'Change name' : 'Save name'}</button></span></form>`}
    <p class="kicker" id="room-live">${roomLine()}</p><button class="btn btn-quiet" data-act="leave-room">Leave the room</button></div></section>`;
}
// What this phone sent, in words, for the locked screen (council loop 7): the person sees their own answer while the room waits
function lockedEcho(c, r) {
  if (r == null) return '';
  const o = i => c.options && c.options[i] != null ? c.options[i] : null, list = xs => xs.length > 1 ? xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1] : xs[0];
  if (c.format === 'estimate') return (EDITION ? '' : 'Your estimate: ') + fmtU(mn(r), c.estimate.unit ?? '%');
  if (c.format === 'forecast') return EDITION && r !== 50 ? `${r > 50 ? 'True' : 'False'}, ${Math.max(r, 100 - r)}% sure` : r > 50 ? `Your answer: true, ${r}% sure` : r < 50 ? `Your answer: false, ${100 - r}% sure` : 'Your answer: not sure either way';
  if (c.format === 'rank' && Array.isArray(r)) return EDITION ? r.map(o).join(', ') : 'Your order: ' + r.map((i, k) => `${k + 1}. ${o(i)}`).join(', ');
  if (c.format === 'multi' && Array.isArray(r)) { const low = (t, k) => k && /^[A-Z][a-z]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t, xs = r.map(o).filter(Boolean).map(low); return !xs.length ? '' : EDITION ? list(r.map(o).filter(Boolean).map(t => `“${t}”`)) : 'You chose: ' + list(xs) }   // later options join mid-sentence, so they open in lower case (loop 8)
  if (typeof r === 'number' && o(r) != null) return (EDITION ? '' : 'You chose: ') + o(r);
  return '';
}
// An answer in display type: a number or a word very large, an option in a size that fits its length, a ranking as a numbered list (loop 45)
function lapSaid(c, r) {
  if (c.format === 'rank' && Array.isArray(r)) return `<ol class="lap-v lap-list">${r.map(i => `<li>${esc(c.options[i])}</li>`).join('')}</ol>`;
  if (c.format === 'forecast') return `<p class="lap-v lap-xl">${r === 50 ? 'Unsure' : r > 50 ? 'True' : 'False'}</p>`;
  const t = lockedEcho(c, r); return `<p class="lap-v ${t.length < 7 ? 'lap-xl' : t.length < 36 ? 'lap-m' : 'lap-m lap-s'}">${esc(t)}</p>`;
}
const lapBox = (cls, h, said) => `<div class="lap-box ${cls}"><h2>${h}</h2>${said}</div>`, lapYour = (c, r) => `Your answer${c.format === 'forecast' && r !== 50 ? `, ${Math.max(r, 100 - r)}% sure` : ''}`;
// A class laptop's result: the person's answer and the study's side by side over the whole screen, the finding in one sentence below (loop 45)
function mirrorReveal(c, rec, top) {   // the question about the room: this person's guess beside what the room said
  const m = st.room.agg.mirror, g = rec.missed ? null : rec.confidence, d = g == null ? 0 : m.yes - g;
  return `<section class="focus">${top}<article class="focus-card reveal lap-rv" aria-labelledby="r-h">
    <div class="lap-top"><h1 class="reveal-title" id="r-h" tabindex="-1">${g == null ? `${m.yes}% of the room said yes.` : Math.abs(d) <= 5 ? 'You read the room well.' : d > 0 ? 'More people said yes than you thought.' : 'Fewer people said yes than you thought.'}</h1></div>
    <div class="lap-two${g == null ? ' lap-one' : ''}">${g == null ? '' : lapBox('', 'Your guess', `<p class="lap-v lap-xl">${g}%</p>`)}${lapBox('lap-ev', 'This room said yes', `<p class="lap-v lap-xl">${m.yes}%</p>`)}</div>
    <div class="lap-end"><p class="lap-find">${esc(c.question)}</p></div></article></section>`;
}
// Where this person stands in the room, in one line. A ranking never says what the room put first
function lapRoom(c, rec) {
  const a = st.room.agg; if (!a || !a.n) return '';
  if (c.format === 'estimate') return a.n < 2 || a.median == null ? '' : `The room’s middle guess was ${mn(Math.round(a.median))}${c.estimate.unit ?? '%'}.`;
  const k = c.format === 'forecast' ? (a.points || []).reduce((x, [v, n]) => x + (v !== 50 && (v > 50) === !!c.forecast.truth ? n : 0), 0) : c.format === 'rank' ? (a.pairs || []).slice(-1)[0] : c.format === 'choice' ? (a.counts || [])[c.answer] : null;
  if (k == null || a.n < 2) return '';
  const others = k - 1;
  return rec.missed || !rec.correct ? (k ? `${k} of ${a.n} in this room had it right.` : 'Nobody in this room had it right.') : others > 0 ? `You and ${others} ${others === 1 ? 'other' : 'others'} in this room had it right.` : 'You were the only one in this room who had it right.';
}
function lapReveal(c, rec, top) {
  const said0 = c.format === 'poll' ? st.room.answers && st.room.answers[c.compare] : null, truth = c.format === 'estimate' ? c.estimate.target : c.format === 'forecast' ? (c.forecast.truth ? 100 : 0) : c.format === 'rank' ? c.rankAnswer : c.format === 'multi' ? c.multiAnswers : c.answer;
  const box = (cls, h, r) => lapBox(cls, h, lapSaid(c, r)), how = rec.missed ? (st.room.lockClosed === c.id ? CLOSED_LOCK : '') : c.format === 'rank' ? rankPairNote(c, rec) : !['poll', 'multi', 'choice'].includes(c.format) && rec.score > 0 && rec.score < 1 && !(c.format === 'forecast' && rec.score > .5) ? scoreHow(c) : '', note = [how, c.stage && c.stage.brief != null ? c.stage.brief : ''].filter(Boolean).join(' ');
  const poll = c.format === 'poll', head = poll ? (said0 === rec.response ? 'You kept your answer.' : 'You changed your answer.') : c.answerTitle, room = poll ? '' : lapRoom(c, rec), first = poll ? '' : rec.missed ? 'You did not answer this one.' : '';   // the finding is the headline: the two boxes already say whether the answer matched
  return `<section class="focus">${top}<article class="focus-card reveal lap-rv" aria-labelledby="r-h">
    <div class="lap-top"><h1 class="reveal-title" id="r-h" tabindex="-1">${esc(head)}</h1>${poll || rec.missed ? '' : `<p class="verdict"><span class="num">Score ${mn(pct(rec.score))} out of 100</span></p>`}</div>
    <div class="lap-two${rec.missed ? ' lap-one' : ''}">${poll ? box('', 'Before the message', said0) + box('', 'After the message', rec.response) : (rec.missed ? '' : box(rec.correct ? 'lap-hit' : '', lapYour(c, rec.response), rec.response)) + box('lap-ev', 'The study', truth)}</div>
    <div class="lap-end">${first || room ? `<p class="lap-find">${esc([first, room].filter(Boolean).join(' '))}</p>` : ''}${note ? `<p class="reveal-body">${esc(note)}</p>` : ''}${poll ? '' : `<p class="gap-caption">${srcHtml(c)}</p>`}</div></article></section>`;
}
function roomLocked(c) {
  const R = st.room;
  const shut = R.phase === 'closed' && !R.sent && !R.failed && !st.pending;
  const holds = c.format === 'poll' && BANK.challenges.some(x => x.compare === c.id);   // a later poll compares with this one: its split is never revealed, so the screen promises none (council loop 4)
  const after = EDITION && !holds ? (c.format === 'poll' ? 'The room’s answers come next.' : 'The result comes next.') : holds ? 'The room’s answers come after the next poll.' : c.format === 'poll' ? 'The room’s answers appear when your instructor reveals them.' : 'The evidence appears for everyone when your instructor reveals it.';
  if (EDITION && R.sent && !shut && !R.failed && st.pending && lockedEcho(c, st.pending.response)) return `<section class="play wrap"><div class="panel card room-wait lap-in" aria-live="polite">
    <p class="scene">${c.format === 'forecast' ? `“${esc(c.forecast.claim)}”` : esc(c.question)}</p>
    <div class="lap-two${c.format === 'poll' && !c.mirror ? ' lap-one' : ''}">${lapBox('', lapYour(c, st.pending.response), lapSaid(c, st.pending.response))}${c.mirror ? lapBox('', 'Your guess about the room', `<p class="lap-v lap-xl">${st.pending.confidence ?? '?'}%</p>`) : c.format === 'poll' ? '' : lapBox('lap-ev lap-wait', 'The study', '<p class="lap-v lap-xl" aria-label="not shown yet">?</p>')}</div>
    <h1 class="q" tabindex="-1">${esc(R.sentMsg || 'Your answer is in.')} <span>${after}</span></h1></div></section>`;   // one glance says what this person committed to while the room answers (loop 45)
  return `<section class="play wrap"><div class="panel card room-wait" aria-live="polite">
    <h1 class="q" tabindex="-1">${shut ? 'Answers are closed.' : R.failed && R.phase !== 'open' ? 'Not counted.' : R.failed ? 'Not sent yet.' : R.sent ? esc(R.sentMsg || 'Your answer is in.') : 'Sending your answer…'}</h1><p class="room-id">Room ${esc(R.code)}, decision: ${esc(c.title)}${/[?!.]$/.test(c.title) ? '' : '.'}</p>${R.sent && st.pending && lockedEcho(c, st.pending.response) ? `<p class="locked-echo"><strong>${esc(lockedEcho(c, st.pending.response))}</strong></p>` : ''}
    <p class="scene">${shut ? `Your instructor stopped answers for this decision, so it is not counted. ${after}` : R.failed && R.phase !== 'open' ? 'Answers closed for this decision before your answer reached the room.' : R.failed ? esc(R.sentMsg) : after}</p><p class="kicker" id="room-live">${roomLine()}</p><div class="room-acts">${R.failed && R.phase === 'open' ? '<button class="btn btn-solid" data-act="resend">Send my answer again</button>' : ''}<button class="btn btn-quiet" data-act="leave-room">Leave the room</button></div></div></section>`;   // a failed send gets a short headline and its reason below (review 35, M1)   // no badge above the headline (review 27, rule 2)
}
function classPanel(c, a) {
  const f = c.format; let body = '';
  const hbars = (labels, vals, ev, show, tag, mx0 = null, dots = null, ends = null) => { const mx = mx0 || Math.max(1, ...vals); return `<div class="hbars">${labels.map((l, i) => `<div class="hb-row"><span class="hb-label">${esc(l)}${tag && ev && ev.includes(i) ? ` <em class="ev-note">${tag}</em>` : ''}</span>${dots ? `<span class="hb-track efx">${dots[i] == null ? '' : `<i class="dotv${ev && ev.includes(i) ? ' ev' : ''}" style="left:${dots[i]}%"></i>`}</span>` : `<span class="hb-track${ev && ev.includes(i) ? ' ev-row' : ''}"><i class="grow ${ev && ev.includes(i) ? 'ev' : 'room'}" style="width:${Math.max(1.5, vals[i] / mx * 100)}%"></i></span>`}<b class="num">${show ? show[i] : vals[i]}</b></div>`).join('')}${dots ? `<div class="hb-row hb-ends" aria-hidden="true"><span class="hb-scale" style="grid-area:t"><em>${ends ? ends[0] : 1}</em><em>${ends ? ends[1] : labels.length}</em></span></div>` : ''}</div>` };   // bars on a stated scale, or a dot on the rank axis (review 38, m4 and m6)
  if (a.counts && f === 'poll') { const o = optionOrder(c), cmp = a.compare, row = (cnt, n) => hbars(o.map(x => x.t), o.map(x => cnt[x.i]), [], o.map(x => `${cnt[x.i]} of ${n}`), null, Math.max(1, n));
    const pairs = () => { const n = cmp.both, bar = (lab, v, k) => `<div class="pr-line ${k}"><em>${lab}</em><span class="pr-track" aria-hidden="true"><i style="width:${v / Math.max(1, n) * 100}%"></i></span><b class="num">${v}</b></div>`;
      return `<div class="rv-pairs">${o.map(x => `<div class="pr-opt"><span class="pr-name">${esc(x.t)}</span>${bar('Before', cmp.bothBefore[x.i], 'pr-before')}${bar('After', cmp.bothAfter[x.i], 'pr-after')}</div>`).join('')}</div><p class="gap-caption">${changedLine(cmp.moved, cmp.both)}</p>` };
    body = cmp ? (cmp.both ? pairs() : `<p class="gap-caption">Nobody has answered both polls yet.</p>${row(a.counts, a.n)}`) : row(a.counts, a.n) }
  else if (a.counts) { const o = optionOrder(c); body = hbars(o.map(x => x.t), o.map(x => a.counts[x.i]), o.map((x, k) => (f === 'multi' ? c.multiAnswers.includes(x.i) : x.i === c.answer) ? k : -1).filter(k => k >= 0), o.map(x => `${a.counts[x.i]} of ${a.n}`), f === 'multi' ? 'in the study' : 'the study’s answer', Math.max(1, a.n)) }   // marked even when nobody picked it (review 36, M1)
  else if (a.hist && f === 'forecast') { const pts = a.points || [], cnt = fn => pts.filter(([v]) => fn(v)).reduce((x, [, k]) => x + k, 0), t = !!c.forecast.truth, rows = [['Said true', cnt(v => v > 50)], ['Said false', cnt(v => v < 50)]], mid = cnt(v => v === 50); if (mid) rows.push(['Said 50, unsure', mid]);
    body = hbars(rows.map(r => r[0]), rows.map(r => r[1]), [t ? 0 : 1], rows.map(r => `${r[1]} of ${a.n}`), '(the study’s answer)', Math.max(1, a.n)) }   // a claim is true or false: two bars on a phone as on the projector, no median of probabilities (review 46, m-I1)
  else if (a.hist) { const lo = a.lo, hi = a.hi, w = (hi - lo) / a.hist.length, mx = Math.max(1, ...a.hist), ev = f === 'estimate' ? c.estimate.target : (c.forecast.truth ? 100 : 0), ex = 10 + (ev - lo) / (hi - lo) * 320, u = f === 'estimate' ? (c.estimate.unit ?? '%') : '%', evT = f === 'estimate' ? `Study ${mn(ev)}${u}` : `The claim is ${c.forecast.truth ? 'true' : 'false'}`; body = `<svg viewBox="0 0 340 136" role="img" aria-label="The room’s distribution, median ${a.median ?? 'none yet'}">${a.hist.map((h, i) => `<rect x="${10 + i * 32}" y="${106 - h / mx * 72}" width="28" height="${h / mx * 72}" rx="3" style="fill:var(--room,#5b6b86)" fill-opacity=".8"/>${h ? `<text x="${24 + i * 32}" y="${101 - h / mx * 72}" font-size="11" style="fill:var(--muted)" text-anchor="middle">${h}</text>` : ''}`).join('')}<line x1="${ex}" y1="18" x2="${ex}" y2="110" style="stroke:var(--ev)" stroke-width="3"/><text x="10" y="128" font-size="12" style="fill:var(--muted)">${mn(lo)}${u}</text><text x="330" y="128" font-size="12" style="fill:var(--muted)" text-anchor="end">${mn(hi)}${u}</text><text x="${ex > 170 ? ex - 6 : ex + 6}" y="13" font-size="12" font-weight="700" style="fill:var(--ev-ink)" text-anchor="${ex > 170 ? 'end' : 'start'}">${esc(evT)}</text></svg><p class="gap-caption">${a.median == null ? 'No answers yet.' : `Room median ${a.median}${f === 'estimate' ? (c.estimate.unit ?? '%') : '%'}.`}</p>` }
  else if (a.pairs && a.pairs.length === 4) { const L = ['The study’s order', 'One move away', 'Two moves away', 'The opposite order'], v = a.pairs.slice().reverse(); body = hbars(L, v, [0], v.map(x => `${x} of ${a.n}`), null, Math.max(1, a.n)) }   // how close the room's orders came, the same rows as on the projector; never the item the room put first (loop 19)
  else if (a.meanPosition) { const o = c.rankAnswer, n = c.options.length, top = (c.rankTies || []).find(g => g.includes(o[0])) || [o[0]];   // rows in the study's order, first place at the right end of every track, so the study's first and the room's first read the same way (council round 2)
    body = `<p class="plate-h">The study’s order, first to last.</p><ul class="hist">${o.map((i, k) => `<li><span>${esc(c.options[i])}${top.includes(i) ? ' <em class="ev-note">the study’s first</em>' : ''}</span><span class="num">${(c.rankTies || []).some(g => g.includes(i)) ? Math.min(...(c.rankTies.find(g => g.includes(i))).map(x => o.indexOf(x))) + 1 + '=' : k + 1}</span></li>`).join('')}</ul>` }   // plain rows, no axis: the lower number is nearer the top, said once (council loop 4)
  else if (a.meanShare) body = hbars(c.options, a.meanShare, (c.allocate.best || [c.allocate.values.indexOf(Math.max(...c.allocate.values))]), a.meanShare.map(v => v == null ? 'none yet' : Math.round(v) + ' pts'), 'worked best', 100);   // the same unit as the player's own split (review 30, m15)
  else if (a.taskCounts) body = `<p class="plate-h">People in the room who routed each task as the evidence suggests</p><ul class="hist">${c.delegate.tasks.map((t, i) => `<li><span>${esc(short(t.text, 60))}</span><span class="num">${[t.answer, ...(t.also || [])].reduce((x, j) => x + (a.taskCounts[i][j] || 0), 0)} of ${a.n}</span></li>`).join('')}</ul>`;
  return `<section class="panel gap" aria-labelledby="class-h"><h2 id="class-h">The room, ${a.n} ${a.n === 1 ? 'answer' : 'answers'}</h2>${f === 'poll' ? '' : `<p class="gap-caption" style="margin:0 0 8px">${a.meanScore === null || a.meanScore === undefined ? 'No answers yet.' : `Average score ${mn(a.meanScore)} out of 100. ${a.shareCorrect ?? 0}% matched the study${a.meanConfidence !== null ? `, at ${a.meanConfidence}% average confidence` : ''}.`}</p>`}${body}</section>`;
}
// How a decision is scored, in one sentence taken from scoring.js (council round 2): shown under the score in a live class
function scoreHow(c) {
  const f = c.format;
  if (f === 'estimate') { const e = c.estimate, u = (e.unit ?? '%') === '%' ? ' percentage points' : String(e.unit).trim() ? ' ' + String(e.unit).trim() : '', t = e.tolerance; return `Scored out of 100: 100 at the study’s value, 50 at ${mn(t)}${u} away and 0 at ${mn(2 * t)} or more. Within ${mn(t)} counts as a match.` }
  if (f === 'forecast') return 'The surer you are of a wrong answer, the less you score.';
  if (f === 'rank') return 'Scored out of 100: the share of pairs you put in the study’s order.';
  if (f === 'multi') { const k = c.multiAnswers.length; return `Scored out of 100: ${Math.round(100 / k)} for each of the study’s ${k} results you picked.` }
  if (f === 'allocate') return 'Scored out of 100: 100 when all your points sit on the option that worked best, and 0 when they all sit on a wrong one.';
  if (f === 'delegate') return 'Scored out of 100: the share of tasks you routed as the evidence suggests.';
  return 'Scored out of 100: 100 for the study’s answer, 0 for any other.';
}
const SCORE_RULE = 'Every decision is scored out of 100 against the published result. On true-or-false claims you also say how sure you are: 50% is a coin flip, 100% is certain, and the surer you are of a wrong answer, the less you score.';
// The join screen's scoring rule, in two sentences: in a class edition the first one also says how many decisions count and that the polls do not
function scoreRule() {
  if (!EDITION) return SCORE_RULE;
  const here = EDITION.ids.map(id => BANK.challenges.find(c => c.id === id)).filter(c => c && !c.own && !c.mirror), polls = here.filter(c => c.format === 'poll' || c.classOnly).length, n = here.length - polls;
  if (!polls || !n) return SCORE_RULE;
  const cap = w => w.charAt(0).toUpperCase() + w.slice(1), word = k => cap(NUMWORD[k] || String(k));
  return `${word(n)} ${n === 1 ? 'decision is' : 'decisions are'} scored out of 100 against the published result, and ${NUMWORD[polls] || polls} moral ${polls === 1 ? 'poll is' : 'polls are'} not scored.`;   // how sure you are is explained where it is asked (loop 22)
}
const NUMWORD = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];
function joinModal() {
  modal(`<h2>Join a class with the code on the screen</h2><form data-form="join" class="tutor-line"><label class="sr-only" for="join-code">Session code</label><input id="join-code" maxlength="8" autocomplete="off" autocapitalize="characters" placeholder="For example K7QPM" style="text-transform:uppercase;font-size:20px;letter-spacing:.12em"><button class="btn btn-solid">Join</button></form><p><label for="join-name">Your name, optional. It shows on the room’s scoreboard.</label></p><input id="join-name" class="ed-field" autocomplete="off" spellcheck="false" placeholder="Optional"><p>No account is needed.</p>`, 'Join a live class');
  setTimeout(() => qs('#join-code')?.focus(), 20);
}

// ---------- render ----------
let toastT;
function notice(s) { const t = qs('#toast'); t.textContent = s; t.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('show'), 3200) }
// Browser Back and Forward move between views; #library, #studies and #record are linkable.
const HASH = { almanac: '#library', atlas: '#studies', record: '#record', play: '#play', home: '' };
const fromHash = h => (Object.entries(HASH).find(([, x]) => x && x === h) || ['home'])[0];
function syncHash() {
  if (st.room) return; const want = HASH[st.view] ?? '';
  if ((location.hash || '') === want) return;
  try { history.pushState(null, '', want || location.pathname + location.search) } catch { }
}
addEventListener('popstate', () => {
  if (st.room) return; const v = fromHash(location.hash);
  st.view = v === 'play' && !st.deck.length ? 'home' : v; closeModal(); render(true);
});
function render(moveFocus) {
  syncHash();
  const v = qs('#view');
  if (st.view === 'almanac' && !libraryLoaded) loadLibrary();
  v.innerHTML = st.view === 'home' ? home() : st.view === 'atlas' ? atlas() : st.view === 'almanac' ? almanac() : st.view === 'record' ? record() : play();
  document.body.classList.toggle('in-play', st.view === 'play');
  fitQuestion(); tieEnds(v); fitHeadings(v); if (EDITION && st.room) fitClass(document.documentElement); balanceReveal(); balanceRecord();   // the reveal is balanced last: the tied pairs and smaller headings change the heights it measures
  qa('.nav button').forEach(b => b.setAttribute('aria-current', (b.dataset.nav === st.view || (b.dataset.nav === 'almanac' && st.view === 'atlas')) ? 'page' : 'false'));
  qs('.nav').classList.toggle('open', st.menu);
  const c = card();
  document.title = (st.view === 'play' && c ? (st.phase === 'reveal' ? c.answerTitle : c.title) + ', ' : st.view === 'atlas' ? 'All decisions, ' : st.view === 'almanac' ? 'Principles, ' : st.view === 'record' ? 'Your record, ' : '') + 'The Human Variable';
  if (moveFocus && (st.phase === 'reveal' || st.hero.done)) animateReveal();
  if (moveFocus) { scrollTo({ top: 0, behavior: 'instant' in document.documentElement.style ? 'instant' : 'auto' }); const h = qs('#view h1'); if (h) { if (!h.hasAttribute('tabindex')) h.setAttribute('tabindex', '-1'); h.focus({ preventScroll: true }) } }
}
function fitQuestion() {   // on a large screen the question and its instrument scale up to use the room, instead of sitting small in the middle (owner, 2026-11-12)
  const root = document.documentElement, card = st.view === 'play' && st.phase === 'predict' ? qs('.focus-card') : null, base = card && card.querySelector('.q-col') ? 1240 : 820;
  root.style.removeProperty('--fitw'); qa('.focus-card').forEach(e => { e.style.zoom = ''; e.style.minHeight = '' });
  if (EDITION && st.room) return fitClass(root);
  if (!card || innerWidth < 1000) return;
  const natural = () => Math.max(...[...card.children].map(e => e.offsetHeight)), avail = innerHeight - 230;
  let z = Math.max(1, Math.min(1.25, innerWidth / (base === 1240 ? 1010 : 760), avail * 0.97 / natural()));
  for (let k = 0; k < 4 && z > 1; k++) {
    root.style.setProperty('--fitw', Math.min(base * z, innerWidth) + 'px'); card.style.zoom = z; card.style.minHeight = '0';
    if (natural() * z <= avail * 0.98) break; z = Math.max(1, z - 0.08);
  }
  if (z <= 1) { root.style.removeProperty('--fitw'); card.style.zoom = ''; card.style.minHeight = ''; return }
}
function fitClass(root) {   // a live class: question, answer sent and result share one width, one left edge, one top and one type size, scaled to the laptop (loop 32)
  const box = qs('.focus-card,.room-wait'); if (!box) { document.body.classList.remove('lap'); return }
  box.style.zoom = ''; root.style.removeProperty('--class-top'); const lap = innerWidth >= 1000 && innerHeight >= 500; document.body.classList.toggle('lap', lap); if (!lap && (innerWidth < 1000 || innerHeight < 560)) return;
  if (lap) {   // question, waiting and result fill the whole laptop: one unit for every size, tried from large to small until nothing is cut off (loop 45)
    const bar0 = qs('.actionbar'), h = innerHeight - (bar0 ? bar0.offsetHeight : 0); root.style.setProperty('--lap-h', h + 'px'); root.style.setProperty('--fitw', innerWidth + 'px');
    const u = Math.min(innerWidth / 100, innerHeight / 50), found = box.querySelector('.rm-found'); let k = 1.2; const near = () => { const b = box.getBoundingClientRect(), f = found.getBoundingClientRect(), m = u * k * 2; return f.top < b.top + m || f.bottom > b.bottom - m }, over = () => (found && near()) || box.scrollHeight > box.clientHeight + 1 || [...box.querySelectorAll('.q-col,.a-col,.lap-box,.lap-v,.lap-top,.lap-end,.own-four,h1')].some(e => e.scrollWidth > e.clientWidth + 1 || (!e.matches('h1,.lap-v,.lap-top') && e.scrollHeight > e.clientHeight + (e.matches('.q-col') ? u * .5 : 2)) || (e.matches('.q-col') && e.offsetHeight > h - u * k * 5));
    for (; k > .5; k -= .05) { root.style.setProperty('--u', u * k + 'px'); if (!over()) return }
    return;
  }
  const bar = qs('.actionbar'), room = innerHeight - (bar ? bar.offsetHeight : 0) - 60, top = Math.max(0, innerHeight * .13 - 32);
  for (let z = Math.min(1.9, innerWidth / 990, innerHeight / 560); z >= 1; z -= .05) {
    root.style.setProperty('--fitw', Math.min(1240 * z, innerWidth) + 'px'); box.style.zoom = z; root.style.setProperty('--class-top', '0px');
    const left = room - box.getBoundingClientRect().height; if ((left < 0 || document.documentElement.scrollHeight > innerHeight) && z > 1.05) continue;
    root.style.setProperty('--class-top', Math.max(0, Math.min(top, left - 4)) / z + 'px'); return;
  }
}
function balanceRecord() {   // the record page's two columns end together: "By area" goes under "This round" when the left column is the taller one (review 47, m-5)
  const g = qs('.rec-grid'); if (!g) return; const [a, b] = g.querySelectorAll(':scope>.rec-col'); if (!a || !b) return;
  const area = [...a.children].find(e => e.querySelector('h2')?.textContent === 'By area'); if (area && a.children.length > 1 && innerWidth > 820 && a.getBoundingClientRect().height > b.getBoundingClientRect().height + area.getBoundingClientRect().height / 2) b.appendChild(area);
}
function balanceReveal() {   // the shorter column takes the study card and the principle strip (review 33, m9); a class, not a DOM move, so reading order stays put (audit 45)
  const rv = qs('.reveal'); if (!rv) return; rv.classList.remove('meta-right', 'meta-wide', 'meta-left', 'fig-tall'); const m0 = qs('.reveal>.rev-meta'); if (m0) m0.style.marginTop = '';
  const fig = qs('.reveal>figure.gap'), meta = qs('.reveal>.rev-meta'), left = qs('.reveal>.action-note'), zz = parseFloat(rv.style.zoom) || 1;   // rectangles are in screen pixels; a margin is in the zoomed box's pixels
  if (!fig || !meta || !left || innerWidth < 1200 || qs('.reveal>section.gap')) return;   // a live-class panel already lengthens the right column
  const fb = fig.getBoundingClientRect().bottom, lb = left.getBoundingClientRect().bottom, mh = meta.getBoundingClientRect().height;
  if (fb > lb + mh + 120) { rv.classList.add('fig-tall'); const dp = qs('.reveal>.deep'); if (!dp || dp.getBoundingClientRect().bottom - fig.getBoundingClientRect().bottom < 420) return; rv.classList.remove('fig-tall') }   // kept only when the text column then ends near the figure; otherwise the figure column would end in a long blank (review 40, I-2)   // a figure much taller than the text: the card, the tabs and the question box all run down the text column beside it (review 39)
  const gWide = Math.abs(lb - fb), gRight = Math.abs(fb + 24 + mh - lb), gLeft = Math.abs(lb + mh - fb);   // empty space each placement leaves: one band under both columns, under the figure, or under the text (review 39)
  if (gRight < gWide && gRight <= gLeft && lb > fb) { rv.classList.add('meta-right'); const gap = meta.getBoundingClientRect().top - fig.getBoundingClientRect().bottom - 24; if (gap > 0) meta.style.marginTop = -gap / zz + 'px' }   // pulled up to sit under the figure, not in a row below the left column (audit 47)
  else if (gLeft < gWide && fb > lb) { rv.classList.add('meta-left'); const gap = meta.getBoundingClientRect().top - lb - 24; if (gap > 0) meta.style.marginTop = -gap / zz + 'px' }   // a tall figure: the card sits under the text, pulled up beside the figure
  else rv.classList.add('meta-wide');
}
let balT; addEventListener('resize', () => { clearTimeout(balT); balT = setTimeout(() => { fitQuestion(); fitHeadings(qs('#view') || document); if (EDITION && st.room) fitClass(document.documentElement); balanceReveal() }, 150) });
function animateReveal() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  // the study's number counts up from the player's call: the one orchestrated moment of the reveal
  qa('.gap-head').forEach(h => { const ev = h.querySelector('.gh-ev'), you = h.querySelector('.gh-you'); if (!ev || !you) return; const m = ev.textContent.match(/^(-?\d+(?:\.\d+)?)(.*)$/), a = parseFloat(you.textContent); if (!m || isNaN(a)) return;
    const to = parseFloat(m[1]), dec = (m[1].split('.')[1] || '').length, t0 = performance.now(), D = 900;
    const step = now => { const k = Math.min(1, (now - t0) / D), e = 1 - Math.pow(1 - k, 3); ev.textContent = (a + (to - a) * e).toFixed(dec) + m[2]; if (k < 1) requestAnimationFrame(step) }; requestAnimationFrame(step) });
  qa('.ev-mark[data-from]').forEach(g => { const d = +g.dataset.from; if (!d) return; g.style.transition = 'none'; g.style.transform = `translateX(${d}px)`; g.style.opacity = '.3'; requestAnimationFrame(() => requestAnimationFrame(() => { g.style.transition = ''; g.style.transform = ''; g.style.opacity = '' })) });

}
function setRange(el) { el.classList.remove('untouched'); el.style.setProperty('--fill', (el.value - el.min) / (el.max - el.min) * 100 + '%') }

// ---------- events ----------
// A tap, click or key press on a slider that still shows its starting value is the player's own answer (loop 14, C-A): no input event fires when the value does not change, so Lock stayed disabled at 75 or 50
const touchSlider = el => { if (el && el.matches && el.matches('input#fc.untouched, input#est.untouched, input#guess.untouched') && !el.disabled && st.phase === 'predict') el.dispatchEvent(new Event('input', { bubbles: true })) };
document.addEventListener('click', e => touchSlider(e.target));
document.addEventListener('keyup', e => { if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End', 'PageUp', 'PageDown', ' '].includes(e.key)) touchSlider(e.target) });
document.addEventListener('click', e => {
  if (e.target.closest('[data-home]')) { e.preventDefault(); closeModal(); st.view = 'home'; st.room = st.room; render(true); return }
  const t = e.target.closest('button,[data-close]'); if (!t) return;
  if (t.dataset.close && (e.target === t || t.classList.contains('close'))) { closeModal(); return }
  if (t.dataset.nav) { closeModal(); if (st.room && t.dataset.nav === 'home' && st.view === 'play') { if (!confirm('Leave the room?')) return; clearTimeout(st.room.timer); st.room = null } st.view = t.dataset.nav; st.menu = false; render(true); return }
  if (t.dataset.track) { st.track = t.dataset.track; const n = st.track === 'Mixed' ? ALL.length : ALL.filter(c => c.track === st.track).length; if (st.length > n) st.length = 5; render(); return }
  if (t.dataset.length) { st.length = +t.dataset.length; render(); return }
  if (t.dataset.themeRound) { st.seed = (Math.random() * 2 ** 32) >>> 0; const done = new Set(records.map(r => r.id)), cs = ALL.filter(c => c.theme === t.dataset.themeRound), left = cs.filter(c => !done.has(c.id)); start(left.length ? left : cs, 99); return }   // "Play the other N" plays the unplayed ones (audit 31)
  if (t.dataset.source) { sourceModal(t.dataset.source); return }
  if (t.dataset.play) { closeModal(); const c = ALL.find(x => x.id === t.dataset.play); if (c) { st.seed = (Math.random() * 2 ** 32) >>> 0; start(c.case ? ALL.filter(x => x.case && x.case.id === c.case.id) : [c], c.case ? c.case.of : 1) } return }
  if (t.dataset.ask) { ask(t.dataset.ask); return }
  if (t.dataset.tab) { st.tab = t.dataset.tab; const y = scrollY; render(); scrollTo(0, y); qs(`[data-tab="${st.tab}"]`)?.focus(); return }
  if (t.dataset.path) { const p = BANK.paths.find(x => x.id === t.dataset.path); const played = new Set(records.map(r => r.id)); let list = p.ids.map(id => ALL.find(c => c.id === id)).filter(Boolean); if (t.dataset.resume) { const rest = list.filter(c => !played.has(c.id)); if (rest.length) list = rest } st.deck = list; st.i = 0; st.session = []; st.view = 'play'; resetCard(); render(true); return }
  if (t.dataset.theme) { st.view = 'almanac'; st.almanacOpen = t.dataset.theme; render(true); qs('#theme-' + t.dataset.theme)?.scrollIntoView(); return }
  if (st.view === 'play' && st.phase === 'predict') {
    const c = card();
    if (t.dataset.choice !== undefined) { const i = +t.dataset.choice; if (c.format === 'multi') { const need = c.pick || (c.multiAnswers || []).length || 2; if (st.resp.includes(i)) st.resp = st.resp.filter(x => x !== i); else if (st.resp.length < need) st.resp = [...st.resp, i]; else { notice(`You can choose ${need}. Choose it again to remove it.`); return } } else st.resp = i; render(); qs(`[data-choice="${i}"]`)?.focus(); return }
    if (t.dataset.rank !== undefined) { const k = +t.dataset.rank, d = +t.dataset.dir, r = st.resp, j = k + d; if (j < 0 || j >= r.length) return;[r[k], r[j]] = [r[j], r[k]]; st.touched = true; render(); const sel = qs(`[data-rank="${j}"][data-dir="${d}"]`) || qs(`[data-rank="${j}"][data-dir="${-d}"]`); sel?.focus(); return }
    if (t.dataset.tf !== undefined) { st.tf = +t.dataset.tf; fcSync(); render(); qs(`[data-tf="${st.tf}"]`)?.focus(); return }
    if (t.dataset.deleg !== undefined) { st.resp[+t.dataset.deleg] = +t.dataset.pick; render(); qs(`[data-deleg="${t.dataset.deleg}"][data-pick="${t.dataset.pick}"]`)?.focus(); return }
  }
  const a = t.dataset.act;
  if (!a) return;
  if (a === 'skip-locked') { next(); return }
  if (a === 'leave') { if (st.room) { if (!confirm('Leave the room?')) return; clearTimeout(st.room.timer); st.room = null } st.view = 'home'; render(true); return }
  if (a === 'resume-off') { store.set('thv:resume-off', t.dataset.id); render(); qs('[data-act="go-start"]')?.focus(); return }
  if (a === 'toggle-custom') { st.custom = !st.custom; render(); qs('[data-act="toggle-custom"]')?.focus(); return }
  if (a === 'menu') { st.menu = !st.menu; t.setAttribute('aria-expanded', st.menu); qs('.nav').classList.toggle('open', st.menu); return }
  if (a === 'go-start') { st.seed = (Math.random() * 2 ** 32) >>> 0; freshRound(); return }   // a new mix of decisions every time; the curated paths stay below (owner, 2026-11-19)
  if (a === 'start' || a === 'replay') { st.seed = (Math.random() * 2 ** 32) >>> 0; startTrack(); return }
  if (a === 'weak') { const tr = t.dataset.area, seen = new Set(records.map(r => r.id)), pool = ALL.filter(c => c.track === tr), fresh = pool.filter(c => !seen.has(c.id)); st.seed = (Math.random() * 2 ** 32) >>> 0; st.track = tr; start(fresh.length >= 3 ? fresh : pool, st.length); return }   // unplayed decisions first
  if (a === 'start-quick') { st.seed = (Math.random() * 2 ** 32) >>> 0; st.track = 'Mixed'; start(ALL.filter(c => c.id !== st.hero.id), 5); return }
  if (a === 'dimant-round') { st.seed = (Math.random() * 2 ** 32) >>> 0; start(ALL.filter(c => c.sources.some(id => /Dimant/.test(SOURCE[id].authors_full || SOURCE[id].authors))), 12); return }
  if (a === 'hero-lock') { if (st.hero.value === null) return; ensureFull(st.hero.id).then(ok => { if (!ok) return; st.hero.done = true; render(); animateReveal(); qs('[data-act="start-quick"]')?.focus({ preventScroll: true }) }); return; st.hero.done = true; render(); animateReveal(); qs('[data-act="start-quick"]')?.focus({ preventScroll: true }); return }
  if (a === 'lock') { lock(); return }
  if (a === 'next') { next(); return }
  if (a === 'save-note') { const c = card(), v = qs('#note')?.value || ''; notes[c.id] = v.slice(0, 480); store.set(NOTE_KEY, notes); notice('Note saved on this device.'); return }
  if (a === 'csv') { exportCSV(); return }
  if (a === 'json') { download('human-variable-record.json', JSON.stringify({ kind: 'thv-record', version: 2, exported: new Date().toISOString(), records }, null, 2), 'application/json'); return }
  if (a === 'remind-class') { download('ask-again-in-four-weeks.ics', classReminder(), 'text/calendar;charset=utf-8'); return }
  if (a === 'save-class') { download('what-a-fix-tells-people.html', classPage(), 'text/html;charset=utf-8'); return }
  if (a === 'erase') { if (confirm('Erase every saved call and field note in this browser? This cannot be undone.')) { records = []; notes = {}; st.session = []; store.del(REC_KEY); store.del(NOTE_KEY); store.del('thv:v1:results'); render(); notice('Record erased.') } return }
  if (a === 'methods') { methodsModal(); return }
  if (a === 'join') { joinModal(); return }
  if (a === 'resend') { const f = st.room && st.room.failed; if (f && !st.room.resending) { st.room.resending = true; roomSubmit(f.c, f.rec).finally(() => { if (st.room) st.room.resending = false }) } return }
  if (a === 'leave-room') { clearTimeout(st.room?.timer); st.room = null; st.view = 'home'; render(true); return }
  if (a === 'about') { methodsModal(); return }
});
document.addEventListener('input', e => {
  const el = e.target, c = card();
  if (el.id === 'hero-range') { st.hero.value = +el.value; setRange(el); qs('.r-hint')?.remove();   // the prompt leaves with the first move (review 38, I-1)
    const hr = qs('#hero-read'); hr.textContent = el.value + '%'; hr.classList.remove('empty'); const hu = qs('.hero-unit'); if (hu) hu.textContent = 'less time, your call'; if (hu) hu.hidden = false; qs('[data-act="hero-lock"]').disabled = false; return }
  if (el.id === 'own-note') { if (st.room) st.room.note = el.value; const k = qs('.actionbar .kicker'); if (k && c) k.textContent = lockHint(c); return }
  if (!c || st.phase !== 'predict') {
    if (el.id === 'atlas-q') { st.atlasQuery = el.value; const tmp = document.createElement('div'); tmp.innerHTML = atlas(); qs('#atlas-grid').replaceWith(tmp.querySelector('#atlas-grid')); qs('#atlas-count').textContent = tmp.querySelector('#atlas-count').textContent }
    return;
  }
  if (el.id === 'est') { st.resp = +el.value; setRange(el); qs('#est-read').textContent = mn(st.resp + (c.estimate.unit ?? '%')); qs('#est-read').classList.remove('empty'); syncLock(); return }
  if (el.id === 'guess') { st.guess = +el.value; el.setAttribute('aria-valuetext', st.guess + ' per cent'); el.style.setProperty('--fill', st.guess + '%'); el.classList.remove('untouched'); const g = qs('#guess-read'); g.textContent = st.guess + '%'; g.classList.remove('empty'); syncLock(); return }
  if (el.id === 'fc') { st.fcSure = +el.value; st.fcTouched = true; el.setAttribute('aria-valuetext', st.fcSure + ' per cent sure'); fcSync(); el.style.setProperty('--fill', (st.fcSure - 50) * 2 + '%'); el.classList.remove('untouched'); qs('#fc-read').textContent = st.fcSure + '%'; qs('#fc-read').classList.remove('empty'); syncLock(); return }
  if (el.dataset.alloc !== undefined) {
    // The points always add up to the total: raising one option takes points from the others in proportion.
    const k = +el.dataset.alloc, a = c.allocate, step = a.step || 10, before = st.resp.slice();
    let v = Math.min(a.total, Math.max(0, +el.value)), need = v - st.resp[k];
    const r = st.resp.slice(); r[k] = v;
    if (need > 0) {
      for (let guard = 0; need > 0 && guard < 100; guard++) {
        const donors = r.map((x, i) => i !== k && x > 0 ? i : -1).filter(i => i >= 0); if (!donors.length) break;
        const i = donors.reduce((m, j) => r[j] > r[m] ? j : m, donors[0]); const take = Math.min(step, r[i], need); r[i] -= take; need -= take;
      }
      if (need > 0) r[k] -= need;
    } else if (need < 0) {
      let give = -need; for (let guard = 0; give > 0 && guard < 100; guard++) { const i = r.map((x, j) => j).filter(j => j !== k).reduce((m, j) => r[j] < r[m] ? j : m, k === 0 ? 1 : 0); const add = Math.min(step, give); r[i] += add; give -= add }
    }
    if (r.some((x, i) => x !== before[i])) st.touched = true;   // only a real change counts as the player's own split
    st.resp = r;
    qa('[data-alloc]').forEach(inp => { const i = +inp.dataset.alloc; inp.value = r[i]; setRange(inp); inp.nextElementSibling.textContent = (a.prefix || '') + r[i] + (a.suffix || '') });
    const sum = r.reduce((x, y) => x + y, 0), tot = qs('.alloc-total'); tot.classList.toggle('ok', sum === a.total); tot.lastElementChild.textContent = `${a.prefix || ''}${sum}${a.suffix || ''} of ${a.prefix || ''}${a.total}${a.suffix || ''}`;
    syncLock(); return;
  }
});
document.addEventListener('change', e => {
  if (e.target.id === 'atlas-track') { st.atlasTrack = e.target.value; render(); qs('#atlas-track').focus() }
  if (e.target.id === 'atlas-format') { st.atlasFormat = e.target.value; render(); qs('#atlas-format').focus() }
});
document.addEventListener('submit', e => { if (e.target.dataset.form === 'tutor') { e.preventDefault(); ask(qs('#tutor-in').value) } if (e.target.dataset.form === 'join') { e.preventDefault(); roomJoin(qs('#join-code').value, qs('#join-name')?.value || '') } if (e.target.dataset.form === 'room-name') { e.preventDefault(); roomName(qs('#room-name-in').value) } });
document.addEventListener('keydown', e => {
  if (qs('#overlay').innerHTML) {
    if (e.key === 'Escape') { closeModal(); return }
    if (e.key === 'Tab') { const f = qa('#overlay button, #overlay a[href]'); if (!f.length) return; const first = f[0], last = f[f.length - 1]; if (e.shiftKey && document.activeElement === first) { last.focus(); e.preventDefault() } else if (!e.shiftKey && document.activeElement === last) { first.focus(); e.preventDefault() } }
    return;
  }
  if (e.target.matches('input[type=text],input[type=search],input:not([type]),textarea,select') || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.target.matches('[role=tab][data-tab]') && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) { const t = qa('[data-tab]'), i = t.indexOf(e.target), n = t[(i + (e.key === 'ArrowRight' ? 1 : t.length - 1)) % t.length]; n.click(); e.preventDefault(); return }
  if (st.view !== 'play') return; const c = card(); if (!c) return;
  if (st.phase === 'predict') {
    if (c.format === 'forecast' && (e.key === '1' || e.key === '2')) { qs(`[data-tf="${e.key === '1' ? 1 : 0}"]`)?.click(); return }
    if ((c.format === 'choice' || c.format === 'causal' || c.format === 'multi' || c.format === 'poll') && /^[1-9]$/.test(e.key)) { const o = optionOrder(c)[+e.key - 1]; if (o) qs(`[data-choice="${o.i}"]`)?.click(); return }
    if (e.key === 'Enter' && !e.target.matches('button, a, summary, textarea') && lockReady(c)) { e.preventDefault(); lock(); return }
  } else if ((e.key === 'n' || e.key === 'N') && !st.room) { next() }
});

// ---------- boot ----------
document.body.insertAdjacentHTML('afterbegin', `<a class="skip" href="#view">Skip to content</a>`);
// Live classes need the Python server; hide their entry points in the offline file and inside Streamlit's frame.
if (!location.protocol.startsWith('http')) qa('[data-act="join"], a[href="classroom.html"]').forEach(el => el.hidden = true);
qs('#brand-glyph').outerHTML = glyph;
if (PUBLIC) { TUTOR_REMOTE = '/api/tutor'; refreshLock() }
if (location.protocol.startsWith('http')) {
  fetch('/api/tutor/status').then(r => r.ok ? r.json() : null).then(d => { if (d && d.enabled) { TUTOR_REMOTE = '/api/tutor'; TUTOR_AI = true; if (st.view === 'play' && st.phase === 'reveal') render() } }).catch(() => { });
}
try { document.fonts && document.fonts.ready.then(() => { fitHeadings(qs('#view') || document); if (EDITION && st.room) fitClass(document.documentElement); balanceReveal(); const old = { ...TW }; for (const k in TW) delete TW[k]; const moved = Object.keys(old).some(k => { const i = k.indexOf('|'); return Math.abs(textWidth(k.slice(i + 1), +k.slice(0, i)) - old[k]) > .5 }); if (moved && document.querySelector('svg.dag')) { const f = document.activeElement && document.activeElement.matches('h1, h2') ? document.activeElement.id || document.activeElement.className : null; render(); if (f) { const e = document.getElementById(f) || document.querySelector('.' + String(f).split(' ')[0]); e && e.focus() } } }) } catch { }   // redraw only if the real font measures differently, and keep focus (audit 33)
if (PARAM.get('room')) { render(); roomJoin(PARAM.get('room')) } else if (PARAM.get('play') && BY_ID[PARAM.get('play')]) { const c = ALL.find(x => x.id === PARAM.get('play')); if (c) start([c], 1); else render() } else { const v = fromHash(location.hash); if (v !== 'play') st.view = v; render(); if (PARAM.get('play')) notice('That decision link is out of date. Pick a decision from the list.') }
if (!PUBLIC || PARAM.has('debug')) window.THV = { st, ALL, BY_ID, records: () => records, curated, tutorChips, biggestMiss, scoreHow, answerWords }; // test hook (offline file only)
})();
