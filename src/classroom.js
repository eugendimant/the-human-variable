(() => {
'use strict';
// Instructor console for a live class. Talks to the Python server; holds the instructor key in sessionStorage only.
const qs = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const FORMAT_NAME = { choice: 'Pick one', causal: 'Find the cause', multi: 'Pick two', estimate: 'Estimate', forecast: 'Forecast', rank: 'Rank', allocate: 'Allocate', delegate: 'Delegate', poll: 'Class poll' };
const LIVE = BANK.challenges.filter(c => c.sources.every(id => BANK.sources[id] && BANK.sources[id].verification.status !== 'quarantined'));
const BY = Object.fromEntries(LIVE.map(c => [c.id, c]));
function hash(str) { let h = 2166136261; for (let i = 0; i < str.length; i++) h = Math.imul(h ^ str.charCodeAt(i), 16777619); return h >>> 0 }
function rng(seed) { let x = seed >>> 0; return () => { x += 0x6D2B79F5; let t = x; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296 } }
function shuffle(a, r) { a = [...a]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1));[a[i], a[j]] = [a[j], a[i]] } return a }
// Same option order as the students' phones: seeded by the session code and the decision.
function order(c) { if (c.format === 'poll') return c.options.map((t, i) => ({ t, i }));   // a poll asked twice keeps one order, as on the phones
  return shuffle(c.options.map((t, i) => ({ t, i })), rng(hash(c.id + '-' + (hash(S.code) >>> 0)))) }
