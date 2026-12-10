const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
for(const kind of ['admin','reseller']){
 const src=fs.readFileSync(__dirname+'/../app/'+kind+'_panel.py','utf8');
 let page='codes',y=420,scrolled=-1,selected='',disconnected=0;
 const storage=new Map(),events={};
 const ctx=vm.createContext({TOKEN:'fixture',selectedServiceId:'orange_bf',selectedResellerId:'7',
  $:()=>({classList:{contains:()=>false}}),
  document:{querySelector:s=>s==='.page.active'?{dataset:{page}}:{}},
  sessionStorage:{setItem:(k,v)=>storage.set(k,v),getItem:k=>storage.get(k),removeItem:k=>storage.delete(k)},
  window:{get scrollY(){return y},scrollTo:o=>scrolled=o.top,addEventListener:(n,f)=>events[n]=f,removeEventListener:()=>{}},
  showPage:n=>selected=n,serviceViews:()=>{},resellerViews:()=>{},
  ResizeObserver:class {observe(){} disconnect(){disconnected++}},
  requestAnimationFrame:f=>f(),setTimeout:()=>1,clearTimeout:()=>{}
 });
 vm.runInContext(src.slice(src.indexOf('function clearPanelView()'),src.indexOf('const esc=',src.indexOf('const pageMeta='))>0 ? src.indexOf('const esc=',src.indexOf('const pageMeta=')):src.indexOf('const $=',src.indexOf('const pageMeta='))),ctx);
 ctx.savePanelView();const snapshot=storage.get('barka_'+kind+'_view');assert(snapshot);assert(!snapshot.includes('fixture'));
 page='dashboard';ctx.restorePanelView();assert.equal(selected,'codes');assert.equal(scrolled,420);
 events.pointerdown();assert.equal(disconnected,1);
 storage.set('barka_'+kind+'_view','{broken');assert.doesNotThrow(()=>ctx.restorePanelView());
 storage.set('barka_'+kind+'_view',JSON.stringify({page:'invalid',y:55}));selected='';ctx.restorePanelView();assert.equal(selected,'');
 ctx.clearPanelView();assert.equal(storage.size,0);
 const iconContext=vm.createContext({});const start=src.indexOf(' const paths=');const end=src.indexOf(' function decorate()',start);
 vm.runInContext(src.slice(start,end),iconContext);
 const labels=kind==='admin'?['Utilisateurs uniques','En ligne','Abonnements actifs','Essais actifs','Redeem actifs','Utilisations Redeem','Paiements confirmés','Services actifs']:['Total des codes','Codes disponibles','Actifs / utilisés','Codes expirés'];
 const icons=labels.map(x=>iconContext.choose(x)[0]);assert.equal(new Set(icons).size,labels.length);
 if(kind==='reseller'){
  assert(src.includes('.top-actions .ghost:not(.icon-btn){display:none}'));
  for(const label of ['ACTIONS RAPIDES','CONSULTER MES CODES','CODES RÉCENTS'])assert(src.includes(label));
 }
}
console.log('LOT62: restored navigation/scroll, safe snapshot, invalid state, logout, unique counter icons, mobile refresh.');
