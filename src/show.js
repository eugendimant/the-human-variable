(() => {
'use strict';
// The whole session in one window: the slides and the game's projector view, in the order of the timetable. One forward button moves everything.
// The server's own state of the class is the truth, so a reload, a jump or a step back never reopens a decision that the room has already seen.
const $ = s => document.querySelector(s), deckF = $('#deck'), gameF = $('#game');
try { const m = /^#launch=([A-Za-z0-9_-]+)$/.exec(location.hash); if (m) { const d = JSON.parse(atob(m[1].replace(/-/g, '+').replace(/_/g, '/'))); if (d && d.code && d.secret) { sessionStorage.setItem('thv:session', JSON.stringify(d)); sessionStorage.setItem('thv:projector', d.code) } history.replaceState(null, '', location.pathname) } } catch { }
const S = JSON.parse(sessionStorage.getItem('thv:session') || 'null');
let deck = null, game = null, steps = [], at = -1, side = null, num = '', busy = false, since = 0, hold = 0, away = null;
const KEY = S ? 'thv:show:' + S.code : 'thv:show', saved = [JSON.parse(localStorage.getItem(KEY) || '{}'), /*@KEPT@*/{}].filter(x => S && x.code === S.code).sort((a, b) => b.t - a.t)[0] || {}, log = saved.log || [], out = new Set(saved.out || []);
let alt = !!saved.alt;   // the opening story for a day on which a speaker before has told the first one   // out: pages that the presenter has taken out because the class runs late
const wait = ms => new Promise(r => setTimeout(r, ms));
// Where the show stands goes to the game server too: Chrome writes its own storage to disk up to a minute later, too late for a laptop that stops in between
const keep = () => { if (!S) return; const x = l => JSON.stringify({ code: S.code, t: Date.now(), at, log: l, out: [...out], alt, end: at === steps.length - 1 }), all = x(log); try { localStorage.setItem(KEY, all) } catch { } fetch('/show/at', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: all.length < 7500 ? all : x([...log.slice(0, 2), ...log.slice(-40)]), keepalive: true }).catch(() => { }) };
const say = t => { try { if (desk && !desk.closed && desk.note) return desk.note(t) } catch { } const n = $('#note'); n.textContent = t; n.hidden = !t; clearTimeout(n._t); if (t) n._t = setTimeout(() => { n.hidden = true }, 4000) };

// "p4" becomes one step for each click of page 4, a decision becomes open and reveal, a poll that the next poll compares with is only stopped
function plan(order) {
  const all = [], starts = deck.starts, total = deck.P.length, clock = game.clock();
  order.forEach((x, k) => {
    const n0 = all.length; if (alt && x === 'p2' && starts[20]) x = 'p21';
    const m = /^p(\d+)$/.exec(x);
    if (m) { const a = starts[m[1] - 1], b = starts[m[1]] || total + 1; for (let i = a; i < b; i++) all.push({ kind: 'deck', i: i - 1, page: +m[1], name: 'Page ' + m[1] }) }
    else if (x === 'join') all.push({ kind: 'join', name: 'Join screen', page: 5 });
    else if (x === 'results') all.push({ kind: 'spot', name: 'Results' }, { kind: 'all', name: 'Results, top three' });
    else { const holds = game.compares(order[k + 1]) === x, t = game.title(x); all.push({ kind: 'open', id: x, name: t }, { kind: holds ? 'close' : 'reveal', id: x, name: t + (holds ? ', stopped' : ', result') }) }
    for (let i = n0; i < all.length; i++) { all[i].part = k; if (clock[k] != null) all[i].due = clock[k] }
  });
  return all;
}
const isDeck = s => s.kind === 'deck';
// Does the class already stand at this step ("here"), or is it past it ("past")?
function standing(s) {
  const g = game.state(), cur = g.challenge === s.id, rev = (g.revealed || []).includes(s.id), played = (g.played || []).includes(s.id);
  if (s.kind === 'join') return !g.challenge ? 'here' : 'past';
  if (s.kind === 'open') return cur && g.phase === 'open' ? 'here' : rev || (cur && g.phase === 'closed') || played ? 'past' : 'ahead';
  if (s.kind === 'close') return cur && g.phase === 'closed' ? 'here' : cur && g.phase === 'open' ? 'ahead' : 'past';
  if (s.kind === 'reveal') return cur && g.phase === 'revealed' ? 'here' : cur && (g.phase === 'open' || g.phase === 'closed') ? 'ahead' : 'past';
  if ((s.kind === 'spot' || s.kind === 'all') && steps.slice(steps.indexOf(s)).some(x => x.kind === 'reveal' && (g.revealed || []).includes(x.id))) return 'past';   // a decision after the results is out: they never come up again on their own
  if (s.kind === 'spot') return g.phase === 'results' && game.spot() === 1 ? 'here' : g.phase === 'results' && game.spot() === 2 ? 'past' : 'ahead';
  return g.phase === 'results' && game.spot() === 2 ? 'here' : 'ahead';
}
function show(which) { side = which; deckF.classList.toggle('on', which === 'deck'); gameF.classList.toggle('on', which === 'game'); if (which === 'game') game.fit() }
// The timetable: on the day by the clock on the wall (14:45), in a rehearsal from the moment page 1 is left. A dot in the corner says "more than two minutes behind"
const DAY = Date.UTC(2027, 1, 12, 14, 45);   // Greenwich time, whatever time zone the laptop is set to
let behind = 0;
function minutes() { const t = Date.now(), d = (t - DAY) / 60000; if (d > -15 && d < 120) return d; return log.length > 1 ? (t - log[1].t) / 60000 + 1 : 0 }
const following = () => { const s = steps[at]; return s && steps.slice(at + 1).find(x => x.due > s.due && !out.has(x.page)) };
const lag = () => { const n = following(); return Math.max(behind, n ? minutes() - n.due : 0) };
function pace(arrived) {
  const s = steps[at]; if (!s || s.due == null) return;
  if (arrived) behind = minutes() - s.due;
  $('#late').hidden = lag() <= 2 || (desk && !desk.closed);   // the private screen says it in words
}
function mark(name, part) { const t = Date.now(), last = log[log.length - 1]; if (!last || last.name !== name) log.push({ name, t, part }); keep() }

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
  at = j; away = null; since = performance.now(); mark(s.name, s.part); pace(true);
}
async function forward() {
  if (lit()) return;
  if (side === 'game' && game.big() != null) { game.fix(game.big()); return }   // a press with one fix up returns to all of them
  if (side === 'game' && game.rest()) { hold = 1800; since = performance.now(); return }   // the dots of the sure answers: the first press turns the wrong ones red
  if (side === 'deck' && deck.busy()) { deck.rest(); since = performance.now(); return }   // a press while a picture moves finishes the picture
  if (away !== null) { if (more()) { deck.go(deck.i + 1); hold = 500; since = performance.now() } else await enter(away, -1); return }   // a backup page plays its own clicks, then the show returns to where it was
  const j = ahead(); if (j < steps.length) await enter(j, 1);
}
const more = () => away !== null && deck.i + 1 < deck.P.length && !deck.starts.includes(deck.i + 2);   // does the backup page have another click?
function ahead() { let j = at + 1; while (j < steps.length && (isDeck(steps[j]) ? out.has(steps[j].page) : standing(steps[j]) === 'past' || !possible(j))) j++; return j }
// More than two minutes late: K takes the next page that may go out of the running order. Typing its number still shows it
const offer = () => { if (lag() <= 2) return 0; const s = steps.find((x, j) => j > at && isDeck(x) && game.spare().includes('p' + x.page) && !out.has(x.page)); return s ? s.page : 0 };
function drop() { const n = offer(); if (n) { out.add(n); keep() } }
// Results need a room and a revealed decision, and a room with no shared mistake goes straight to the full screen. Without any answer the screens that show nothing but the room are left out, so the talk also runs when nobody can join
function possible(j) {
  const s = steps[j], g = game.state(); if (s.kind === 'spot' || s.kind === 'all') return g.participants > 0 && (g.revealed || []).length > 0;
  return !(['close', 'reveal'].includes(s.kind) && g.challenge === s.id && !g.responses && game.ours(s.id));
}
// After B a press only brings the picture back, so no decision opens behind a black screen
const lit = () => { const b = document.body.classList, was = b.contains('off'); b.remove('off'); return was };
async function back() {
  if (lit()) return;
  if (away !== null) { const j = away; await enter(j, -1); return }
  let j = at - 1; while (j >= 0 && !isDeck(steps[j]) && standing(steps[j]) !== 'here') j--;
  if (j >= 0) await enter(j, -1);
}
// A page number is a look: forward comes back to where the show stood. Among the slides that are up, and when the number is typed a second time, the show goes on from that page
async function jump(n) {
  const live = game.state().phase === 'open' || game.state().phase === 'closed', j = steps.findIndex(s => s.page === n), first = deck.starts[n - 1];
  if (j >= 0 && live && j > at) return say('Reveal the open decision first.');
  const near = j >= 0 && steps.slice(Math.min(j, at), Math.max(j, at) + 1).every(isDeck), again = j >= 0 && away !== null && side === 'deck' && deck.i + 1 >= first && deck.i + 1 < (deck.starts[n] || deck.P.length + 1);
  if (near || again || (j >= 0 && !first)) return enter(j, 1);
  if (first) { if (away === null) away = at; deck.go(first - 1); show('deck'); hold = 500; since = performance.now(); mark('Page ' + n) }
}
async function act(f) { if (busy) return; busy = true; try { await f() } catch (e) { say(e.message) } finally { busy = false } }

// S on pages 1 and 2 changes the opening story. Later it puts the replacement for a decision that a speaker before has already told into the running order, or takes it out again. Never for a decision the room has seen
async function swap() {
  const o = steps.findLastIndex(s => s.page === 2 || s.page === 21);
  if (at <= o && deck.starts[20]) { alt = !alt; steps = plan(game.order()); window.show.steps = steps; if (at > 0) await enter(1, 1); else if (away !== null) await enter(0, -1); else keep(); return say(`Page 2 is now ${alt ? 'the letter about saving' : 'the sign in the park'}.`) }
  const old = steps; if (await game.swap() === null) return;
  const next = plan(game.order()), k = next.findIndex((x, i) => x.id !== (old[i] || {}).id); if (k < 0) return;
  if (at >= k || standing(old[k]) !== 'ahead') { await game.swap(); return say('The room has already seen this decision.') }
  steps = next; window.show.steps = steps; say('Next in its place: ' + steps[k].name + '.');
}
// The timetable against the clock: each part of the running order with its planned and its real minutes
function parts() {
  const order = game.order(), clock = game.clock(), rows = [], end = 90;
  order.forEach((x, k) => { const s = steps.find(q => q.part === k); if (s) rows.push({ name: x === 'results' ? 'Results' : s.name, plan: ((clock[k + 1] ?? end) - clock[k]) * 60, spent: 0, seen: false }) });
  log.forEach((x, i) => { const d = ((log[i + 1] ? log[i + 1].t : Date.now()) - x.t) / 1000; let r = x.part == null ? rows.find(q => q.name === x.name && q.plan === 0) : rows[x.part]; if (!r) rows.push(r = { name: x.name, plan: 0, spent: 0 }); r.spent += d; r.seen = true });
  return rows;
}
const mm = s => { const n = Math.round(Math.abs(s)); return Math.floor(n / 60) + ':' + String(n % 60).padStart(2, '0') };
function table(node) {
  const rows = parts().filter(r => r.seen), d = node.ownerDocument;
  node.innerHTML = '<table><tr><th>Part</th><th>Plan</th><th>Spent</th><th>Over</th></tr>' + rows.map(r => { const o = r.spent - r.plan; return `<tr${o > 30 ? ' class="over"' : ''}><td></td><td>${mm(r.plan)}</td><td>${mm(r.spent)}</td><td>${o > 0 ? mm(o) : ''}</td></tr>` }).join('') + '</table>';
  node.querySelectorAll('tr td:first-child').forEach((c, i) => { c.replaceChildren(d.createTextNode(rows[i].name)) });
  return rows.map(r => [r.name, mm(r.plan), mm(r.spent)].join('\t')).join('\n');
}
function times() { if (desk && !desk.closed) return desk.dispatchEvent(new desk.KeyboardEvent('keydown', { key: 't' })); const t = $('#times'); if (!t.hidden) { t.hidden = true; return } table(t); t.hidden = false }
// M opens a second window for the presenter's own screen: what is up, what comes next, the clock and the answers
let desk = null, screens = null;
const own = () => screens.screens.find(s => s.isInternal) || screens.screens.find(s => s.isPrimary) || screens.screens[0];
const two = () => screens && screens.screens.length > 1;
function privately() {
  if (desk && !desk.closed) { desk.focus(); return }
  if (two()) { const s = own(); desk = open('/show/desk', 'thv-desk', `popup,left=${s.availLeft},top=${s.availTop},width=${s.availWidth},height=${s.availHeight}`); return }
  if (document.fullscreenElement) return say('Press F first, then M.');
  const s = screen; desk = open('/show/desk', 'thv-desk', `popup,left=${(s.availLeft || 0) + 60},top=${(s.availTop || 0) + 110},width=${Math.min(1280, s.availWidth - 80)},height=${Math.min(680, s.availHeight - 160)}`);
}
// With a projector the show fills it and the private screen opens on the laptop, also when the cable goes in later. Chrome allows this in the window that the launcher opens, anywhere else M and F do it by hand
let placing = 0;
async function place() {
  if (!two() || placing) return; placing = 1;
  try {
    const big = screens.screens.find(s => s !== own());
    if (screens.currentScreen !== big || !document.fullscreenElement) {
      if (document.fullscreenElement) await document.exitFullscreen();
      moveTo(big.availLeft, big.availTop); await wait(500); await document.documentElement.requestFullscreen({ navigationUI: 'hide' }).catch(() => say('Press F for full screen.'));
    }
    await wait(500); if (!desk || desk.closed) privately();
  } catch { } finally { placing = 0 }
}
// The stop button of a clicker sends Escape, and Chrome then leaves the full screen on its own. The show takes it back, at once where Chrome allows it and otherwise with the next press. Only F leaves it for good
let full = false;
const fill = () => document.documentElement.requestFullscreen({ navigationUI: 'hide' }).catch(() => { });
document.addEventListener('fullscreenchange', () => { if (document.fullscreenElement) full = true; else if (full) setTimeout(() => { if (full && !placing && !document.fullscreenElement) fill() }, 300) });
async function watch() {
  try { if ((await navigator.permissions.query({ name: 'window-management' })).state !== 'granted') return; screens = await getScreenDetails() } catch { return }
  let t = 0; screens.addEventListener('screenschange', () => { clearTimeout(t); t = setTimeout(place, 1500) }); await place();
}
function key(e) {
  if (e.ctrlKey || e.metaKey || e.altKey) return; const k = e.key;
  if (['F11', 'F12', 'Tab'].includes(k)) return;
  e.preventDefault(); e.stopImmediatePropagation(); if (e.repeat) return;
  if (k === 'F5') return fill();   // the start button of a clicker: the show fills the screen and is never loaded again
  if (/^[0-9]$/.test(k)) { num += k; return }
  if (k === 'Enter' && num) { const n = +num; num = ''; act(() => jump(n)); return } num = '';
  if (['ArrowRight', 'ArrowDown', 'PageDown', ' ', 'Enter', 'n'].includes(k)) press();
  else if (['ArrowLeft', 'ArrowUp', 'PageUp', 'Backspace', 'p'].includes(k)) act(back);
  else if (k === 'r' || k === 'R') { if (side === 'deck') deck.play() }
  else if (k === 's' || k === 'S') act(swap);
  else if (k === 't' || k === 'T') times();
  else if (k === 'k' || k === 'K') drop();
  else if (k === 'm' || k === 'M') privately();
  else if (k === 'h' || k === 'H') game.hide();
  else if (k === 'j' || k === 'J') game.join();
  else if (k === 'f' || k === 'F') { if (document.fullscreenElement) { full = false; document.exitFullscreen() } else fill() }
  else if (k === 'b' || k === 'B' || k === '.') document.body.classList.toggle('off');
}
function press() { if (full && !document.fullscreenElement && !placing) fill(); if (performance.now() - since < hold) return; act(forward) }   // a second press right after a change is a slip: it never skips a result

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
  await enter(j, -1);
  window.show = { steps, get at() { return at }, get side() { return side }, log, forward: press, key, deck, game, minutes, lag, offer, following, table, get next() { return more() ? { kind: 'deck', i: deck.i + 1, name: 'Page ' + deck.starts.filter(x => x <= deck.i + 1).length } : away !== null ? steps[at] : steps[ahead()] } };
  setInterval(pace, 5000); focus(); watch();
})();
})();
