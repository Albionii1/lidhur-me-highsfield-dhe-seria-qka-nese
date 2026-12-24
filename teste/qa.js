const {chromium,devices}=require('playwright');
const R=[];const ok=(n,c,x='')=>R.push((c?'PASS ':'FAIL ')+n+(x?' — '+x:''));
(async()=>{const b=await chromium.launch();
// 1. viewports: overflow, broken images, console errors
for(const [nm,o] of [['iPhone SE 320',{viewport:{width:320,height:640},isMobile:true,hasTouch:true}],['iPhone 13',devices['iPhone 13']],['Android',devices['Pixel 7']],['Tablet',{viewport:{width:768,height:1024}}],['Laptop',{viewport:{width:1366,height:768}}],['Desktop 1920',{viewport:{width:1920,height:1080}}]]){
 const c=await b.newContext({...o,deviceScaleFactor:1});const p=await c.newPage();const errs=[];const bad=[];
 p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
 p.on('response',r=>{if(r.status()>=400)bad.push(r.status()+' '+r.url())});
 await p.goto('http://localhost:8766/',{waitUntil:'networkidle'});
 await p.evaluate(async()=>{for(let y=0;y<document.body.scrollHeight;y+=400){scrollTo(0,y);await new Promise(r=>setTimeout(r,40))}});
 await p.waitForTimeout(800);
 const r=await p.evaluate(()=>({ovf:document.documentElement.scrollWidth-innerWidth,broken:[...document.images].filter(i=>i.getAttribute('src')&&i.complete&&i.naturalWidth===0).map(i=>i.src),n:document.images.length}));
 ok(nm+': pa rrëshqitje anash',r.ovf<=0,'ovf '+r.ovf);
 ok(nm+': krejt fotot hapen ('+r.n+')',r.broken.length===0&&bad.length===0,[...r.broken,...bad].join(', '));
 ok(nm+': pa gabime në konsolë',errs.length===0,errs.join(' | '));
 await c.close()}
// 2. functional on iPhone
const c=await b.newContext({...devices['iPhone 13']});const p=await c.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));
await p.route(/wa\.me/,r=>r.abort());
await p.goto('http://localhost:8766/');await p.waitForTimeout(600);
const data=await p.evaluate(()=>[...new Set([...document.querySelectorAll('.card[data-open]')].map(e=>e.dataset.open))]);
ok('Menyja ka produkte',data.length===43,data.length+' produkte');
// add every product via sheet or plus
let fails=[];
for(const id of data){
 const card=p.locator(`.card[data-open="${id}"]`);await card.scrollIntoViewIfNeeded();
 const before=await p.evaluate(()=>+document.querySelector('#fabN').textContent||0);
 await card.locator('[data-plus]').click();
 if(await p.locator('#item[open]').count()){await p.click('#iAdd')}
 await p.waitForTimeout(60);
 const after=await p.evaluate(()=>+document.querySelector('#fabN').textContent||0);
 if(after!==before+1)fails.push(id)}
ok('Çdo produkt shtohet në porosi',fails.length===0,fails.join(','));
// offers & banners & circles
for(const sel of ['.pst','.deal[data-open]','.ban','.cir']){const n=await p.locator(sel).count();let f=0;
 for(let i=0;i<n;i++){const el=p.locator(sel).nth(i);await el.scrollIntoViewIfNeeded();const before=await p.evaluate(()=>+document.querySelector('#fabN').textContent||0);await p.waitForTimeout(250);await el.click();if(await p.locator('#item[open]').count())await p.click('#iAdd');await p.waitForTimeout(60);const after=await p.evaluate(()=>+document.querySelector('#fabN').textContent||0);if(after!==before+1)f++}
 ok('Shtimi nga '+sel.split(' ')[0]+' ('+n+')',f===0,f+' dështuan')}