let fullLoaded = !BANK.public;
async function loadFull() { if (fullLoaded || !S) return; try { const d = await api('/api/instructor/bank?code=' + S.code); d.challenges.forEach(x => { if (BY[x.id]) Object.assign(BY[x.id], x) }); fullLoaded = true; render() } catch { } }
let etag = '';
const cid = (() => { let v = sessionStorage.getItem('thv:inst'); if (!v) { v = 'inst' + Math.random().toString(36).slice(2, 10); sessionStorage.setItem('thv:inst', v) } return v })();
try { const m = /^#launch=([A-Za-z0-9_-]+)$/.exec(location.hash); if (m) { const d = JSON.parse(atob(m[1].replace(/-/g, '+').replace(/_/g, '/'))); if (d && d.code && d.secret) sessionStorage.setItem('thv:session', JSON.stringify(d)); history.replaceState(null, '', location.pathname) } } catch { }   // start_cambridge.py hands over the session it created, then the key leaves the address bar
let S = JSON.parse(sessionStorage.getItem('thv:session') || 'null'); // {code, secret, title}
let state = null, filter = { q: '', track: 'All', format: 'All' }, timer = null, plan = JSON.parse(sessionStorage.getItem('thv:plan') || '[]');

async function api(path, body, method) {
  const h = { 'X-Client-Id': cid }; if (body !== undefined) h['Content-Type'] = 'application/json'; if (S) h['X-Instructor-Key'] = S.secret;
  let r;
  for (let i = 0; i < 5; i++) {   // a busy class network can throttle the console too: wait and retry instead of dropping the instructor's click
    r = await fetch(path, { method: method || (body === undefined ? 'GET' : 'POST'), headers: h, body: body === undefined ? undefined : JSON.stringify(body) });
    if (r.status !== 429) break; await new Promise(res => setTimeout(res, 1000 * (+(r.headers.get('Retry-After')) || 1 + i)));
  }
  const d = await r.json().catch(() => ({})); if (!r.ok) throw Error(d.error || 'Request failed (' + r.status + ')'); return d;
}
function toast(m) { const t = qs('#toast'); t.textContent = m; t.classList.add('show'); clearTimeout(t._t); t._t = setTimeout(() => t.classList.remove('show'), 3000) }
const PRESETS = Object.fromEntries((BANK.presets || []).map(p => [p.id, { ...p, ids: p.ids.filter(id => BY[id]) }]));
function joinPath() { const ed = state && state.edition; return '/?room=' + S.code + (ed ? '&edition=' + encodeURIComponent(ed) : '') }
const joinHost = () => S.public ? S.public.replace(/^https?:\/\//, '') : location.host;
function joinURL() { return (S.public || location.origin) + joinPath() }   // a room run from a session sequence opens the class's own edition on the phones
// The way in: the short address is the same in every class and needs the code, the long one leads into the class by itself.
function joinText() {
  if (S.public === '') return '<span class="join-line"><strong class="join-url"><span>The way in opens shortly</span></strong></span>';   // the slides opened before the public link
  const code = `<span class="join-line join-codes"><span class="kicker">${S.short && !(state && state.challenge) ? "Then type" : "Code"}</span><strong class="join-code" aria-label="Session code ${esc(S.code.split('').join(' '))}">${esc(S.code)}</strong>${S.title ? `<span class="kicker">${esc(S.title)}</span>` : ''}</span>`;
  const url = `<span class="join-line"><span class="kicker">${state && state.challenge ? 'Join at' : 'On your laptop, open'}</span><strong class="join-url${S.short ? ' join-short' : S.public ? ' bare' : ''}">${S.short ? `<span>${esc(S.short)}</span>` : S.public ? joinHost().replace(/^([^.]+)(.+)$/, (_, a, b) => `<span>${esc(a)}</span><span>${esc(b)}</span>`) : `<span>${esc(joinHost())}</span><wbr><span>${esc('/?room=' + S.code)}</span>`}</strong></span>`;
  return S.short ? url + code : code + url;
}
// The loaded session sequence: the decision now on screen, the next one, and positions in the running order.
function seq() {
  const q = state && state.sequence; if (!q || !q.length) return null;
  const done = new Set(state.revealed || []), cur = q.indexOf(state.challenge);
  const after = q[cur + 1] || null, skipsOn = state.phase === 'closed' && after && BY[after] && BY[after].compare === state.challenge;   // a before-and-after poll may open as soon as answers are stopped, so the room does not see its own split first
  const next = cur >= 0 ? (state.phase === 'open' || (state.phase === 'closed' && !skipsOn) ? null : after) : q.find(id => !done.has(id)) || null;
  return { q, cur, next, done, title: (PRESETS[state.preset] || {}).title || 'Session sequence' };
}
// Where a decision stands in the running order: scored decisions and class polls are counted apart, so "of 8" is the number the room was told
const isPoll = x => !!BY[x] && BY[x].format === 'poll';
function posOf(id) {
  const about = x => BY[x] && (BY[x].own || BY[x].mirror); if (about(id)) return BY[id].title;   // a question about the room itself stands outside the count
  const q = ((state && state.sequence) || []).filter(x => !about(x)), poll = x => !!BY[x] && BY[x].format === 'poll', same = q.filter(x => poll(x) === poll(id));
  return same.length ? `${poll(id) ? 'Poll' : 'Decision'} ${same.indexOf(id) + 1} of ${same.length}` : '';
}
function nextButton(quiet) {
  const s = seq(); if (!s) return '';
  if (s.next) return `<button class="btn ${quiet ? 'btn-quiet' : 'btn-solid'}" data-open="${esc(s.next)}">Next: ${esc(BY[s.next].title)}</button><span class="seq-pos">${posOf(s.next)}</span>`;
  return s.done.size && state.phase !== 'results' ? `<button class="btn btn-solid" data-act="results">Show the room’s results</button>` : '';
}
function qr(text, cell = 6) { const q = qrcode(0, 'M'); q.addData(text); q.make(); const n = q.getModuleCount(); let p = ''; for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (q.isDark(r, c)) p += `M${c * cell} ${r * cell}h${cell}v${cell}h-${cell}z`; const s = n * cell; return `<svg viewBox="-${cell * 2} -${cell * 2} ${s + cell * 4} ${s + cell * 4}" role="img" aria-label="QR code for the join link" class="qr"><rect x="-${cell * 2}" y="-${cell * 2}" width="${s + cell * 4}" height="${s + cell * 4}" fill="#fff"/><path d="${p}" fill="#14203a"/></svg>` }

function setup() {
  return `<section class="wrap" style="padding-top:48px;padding-bottom:64px"><div class="section-head"><h1 class="console-h">Run a live class.</h1><p>Participants join on a laptop or phone with a code. You open one decision at a time, watch answers arrive, then reveal the class picture next to the evidence.</p></div>
  <form class="panel" data-form="create" style="padding:24px;max-width:620px;display:grid;gap:14px">
    <label class="kicker" for="title">Session name (shown to students)</label><input id="title" class="field" maxlength="80" placeholder="For example: Leading with AI, week 3">
    ${Object.keys(PRESETS).length ? `<label class="kicker" for="preset">Session sequence (optional)</label><select id="preset" class="field"><option value="">None, pick decisions as you go</option>${Object.values(PRESETS).map(p => `<option value="${esc(p.id)}">${esc(p.title)}, ${p.ids.length} decisions</option>`).join('')}</select>` : ''}
    <label class="kicker" for="pass">Instructor passcode (only if your server requires one)</label><input id="pass" class="field" type="password" autocomplete="off">
    <button class="btn btn-solid">Create the session</button></form></section>`;
}

function picker() {
  const q = filter.q.toLowerCase().replace(/[\u2018\u2019]/g, "'");   // curly and straight apostrophes match (audit 35)
  const list = LIVE.filter(c => (filter.track === 'All' || c.track === filter.track) && (filter.format === 'All' || FORMAT_NAME[c.format] === filter.format) && (!q || (c.title + ' ' + c.question + ' ' + c.concept + ' ' + BANK.sources[c.sources[0]].authors).toLowerCase().replace(/[\u2018\u2019]/g, "'").includes(q)));
  const played = new Set(state?.played || []);
  return `<div class="panel" style="padding:18px"><h2 style="font-size:18px;margin:0 0 10px">Choose a decision</h2>
    <div class="atlas-tools" style="margin:0 0 12px"><label class="search"><span class="sr-only">Search decisions</span><input id="f-q" type="search" value="${esc(filter.q)}" placeholder="Search title, idea or author"></label>
    <select id="f-track" class="seg" aria-label="Area">${['All', 'AI × Business', 'Business', 'Culture & Society', 'Judgment'].map(t => `<option ${filter.track === t ? 'selected' : ''}>${t}</option>`).join('')}</select>
    <select id="f-format" class="seg" aria-label="Format">${['All', ...new Set(Object.values(FORMAT_NAME))].map(t => `<option ${filter.format === t ? 'selected' : ''}>${t}</option>`).join('')}</select></div>
    <ul class="hist pick-list" id="pick-list">${list.map(c => `<li><span><strong>${esc(c.title)}</strong>${played.has(c.id) ? ' <span class="tag">played</span>' : ''}<br><small>${esc(c.track)}, ${FORMAT_NAME[c.format]}${c.case ? `, case step ${c.case.step} of ${c.case.of}` : ''}. ${esc(c.question)}</small></span><button class="btn btn-quiet" data-open="${c.id}">Open</button></li>`).join('') || '<li>No decision matches.</li>'}</ul></div>`;
}

// The projected list of a ranking's options: the order the phones start on (named by the server, never the study's), else a shuffle that is not the study's order
function rankList(c) {
  if (Array.isArray(c.rankStart) && c.rankStart.length === c.options.length) return c.rankStart;
  const R = rng(hash(c.id + (hash(S.code) >>> 0)));
  let o = shuffle(c.options.map((_, i) => i), R);
  for (let k = 0; k < 20 && c.rankAnswer && o.join() === c.rankAnswer.join(); k++) o = shuffle(o, R);
  return o;
}
function stage() {
  const s = state, c = s.challenge ? BY[s.challenge] : null;
  if (s.phase === 'results' && s.scoreboard) return (document.body.classList.contains('projector') && ((spotOn === 1 && spotlight(s.scoreboard)) || (spotOn && finale(s.scoreboard)))) || results(s.scoreboard);
  const sq = seq();
  if (!c && sq) return `<div class="panel card"><div class="count-row joined-n"><span class="joined-dots" aria-hidden="true">${'<i></i>'.repeat(Math.min(60, state.participants || 0))}</span><b class="num" id="joined-count">${state.participants || 0}</b><span>${state.participants === 1 ? 'person has' : 'people have'} joined</span></div><div class="next-row proj-controls">${nextButton()}</div></div>`;   // the projected waiting screen speaks to the room; the Next button is the instructor's
  if (!c) return `<div class="panel card"><h2 class="q">Nothing open yet.</h2><p class="scene">Pick a decision on the right. Students see a waiting screen until you open one.</p></div>`;
  const nextInCase = c.case && c.case.step < c.case.of ? LIVE.find(x => x.case && x.case.id === c.case.id && x.case.step === c.case.step + 1) : null;
  const projRv = s.phase === 'revealed' && !!s.aggregate && !!c.answerTitle && document.body.classList.contains('projector');
  const holds = !!(sq && sq.cur >= 0 && BY[sq.q[sq.cur + 1]] && BY[sq.q[sq.cur + 1]].compare === s.challenge);   // the next poll compares with this one: the primary button, Space, Enter and a clicker never reveal its split (loop 3)
  const controls = s.phase === 'open' ? (holds ? `<button class="btn btn-solid" data-act="close">Stop answers</button><button class="btn btn-quiet" data-act="reveal">Reveal to the room</button>` : `<button class="btn btn-quiet" data-act="close">Stop answers</button><button class="btn btn-solid" data-act="reveal">Reveal to the room</button>`)
    : s.phase === 'closed' ? (holds && sq.next ? `${nextButton()}<button class="btn btn-quiet" data-act="reveal">Reveal to the room</button>` : `<button class="btn btn-solid" data-act="reveal">Reveal to the room</button>${sq && sq.next ? nextButton(true) : ''}`)
      : `${sq ? nextButton() : nextInCase ? `<button class="btn btn-solid" data-open="${nextInCase.id}">Open case step ${nextInCase.case.step}</button>` : ''}<button class="btn btn-quiet proj-hide" data-act="lobby">Back to waiting screen</button>`;
  if (projRv && c.stage) return revealStage(c, s.aggregate, controls);   // the class projector's own reveal: a headline, the room, the study and one takeaway (loop 16)
  return `<div class="panel card"${c.stage ? ' data-told="1"' : ''}>
    ${s.phase === 'revealed' && !(c.compare && c.message) ? '' : `<p class="kicker stage-kick">${sq && sq.cur >= 0 ? `<span class="proj-pos">${posOf(s.challenge)}${c.format === 'poll' ? ', not scored' : ''}</span>` : ''}${sq && sq.cur >= 0 ? '' : esc(c.title)}</p>`}<p class="scene">${esc(c.scene)}</p>${c.message ? `<blockquote class="claim pull">${esc(c.message)}</blockquote>` : ''}${c.format === 'forecast' ? `<p class="proj-only tf-ask">True or false?</p><h2 class="q stage-h claim-h" tabindex="-1">“${esc(c.forecast.claim)}”</h2>${s.phase === 'open' || s.phase === 'closed' ? '<p class="fc-ask">Is this what the study found? Choose true or false, then how sure you are.</p>' : ''}` : `<h2 class="q stage-h" tabindex="-1">${esc(c.question)}</h2>${c.mirror ? `<p class="mir-ask">${esc(c.mirror.ask)}</p>` : ''}`}<p class="stage-meta m-${s.phase}"><strong>${{ open: 'Answers are open.', closed: 'Answers are closed.', revealed: 'Revealed.', lobby: 'Waiting screen.', results: 'Results.' }[s.phase]}</strong> <span class="proj-hide">${sq && sq.cur >= 0 ? `${posOf(s.challenge)}. ` : ''}${c.format === 'poll' ? 'Not scored. ' : ''}${FORMAT_NAME[c.format]}, ${esc(c.track)}${c.case ? `, case step ${c.case.step} of ${c.case.of}` : ''}.</span></p>
    ${c.format === 'multi' && s.phase !== 'revealed' ? '<p class="kicker fc-ask">Choose two.</p>' : ''}
    ${c.format === 'allocate' && s.phase !== 'revealed' ? `<p class="kicker">Spread ${(c.allocate && c.allocate.total) || 100} points by how likely each option is to be the one that worked best.</p>` : ''}
    ${c.format === 'causal' && c.dag ? `<p class="kicker proj-factors">Factors in play: ${c.dag.nodes.map(n => n.mask && s.phase !== 'revealed' ? '?' : esc(n.label)).join(', ')}</p>` : ''}
    ${['choice', 'causal', 'multi', 'poll'].includes(c.format) ? `<ol class="present-opts proj-prelist${c.permuted ? ' nonum' : ''}">${order(c).map(o => `<li>${esc(o.t)}</li>`).join('')}</ol>` : ''}
    ${c.format === 'rank' && s.phase !== 'revealed' ? `<ul class="present-opts">${rankList(c).map(i => `<li>${esc(c.options[i])}</li>`).join('')}</ul>` : ''}${c.format === 'allocate' && s.phase !== 'revealed' ? `<ul class="present-opts">${order(c).map(o => `<li>${esc(o.t)}</li>`).join('')}</ul>` : ''}
    ${c.format === 'delegate' ? `<p class="kicker proj-prelist">Route each task to: ${c.delegate.choices.map(esc).join(', ')}</p><ul class="present-opts proj-prelist">${c.delegate.tasks.map(t => `<li>${esc(t.text)}</li>`).join('')}</ul>` : ''}
    <div class="count-row${s.participants ? '' : ' nobody'}">${s.participants && s.participants <= 60 ? `<span class="who-dots" style="--n:${s.participants > 40 ? Math.ceil(s.participants / 2) : s.participants}" aria-hidden="true">${litDots(s)}</span>` : ''}<b class="num" id="resp-count">${s.responses}</b><span>of ${s.participants} <span class="proj-hide">${s.participants === 1 ? 'participant' : 'participants'} </span>answered</span><span class="meter-bar"><i style="width:${s.participants ? Math.round(100 * s.responses / s.participants) : 0}%"></i></span></div>
    ${projRv ? '' : `<div class="next-row proj-controls">${controls}</div>`}
    ${s.phase === 'revealed' && c.answerTitle ? `<div class="lessons proj-left">${c.format === 'causal' && c.dag && c.dag.edges && c.dag.edges.length ? projDag(c.dag) : ''}<p class="pl-explain">${esc(c.explain)}</p><div class="lesson"><h3>For a manager</h3><p>${esc(c.implication)}</p></div><div class="lesson"><h3>Where the evidence comes from</h3><p>${esc(c.boundary)}</p></div>${(src => src ? `<p class="kicker pl-cite">${esc(src.authors)} (${src.year}), ${esc(src.venue)}.</p>` : '')(BANK.sources[c.sources[0]])}</div>` : ''}
    ${s.phase === 'revealed' && s.aggregate ? (c.answerTitle ? (projRv ? `<div class="rv-col">${reveal(c, s.aggregate)}<div class="next-row proj-controls">${controls}</div></div>` : reveal(c, s.aggregate)) : '<p class="kicker">Loading the evidence…</p>') : ''}</div>`;   // projected, the controls close the evidence column, so Next is in view and costs no height under the explanation (council round 2)
}

// ---- The projected reveal as a stage (loop 16): the laptops carry the explanation, the scoring rule and the lessons, the screen carries one answer.
// On the press that reveals, the room's answers come first and the study's result about 1.5 s later. A reload, a window opened later and
// prefers-reduced-motion show the final state at once: only a window that itself saw the answers turn into the reveal plays the delay.
const STUDY_DELAY = 1500; let revealAt = 0, spotAt = 0, spotOn = 0, dots = false;   // the projected results after a press: 1 the biggest miss, 2 the closing screen; 0 after a reload, the full card
let sinceStep = -1e9;   // when the class last moved on: a clicker press that comes too soon after it is a second press by mistake
let lit = { id: '', n: 0 };   // one dot per person in the room: it turns amber when somebody answers, and only the new ones move (loop 45)
function litDots(s) { const was = lit.id === s.challenge ? lit.n : 0; if (lit.id !== s.challenge || lit.n !== s.responses) lit = { id: s.challenge, n: s.responses }; return Array.from({ length: s.participants }, (_, i) => `<i${i < s.responses ? ` class="on${i >= was ? ' new' : ''}"` : ''}></i>`).join('') }
function noteReveal(prev, next) {
  if (prev && (prev.phase !== next.phase || prev.challenge !== next.challenge)) sinceStep = performance.now();
  if (next.phase !== 'revealed') { revealAt = 0; return }
  if (prev && prev.challenge === next.challenge && (prev.phase === 'open' || prev.phase === 'closed') && !matchMedia('(prefers-reduced-motion: reduce)').matches) revealAt = performance.now();
}
// Everyone who answered is a dot, and the dots on a row are the people who chose it. Two lines fill column by column, so the length is the share. A room too large for dots gets a bar
const people = (r, n, few, most = n) => r.n && n <= 45 ? `<span class="stg-ppl${n > 12 ? ' two' : ''}${few ? '' : ' four'}" style="--c:${Math.max(8, n > 12 ? Math.ceil(most / 2) : most)}" aria-hidden="true">${Array.from({ length: r.v }, (_, i) => `<i class="on${r.ev ? ' ev' : ''}" style="--i:${i}"></i>`).join('')}</span>` : '';
function stageRows(rows, max, stacked) {   // one row per answer or result: its words, a bar from zero and its number
  return `<div style="flex-grow:${rows.length};--nw:${Math.max(...rows.map(r => String(r.show ?? r.v).length)) + .5}ch" class="stg-rows${stacked ? ' stacked' : rows.some(r => r.label.length > 22) ? ' long' : ''}">${rows.map(r => `<div class="stg-row"><span class="stg-lab">${esc(r.label)}${r.tag ? ` <em class="stg-tag late"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 8.6l4 4L14 3.4"/></svg><span class="sr-only">${esc(r.tag)}</span></em>` : ''}</span>${(p => p && `<b class="num">${esc(r.show ?? r.v)}</b>${p}`)(people(r, max, rows.length < 4, Math.max(...rows.map(x => x.v || 0)))) || `<span class="stg-track" aria-hidden="true"><i style="width:${Math.max(0, Math.min(100, (r.v || 0) / Math.max(max, 1e-9) * 100))}%"${r.ev ? ' class="ev"' : ''}></i></span><b class="num">${esc(r.show ?? r.v)}</b>`}</div>`).join('')}</div>`;
}
// A headline that can stand on one line is set to the size that does it; a longer one wraps at full size
const headSize = t => { const f = 186 / Math.max(1, String(t).length); return f < 3.05 && f >= 2.8 ? ` style="--hs:${f.toFixed(2)}"` : '' };
const stagePanel = (title, side, body, late) => `<section class="stg-panel${late ? ' late' : ''}"><h3><span>${esc(title)}</span>${side ? `<small>${esc(side)}</small>` : ''}</h3>${body}</section>`;
// The study's result as a picture of what was counted: a field of one hundred for a share, a stair for a course over time, a line from before to after, a span for a spread
function studyPicture(c, groups, unit, hi) {
  if (groups.length !== 1) return '';
  const R = groups[0].rows, on = i => hi[1] === i, num = r => esc(r[2] || r[1] + unit), T = (x, y, t, k, a = 'middle') => `<text x="${x}" y="${y}" text-anchor="${a}" class="pic-${k}">${esc(t)}</text>`;
  const pic = (h, b) => `<svg class="stg-pic" viewBox="0 0 560 ${h}" role="img" aria-label="${esc(R.map(r => `${r[0]}: ${r[2] || r[1] + unit}`).join('. '))}">${b}</svg>`;
  if (c.id === 'civic-wallet-experts') { let k = 0; const p = 28, B = [[R[0][1], R[0][0], ''], [100 - R[0][1] - R[1][1], 'Neither', ' no'], [R[1][1], R[1][0], ' ev']], x = [0, 278, 560];   // one group of economists, so one field: a fall, neither, a rise
    return pic(310, B.map(([n, lab, e], i) => { const a = i === 1 ? 'middle' : i ? 'end' : 'start', X = i === 1 ? (Math.floor(R[0][1] / 5) * p + (100 - R[1][1]) / 5 * p) / 2 : x[i]; return `<g>${Array.from({ length: n }, () => { const q = k++; return `<rect x="${(q / 5 | 0) * p}" y="${84 + q % 5 * p}" width="23" height="23" rx="2" class="pic-sq${e}" style="--i:${q}"/>` }).join('')}<g>${T(X, 62, n + '%', 'num' + e, a)}${T(X, 258, lab, 'lab', a)}</g></g>` }).join('')) }
  if (c.id === 'dimant-deviant-choice') { const y = 226, len = (R[1][1] - R[0][1]) * 13;   // the amber arrow the keynote shows next, 13 px for one point
    const h = (R[2][1] - R[0][1]) * 13, lab = (x, a, b) => T(x, y + 30, a, 'lab') + T(x, y + 56, b, 'lab');   // no fine and no message is the line itself, so its figure stands on it
    return pic(334, `<path d="M0,${y}H560" class="pic-base"/><g class="pic-in" style="--i:0">${T(496, y - 14, num(R[0]), 'num')}${lab(496, 'No fine,', 'no message')}</g><g class="pic-in" style="--i:1"><path d="M304,${y}V${y - h + 24}H292L317,${y - h}L342,${y - h + 24}H330V${y}Z" class="pic-box no"/>${T(317, y - h - 12, num(R[2]), 'num')}${lab(317, 'Small fine plus', '“most others comply”')}</g><g class="pic-in" style="--i:2"><path d="M55,${y}V${y - len + 62}H27L99,${y - len}L171,${y - len + 62}H143V${y}Z" class="pic-box ev"/>${T(186, y - 110, num(R[1]), 'num ev huge', 'start')}${lab(99, 'Small fine plus', '“most think it’s right”')}${T(0, y + 100, c.stage.beside, 'lab', 'start')}</g>`) }
  if (c.id === 'civic-wallet-rank') return pic(318, R.map((r, i) => { const x = 85 + i * 195, y = 214 - (r[1] - 46) * 4.4, e = on(i) ? ' ev' : ''; return `<g class="pic-in" style="--i:${i}"><rect x="${x - 60}" y="${y - 40}" width="120" height="80" rx="9" class="pic-wal${e}"/><path d="M${x - 60},${y - 20}H${x + 60}M${x + 60},${y - 6}H${x + 26}a12,12 0 0 0 0,24H${x + 60}" class="pic-wal${e}"/><g>${T(x, y - 58, num(r), 'num' + e)}${T(x, y + 70, r[0], 'lab')}</g></g>` }).join(''));   // three wallets, the fuller the higher
  if (unit === '%') return `<div class="stg-fields n${R.length}">${R.map((r, i) => `<div class="stg-field${on(i) ? ' ev' : ''}"><b class="num">${num(r)}</b><svg viewBox="0 0 100 100" aria-hidden="true">${Array.from({ length: 100 }, (_, k) => `<rect x="${k % 10 * 10 + 1}" y="${91 - (k / 10 | 0) * 10}" width="8" height="8" rx="1"${k < Math.round(r[1]) ? ` class="on" style="--i:${k}"` : ''}/>`).join('')}</svg><span>${esc(r[0])}</span></div>`).join('')}</div>`;
  if (c.id === 'bz08') { const X = [0, 112, 424, 560], Y = v => 300 - v * 12.2;   // one staircase: four weeks before, twelve with the fine, four after
    return pic(270, R.map((r, i) => { const m = (X[i] + X[i + 1]) / 2, e = i ? ' ev' : '', w = i === 1 ? [r[0]] : r[0].split(/ (?=the fine$|fine ended)/); return `<g class="pic-in" style="--i:${i}"><path d="M${X[i]},${Y(R[i ? i - 1 : 0][1]) + (i ? 4 : 0)}V${Y(r[1])}H${X[i + 1]}" class="pic-line${e}"/><g>${T(i === 2 ? 560 : m, Y(r[1]) - 16, r[2] || String(r[1]), 'num' + e, i === 2 ? 'end' : 'middle')}${w.map((t, j) => T(m, Y(r[1]) + 32 + j * 25, t, 'lab')).join('')}</g></g>` }).join('')) }
  if (c.id === 'dimant-observability-choice') { const U = 126, y0 = 176, n = 10;   // the charity's dollar as a stack of coins: the dashed line is the dollar every stack began with
    return pic(300, `<path d="M0,${y0 - U}H560" class="pic-start"/>${T(0, y0 - U - 12, 'Start: $1.00', 'lab', 'start')}` + R.map((r, i) => { const x = 84 + i * 186, e = on(i) ? ' ev' : '', w = i === 2 ? ['Asked what others', 'did, then watched'] : [r[0]], h = r[1] * U, k = Math.round(r[1] * n); return `<g class="pic-in" style="--i:${i}">${Array.from({ length: k }, (_, q) => `<ellipse cx="${x}" cy="${y0 - 9 - q * (h - 18) / (k - 1)}" rx="52" ry="9" class="pic-coin${e}"/>`).join('')}<g>${T(x, y0 + 52, num(r), 'num' + e)}${w.map((t, j) => T(x, y0 + 86 + j * 28, t, 'lab')).join('')}</g></g>` }).join('')) }
  if (c.id === 'biz05') return pic(300, `<circle cx="16" cy="246" r="10" class="pic-dot"/>` + R.map((r, i) => { const y = 246 - r[1] * 176, e = on(i) ? ' ev' : ''; return `<g class="pic-in" style="--i:${i}"><path d="M16,246L330,${y}" class="pic-line${e}"/>${/smiley/i.test(r[0]) ? `<g class="pic-face"><circle cx="330" cy="${y}" r="24"/><path d="M322,${y - 7}v1M338,${y - 7}v1M320,${y + 6}q10,10 20,0"/></g>` : `<circle cx="330" cy="${y}" r="14" class="pic-dot${e}"/>`}<g>${T(368, y + 8, '+' + (r[2] || r[1]), 'num' + e, 'start')}${T(368, y + 40, r[0], 'lab', 'start')}</g></g>` }).join(''));   // both groups start from one point
  if (c.id === 'dimant-polarizednorms-choice') return pic(330, R.map((r, i) => { const w = Math.sqrt(r[1]) * 152, y = 118 + i * 170, man = x => `<circle cx="${x}" cy="${y - 44}" r="15"/><path d="M${x - 21},${y + 32}v-34a21,21 0 0 1 42,0v34z"/>`;   // two people as far apart as the choices were: the distance is the square root of the variance
    return `<g class="pic-in pic-two${i ? ' ev' : ''}" style="--i:${i}">${T(280, y - 78, r[0], 'lab big')}${man(280 - w)}${man(280 + w)}<path d="M${280 - w + 40},${y}H${280 + w - 40}M${280 - w + 58},${y - 15}l-18,15l18,15M${280 + w - 58},${y - 15}l18,15l-18,15" class="pic-line pic-span${i ? ' ev' : ''}"/></g>` }).join(''));
  return '';
}
function studyPanel(c) {
  const st = c.stage, ch = c.chart, unit = st.unit ?? (ch && ch.unit) ?? '', hi = st.highlight || [0, ch ? ch.highlight : -1];
  const groups = st.groups || (ch ? [{ rows: ch.labels.map((l, i) => [l, ch.values[i]]) }] : []); if (!groups.length) return '';
  const cap = st.caption ?? (ch && ch.note), pic = studyPicture(c, groups, unit, hi);
  if (pic) return stagePanel('The study', '', (groups[0].label ? `<h4>${esc(groups[0].label)}</h4>` : '') + pic + (cap ? `<p class="stg-cap">${esc(cap)}</p>` : ''), true);
  const max = unit === '%' ? 100 : Math.max(...groups.flatMap(g => g.rows.map(r => r[1]))) * 1.02;
  return stagePanel('The study', '', groups.map((g, k) => `${g.label ? `<h4>${esc(g.label)}</h4>` : ''}${stageRows(g.rows.map(([label, v, show], i) => ({ label, v, show: show || v + unit, ev: hi[0] === k && hi[1] === i })), max, true).replace('stg-rows stacked', unit === '%' ? 'stg-rows stacked' : 'stg-rows stacked no-track')}`).join('') + (cap => cap ? `<p class="stg-cap">${esc(cap)}</p>` : '')(st.caption ?? (ch && ch.note)), true);
}
function stageStrip(c, a, say = { ev: 'Study', med: 'Your middle guess' }) {   // every answer as a dot on the study's own axis, full width: the study's figure, the band that counts as a match and, where it exists, the men's own guess
  const e = c.estimate, u = e.unit ?? '%', W = 1200, H = 412, L = 30, R = W - 30, top = 92, base = 336, lo = a.lo, hi = c.id === 'dimant-proximity-estimate' && !(a.points || []).some(([v]) => v > 120) ? 120 : a.hi, sx = v => L + (Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo) * (R - L), m = v => String(v).replace(/^-/, '\u2212') + u;
  const pts = a.points || [], all = pts.flatMap(([v, n]) => Array(n).fill(v)).sort((x, y) => x - y), pile = r => { const last = []; return all.map(v => { const x = sx(v); let k = 0; while (last[k] != null && x - last[k] < 2 * r) k++; last[k] = x; return [x, k, v] }) };   // nobody is hidden: a dot that would touch its neighbour stands on top of it
  let r = 17, P = pile(r); while (r > 1.5 && (Math.max(0, ...P.map(p => p[1])) + 1) * 2 * r > base - top) P = pile(r -= .5);
  const ex = sx(e.target);
  const end = (x, w) => x > R - w ? 'end' : x < L + w ? 'start' : 'middle', med = a.median == null ? null : Math.round(a.median), mdx = med == null ? 0 : sx(med), al = e.also, ax = al ? sx(al.value) : 0, left = al && al.value < e.target;
  const dots = P.map(([x, k, v]) => `<circle cx="${x}" cy="${base - r - 2 * r * k}" r="${Math.max(1.5, r - .8)}" class="ds-dot${Math.abs(v - e.target) <= e.tolerance ? ' hit' : ''}"/>`).join(''), ref = c.id === 'dimant-proximity-estimate' ? 100 : null;   // the group that saw no choices
  return `<section class="stg-panel stg-wide"><h3 class="sr-only"><span>This room</span></h3><svg class="stg-strip dot-strip" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`The room’s answers, ${a.n} in all${med == null ? '' : `, median ${m(med)}`}. ${say.ev === 'Study' ? `The study found ${m(e.target)}. Answers from ${m(Math.max(lo, e.target - e.tolerance))} to ${m(Math.min(hi, e.target + e.tolerance))} count as a match` : `${say.ev}: ${m(e.target)}`}${al ? `. ${al.label}` : ''}`)}">${dots}<line x1="${L}" y1="${base}" x2="${R}" y2="${base}" class="ds-axis"/><text x="${L}" y="${base + 30}" class="ds-tick">${esc(m(lo))}</text><text x="${R}" y="${base + 30}" text-anchor="end" class="ds-tick">${esc(m(hi))}</text>${ref == null ? '' : `<line x1="${sx(ref)}" y1="${top - 34}" x2="${sx(ref)}" y2="${base}" class="ds-ref"/><text x="${sx(ref) + 12}" y="${top - 14}" class="ds-tick">${ref}, saw nothing</text><g class="late"><path d="M${sx(ref)},${top - 6}H${ex + 24}" class="ds-fall"/><path d="M${ex + 3},${top - 6}l26,-15v30z" class="ds-head"/></g>`}${med == null ? '' : `<line x1="${mdx}" y1="${base}" x2="${mdx}" y2="${base + 16}" class="ds-med"/><text x="${mdx}" y="${base + 54}" text-anchor="${end(mdx, 200)}" class="stg-med">${say.med} ${esc(m(med))}</text>`}<g class="late"><line x1="${ex}" y1="${top - 34}" x2="${ex}" y2="${base}" class="ds-ev"/><text x="${ex}" y="44" text-anchor="${end(ex, 140)}" class="stg-ev">${say.ev} ${esc(m(e.target))}</text>${al ? `<line x1="${ax}" y1="${top - 44}" x2="${ax}" y2="${base}" class="ds-also"/><text x="${ax + (left ? -12 : 12)}" y="${top - 24}" text-anchor="${left ? 'end' : 'start'}" class="stg-also">${esc(al.label)}</text>` : ''}</g></svg></section>`;
}
// Before and after on one set of people: every person is a line from the first answer to the second, amber lines moved to the answer the message points to and white lines moved away
function flow(o, m) {
  if (o.length !== 2 || !m.both) return '';
  const [t, u] = o, b = m.bothBefore, a = m.bothAfter, into = (m.moved + a[t.i] - b[t.i]) / 2, out = m.moved - into, W = 1200, H = 396, y0 = 46, y1 = H - 42, p = Math.min(10, (y1 - y0 - 40) / m.both), L = 96, Q = W - 96, Y = (i, low) => low ? y1 - (i + .5) * p : y0 + (i + .5) * p;
  if (into < 0 || out < 0 || into % 1) return '';
  const one = (y, z, mv, i) => `<g class="fl${mv ? ' mv' : ''}${mv === 2 ? ' aw' : ''}" style="--i:${i}"><path pathLength="1" d="M${L},${y}C${W / 2},${y} ${W / 2},${z} ${Q},${z}"/><circle cx="${L}" cy="${y}" r="${p * .42}"/><circle cx="${Q}" cy="${z}" r="${p * .42}" class="to"/></g>`, seq = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');
  const s0 = b[t.i] - out, s1 = b[u.i] - into, mid = (n, low) => Y((n - 1) / 2, low) + 19, num = (x, n, low, an) => `<text x="${x}" y="${mid(Math.max(1, n), low)}" text-anchor="${an}" class="pic-num">${n}</text>`;
  return `<section class="stg-panel stg-wide"><h3><span>Before the message</span><span class="fl-after">After the message</span></h3><svg class="stg-pic" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.map(x => `${x.t}: ${b[x.i]} before, ${a[x.i]} after`).join('. '))}">${seq(s0, i => one(Y(i, 0), Y(i, 0), 0, i))}${seq(s1, i => one(Y(i, 1), Y(i, 1), 0, s0 + i))}${seq(out, i => one(Y(s0 + i, 0), Y(s1 + out - 1 - i, 1), m.target === u.t ? 1 : 2, i))}${seq(into, i => one(Y(s1 + i, 1), Y(s0 + into - 1 - i, 0), m.target === u.t ? 2 : 1, out + i))}${num(0, b[t.i], 0, 'start')}${num(0, b[u.i], 1, 'start')}<g class="late">${num(W, a[t.i], 0, 'end')}${num(W, a[u.i], 1, 'end')}</g><text x="${L}" y="28" class="pic-lab fl-lab">${esc(t.t)}</text><text x="${L}" y="${H - 8}" class="pic-lab fl-lab">${esc(u.t)}</text></svg></section>`;
}
let bigFix = null;   // the number of the person whose fix fills the screen while the room talks about it
let hideFixes = false;   // H in the show: the closing answers without the words people wrote
const bigVoice = () => bigFix != null && !hideFixes && (state.voices || []).find(v => v.number === bigFix && v.note);
function revealStage(c, a, controls) {
  const f = c.format, st = c.stage, cmp = f === 'poll' ? a.compare : null, rows = (cnt, right = [], tag = '') => order(c).map(x => ({ label: x.t, n: 1, v: cnt[x.i], ev: right.includes(x.i), tag: right.includes(x.i) ? tag : '' }));
  let head = c.answerTitle, sub = '', body = '', lateHead = true, note = st.note || '';
  if (f === 'estimate') body = stageStrip(c, a);
  else if (c.mirror && a.mirror) {   // the room as its own study: every dot is one person's guess, the line is what the room said
    const m = a.mirror, med = m.median == null ? null : Math.round(m.median); head = `${m.yes}% of you said yes.${med == null ? '' : ` You guessed ${med}%`}`;
    body = stageStrip({ id: c.id, estimate: { min: 0, max: 100, unit: '%', target: m.yes, tolerance: 5 } }, { n: a.n, points: m.points, median: m.median, lo: 0, hi: 100 }, { ev: 'This room', med: 'Your middle guess' }) }
  else if (cmp && cmp.both) { const h = cmpWords(cmp); head = h.big; sub = h.dir; if (cancels(cmp) && !(cmp.towards > 0 && cmp.towards < cmp.moved)) sub += ' ' + CANCEL_NOTE;
    body = flow(order(c), cmp) || stagePanel('Before the message', '', stageRows(rows(cmp.bothBefore), cmp.both, true)) + stagePanel('After the message', '', stageRows(rows(cmp.bothAfter), cmp.both, true), true) }
  else if (c.own && bigVoice()) { const v = bigVoice(); lateHead = false; head = v.note;   // the words this person wrote, and the four questions to put to them, their own one lit
    body = `<ol class="own-big">${c.options.map((t, i) => `<li${i === v.answer ? ' class="on"' : ''}><b>${i + 1}</b><span>${esc(t)}</span></li>`).join('')}</ol>` }
  else if (c.own) { lateHead = false; let k = 0;   // the screen that stays up while the room talks: one person, one dot, and beside it the fix that the person named
    const said = i => (state.voices || []).filter(v => v.answer === i && v.note).map(v => v.note), named = !hideFixes && (state.voices || []).some(v => v.note), d = named ? 26 : 60, cols = Math.max(6, Math.ceil(Math.max(...a.counts) / (a.n > 12 ? 2 : 1)));
    body = `<div class="own-rv${named ? ' named' : a.n > 12 ? ' two' : ''}" style="--d:${d}px;--c:${cols};--f:30px;zoom:${Math.max(1, Math.min(innerWidth / 1280, innerHeight / 720)).toFixed(3)}">${c.options.map((t, i) => { const w = named ? said(i) : []; return `<p>${esc(t)}${st.reminders ? `<small>${esc(st.reminders[i])}</small>` : ''}</p><b class="num">${a.counts[i]}</b><span>${w.map(x => `<em><i style="--i:${k++}"></i>${esc(x)}</em>`).join('')}${(x => x && named ? `<em class="bare">${x}</em>` : x)(Array.from({ length: a.counts[i] - w.length }, () => `<i style="--i:${k++}"></i>`).join(''))}</span>` }).join('')}</div>` }
  else if (f === 'poll') { if (cmp) head = 'Nobody has answered both polls yet'; lateHead = false; body = stagePanel('This room', '', stageRows(rows(a.counts), Math.max(1, a.n), true)) }
  else {
    let room = '';
    if (f === 'forecast') { const cnt = fn => (a.points || []).filter(([v]) => fn(v)).reduce((x, [, k]) => x + k, 0), t = !!c.forecast.truth, mid = cnt(v => v === 50), said = (c.stage || {}).said || ['Said true', 'Said false'], R = [{ label: said[0], v: cnt(v => v > 50), ev: t }, { label: said[1], v: cnt(v => v < 50), ev: !t }]; if (mid) R.push({ label: 'Said 50, unsure', v: mid });
      room = stageRows(R.map(r => ({ ...r, n: 1, tag: r.ev ? 'the study’s answer' : '' })), Math.max(1, a.n), true) }
    else if (f === 'rank') { const P = a.pairs || [], k = P.length - 1, w = ['None', 'One', 'Two', 'Three', 'Four', 'Five', 'Six'];   // how close the orders came, never which item the room put first
      room = stageRows((k === 3 ? [['The opposite order', P[0]], ['Something in between', P[1] + P[2]], ['The study’s order', P[3]]].map(([label, v], i) => ({ label, v, n: 1, ev: i === 2 })) : P.map((v, i) => ({ label: i === k ? `All ${(w[k] || String(k)).toLowerCase()} pairs` : i ? `${w[i] || i} of ${(w[k] || String(k)).toLowerCase()} pairs` : 'None', v, n: 1, ev: i === k, tag: i === k ? 'the study’s order' : '' }))).reverse(), Math.max(1, a.n), true) + (k === 3 ? '' : '<p class="stg-cap">Pairs in the study’s order, per answer.</p>') }
    else room = stageRows(rows(a.counts, f === 'multi' ? c.multiAnswers : [c.answer], f === 'multi' ? 'in the study' : 'the study’s answer'), Math.max(1, a.n), true);
    const k = f === 'multi' ? c.multiAnswers.length : 0, two = k === 2 && a.counts.reduce((x, y) => x + y, 0) === 2 * a.n;   // two picks each, so the rows add up to twice the people
    body = (a.n ? stagePanel('This room', two ? `${a.n} ${a.n === 1 ? 'person' : 'people'}, two picks each` : '', room) : '') + studyPanel(c);   // without a single answer the study has the screen to itself
  }
  const src = BANK.sources[c.sources[0]], q = f === 'forecast' ? `The claim: “${esc(c.forecast.claim)}”` : c.message ? `“${esc(c.message)}”` : esc(c.question), left = revealAt ? STUDY_DELAY - (performance.now() - revealAt) : -9999, play = left > -500, late = lateHead ? ' late' : '';
  return `<div class="stg${play ? ' stg-play' : ''}${cmp ? ' stg-m2' : ''}${c.own && bigVoice() ? ' stg-big' : ''}"${play ? ` style="--late:${Math.round(left)}ms"` : ''}><h2 class="stage-h stg-q${f === 'forecast' && !c.forecast.truth && !st.said ? '' : ' sr-only'}" tabindex="-1">${q}</h2>${/Dimant/.test(src.authors_full || src.authors) ? `<p class="stg-kick${late}">Our study</p>` : ''}<p class="stg-head${late}"${c.own && bigVoice() ? ` style="--z:${head.length > 21 ? 8.6 : Math.min(15, 88 / (.56 * head.length)).toFixed(1)}"` : headSize(head)}>${esc(head)}</p>${sub ? `<p class="stg-sub${late}">${esc(sub.trim()).replace(/^\d+ moved to “[^”]+”/, '<strong>$&</strong>')}</p>` : ''}<div class="stg-panels">${body}</div>${st.takeaway ? `<p class="stg-take late"><span class="sb-take-k">Takeaway</span> ${esc(st.takeaway)}</p>` : ''}<p class="stg-cite late">${c.own ? '' : `${note ? esc(note) + ' ' : ''}${esc(src.authors)} (${src.year}), ${esc(src.venue)}.${st.cite ? ' ' + esc(st.cite) : ''}`}</p><div class="next-row proj-controls">${controls}</div></div>`;
}
// The room's middle answer and the study's figure, alone and as large as the box allows
function gapPicture(e, text) {
  const f = String(e.target).replace(/^-/, '\u2212') + (e.unit ?? '%'), z = Math.min(252, 860 / Math.max(text.length, f.length)), n = (x, t, l, c) => `<g class="${c}"><text x="${x}" y="300" text-anchor="middle" class="gap-num" style="--z:${z.toFixed(0)}px">${esc(t)}</text><text x="${x}" y="384" text-anchor="middle" class="gap-lab">${l}</text></g>`;
  return `<section class="stg-panel stg-wide"><svg class="stg-pic" viewBox="0 0 1200 460" role="img" aria-label="${esc(`Your middle guess ${text}. The study, ${f}`)}">${n(300, text, 'Your middle guess', '')}${n(900, f, 'The study', 'late ev')}</svg></section>`;
}
// The first results screen: the decision where the largest share of the room agreed on a wrong answer, alone at full size. The next press shows the full card.
// How often the room was wrong when it felt sure: one dot for each answer given with that certainty. All of them stay white while the room guesses, then the wrong ones turn red
function sureStage(sb) {
  const s = sb.sure; if (!s || s.n < 10 || s.right / s.n >= s.from / 100) return '';   // a room that was as good as it felt has no such story
  const W = 1200, wrong = s.n - s.right, f = R => Math.min(W / Math.ceil(s.n / R), 370 / R), R = [2, 3, 4, 5, 6, 7].reduce((a, b) => f(b) > f(a) ? b : a), cols = Math.ceil(s.n / R), p = Math.min(110, f(R)), px = cols > 1 ? Math.min((W - p) / (cols - 1), p * 1.4) : p, x0 = 0, H = p * R + 82, pct = Math.floor(100 * s.right / s.n + .5);
  const el = dots ? 0 : performance.now() - spotAt, play = !dots && spotAt && el < 7200, end = x0 + px * (cols - 1) + p;
  const ask = `You were at least ${s.from}% sure. How many answers are wrong?`, head = `When you felt sure, you were wrong ${100 - pct}% of the time`;
  return `<div class="stg stg-spot stg-sure${dots ? ' spot-wait' : play ? ' spot-play' : ''}"${play ? ` style="--el:-${Math.round(el)}ms"` : ''}><h2 class="stg-head stage-h sb-title" tabindex="-1"${headSize(ask)}${play ? ` data-ask="${ask}"` : ''}>${dots ? ask : `<span class="late">${head}</span>`}</h2><div class="stg-panels"><section class="stg-panel stg-wide"><svg class="stg-pic" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMinYMid" role="img" aria-label="${s.right} right, ${wrong} wrong">${Array.from({ length: s.n }, (_, i) => `<circle cx="${(x0 + px * Math.floor(i / R) + p * .5).toFixed(1)}" cy="${(p * (i % R + .5)).toFixed(1)}" r="${(p * .41).toFixed(1)}" class="${i < s.right ? 'sure-r' : 'sure-w'}"/>`).join('')}<g class="late"><text x="${x0}" y="${p * R + 70}" class="pic-num">${s.right} right</text><text x="${end}" y="${p * R + 70}" text-anchor="end" class="pic-num sure-n">${wrong} wrong</text></g></svg></section></div><div class="next-row proj-controls"><button class="btn btn-solid" data-act="results-all">Show all the room’s results</button><button class="btn btn-quiet proj-exit" data-act="projector">Exit projector view</button></div></div>`;
}
function spotlight(sb) {
  const told = sureStage(sb); if (told) return told;
  const D = Object.fromEntries(sb.decisions.map(d => [d.id, d])), d = sb.misses.map(id => D[id]).find(x => x && x.format !== 'rank' && BY[x.id]); if (!d) return '';   // a ranking is left to the full card: the screen never says at full size what the room put first
  const c = BY[d.id], pct = d.miss.pct + '%', who = (/^\d+% of (.+?) (?:chose|said|estimated|put) /.exec(d.miss.parts[0][1]) || [])[1] || 'this room', q = t => '“' + t + '”';
  const big = (t, cap) => `<p class="spot-big${t.length > 8 ? ' words' : ''}">${esc(t)}</p>${cap ? `<p class="spot-cap">${esc(cap)}</p>` : ''}`; let room, study, gap = '', line = '';
  if (d.format === 'estimate') { const u = c.estimate.unit ?? '%', m = x => x.map(([b, t]) => b ? `<strong>${esc(t)}</strong>` : esc(t)).join(''); room = big(d.popular.text, 'Your middle guess'); study = big(String(c.estimate.target).replace(/^-/, '\u2212') + u, c.estimate.label);
    const med = parseFloat(String(d.popular.text).replace('\u2212', '-')); if (!isNaN(med)) gap = gapPicture(c.estimate, d.popular.text) }
  else if (d.format === 'forecast') { room = big(pct, `of ${who} said the claim was ${d.popular.text}`); study = big(c.forecast.truth ? 'True' : 'False', 'is what the study found') }
  else { const right = d.format === 'multi' ? c.multiAnswers.map(i => q(c.options[i])).join(' and ') : d.format === 'allocate' ? '' : q(c.options[c.answer]); if (!right) return '';
    room = big(pct, `of ${who} chose ${d.miss.parts.slice(1, d.format === 'multi' ? 4 : 2).map(x => x[1]).join('')}`); study = big(right, '') }
  const el = performance.now() - spotAt, play = gap && spotAt && el < 2200;   // a redraw in the middle of the motion carries on from where it was
  return `<div class="stg stg-spot${play ? ' spot-play' : ''}"${play ? ` style="--el:-${Math.round(el)}ms"` : ''}><h2 class="stg-head stage-h sb-title" tabindex="-1"${headSize('What most of this room got wrong')}>What most of this room got wrong</h2><p class="spot-q">${d.format === 'forecast' ? `“${esc(c.forecast.claim)}”` : esc((d.format === 'estimate' && c.stage && c.stage.question) || c.question)}</p><div class="stg-panels">${gap || stagePanel('This room', '', room) + stagePanel('The study', '', study)}</div>${line ? `<p class="spot-line">${line}</p>` : ''}<div class="next-row proj-controls"><button class="btn btn-solid" data-act="results-all">Show all the room’s results</button><button class="btn btn-quiet proj-exit" data-act="projector">Exit projector view</button></div></div>`;
}

// How often a guess would match, for one decision: every way to answer that counts as a match, over every way to answer
function chanceOf(c) {
  const fact = n => n <= 1 ? 1 : n * fact(n - 1), n = (c.options || []).length, f = c.format;
  if (f === 'forecast') return .5;
  if (f === 'choice' || f === 'causal') return 1 / n;
  if (f === 'rank' && !(c.rankTies || []).length) return 1 / fact(n);
  if (f === 'multi') { const k = c.pick || c.multiAnswers.length; return fact(k) * fact(n - k) / fact(n) }
  if (f === 'estimate' && c.estimate.tolerance != null) { const e = c.estimate, s = e.step || 1; return (Math.floor((Math.min(e.max, e.target + e.tolerance) - Math.max(e.min, e.target - e.tolerance)) / s) + 1) / (Math.round((e.max - e.min) / s) + 1) }
  return null;
}
// The closing screen of a class session (loop 18): the top three and the share of the room that matched each study, with what a guess would give marked on every bar
function finale(sb) {
  if (!seq() || !sb.decisions.length || sb.decisions.some(d => !BY[d.id])) return '';
  const rows = sb.decisions.slice().sort((a, b) => (b.share ?? -1) - (a.share ?? -1)), all = sb.top.length > 0 && sb.top.every(p => p.answered === sb.n_decisions), head = sb.meanMatched == null ? 'How close did this room come?' : `On average, you got <strong>${sb.meanMatched.toFixed(1)} of ${sb.n_decisions}</strong> right`;
  const had = d => Math.round((d.share || 0) * d.n / 100);   // people, as on every reveal before it
  const bars = `<ol class="stg-rows fin-rows">${rows.map(d => { return `<li class="stg-row"><span class="stg-lab">${esc(d.title)}</span>${(p => p && `<b class="num">${had(d)}</b>${p}`)(people({ n: d.n, v: had(d), ev: 1 }, d.n, true, Math.max(...rows.map(had)))) || `<span class="stg-track"><i style="width:${d.share || 0}%"></i></span><b class="num sr-only">${d.share == null ? 'none' : d.share + '%'}</b>`}</li>` }).join('')}</ol>`;
  const top = sb.top.length ? `${all ? '' : '<h4>Most decisions answered, then average score out of 100</h4>'}<ol class="fin-top"${spotAt && performance.now() - spotAt < 5000 ? ` style="--el:-${Math.round(performance.now() - spotAt)}ms"` : ''}>${sb.top.map((p, i) => `<li style="--p:${sb.top.length - 1 - i}"><span class="fin-rk num" aria-hidden="true">${1 + sb.top.findIndex(q => q.average === p.average && q.answered === p.answered)}</span><strong>${esc(p.name || 'Participant ' + p.number)}</strong>${all ? '' : `<b class="num">${p.average == null ? '' : String(p.average).replace(/^-/, '\u2212')}</b>`}${all ? '' : `<small>${p.answered} of ${sb.n_decisions} answered</small>`}</li>`).join('')}</ol>` : '<p class="stg-cap">No answers yet.</p>';
  return `<div class="stg stg-fin${spotAt && performance.now() - spotAt < 5000 ? ' fin-play' : ''}"><h2 class="stg-head stage-h sb-title" tabindex="-1"${headSize(head.replace(/<[^>]+>/g, ''))}>${head}</h2><div class="stg-panels">${stagePanel('Top three', '', top)}${stagePanel(sb.decisions.every(d => d.n <= 45) ? 'How many of you got it right' : 'Share of the room that got it right', '', bars)}</div><div class="next-row proj-controls"><button class="btn btn-quiet proj-hide" data-act="lobby">Back to waiting screen</button><button class="btn btn-quiet proj-exit" data-act="projector">Exit projector view</button></div></div>`;
}

// The revealed causal diagram for the projector: the stored layout on a 700-wide canvas, the asked-about link dashed in amber (review 32, m7)
function projDag(d) {
  const xs = d.nodes.map(n => n.x), ys = d.nodes.map(n => n.y), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), W = 700;
  const N = Object.fromEntries(d.nodes.map(n => [n.id, { ...n, x: x1 > x0 ? 70 + (n.x - x0) * (W - 140) / (x1 - x0) : W / 2, y: 34 + (n.y - y0) * 0.95 }])), H = Math.max(...Object.values(N).map(n => n.y)) + 40;
  const line = ([a, b, st]) => { const A = N[a], B = N[b], dx = B.x - A.x, dy = B.y - A.y, L = Math.hypot(dx, dy), ux = dx / L, uy = dy / L, t = Math.min(Math.abs(ux) > 1e-9 ? 76 / Math.abs(ux) : 1e9, Math.abs(uy) > 1e-9 ? 34 / Math.abs(uy) : 1e9), q = st === 'q';
    return `<line x1="${A.x + ux * t}" y1="${A.y + uy * t}" x2="${B.x - ux * t}" y2="${B.y - uy * t}" stroke="${q ? '#e0a01c' : '#14203a'}" stroke-width="${q ? 4 : 2}" ${q ? 'stroke-dasharray="7 5"' : ''} marker-end="url(#${q ? 'pq' : 'pa'})"/>` };
  const words = t => { const w = String(t).split(' '); if (String(t).length <= 14 || w.length < 2) return [String(t)]; let best = null; for (let k = 1; k < w.length; k++) { const a = w.slice(0, k).join(' '), b = w.slice(k).join(' '), m = Math.max(a.length, b.length); if (!best || m < best.m) best = { a, b, m } } return [best.a, best.b] };
  const node = n => { const ls = words(n.label), hh = ls.length > 1 ? 30 : 24; return `<rect x="${n.x - 70}" y="${n.y - hh}" width="140" height="${2 * hh}" rx="24" fill="#14203a"/>${ls.map((l, i) => `<text x="${n.x}" y="${n.y + (ls.length > 1 ? (i ? 16 : -6) : 6)}" text-anchor="middle" font-size="17" font-weight="650" fill="#fff" font-family="Schibsted Grotesk,system-ui">${esc(l)}</text>`).join('')}` };
  return `<svg class="proj-dag" viewBox="-6 0 712 ${H}" role="img" aria-label="${esc(d.alt || 'Causal diagram')}"><defs><marker id="pa" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#14203a"/></marker><marker id="pq" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="#e0a01c"/></marker></defs>${d.edges.map(line).join('')}${Object.values(N).map(node).join('')}</svg>`;
}
// The headline of the before-and-after reveal: how many of those who answered both polls changed their answer, in words that stay right for none and for one,
// and the direction only when the bank names the option the message points at (messageTowards), so it is never a guess
// More people changed than the bars' net change needs (moved is above the sum of the options' gains), so some moved the other way and the totals change by less than the number who changed
const CANCEL_NOTE = 'Some people moved the other way, so the totals change by less than the number who changed.';
function cancels(m) { const net = (m.bothAfter || []).reduce((t, v, i) => t + Math.max(0, v - m.bothBefore[i]), 0); return m.moved > net }
function cmpWords(m) {
  const big = m.both === 0 ? 'Nobody has answered both polls yet' : m.both === 1 ? `The one person ${m.moved ? 'changed' : 'kept'} their answer` : m.moved === 0 ? `None of the ${m.both} changed their answer` : `${m.moved} of ${m.both} changed their answer`;
  const t = m.towards, aim = m.target ? `“${String(m.target).split(' and ')[0].replace(/[.\s]+$/, '')}”` : '', pointed = `${aim}, the answer the message points to`;   // the option's first clause keeps the line short enough to stay at full size on the projector
  const dir = typeof t !== 'number' || !m.moved || !aim ? '' : m.moved === 1 ? `That person moved ${t ? 'to' : 'away from'} ${pointed}.` : t === 0 ? `None of the ${m.moved} who changed moved to ${pointed}.` : t === m.moved ? `All ${m.moved} who changed moved to ${pointed}.` : `${t} moved to ${aim}, where the message points. ${m.moved - t} moved away from it.`;   // a poll with two options: whoever did not move to it moved away from it
  return { big, dir };
}
function cmpHead(m) { const { big, dir } = cmpWords(m); return `<p class="cmp-head"><strong>${esc(big)}</strong></p>${dir ? `<p class="cmp-dir">${esc(dir)}</p>` : ''}` }
// Before and after on one set of people: one pair of bars per option, counted over those who answered both, one total in the header
function pairs(o, cmp) {
  const n = cmp.both, bar = (lab, v, k) => `<div class="pr-line ${k}"><em>${lab}</em><span class="pr-track" aria-hidden="true"><i style="width:${v / Math.max(1, n) * 100}%"></i></span><b class="num">${v}</b></div>`;
  return `<p class="kicker pr-total">${n} who answered both polls</p><div class="rv-pairs">${o.map(x => `<div class="pr-opt"><span class="pr-name">${esc(x.t)}</span>${bar('Before', cmp.bothBefore[x.i], 'pr-before')}${bar('After', cmp.bothAfter[x.i], 'pr-after')}</div>`).join('')}</div>`;
}
function reveal(c, a) {
  const f = c.format; let chart = '';
  const bars = (labels, vals, ev, suffix = '', show = null, scale = null, chips = null, tag = null) => { const mx = scale || Math.max(1, ...vals); return `<div class="rv-bars">${labels.map((l, i) => `<div class="rv-row"><span>${esc(l)}${tag && ev.includes(i) ? ` <em class="rv-tag">${tag}</em>` : ''}${chips ? `<em class="rv-chip">${esc(chips[i])}</em>` : ''}</span><span class="rv-track${ev.includes(i) ? ' ev-row' : ''}"><i style="width:${(vals[i] || 0) / mx * 100}%" class="${ev.includes(i) ? 'ev' : ''}"></i></span><b class="num">${show ? show[i] : vals[i] == null ? 'none yet' : vals[i] + suffix}</b></div>`).join('')}</div>` };
  const lab = (x, k) => c.permuted ? x.t : `${k + 1}. ${x.t}`;   // options shuffled per player carry different numbers on each laptop, so the projector names them by their words (loop 12)
  if (a.counts && f === 'poll') { const o = order(c), cmp = a.compare, row = (cnt, n) => bars(o.map((x, k) => lab(x, k)), o.map(x => cnt[x.i]), [], '', o.map(x => `${cnt[x.i]} of ${n}`), Math.max(1, n));   // the room's own choice: no answer marked
    chart = cmp ? (cmp.both ? pairs(o, cmp) : `<p class="kicker">Nobody has answered both polls yet.</p>${row(a.counts, a.n)}`) : row(a.counts, a.n) }
  else if (a.counts) { const o = order(c); chart = bars(o.map((x, k) => lab(x, k)), o.map(x => a.counts[x.i]), o.map((x, k) => (f === 'multi' ? c.multiAnswers.includes(x.i) : x.i === c.answer) ? k : -1).filter(k => k >= 0), '', o.map(x => `${a.counts[x.i]} of ${a.n}`), Math.max(1, a.n), null, f === 'multi' ? 'in the study' : 'the study’s answer') }   // marked in words and outline even at 0 picks (review 36, M1)
  // The class's answers as stacked dots on one axis, with the study's value and the hit band marked on it (review 26, Tufte: one scale, the comparison drawn)
  const dotStrip = (a, ev, band, unit, evText, also = null) => { const W = 900, L = 24, R = W - 24, base = 180, top = 72, sx = v => L + (Math.min(a.hi, Math.max(a.lo, v)) - a.lo) / (a.hi - a.lo) * (R - L), m = x => String(x).replace(/^-/, '\u2212') + unit;
    // every answer at its own value (audit 31, M4): stacked dots while they fit the height, bars with counts when a class is too large for dots
    const pts = a.points || a.hist.map((n, i) => [a.lo + (i + .5) * (a.hi - a.lo) / a.hist.length, n]), mx = Math.max(1, ...pts.map(p => p[1])), xs = pts.map(p => sx(p[0])), gap = Math.min(40, ...xs.slice(1).map((x, i) => x - xs[i]).filter(d => d > 0));
    const r = Math.min(10, (base - top) / (2 * mx));   // as large as the stack's height allows (loop 14: dots of about 6 px on the screen, readable from the back); neighbours that sit close may touch, the outline keeps them apart
    const marks = r >= 2.5 ? pts.flatMap(([v, n]) => Array.from({ length: n }, (_, k) => `<circle cx="${sx(v)}" cy="${base - r - k * 2 * r}" r="${Math.max(1.5, r - .8)}" class="ds-dot"/>`)).join('')
      : pts.map(([v, n]) => { const h = Math.max(4, n / mx * (base - top)), bw = Math.max(2, Math.min(12, gap * .8)); return `<rect x="${sx(v) - bw / 2}" y="${base - h}" width="${bw}" height="${h}" class="ds-dot"/>${n === mx ? `<text x="${Math.min(R - 24, Math.max(L + 24, sx(v)))}" y="${base - h - 8}" text-anchor="middle" class="ds-tick">${n}</text>` : ''}` }).join('');
    const b0 = band != null ? Math.max(a.lo, ev - band) : null, b1 = band != null ? Math.min(a.hi, ev + band) : null;
    const bandRect = band != null ? `<rect x="${sx(b0)}" y="${top - 8}" width="${sx(b1) - sx(b0)}" height="${base - top + 8}" class="ds-band"/>` : '';
    const ex = sx(ev), anc = ex > R - 200 ? 'end' : ex < L + 200 ? 'start' : 'middle';
    const al = also && typeof also.value === 'number' ? also : null, ax = al ? sx(al.value) : 0;   // a second known value from the evidence (the men's own guess in Riyadh), drawn as its own dashed tick and named in words
    const alsoMark = al ? `<line x1="${ax}" y1="${top - 8}" x2="${ax}" y2="${base}" class="ds-also"/><text x="${ax < L + 300 ? ax + 12 : ax - 12}" y="${top + 24}" text-anchor="${ax < L + 300 ? 'start' : 'end'}" class="ds-alsol">${esc(al.label)}</text>` : '';
    return `<svg class="dot-strip" viewBox="0 0 ${W} 235" role="img" aria-label="${esc(`The room’s answers, ${a.n} in all, median ${m(a.median)}. ${evText}${band != null ? `, answers from ${m(+b0.toFixed(1))} to ${m(+b1.toFixed(1))} count as a match` : ''}${al ? `. ${al.label}` : ''}`)}">${bandRect}${marks}<line x1="${L}" y1="${base}" x2="${R}" y2="${base}" class="ds-axis"/><line x1="${ex}" y1="${top - 8}" x2="${ex}" y2="${base}" class="ds-ev"/><text x="${ex}" y="32" text-anchor="${anc}" class="ds-evl">${esc(evText)}</text>${alsoMark}${a.median != null ? `<line x1="${sx(a.median)}" y1="${base}" x2="${sx(a.median)}" y2="${base + 12}" class="ds-med"/><text x="${sx(a.median)}" y="${base + 40}" text-anchor="${sx(a.median) < L + 110 ? 'start' : sx(a.median) > R - 110 ? 'end' : 'middle'}" class="ds-medl">room median ${esc(m(a.median))}</text>` : ''}${a.median == null || sx(a.median) - L > 230 ? `<text x="${L}" y="${base + 40}" class="ds-tick">${esc(m(a.lo))}</text>` : ''}${a.median == null || R - sx(a.median) > 230 ? `<text x="${R}" y="${base + 40}" text-anchor="end" class="ds-tick">${esc(m(a.hi))}</text>` : ''}</svg>` };
  if (a.hist && f === 'estimate') { const e = c.estimate, u = e.unit ?? '%'; chart = dotStrip(a, e.target, e.tolerance ?? null, u, `Study ${String(e.target).replace(/^-/, '\u2212')}${u}`, e.also) }
  else if (a.hist && f === 'forecast') { const pts = a.points || [], cnt = fn => pts.filter(([v]) => fn(v)).reduce((x, [, k]) => x + k, 0), t = !!c.forecast.truth, rows = [['Said true', cnt(v => v > 50)], ['Said false', cnt(v => v < 50)]], mid = cnt(v => v === 50); if (mid) rows.push(['Said 50, unsure', mid]);
    chart = bars(rows.map(r => r[0]), rows.map(r => r[1]), [t ? 0 : 1], '', rows.map(r => `${r[1]} of ${a.n}`), Math.max(1, a.n), null, '(the study’s answer)') }   // a claim is true or false: two bars, the right side marked, no median of probabilities (review 45, m-I5)
  else if (a.hist) { const ev = f === 'estimate' ? c.estimate.target : c.forecast.truth ? 100 : 0, w = (a.hi - a.lo) / a.hist.length; const u = f === 'estimate' ? (c.estimate.unit ?? '%') : '%'; const eb = Math.min(a.hist.length - 1, Math.floor((ev - a.lo) / w)), used = a.hist.map((h, i) => h || i === eb ? i : -1).filter(i => i >= 0), b0 = Math.min(...used), b1 = Math.max(...used), H = a.hist.slice(b0, b1 + 1);   // only the span of bins between the lowest and highest answer (and the evidence), so three answers are not ten rows (review 39, I-5)
    chart = bars(H.map((_, k) => `${Math.round(a.lo + (b0 + k) * w)} to ${Math.round(a.lo + (b0 + k + 1) * w) - (w >= 2 && b0 + k < a.hist.length - 1 ? 1 : 0)}${u}`), H,   /* bins do not share an end: 0 to 9, 10 to 19, and the last one to 100 (review 40) */ [eb - b0], '', null, Math.max(1, a.n), null, f === 'estimate' ? `the study, ${c.estimate.target}${u}` : c.forecast.truth ? 'the claim is true' : 'the claim is false') + `<p class="kicker">Room median ${a.median}${u}.</p>` }   // the unit on every bin and the evidence named on its own row (review 38, m7)
  if (a.meanPosition) { const tieOf = i => (c.rankTies || []).find(t => t.includes(i)), place = k => { const g = tieOf(c.rankAnswer[k]); return g ? Math.min(...g.map(x => c.rankAnswer.indexOf(x))) : k };   // tied options share the higher place, "1=" (review 29, m8)
    chart = `<ol class="rank-proj">${c.rankAnswer.map((i, k) => `<li><span class="rp-badge${place(k) === 0 ? ' top' : ''}">${place(k) + 1}${tieOf(i) ? '=' : ''}</span><span class="rp-name">${esc(c.options[i])}${c.rankValues && c.rankValues[i] ? `<small>${esc(String(c.rankValues[i]).replace(/-(?=\d)/g, '−'))}</small>` : ''}</span></li>`).join('')}</ol>${(c.rankTies || []).length ? '<p class="kicker">= marks places the study did not separate.</p>' : ''}`;
    chart = '<p class="rp-cap" aria-hidden="true"><span>The study’s order. Score: the share of pairs in the study’s order.</span></p>' + chart; }   // one header, the measured value beside each name, a one-line key: the reveal fits one screen (review 37, m1)
  if (a.meanShare) { const o = order(c), best = c.allocate.best || [c.allocate.values.indexOf(Math.max(...c.allocate.values))]; chart = bars(o.map(x => x.t), o.map(x => a.meanShare[x.i]), o.map((x, k) => best.includes(x.i) ? k : -1).filter(k => k >= 0), ' pts', null, 100, null, 'worked best') + `<p class="kicker">Average share of the budget. Reported effects: ${c.options.map((o, i) => { const v = String(c.allocate.valueLabels ? c.allocate.valueLabels[i] : c.allocate.values[i]); return esc(o) + (/^baseline$/i.test(v) ? ' (baseline)' : ' ' + esc(v.replace('(n.s.)', ', not significant').replace(' ,', ','))) }).join('. ')}.</p>` }
  if (a.taskCounts) { const right = c.delegate.tasks.map((t, i) => [t.answer, ...(t.also || [])].reduce((x, j) => x + (a.taskCounts[i][j] || 0), 0)), tot = a.taskCounts.map(r => Object.values(r).reduce((x, y) => x + (y || 0), 0)), n = Math.max(1, ...tot);
    chart = '<p class="kicker rp-cap" style="text-align:left">In the room: routed as the evidence suggests</p>' + bars(c.delegate.tasks.map(t => t.text), right, [], '', right.map((r, i) => `${r} of ${tot[i]}`), n, c.delegate.tasks.map(t => 'Evidence: ' + [t.answer, ...(t.also || [])].map(j => c.delegate.choices[j]).join(' or '))) }   // the bars' measure is stated (review 38, m8)
  const s = BANK.sources[c.sources[0]];
  const cmpOn = f === 'poll' && !!a.compare;   // the before-and-after reveal says when changes in both directions cancel; its poll title and message stay on the left of the projected reveal (loop 10)
  return `<div class="rv"><h3 class="reveal-title rv-lead">${esc(c.answerTitle)}</h3>${cmpOn ? cmpHead(a.compare) : ''}<div class="rv-head">${f === 'poll' && a.compare ? '' : `<div><span class="kicker">The room</span><b class="num">${a.n}<small class="rv-unit"> ${a.n === 1 ? 'answer' : 'answers'}</small></b></div>`}${f === 'poll' ? (a.compare ? '' : '<div><span class="kicker">Class poll</span><b class="num">No key<small class="rv-unit">, not scored</small></b></div>') : `<div><span class="kicker">${({ allocate: 'Most points on the best option', delegate: 'Every task routed right', rank: 'Exact order' })[c.format] || 'Matched'}</span><b class="num">${a.shareCorrect ?? 0}%</b></div><div><span class="kicker">Average score</span><b class="num">${a.meanScore === null || a.meanScore === undefined ? 'No answers yet</b>' : String(a.meanScore).replace(/^-/, '\u2212') + '<small class="rv-unit"> out of 100</small></b>'}</div>`}${a.meanConfidence !== null && a.meanConfidence !== undefined ? `<div><span class="kicker">Average confidence</span><b class="num">${a.meanConfidence}%</b></div>` : ''}</div>${f !== 'poll' && !['allocate', 'delegate', 'rank'].includes(f) ? `<p class="kicker rv-def">Matched = ${f === 'multi' && c.multiAnswers ? `an answer picked ${c.multiAnswers.length === 2 ? 'both' : 'all ' + c.multiAnswers.length} of the study’s results` : 'an answer agreed with the study'}${f === 'estimate' && c.estimate.tolerance != null ? `, within ${String(c.estimate.tolerance)}${(c.estimate.unit ?? '%') === '%' ? ` points of ${String(c.estimate.target)}%` : ' ' + String(c.estimate.unit).trim()}` : ''}.${f === 'estimate' && c.estimate.tolerance != null ? ` Score: 100 on the study’s figure, 50 at ${c.estimate.tolerance} away, 0 at ${2 * c.estimate.tolerance} or more.` : ''}${f === 'multi' && c.multiAnswers ? ` Score: ${Math.round(100 / c.multiAnswers.length)} for each of the study’s ${c.multiAnswers.length} results picked, so one right scores ${Math.round(100 / c.multiAnswers.length)} and does not count as a match.` : ''}</p>` : ''}${chart ? `<div class="rv-chart">${chart}</div>` : ''}${cmpOn && cancels(a.compare) ? `<p class="cmp-note">${CANCEL_NOTE}</p>` : ''}
    <p class="reveal-body">${esc(c.explain)}</p>
    <div class="lessons"><div class="lesson"><h3>For a manager</h3><p>${esc(c.implication)}</p></div><div class="lesson"><h3>Where the evidence comes from</h3><p>${esc(c.boundary)}</p></div></div><p class="kicker rv-cite">${esc(s.authors)} (${s.year}), ${esc(s.venue)}.</p></div>`;
}


// What guessing alone would match, in plain words, for the decisions on this screen: the chance differs by format
function chanceNote(sb) {
  const fact = n => n <= 1 ? 1 : n * fact(n - 1), choose = (n, k) => fact(n) / (fact(k) * fact(n - k)), words = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight'], seen = new Map(), nums = [];
  for (const d of sb.decisions) {
    const c = BY[d.id]; if (!c) continue; const n = (c.options || []).length; let x = null, label = null;
    if (c.format === 'rank' && n) { x = fact(n); label = 'a ranking' } else if (c.format === 'multi' && n) { const k = c.pick || (c.multiAnswers || []).length || 2; x = choose(n, k); label = `picking ${words[k] || k}` }
    else if (c.format === 'forecast') { x = 2; label = 'true or false' } else if ((c.format === 'choice' || c.format === 'causal') && n) { x = n; label = `${words[n] || n} options` }
    else if (c.format === 'estimate' && c.estimate.tolerance != null && (c.estimate.step || 1) === 1) { const lo = Math.max(c.estimate.min, Math.ceil(c.estimate.target - c.estimate.tolerance)), hi = Math.min(c.estimate.max, Math.floor(c.estimate.target + c.estimate.tolerance)); nums.push((c.estimate.max - c.estimate.min + 1) / (hi - lo + 1)) }
    else if (c.format === 'estimate') nums.push(null);
    if (x && !seen.has(label)) seen.set(label, Math.round(x));
  }
  if (!seen.size && !nums.length) return '';
  // at most thirty words (loop 11): kinds with the same odds share one clause, "1 in 6 on a ranking or picking two"; true-or-false and choice odds come first
  const rank = l => l === 'true or false' ? 0 : / options$/.test(l) ? 1 : /^a ranking/.test(l) ? 2 : 3, lead = 'Guessing alone would match about ', fit = [], by = new Map();
  for (const [l, x] of [...seen].sort((a, b) => rank(a[0]) - rank(b[0]))) by.set(x, [...(by.get(x) || []), l]);
  for (const [x, ls] of [...by].sort((a, b) => a[0] - b[0])) {
    const next = [...fit, `1 in ${x} on ${ls.join(' or ')}`], text = next.length > 1 ? next.slice(0, -1).join(', ') + ' and ' + next[next.length - 1] : next[0];
    if ((lead + text + '.').split(/\s+/).length <= 30) fit.push(next[next.length - 1]);
  }
  const numLine = !nums.length ? '' : nums.every(r => r !== null && Math.round(r) >= 9 && Math.round(r) <= 11) ? 'On a number, a guess lands within a few points of the study about 1 in 10 times.' : 'On a number, a guess rarely lands within a few points of the study.';
  if (fit.length) return lead + (fit.length > 1 ? fit.slice(0, -1).join(', ') + ' and ' + fit[fit.length - 1] : fit[0]) + '.';
  return numLine;
}
// The closing picture: the room against the evidence, over every revealed decision (computed on the server from stored answers).
// An estimate matches only inside a band, so its row says how wide the band was
function rowRule(id) {
  const c = BY[id]; if (!c || c.format !== 'estimate' || c.estimate.tolerance == null) return '';
  const u = c.estimate.unit ?? '%'; return ` (within ${c.estimate.tolerance}${u === '%' ? ' points' : String(u).trim() ? ' ' + String(u).trim() : ''})`;
}
function results(sb) {
  const D = Object.fromEntries(sb.decisions.map(d => [d.id, d]));
  const line = parts => parts.map(([b, t], i) => { const prev = parts[i - 1]; if (!b && prev && prev[0] && /[.?!]$/.test(prev[1]) && t.startsWith('.')) t = t.slice(1); return b ? `<strong>${esc(t)}</strong>` : esc(t) }).join('');
  const misses = sb.misses.slice(0, 2).map(id => D[id]), gaps = (sb.gaps || []).slice(0, 2).map(id => D[id]);
  const pc = v => v == null ? 'none yet' : v + '%', sign = v => v == null ? 'none yet' : String(v).replace(/^-/, '\u2212');
  const rows = sb.decisions.slice().sort((a, b) => (b.share ?? -1) - (a.share ?? -1));
  const who = p => esc(p.name || 'Participant ' + p.number);
  const list = (ds, key) => `<ol class="sb-misses">${ds.map(d => `<li><span class="sb-dt">${esc(d.title)}</span><p class="sb-line">${line(d[key].parts)}</p></li>`).join('')}</ol>`;
  // a decision where most of the room gave one wrong answer; else the widest gap between the most common answer and the study; else a plain line
  const allMatch = sb.decisions.length > 0 && sb.decisions.every(d => d.share != null && d.share > 0);   // the plain line claims a match only where every decision has answers that matched (loop 12)
  const lead = misses.length ? `<h3 class="sb-h3">What most of this room got wrong</h3>${list(misses, 'miss')}`
    : gaps.length ? `<h3 class="sb-h3">No majority was wrong together</h3><p class="sb-plain">The widest gap between the room’s most common answer and the study:</p>${list(gaps, 'gap')}`
      : allMatch ? `<h3 class="sb-h3">No majority was wrong together</h3><p class="sb-plain">On every decision, the room’s most common answer matched the study.</p>`
        : '<h3 class="sb-h3">Decision by decision</h3><p class="sb-plain">Each row shows the share of the room that matched the study. A row reads none yet where nobody has answered.</p>';
  const take = '<p class="sb-take"><span class="sb-take-k">Takeaway</span> Before you launch a fix, ask what it tells people.</p>';   // the text sits directly in the block: tieEnds reads clientWidth, which an inline strong does not have (loop 12)
  return `<div class="panel sb-card"><h2 class="stage-h sb-title" tabindex="-1">This room against the evidence</h2>
    <p class="stage-meta">${sb.participants} ${sb.participants === 1 ? 'participant' : 'participants'}, ${sb.n_decisions} ${sb.n_decisions === 1 ? 'decision' : 'decisions'}, each scored out of 100.</p>
    <div class="sb-grid"><div class="sb-main">${lead}</div>
    <div class="sb-list"><h3 class="sb-h3">Share of the room that matched the study</h3><p class="sb-rule">A match is the study’s answer, its order or a figure in the range shown.</p><ol class="sb-rows">${rows.map(d => `<li><span class="sb-name">${esc(d.title)}${rowRule(d.id)}</span>${d.share == null ? '<span class="sb-track" aria-hidden="true"></span>' : `<span class="sb-track" role="img" aria-label="${d.share}% matched the evidence"><i style="left:${d.share}%"></i></span>`}<b class="num">${pc(d.share)}</b></li>`).join('')}</ol><p class="sb-axis" aria-hidden="true"><span><span>0%</span><span>100%</span></span></p><p class="kicker sb-chance">${esc(chanceNote(sb))}</p><div class="sb-sum">${sb.shift ? `<p class="sb-shift"><span class="kicker sb-shift-k">Moral Machine polls</span> After the scripted message in the second brakes-fail poll, ${sb.shift.both === 1 ? `the one person who answered both <strong>${sb.shift.moved ? 'changed' : 'kept'}</strong> their answer.` : sb.shift.moved === 0 ? `<strong class="num">none</strong> of the <strong class="num">${sb.shift.both}</strong> changed their answer.` : `<strong class="num">${sb.shift.moved}</strong> of <strong class="num">${sb.shift.both}</strong> changed their answer.`}</p>` : ''}
      <div><span class="kicker">Top three: most decisions answered, then average</span><ol class="sb-top">${sb.top.map((p, i) => `<li><span class="sb-rk num" aria-hidden="true">${i + 1}</span><strong>${who(p)}</strong><span class="num">${sign(p.average)}</span><span class="sb-n">${p.answered} of ${sb.n_decisions} answered</span></li>`).join('') || '<li>No answers yet.</li>'}</ol></div></div><div class="next-row proj-controls"><button class="btn btn-quiet proj-hide" data-act="lobby">Back to waiting screen</button><button class="btn btn-quiet proj-exit" data-act="projector">Exit projector view</button></div></div></div>${take}</div>`;   // the Takeaway is its own full-width row under both columns, so the M2 sentence is not read as part of it (loop 13); the room's totals and the controls close the right-hand column, so a long list of misses on the left keeps its size (council round 2); the join banner leaves the projected results, so the way out sits there too
}

let showPicker = false, showJoin = false;
// In the one-window show the way in leaves the questions once two results are out: everyone is in, and the private screen keeps it. J brings it back
const known = () => document.documentElement.classList.contains('in-show') && !showJoin && !!state && !!state.challenge && (state.revealed || []).length > 1;
const live = () => state && (state.phase === 'open' || state.phase === 'closed');
function console_() {
  return `<section class="wrap" style="padding-top:22px;padding-bottom:64px"><h1 class="sr-only">Live class ${esc(S.code)}</h1>
    <div class="join-banner panel${known() ? ' join-known' : ''}${S.short ? ' with-code' : ''} ${state && state.challenge ? 'join-slim' : 'join-wait'}" style="--n:${S.short ? S.short.length : S.public ? Math.max(18, joinHost().split('.')[0].length) : Math.max(joinHost().length, 7 + S.code.length)}"><div class="join-text">${joinText()}</div><div class="join-end"><button class="btn btn-quiet proj-exit" data-act="projector">Exit projector view</button>${S.public === '' ? '' : qr(joinURL())}</div></div>
    <div class="play-grid" style="margin-top:16px">${stage()}<div class="side" style="top:16px">${seq() && !showPicker ? '<div class="panel" style="padding:18px"><button class="btn btn-quiet" data-act="picker">Other decisions</button></div>' : live() && !showPicker ? `<div class="panel" style="padding:18px"><p style="margin:0 0 10px">The decision list is hidden while answers are live, so the projector shows only the question.</p><button class="btn btn-quiet" data-act="picker">Show the decision list</button></div>` : picker()}${sequencePanel()}<div class="panel" style="padding:18px;display:flex;gap:8px;flex-wrap:wrap"><button class="btn btn-quiet" data-act="projector">Projector view</button><button class="btn btn-quiet" data-act="copy">Copy join link</button><button class="btn btn-quiet" data-act="csv">Download answers (CSV)</button><button class="btn btn-quiet" data-act="joining" aria-pressed="${state && state.joining === false ? 'true' : 'false'}">${state && state.joining === false ? 'Reopen joining' : 'Close joining'}</button><button class="btn btn-quiet" data-act="end">End session and delete data</button></div></div></div></section>`;
}

function sequencePanel() {
  const sq = seq(), canResults = state && (state.revealed || []).length && !live() && state.phase !== 'results';
  if (!sq && !Object.keys(PRESETS).length && !canResults) return '';
  if (sq && !canResults && !showPicker) return '';   // the Next button already says where the class is
  const body = sq ? `<p style="margin:0 0 10px"><strong>${esc(sq.title)}</strong>, ${sq.q.filter(id => !isPoll(id) && sq.done.has(id)).length} of ${sq.q.filter(id => !isPoll(id)).length} scored decisions revealed.</p><div style="display:flex;gap:8px;flex-wrap:wrap">${canResults ? '<button class="btn btn-quiet" data-act="results">Show the room’s results</button>' : ''}${showPicker ? '<button class="btn btn-quiet" data-act="preset-clear">Unload the sequence</button>' : ''}</div>`
    : `<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">${Object.keys(PRESETS).length ? `<label class="sr-only" for="preset-pick">Session sequence</label><select id="preset-pick" class="seg">${Object.values(PRESETS).map(p => `<option value="${esc(p.id)}">${esc(p.title)}</option>`).join('')}</select><button class="btn btn-quiet" data-act="preset-load">Load sequence</button>` : ''}${canResults ? '<button class="btn btn-quiet" data-act="results">Show the room’s results</button>' : ''}</div>`;
  return `<div class="panel" style="padding:18px">${sq ? '' : '<h2 style="font-size:18px;margin:0 0 10px">Session sequence</h2>'}${body}</div>`;
}
function render() { qs('#view').innerHTML = S ? (state ? console_() : '<p class="wrap" style="padding:40px 0">Connecting…</p>') : setup(); fitProjector(); tieEnds(qs('#view')); connNote() }
let pollMisses = 0;
function fitProjector() {   // the projected page always fits its screen, at 1280x720 as at 1440x900 (review 38, I-3)
  const b = document.body; b.style.zoom = '';
  if (!b.classList.contains('projector')) return;
  const bottom = () => Math.max(0, ...[...document.querySelectorAll('.join-banner, .play-grid>.card, .play-grid>.sb-card, .play-grid>.stg')].map(e => e.getBoundingClientRect().bottom + scrollY)) + 20;   // plus the scroll position: the console is usually scrolled to its Projector view button when the view is switched on, and the fit measured the content as already above the screen's bottom (loop 13)   // the content's own bottom edge on the screen, not the wrapper's padding (review 39, I-3)
  b.classList.remove('proj-tight', 'cite-left'); let z = 1;
  // The zoom shrinks everything, so any text that would land under 20 px on the screen is enlarged by the inverse of the zoom (loop 2: nothing the room reads is under 20 px)
  const texts = [...document.querySelectorAll('.join-banner *, .play-grid>.card *, .sb-card *, .play-grid>.stg *')].filter(e => !e.closest('.sr-only, .proj-controls') && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()))
    .map(e => { e.style.fontSize = ''; const svg = e.tagName.toLowerCase() === 'text' ? e.ownerSVGElement : null; return { e, fs: parseFloat(getComputedStyle(e).fontSize), svg } });
  const keepLegible = zoom => { for (const t of texts) { const sc = t.svg ? t.svg.getBoundingClientRect().width / t.svg.viewBox.baseVal.width : zoom; const floor = t.e.matches('.sb-take') ? 32 : 20; t.e.style.fontSize = t.fs * sc < floor && sc > 0 ? (floor / sc).toFixed(2) + 'px' : '' } };   // the results Takeaway keeps 32 px on the screen (loop 13)
  keepLegible(1);   // at full size only the figures' own text can be small: it is scaled with its drawing

  const own = qs('.own-rv.named');   // the room's own words: smaller until all four questions fit, then the longest ones stay as a dot (the private screen lists every one)
  if (own) { const over = () => Math.max(...[...own.children].map(e => e.getBoundingClientRect().bottom)) > innerHeight - 36;
    for (let f = 30; f >= 20 && (own.style.setProperty('--f', f + 'px'), over()); f--);
    const words = [...own.querySelectorAll('em:not(.bare)')].sort((x, y) => y.textContent.length - x.textContent.length); while (over() && words.length) words.shift().lastChild.remove() }
  const L = qs('.play-grid>.card>.proj-left'), R = qs('.play-grid>.card>.rv-col');   // the source line goes to whichever column of the reveal is shorter (council round 2)
  if (L && R && L.getBoundingClientRect().bottom < R.getBoundingClientRect().bottom) b.classList.add('cite-left');
  const sum = qs('.sb-card .sb-sum'), sm = qs('.sb-main'), sl = qs('.sb-list');   // the room's totals and the controls close whichever results column ends higher
  if (sum && sm && sl) { const ctl = sum.nextElementSibling, low = () => Math.max(sm.getBoundingClientRect().bottom, sl.getBoundingClientRect().bottom);
    sl.append(sum, ctl); const inList = low(); sm.append(sum, ctl); if (low() > inList) sl.append(sum, ctl) }
  const open = qs('.join-slim+.play-grid>.card:not(:has(.rv))');   // an open question grows until it fills its card: the back row reads it from there (loop 18)
  if (open) { const set = q => { open.style.setProperty('--q', q.toFixed(3)); keepLegible(1); return bottom() <= innerHeight + 1 }; let lo = .8, hi = 1.95; if (set(hi)) return; if (set(lo)) { for (let k = 0; k < 8; k++) { const mid = (lo + hi) / 2; if (set(mid)) lo = mid; else hi = mid } set(lo); return } set(1) }
  if (bottom() <= innerHeight + 1) {   // the results card has fixed sizes, so a larger screen enlarges it until it fills the height (loop 16)
    if (!qs('.sb-card')) return;
    let lo = 1, hi = 2; const grow = x => { b.style.zoom = x.toFixed(3); keepLegible(x); const d = document.documentElement; return bottom() <= innerHeight - 4 && d.scrollHeight <= innerHeight && d.scrollWidth <= innerWidth + 1 };
    for (let k = 0; k < 9; k++) { const mid = (lo + hi) / 2; if (grow(mid)) lo = mid; else hi = mid }
    if (lo > 1.02) grow(lo); else { b.style.zoom = ''; keepLegible(1) } return;
  }
  b.classList.add('proj-tight'); if (bottom() <= innerHeight + 1) return;   // a short screen drops the secondary lines first, so the rest keeps its size (review 56, m-5)
  // Review 44, m-2: the cards' heights do not scale in step with the zoom (text rewraps), so proportional steps stopped short and left up to 80 px
  // of empty screen at a smaller type size. Search for the largest zoom whose content still ends inside the screen (council round 2).
  let legible = true;   // a decision with so much on it that even the smallest zoom cannot hold it at 20 px falls back to fitting the screen first
  const fits = zoom => { b.style.zoom = zoom.toFixed(3); if (legible) keepLegible(zoom); else for (const t of texts) if (!t.svg) t.e.style.fontSize = ''; return bottom() <= innerHeight + 1 };
  const search = () => { let lo = .6, hi = 1; for (let k = 0; k < 9; k++) { const mid = (lo + hi) / 2; if (fits(mid)) lo = mid; else hi = mid } return lo };
  z = search(); if (!fits(z)) { legible = false; z = search() }
  if (!fits(z)) { z = Math.max(.6, z * (innerHeight - 4) / bottom()); fits(z) }
}
function connNote() {   // the console says when its own polls fail (review 38, m9)
  let n = qs('#conn-note');
  if (pollMisses < 2) { if (n) n.remove(); return }
  if (!n) { n = document.createElement('p'); n.id = 'conn-note'; n.className = 'conn-note'; n.setAttribute('role', 'status'); n.textContent = 'Reconnecting to the class server… counts may be behind.'; document.body.append(n) }
}
addEventListener('resize', fitProjector);
function focusKey(el) { if (!el || el === document.body) return null; if (el.id) return '#' + el.id; for (const k of ['act', 'open']) if (el.dataset && el.dataset[k]) return `[data-${k}="${el.dataset[k]}"]`; return null }
function rerender() { const key = focusKey(document.activeElement), pos = qs('#pick-list')?.scrollTop, sel = document.activeElement?.selectionStart; render(); const pl = qs('#pick-list'); if (pos && pl) pl.scrollTop = pos; const el = key && qs(key); if (el) { el.focus({ preventScroll: true }); if (sel !== undefined && el.setSelectionRange) try { el.setSelectionRange(sel, sel) } catch { } } }
async function poll() {
  if (!S) return;
  try {
    const d = await api('/api/rooms/' + S.code + (etag ? '?v=' + encodeURIComponent(etag) : ''));
    if (pollMisses) { pollMisses = 0; connNote() }
    if (!d.same) { if (d.public) { S.public = d.public; S.short = d.short } noteReveal(state, d); state = d; etag = d.etag || ''; if (d.evidence && BY[d.evidence.id]) Object.assign(BY[d.evidence.id], d.evidence); if (!fullLoaded) loadFull(); rerender() }
  }
  catch (e) { if (/No session/.test(e.message)) { sessionStorage.removeItem('thv:session'); S = null; state = null; render(); toast('That session no longer exists.'); return } pollMisses++; connNote() }
  clearTimeout(timer); timer = setTimeout(poll, state && state.phase === 'open' ? 1500 : 3000);
}
// A window that sat behind the deck wakes its timers late: refresh at once when it is shown again
document.addEventListener('visibilitychange', () => { if (!document.hidden && S) { clearTimeout(timer); poll() } });
async function control(action, challenge) { try { const d = await api(`/api/rooms/${S.code}/control`, { action, challenge }); noteReveal(state, d); state = d; etag = ''; rerender(); const h = qs('.stage-h'); if (action === 'open' && h) h.focus() } catch (e) { toast(e.message) } }

