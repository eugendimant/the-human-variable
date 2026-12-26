// Shared by the game and the classroom pages (build.py puts it in front of app.js and classroom.js).
// Owner, 2026-11-12: no word alone on the last line, anywhere. Loop 5: no last line of one or two words. In every text block the last three words stay together (two when three would be too wide) (a nowrap span; the text itself does not change).
// Iteration 73: the tied pair is measured. If it is wider than 85% of its box it is put back, because it would push a long word to the next line and leave the line above short (review 45, m-I1; a long pair in a narrow column breaks one word per line).
// Iteration 70: this walks every text block on the page instead of a list of selectors. Flex and grid boxes are skipped, because their text is an anonymous item and a nowrap span would be pushed away from the rest (review 43, M-1).
const TIE_SKIP = 'svg,script,style,textarea,input,select,option,button,pre,code,.tutor-answer,[contenteditable],.nw';
function tieEnds(root) {
  for (const e of root.querySelectorAll('*')) {
    if (e.matches(TIE_SKIP) || e.closest('svg,script,style,textarea,select,pre,.tutor-answer,.nw') || e.querySelector(':scope > .nw')) continue;
    let n = e.lastChild; if (!n || n.nodeType !== 3 || !n.textContent.trim()) continue;
    if (e.textContent.trim().split(/\s+/).length < 3) continue;   // a block of one or two words cannot strand a word
    const cs = getComputedStyle(e), d = cs.display;
    if (/flex|grid|contents|table(?!-cell)/.test(d) || cs.whiteSpace === 'nowrap' || cs.whiteSpace === 'pre') continue;
    // The last three words stay together (owner, council loop 5: a last line of one or two words is a stranded line). Three that would be wider than 85% of the box fall back to two.
    const tx = n.textContent, few = e.textContent.trim().split(/\s+/).length < 6;   // four or five words over two lines: two and two, never a first line of one word
    for (const k of few ? [2] : [3, 2]) {   // k words are tied: the last k of this text node
      const m = tx.match(new RegExp('^([\\s\\S]*\\S)\\s+((?:\\S+\\s+){' + (k - 1) + '}\\S+\\s*)$')); if (!m) continue;
      if (m[2].trim().length > (k === 3 ? 48 : 40)) continue;
      const sp = document.createElement('span'); sp.className = 'nw'; sp.textContent = m[2];
      n.textContent = m[1] + ' '; n.after(sp);
      if (k === 3 && /^(H[1-3]|P|BLOCKQUOTE)$/.test(e.tagName)) {   // three tied words must not leave a stub on the line above (loop 32)
        const g = document.createRange(); g.selectNodeContents(n); const r = [...g.getClientRects()].pop(), q = sp.getBoundingClientRect(), box = e.getBoundingClientRect();
        if (r && q.top > r.top + r.height / 2 && r.right - box.left < .72 * box.width && box.width > 480) { sp.remove(); n.textContent = tx; continue }
      }
      if (sp.offsetWidth > (k === 3 ? .85 : 1) * e.clientWidth) { sp.remove(); n.textContent = tx; continue }   // too wide for its box: the shorter tie, then none
      break;
    }
  }
}

function fitHeadings(root) {   // a heading with a line of one word (beside the tied pair, or last) is set smaller, 5% at a time up to 34%, until none is (review 45, m-I1). Call after the fonts load and after every resize.
  for (const h of root.querySelectorAll('h1,h2,h3')) {
    h.style.fontSize = ''; if (!stranded(h)) continue;
    let f = parseFloat(getComputedStyle(h).fontSize);
    for (let i = 0; i < 8 && stranded(h); i++) { f *= .95; h.style.fontSize = f + 'px' }
    if (stranded(h)) h.style.fontSize = '';
  }
}
function stranded(e) {   // true when a line of the block holds two words or fewer and is not the only line
  const r = document.createRange(), lines = []; let top = null;
  const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let t;
  while ((t = w.nextNode())) for (const m of t.textContent.matchAll(/\S+/g)) { r.setStart(t, m.index); r.setEnd(t, m.index + m[0].length); const y = Math.round(r.getBoundingClientRect().top / 4); if (y !== top) { lines.push(0); top = y } lines[lines.length - 1]++ }
  return lines.length > 1 && lines.some(c => c <= 2);
}
