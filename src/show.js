(() => {
'use strict';
// The whole session in one window: the slides and the game's projector view, in the order of the timetable. One forward button moves everything.
// The server's own state of the class is the truth, so a reload, a jump or a step back never reopens a decision that the room has already seen.
const $ = s => document.querySelector(s), deckF = $('#deck'), gameF = $('#game');
try { const m = /^#launch=([A-Za-z0-9_-]+)$/.exec(location.hash); if (m) { const d = JSON.parse(atob(m[1].replace(/-/g, '+').replace(/_/g, '/'))); if (d && d.code && d.secret) { sessionStorage.setItem('thv:session', JSON.stringify(d)); sessionStorage.setItem('thv:projector', d.code) } history.replaceState(null, '', location.pathname) } } catch { }
const S = JSON.parse(sessionStorage.getItem('thv:session') || 'null');
let deck = null, game = null, steps = [], at = -1, side = null, num = '', busy = false, since = 0, hold = 0, away = null;
const KEY = S ? 'thv:show:' + S.code : 'thv:show', saved = JSON.parse(localStorage.getItem(KEY) || '{}'), log = saved.log || [];
const wait = ms => new Promise(r => setTimeout(r, ms));
const keep = () => { try { localStorage.setItem(KEY, JSON.stringify({ at, log })) } catch { } };
const say = t => { const n = $('#note'); n.textContent = t; n.hidden = !t; clearTimeout(n._t); if (t) n._t = setTimeout(() => { n.hidden = true }, 4000) };

// "p4" becomes one step for each click of page 4, a decision becomes open and reveal, a poll that the next poll compares with is only stopped
function plan(order) {
  const out = [], starts = deck.starts, total = deck.P.length, clock = game.clock();
  order.forEach((x, k) => {
    const n0 = out.length;
    const m = /^p(\d+)$/.exec(x);
    if (m) { const a = starts[m[1] - 1], b = starts[m[1]] || total + 1; for (let i = a; i < b; i++) out.push({ kind: 'deck', i: i - 1, page: +m[1], name: 'Page ' + m[1] }) }
    else if (x === 'join') out.push({ kind: 'join', name: 'Join screen' });
    else if (x === 'results') out.push({ kind: 'spot', name: 'Results' }, { kind: 'all', name: 'Results, top three' });
    else { const holds = game.compares(order[k + 1]) === x, t = game.title(x); out.push({ kind: 'open', id: x, name: t }, { kind: holds ? 'close' : 'reveal', id: x, name: t + (holds ? ', stopped' : ', result') }) }
    if (clock[k] != null) for (let i = n0; i < out.length; i++) out[i].due = clock[k];
  });
  return out;
}
const isDeck = s => s.kind === 'deck';
// Does the class already stand at this step ("here"), or is it past it ("past")?
function standing(s) {
  const g = game.state(), cur = g.challenge === s.id, rev = (g.revealed || []).includes(s.id), played = (g.played || []).includes(s.id);
  if (s.kind === 'join') return !g.challenge ? 'here' : 'past';
  if (s.kind === 'open') return cur && g.phase === 'open' ? 'here' : rev || (cur && g.phase === 'closed') || played ? 'past' : 'ahead';
  if (s.kind === 'close') return cur && g.phase === 'closed' ? 'here' : cur && g.phase === 'open' ? 'ahead' : 'past';
  if (s.kind === 'reveal') return cur && g.phase === 'revealed' ? 'here' : cur && (g.phase === 'open' || g.phase === 'closed') ? 'ahead' : 'past';
  if (s.kind === 'spot') return g.phase === 'results' && game.spot() === 1 ? 'here' : g.phase === 'results' && game.spot() === 2 ? 'past' : 'ahead';
  return g.phase === 'results' && game.spot() === 2 ? 'here' : 'ahead';
}
function show(which) { side = which; deckF.classList.toggle('on', which === 'deck'); gameF.classList.toggle('on', which === 'game'); if (which === 'game') game.fit() }
// The timetable: on the day by the clock on the wall (14:45), in a rehearsal from the moment page 1 is left. A dot in the corner says "more than two minutes behind"
const DAY = new Date(2027, 1, 12, 14, 45).getTime();
let behind = 0;
function minutes() { const t = Date.now(), d = (t - DAY) / 60000; if (d > -15 && d < 120) return d; return log.length > 1 ? (t - log[1].t) / 60000 + 1 : 0 }
function pace(arrived) {
  const s = steps[at], next = s && steps.slice(at + 1).find(x => x.due > s.due); if (!s || s.due == null) return;
  if (arrived) behind = minutes() - s.due;
  $('#late').hidden = Math.max(behind, next ? minutes() - next.due : 0) <= 2;
}
function mark(name) { const t = Date.now(), last = log[log.length - 1]; if (!last || last.name !== name) log.push({ name, t }); keep() }

async function enter(j, dir) {
  let s = steps[j];
  if (isDeck(s)) { deck.go(s.i, dir < 0); show('deck'); hold = 500 }
  else {
    if (standing(s) === 'ahead') {
      if (s.kind === 'open') await game.control('open', s.id);
      else if (s.kind === 'close') await game.control('close');
      else if (s.kind === 'reveal') await game.control('reveal');
      else if (s.kind === 'spot') await game.results(1);
      else await game.results(2);
      if (s.kind === 'spot' && standing(steps[j + 1]) === 'here') { j++; s = steps[j] }   // no answer that most of the room shared: straight to the full screen
      if (standing(s) !== 'here') throw Error('No answer from the game. Press again.');
    }
    show('game'); hold = s.kind === 'open' ? 3000 : s.kind === 'join' ? 1500 : 2200;
  }
  at = j; away = null; since = performance.now(); mark(s.name); pace(true);
}
async function forward() {
  if (away !== null) { const j = away; await enter(j, -1); return }   // after a backup page the show returns to where it was
  if (side === 'deck' && deck.busy()) { deck.rest(); since = performance.now(); return }   // a press while a picture moves finishes the picture
  let j = at + 1;
  while (j < steps.length && !isDeck(steps[j]) && (standing(steps[j]) === 'past' || !possible(j))) j++;
  if (j < steps.length) await enter(j, 1);
}
// Results need at least one revealed decision, and a room with no shared mistake goes straight to the full screen
function possible(j) { const s = steps[j], g = game.state(); if (s.kind === 'spot' || s.kind === 'all') return (g.revealed || []).length > 0; return true }
async function back() {
  if (away !== null) { const j = away; await enter(j, -1); return }
  let j = at - 1; while (j >= 0 && !isDeck(steps[j]) && standing(steps[j]) !== 'here') j--;
  if (j >= 0) await enter(j, -1);
}
async function jump(n) {   // a numbered page: inside the timetable the show continues from there, a backup page comes back
  const live = game.state().phase === 'open' || game.state().phase === 'closed';
  const j = steps.findIndex(s => s.page === n);
  if (j >= 0) { if (live && j > at) return say('Reveal the open decision first.'); await enter(j, 1); return }
  if (deck.starts[n - 1]) { if (away === null) away = at; deck.go(deck.starts[n - 1] - 1); show('deck'); hold = 500; since = performance.now(); mark('Page ' + n) }
}
async function act(f) { if (busy) return; busy = true; try { await f() } catch (e) { say(e.message) } finally { busy = false } }

// S puts the replacement for a decision that a speaker before has already told into the running order, or takes it out again. Never for a decision the room has seen
async function swap() {
  const old = steps; if (await game.swap() === null) return;
  const next = plan(game.order()), k = next.findIndex((x, i) => x.id !== (old[i] || {}).id); if (k < 0) return;
  if (at >= k) { await game.swap(); return say('The room has already seen this decision.') }
  steps = next; window.show.steps = steps; say('Next in its place: ' + steps[k].name + '.');
}
function times() {
  const t = $('#times'); if (!t.hidden) { t.hidden = true; return }
  const mm = ms => { const s = Math.round(ms / 1000); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0') };
  t.innerHTML = '<table><tr><th>Shown at</th><th>What</th><th>Time spent</th><th>Since the start</th></tr>' + log.map((x, i) => `<tr><td>${new Date(x.t).toLocaleTimeString('en-GB')}</td><td></td><td>${mm((log[i + 1] ? log[i + 1].t : Date.now()) - x.t)}</td><td>${mm(x.t - log[0].t)}</td></tr>`).join('') + '</table>';
  t.querySelectorAll('tr td:nth-child(2)').forEach((c, i) => { c.textContent = log[i].name }); t.hidden = false;
}
function key(e) {
  if (e.ctrlKey || e.metaKey || e.altKey) return; const k = e.key;
  if (['F5', 'F11', 'F12', 'Tab'].includes(k)) return;
  e.preventDefault(); e.stopImmediatePropagation(); if (e.repeat) return;
  if (/^[0-9]$/.test(k)) { num += k; return }
  if (k === 'Enter' && num) { const n = +num; num = ''; act(() => jump(n)); return } num = '';
  if (['ArrowRight', 'ArrowDown', 'PageDown', ' ', 'Enter', 'n'].includes(k)) press();
  else if (['ArrowLeft', 'ArrowUp', 'PageUp', 'Backspace', 'p'].includes(k)) act(back);
  else if (k === 'r' || k === 'R') { if (side === 'deck') deck.play() }
  else if (k === 's' || k === 'S') act(swap);
  else if (k === 't' || k === 'T') times();
  else if (k === 'f' || k === 'F') document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => { });
  else if (k === 'b' || k === 'B' || k === '.') document.body.classList.toggle('off');
}
function press() { if (performance.now() - since < hold) return; act(forward) }   // a second press right after a change is a slip: it never skips a result

async function ready(f, what) { for (let i = 0; i < 200; i++) { try { const x = f(); if (x) return x } catch { } await wait(50) } throw Error(what) }
(async () => {
  if (!S) { say('Start the session with start_cambridge.bat.'); return }
  gameF.src = '/classroom';
  try {
    deck = await ready(() => deckF.contentWindow.live, 'The slides are missing.');
    game = await ready(() => gameF.contentWindow.thvShow && gameF.contentWindow.thvShow.state() && gameF.contentWindow.thvShow, 'The game does not answer.');
  } catch (e) { say(e.message); $('#note').style.fontSize = '28px'; return }
  for (const w of [window, deckF.contentWindow, gameF.contentWindow]) w.addEventListener('keydown', key, true);
  $('#hit').addEventListener('click', press);
  steps = plan(game.order());
  let j = Number.isInteger(saved.at) ? saved.at : -1;
  if (j < 0) { j = 0; steps.forEach((s, k) => { if (!isDeck(s) && s.kind !== 'join' && standing(s) === 'here') j = k }) }   // a new window on a running class opens where the class is
  if (!isDeck(steps[j]) && standing(steps[j]) !== 'here') { const h = steps.findIndex(s => !isDeck(s) && s.kind !== 'join' && standing(s) === 'here'); if (h >= 0) j = h }
  await enter(j, -1); window.show = { steps, get at() { return at }, get side() { return side }, log, forward: press };
  setInterval(pace, 5000); focus();
})();
})();