// The one-window show (/show) holds this page in a frame and presses its buttons through these few functions.
const PLAIN = { join: () => { showJoin = !showJoin; rerender() }, hide: () => { hideFixes = !hideFixes; rerender() }, big: () => bigVoice() ? bigFix : null, fix: n => { bigFix = bigFix === n ? null : n; rerender() }, refresh: () => { clearTimeout(timer); poll() }, spot: () => spotOn, fit: () => fitProjector(), state: () => state, way: () => S.public === '' ? '' : [S.short || joinHost(), S.code], order: () => (PRESETS[state.preset] || {}).show || [], clock: () => (PRESETS[state.preset] || {}).clock || [], spare: () => (PRESETS[state.preset] || {}).spare || [], ask: id => BY[id] ? { question: BY[id].question, answer: BY[id].answerTitle } : {}, swap: () => { const a = state.preset, z = a.endsWith('-b') ? a.slice(0, -2) : a + '-b'; return PRESETS[z] ? control('preset', z) : null }, title: id => BY[id] ? BY[id].title : id, ours: id => !!BY[id] && (BY[id].format === 'poll' || !!BY[id].mirror || !!BY[id].own), options: id => (BY[id] || {}).options || [], compares: id => BY[id] && BY[id].compare,
  control: (action, id) => control(action, id),
  waits: () => dots && spotOn === 1 && state.phase === 'results',
  rest: () => { if (!PLAIN.waits()) return false; dots = false; spotAt = performance.now() - 5000; rerender(); return true },   // his press turns the wrong ones red
  results: async n => { if (n === 1 && (state.phase !== 'results' || !spotOn)) { spotOn = 1; dots = true; spotAt = performance.now(); if (state.phase !== 'results') await control('results'); else rerender(); if (state.scoreboard && dots && !sureStage(state.scoreboard)) { dots = false; spotAt = performance.now(); rerender() } if (state.scoreboard && !spotlight(state.scoreboard)) { spotOn = 2; spotAt = performance.now(); rerender() } } else { if (state.phase !== 'results') await control('results'); spotOn = 2; spotAt = performance.now(); rerender() } } };