// total math
const tot=await p.evaluate(()=>{const c=JSON.parse(localStorage.getItem('jummy-cart3'));return [c.reduce((a,l)=>a+l.q*l.p,0).toFixed(2),document.querySelector('#total').textContent]});
ok('Totali llogaritet saktë','€'+tot[0]===tot[1],tot.join(' vs '));
const tels=await p.evaluate(()=>[...new Set([...document.querySelectorAll('a[href^="tel:"]')].map(a=>a.getAttribute('href')))]);
ok('Linqet e thirrjes',tels.length===1&&tels[0]==='tel:+38343809217',tels.join(','));
// sizes priced right
await p.evaluate(()=>{localStorage.removeItem('jummy-cart3')});await p.reload();await p.waitForTimeout(400);
await p.locator('.card[data-open=c1]').scrollIntoViewIfNeeded();await p.click('.card[data-open=c1]');await p.click('#iOpts label:nth-child(3)');await p.click('#iInc');await p.click('#iInc');
ok('Madhësia + sasia: 3× Tenders 18 copë = €47.97',(await p.textContent('#iAdd')).includes('€47.97'),await p.textContent('#iAdd'));
await p.click('#iAdd');
// persistence
await p.reload();await p.waitForTimeout(400);
ok('Porosia ruhet pas rifreskimit',(await p.textContent('#fabN'))==='3');
// search
await p.fill('#q','qofte');await p.waitForTimeout(150);
let vis=await p.evaluate(()=>[...document.querySelectorAll('.card')].filter(c=>!c.hidden&&!c.closest('.cat').hidden).map(c=>c.dataset.open));
ok('Kërkimi "qofte"',vis.length===1&&vis[0]==='g3',vis.join(','));
await p.fill('#q','xyzabc');await p.waitForTimeout(150);
ok('Kërkim pa rezultat tregon mesazh',await p.isVisible('#none'));
await p.fill('#q','');
// chips
await p.click('.chip[data-cat=pije]');await p.waitForTimeout(700);
vis=await p.evaluate(()=>[...document.querySelectorAll('.cat')].filter(c=>!c.hidden).map(c=>c.id));
ok('Kategoria "Pije" filtron',vis.length===1&&vis[0]==='pije',vis.join(','));
await p.click('.chip[data-cat=""]');await p.waitForTimeout(500);
vis=await p.evaluate(()=>[...document.querySelectorAll('.cat')].filter(c=>!c.hidden).length);
ok('"Të gjitha" i kthen krejt kategoritë',vis===11,vis+'');
// cart dialog: qty +/-
await p.click('#fab');await p.waitForTimeout(400);
await p.click('[data-li="0"]');ok('+ te porosia rrit sasinë',(await p.textContent('#fabN'))==='4');
for(let i=0;i<4;i++){if(await p.locator('[data-ld="0"]').count())await p.click('[data-ld="0"]')}
ok('− e heq produktin kur bie në 0',(await p.textContent('#lines')).includes('bosh'));
// validation
await p.click('#send');ok('Pa produkte s\'lejon dërgim',(await p.textContent('#err')).includes('artikull'));
await p.keyboard.press('Escape');await p.waitForTimeout(200);
ok('Escape e mbyll dritaren',!(await p.locator('#cart[open]').count()));
await p.locator('.card[data-open=b1] [data-plus]').click();
await p.click('#fab');await p.waitForTimeout(300);
await p.fill('#name','');await p.fill('#tel','12');await p.fill('#adr','');await p.click('#send');
const e1=await p.textContent('#err');ok('Kërkon emrin, telefonin dhe adresën',e1.includes('emrin')&&e1.includes('telefonit')&&e1.includes('adresën'),e1);
await p.click('.mode label:has-text("Merr vetë")');ok('Te "Merr vetë" fshihet adresa',!(await p.isVisible('#adr')));
await p.fill('#name','Arta');await p.fill('#tel','049 123 456');
let href='';p.on('request',r=>{if(r.url().includes('wa.me'))href=r.url()});
await p.click('#send');await p.waitForTimeout(500);
const msg=decodeURIComponent(href.split('text=')[1]||'');
ok('WhatsApp: numri +383 43 809 217',href.startsWith('https://wa.me/38343809217'));
ok('WhatsApp: mesazhi i plotë',msg.includes('1× Jummy Burger – €2.70')&&msg.includes('Mënyra: Merr vetë')&&msg.includes('Emri: Arta')&&!msg.includes('Adresa'),JSON.stringify(msg));

// open/closed logic at fixed times
for(const [t,exp] of [['2026-12-14T08:59:00','Mbyllur'],['2026-12-14T09:00:00','Hapur'],['2026-12-14T23:59:00','Hapur'],['2026-12-15T00:09:00','Hapur'],['2026-12-15T00:10:00','Mbyllur']]){
 const c2=await b.newContext();await c2.addInitScript(`{const T=new Date('${t}').getTime();const D=Date;class F extends D{constructor(...a){a.length?super(...a):super(T)}static now(){return T}};Date=F}`);
 const q=await c2.newPage();await q.goto('http://localhost:8766/');const s=await q.textContent('#st');ok('Statusi në '+t.slice(11,16)+' → '+exp,s.includes(exp),s);await c2.close()}
ok('Pa gabime JS gjatë testit',errs.length===0,errs.join('|'));
await b.close();
console.log(R.join('\n'));console.log('\n'+R.filter(r=>r.startsWith('PASS')).length+'/'+R.length+' kaluan');
})();
