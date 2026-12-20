()=>{const lum=c=>{const [r,g,b]=c.map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*r+.7152*g+.0722*b};
const parse=s=>{const m=s.match(/rgba?\(([^)]+)\)/);if(!m)return null;const p=m[1].split(',').map(x=>parseFloat(x));return p.length==4?p:[...p,1]};
const bgOf=el=>{let stack=[];for(let e=el;e;e=e.parentElement){const c=parse(getComputedStyle(e).backgroundColor);if(c&&c[3]>0)stack.push(c);if(c&&c[3]>=1)break}
 let base=[0,0,0];for(const c of stack.reverse()){base=base.map((v,i)=>v*(1-c[3])+c[i]*c[3])}return base};
const out=[];const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
while(n=w.nextNode()){const t=n.textContent.trim();if(!t)continue;const el=n.parentElement;const cs=getComputedStyle(el);if(cs.visibility==='hidden'||cs.display==='none'||+cs.opacity===0)continue;const r=el.getBoundingClientRect();if(!r.width||!r.height)continue;
 const fg=parse(cs.color);if(!fg)continue;const bg=bgOf(el);const f=fg.slice(0,3).map((v,i)=>v*fg[3]+bg[i]*(1-fg[3]));
 const L1=lum(f),L2=lum(bg),ratio=(Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05);
 const px=parseFloat(cs.fontSize),big=px>=24||(px>=18.66&&+cs.fontWeight>=700);
 if(ratio<(big?3:4.5))out.push([ratio.toFixed(2),t.slice(0,50),cs.color,px])}return out}