if (parent !== window) try { if (parent.location.pathname === '/show') { window.thvShow = PLAIN; document.documentElement.classList.add('in-show') } } catch { }

document.addEventListener('submit', async e => {
  if (e.target.dataset.form !== 'create') return; e.preventDefault();
  try { const d = await api('/api/rooms', { title: qs('#title').value, passcode: qs('#pass').value, preset: qs('#preset') ? qs('#preset').value : '' }); S = d; sessionStorage.setItem('thv:session', JSON.stringify(d)); render(); poll() } catch (err) { toast(err.message) }
});
document.addEventListener('click', async e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.open) { showPicker = false; await control('open', b.dataset.open); return }
  const a = b.dataset.act;
  if (a === 'close' || a === 'reveal' || a === 'lobby') { showPicker = false; await control(a); return }
  if (a === 'projector') { document.body.classList.toggle('projector'); const on = document.body.classList.contains('projector'); try { on ? sessionStorage.setItem('thv:projector', S ? S.code : '1') : sessionStorage.removeItem('thv:projector') } catch { } if (on) scrollTo(0, 0); render(); dispatchEvent(new Event('resize')); if (on) qs('.stage-h')?.focus({ preventScroll: true }); return }   // scrolled to the top first and refitted after the render: a console scrolled down to its Projector view button was measured as already fitting (loop 13); re-rendered so the projected reveal places its controls in the evidence column   // the resize event refits a reveal or results screen that was already showing when the view was toggled, in a window that never changes size (loop 13)   // re-rendered: the projected reveal places its controls in the evidence column
  if (a === 'results-all') { spotOn = 2; spotAt = performance.now(); rerender(); qs('.sb-title')?.focus({ preventScroll: true }); return }   // the second press: the full results card
  if (a === 'results') { showPicker = false; spotOn = document.body.classList.contains('projector') ? 1 : 0; spotAt = performance.now(); await control('results'); qs('.sb-title')?.focus({ preventScroll: true }); return }
  if (a === 'preset-load') { await control('preset', qs('#preset-pick').value); return }
  if (a === 'preset-clear') { await control('preset', ''); return }
  if (a === 'picker') { showPicker = true; rerender(); qs('#f-q')?.focus(); return }
  if (a === 'joining') { await control(state && state.joining === false ? 'unlockjoin' : 'lockjoin'); toast(state && state.joining === false ? 'Joining closed. Students already in can keep answering.' : 'Joining is open again.'); return }
  if (a === 'copy') { try { await navigator.clipboard.writeText(joinURL()); toast('Join link copied.') } catch { toast(joinURL()) } return }
  if (a === 'csv') { try { const r = await fetch(`/api/rooms/${S.code}/export.csv`, { headers: { 'X-Instructor-Key': S.secret, 'X-Client-Id': cid } }); if (!r.ok) throw Error('Export failed'); const blob = await r.blob(); const u = URL.createObjectURL(blob); const l = document.createElement('a'); l.href = u; l.download = `human-variable-${S.code}.csv`; document.body.append(l); l.click(); l.remove(); setTimeout(() => URL.revokeObjectURL(u), 3000) } catch (err) { toast(err.message) } return }
  if (a === 'end') { if (!confirm('End the session for everyone and delete all answers? Download the CSV first if you need it.')) return; await control('end'); sessionStorage.removeItem('thv:session'); sessionStorage.removeItem('thv:projector'); document.body.classList.remove('projector'); S = null; state = null; clearTimeout(timer); render(); toast('Session ended. All answers deleted.'); return }
});
// Space, Enter or a clicker's Page Down performs the one primary action on the stage: Reveal, then Next, then the room's results (council round 2).
// A focused button, field or list keeps its own keys, and a held key does not repeat the action.
let busy = false;
document.addEventListener('keydown', async e => {
  if (e.key === 'Escape' && S && document.body.classList.contains('projector')) { qs('[data-act=projector]')?.click(); return }   // the way out of the projected view when its buttons are out of sight
  if (!S || !state || busy || e.repeat || e.altKey || e.ctrlKey || e.metaKey || ![' ', 'Enter', 'PageDown'].includes(e.key)) return;
  const t = e.target; if (t && t.closest && t.closest('button, a, input, select, textarea, summary, [contenteditable]')) return;
  const b = qs('.play-grid .proj-controls .btn-solid'); if (!b) return;
  e.preventDefault(); if (performance.now() - sinceStep < (state.phase === 'open' ? 3000 : 2200)) return;
  busy = true; try { b.click(); await new Promise(r => setTimeout(r, 600)) } finally { busy = false }
});
document.addEventListener('input', e => { if (e.target.id === 'f-q') { filter.q = e.target.value; const tmp = document.createElement('div'); tmp.innerHTML = picker(); qs('#pick-list')?.replaceWith(tmp.querySelector('#pick-list')) } });
document.addEventListener('change', e => { if (e.target.id === 'f-track') { filter.track = e.target.value; render() } if (e.target.id === 'f-format') { filter.format = e.target.value; render() } });
if (!location.protocol.startsWith('http')) { qs('#view').innerHTML = '<section class="wrap" style="padding:48px 0"><h1 class="q">The live classroom needs the server.</h1><p class="scene">Run <code>python start_classroom.py</code> in the project folder and open http://localhost:8502/classroom, or use your hosted address.</p></section>' }
else { try { if (S && sessionStorage.getItem('thv:projector') === S.code) document.body.classList.add('projector') } catch { } render(); if (S) poll() }   // a refresh keeps the projected view, so the console never lands on the big screen (council round 2)
})();
