from __future__ import annotations

ADMIN_PANEL_HTML = r"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Barka Tunnel Admin</title>
<link rel="manifest" href="/admin/manifest.webmanifest">
<link rel="apple-touch-icon" href="/admin/icon-192.png">
<script>
(()=>{
 let promptEvent;
 const standalone=()=>window.matchMedia('(display-mode: standalone)').matches||navigator.standalone;
 window.addEventListener('beforeinstallprompt',event=>{
  event.preventDefault();promptEvent=event;
  const hint=document.getElementById('installHint');if(hint)hint.hidden=true;
 });
 window.addEventListener('appinstalled',()=>{
  promptEvent=null;document.getElementById('installPanel').hidden=true;
 });
 window.addEventListener('DOMContentLoaded',()=>{
  const box=document.getElementById('installPanel'),btn=document.getElementById('installButton'),hint=document.getElementById('installHint');
  if(!window.isSecureContext||standalone())return;
  box.hidden=false;
  if('serviceWorker' in navigator)navigator.serviceWorker.register('/admin/sw.js',{scope:'/admin'}).catch(()=>{});
  btn.onclick=async()=>{
   if(!promptEvent){hint.hidden=!hint.hidden;return}
   const current=promptEvent;promptEvent=null;btn.disabled=true;
   try{await current.prompt();if((await current.userChoice).outcome==='accepted')box.hidden=true}
   catch{hint.hidden=false}finally{btn.disabled=false}
  };
 });
})();
</script>
<style>
:root{--blue:#126ee8;--blue-2:#0b60d1;--navy:#0f172a;--navy-2:#182235;--muted:#667085;--line:#e2e8f0;--bg:#f4f7fb;--surface:#fff;--ok:#16a34a;--bad:#dc2626;--warn:#d97706;--shadow:0 12px 35px rgba(15,23,42,.08)}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--navy)}button,input,select,textarea{font:inherit}
.hidden{display:none!important}.mobile-only{display:none}.desktop-only{display:inline-flex}
.login-page{min-height:100vh;display:grid;place-items:center;padding:24px;background:radial-gradient(circle at top right,#dbeafe 0,transparent 35%),linear-gradient(135deg,#f8fbff,#eef4ff)}
.login-card{width:min(460px,100%);background:#fff;border:1px solid var(--line);border-radius:28px;padding:28px;box-shadow:0 24px 70px rgba(15,23,42,.12)}.brand-lockup{display:flex;align-items:center;gap:13px;margin-bottom:24px}.brand-mark{width:48px;height:48px;border-radius:16px;display:grid;place-items:center;background:#fff;box-shadow:0 10px 24px rgba(18,110,232,.18);border:1px solid #dbeafe;overflow:hidden}.brand-mark svg{width:88%;height:88%;display:block}.brand-lockup h1{font-size:21px;margin:0}.brand-lockup p{margin:3px 0 0;color:var(--muted);font-size:13px}
.app-shell{min-height:100vh;display:grid;grid-template-columns:255px 1fr}.sidebar{position:sticky;top:0;height:100vh;background:linear-gradient(180deg,#0d1729,#111d31);color:#fff;padding:18px 14px;display:flex;flex-direction:column;z-index:20}.side-brand{display:flex;align-items:center;gap:11px;padding:8px 8px 20px;border-bottom:1px solid rgba(255,255,255,.08);margin-bottom:14px}.side-brand .brand-mark{width:40px;height:40px;border-radius:13px}.side-brand strong{display:block}.side-brand span{display:block;color:#9fb0c9;font-size:11px;margin-top:2px}.nav-label{color:#72839f;font-size:10px;font-weight:800;letter-spacing:.12em;padding:11px 10px 7px;text-transform:uppercase}.nav{display:grid;gap:5px}.nav button{width:100%;display:flex;align-items:center;gap:11px;border:0;background:transparent;color:#b9c5d7;padding:11px 12px;border-radius:12px;text-align:left;font-weight:700;cursor:pointer}.nav button:hover{background:rgba(255,255,255,.07);color:#fff}.nav button.active{background:linear-gradient(90deg,rgba(18,110,232,.28),rgba(18,110,232,.12));color:#fff;box-shadow:inset 3px 0 0 #4da0ff}.nav-icon{width:24px;text-align:center;font-size:16px}.side-footer{margin-top:auto;padding:12px 8px;border-top:1px solid rgba(255,255,255,.08)}.side-footer .small{color:#7f91ac}
.main{min-width:0}.topbar{height:72px;position:sticky;top:0;z-index:15;background:rgba(244,247,251,.92);backdrop-filter:blur(16px);border-bottom:1px solid rgba(226,232,240,.85);display:flex;align-items:center;justify-content:space-between;padding:0 28px;gap:12px}.topbar-main{display:flex;align-items:center;gap:10px;min-width:0;flex:1 1 auto}.topbar-copy{min-width:0;flex:1 1 auto}.topbar h2{font-size:19px;margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.topbar p{font-size:12px;color:var(--muted);margin:2px 0 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.top-actions{display:flex;align-items:center;gap:8px;flex:0 0 auto}.content{padding:24px 28px 40px;max-width:1500px;margin:auto}.page{display:none}.page.active{display:block}.page-head{display:flex;justify-content:space-between;gap:18px;align-items:flex-start;margin-bottom:18px}.page-head h1{font-size:25px;margin:0 0 5px}.page-head p{color:var(--muted);margin:0;font-size:13px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:20px;padding:20px;margin-bottom:18px;box-shadow:var(--shadow)}.title{font-weight:850;font-size:18px;margin-bottom:12px;color:#0b60d1}.section-note{color:var(--muted);font-size:12px;margin-top:-5px;margin-bottom:14px}.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.stat{border:1px solid var(--line);border-radius:17px;padding:16px;background:linear-gradient(180deg,#fff,#fbfdff)}.stat b{display:block;font-size:28px;letter-spacing:-.03em}.stat span{font-size:12px;color:var(--muted)}
label{display:block;font-size:12px;font-weight:750;margin:10px 0 6px;color:#344054}input,select,textarea{width:100%;border:1px solid #cfd7e6;border-radius:12px;padding:11px 12px;background:#fff;color:#111827;outline:none;transition:.18s}input:focus,select:focus,textarea:focus{border-color:#69a7f5;box-shadow:0 0 0 4px rgba(18,110,232,.09)}textarea{min-height:135px;font-family:ui-monospace,SFMono-Regular,monospace;font-size:12px;resize:vertical}button{border:0;border-radius:12px;padding:11px 14px;background:var(--blue);color:#fff;font-weight:800;font-size:13px;cursor:pointer;transition:.18s}button:hover{filter:brightness(.98);transform:translateY(-1px)}button.secondary{background:#eef4ff;color:#0b60d1}button.ghost{background:#fff;color:#344054;border:1px solid var(--line)}button.danger{background:#fff1f2;color:#be123c;border:1px solid #fecdd3}.icon-btn{width:40px;height:40px;padding:0;display:grid;place-items:center}.row{display:flex;gap:10px;align-items:center}.row>*{flex:1}.status{font-size:13px;margin:10px 0;padding:11px 12px;border-radius:12px;background:#f2f4f7}.ok{color:var(--ok)}.bad{color:var(--bad)}.code{font-family:ui-monospace,monospace;font-weight:800;letter-spacing:.4px}.code-row{border-top:1px solid #eef1f6;padding:11px 0}.code-row.expired{background:#fff1f2;border:1px solid #fecdd3;border-radius:14px;margin:8px 0;padding:11px}.expired-label{color:#b91c1c;font-weight:900}.code-actions{display:flex;gap:7px;justify-content:flex-end;flex:0 0 auto}.code-actions button{flex:0 0 auto;padding:8px 10px}.small{font-size:11px;color:var(--muted)}.services{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.service{border:1px solid var(--line);border-radius:18px;padding:16px;background:#fff}.reseller-card{border:1px solid var(--line);border-radius:17px;padding:15px;margin-top:10px;background:#fbfdff}.reseller-card .code-actions{flex-wrap:wrap}.credentials{background:#ecfdf3;border:1px solid #bbf7d0;border-radius:15px;padding:14px;margin-top:12px;overflow-wrap:anywhere}.pill{font-size:10px;font-weight:850;background:#eef4ff;color:#0b60d1;border-radius:99px;padding:5px 8px;display:inline-block;white-space:nowrap}.switch{display:flex;align-items:center;gap:8px}.switch input{width:auto}.toolbar{display:flex;gap:8px;flex-wrap:wrap}.toolbar button{min-width:130px}.two-col{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(280px,.75fr);gap:18px}.filterbar{display:flex;gap:10px;align-items:center;margin:12px 0}.filterbar input{flex:1}.muted-box{background:#f8fafc;border:1px dashed #cbd5e1;border-radius:14px;padding:13px;color:var(--muted);font-size:12px}.quick-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.quick{border:1px solid var(--line);border-radius:16px;padding:15px;background:#fbfdff}.quick b{display:block;margin-bottom:4px}.quick span{font-size:12px;color:var(--muted)}
.overlay{display:none}.toast{position:fixed;right:20px;bottom:20px;z-index:50;background:#0f172a;color:#fff;padding:12px 15px;border-radius:12px;box-shadow:0 14px 40px rgba(15,23,42,.24);font-size:13px;opacity:0;pointer-events:none;transform:translateY(10px);transition:.22s}.toast.show{opacity:1;transform:none}
@media(max-width:1080px){.grid{grid-template-columns:repeat(2,1fr)}.services{grid-template-columns:1fr}.two-col{grid-template-columns:1fr}.quick-grid{grid-template-columns:1fr 1fr}}
@media(max-width:760px){.mobile-only{display:inline-grid}.desktop-only{display:none}.app-shell{display:block}.sidebar{position:fixed;left:-270px;width:255px;transition:.22s;box-shadow:18px 0 55px rgba(15,23,42,.28)}.app-shell.menu-open .sidebar{left:0}.overlay{display:block;position:fixed;inset:0;background:rgba(15,23,42,.42);z-index:19;opacity:0;pointer-events:none;transition:.22s}.app-shell.menu-open .overlay{opacity:1;pointer-events:auto}.topbar{height:64px;padding:0 12px;gap:8px}.topbar-main{gap:8px}.topbar .icon-btn{width:40px;min-width:40px;max-width:40px;height:40px;flex:0 0 40px;padding:0}.topbar h2{font-size:16px}.topbar p{font-size:11px}.top-actions{gap:6px}.content{padding:18px 14px 34px}.page-head{display:block}.page-head h1{font-size:22px}.grid{grid-template-columns:repeat(2,1fr)}.quick-grid{grid-template-columns:1fr}.row.mobile-stack{display:block}.filterbar{align-items:stretch;flex-direction:column}.stat{padding:14px}.stat b{font-size:24px}.card{padding:16px;border-radius:17px}.login-card{padding:22px;border-radius:22px}}
.code-row.in-use{background:#f0fdf4;border:1px solid #bbf7d0;border-radius:14px;margin:8px 0;padding:11px}.code-row.in-use .code,.code-row.in-use .small{color:#166534}.code-row.expired .code,.code-row.expired .small{color:#b91c1c}.code-actions{flex-wrap:wrap}.credentials-grid{display:grid;gap:10px}.credential-line{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:12px;background:white;border-radius:12px}.credential-line>div{min-width:0;overflow-wrap:anywhere}.credential-line button{flex-shrink:0}.audit-line{border-top:1px solid var(--line);padding:10px 0;overflow-wrap:anywhere}.bulk-action{margin-bottom:12px}
.unlimited-label,#subscriptionPlan.unlimited-selected{color:#A21CAF!important;font-weight:800}#subscriptionPlan option{color:#111827}#subscriptionPlan option[value="unlimited"]{color:#A21CAF}
.reseller-card>summary{cursor:pointer;display:flex;align-items:center;gap:10px;list-style:none}.reseller-card>summary::-webkit-details-marker{display:none}.reseller-card>summary::before{content:'▸';color:var(--muted)}.reseller-card[open]>summary::before{content:'▾'}.reseller-card>summary b{flex:1;overflow-wrap:anywhere}.reseller-body{border-top:1px solid var(--line);margin-top:14px;padding-top:14px}.reseller-body .small{overflow-wrap:anywhere;margin-bottom:12px}.reseller-body>.row{flex-wrap:wrap;align-items:flex-end}.reseller-body>.row>div{min-width:0;max-width:100%;flex:1 1 240px!important}.reseller-body>.row>div:last-child{display:flex;flex-wrap:wrap;gap:8px}.reseller-body>.row button{max-width:100%;white-space:normal;overflow-wrap:anywhere}.reseller-state{font-size:12px;font-weight:800;border-radius:99px;padding:5px 10px;white-space:nowrap}.reseller-state.ok{background:#dcfce7;color:#15803d}.reseller-state.bad{background:#fee2e2;color:#b91c1c}.reseller-close{margin-top:12px}.service-note{margin:10px 0;font-size:12px;color:var(--muted)}button:disabled{opacity:.55;cursor:wait;transform:none}
.suggestion-badge{margin-left:auto;background:#ef4444;color:white;border-radius:999px;min-width:22px;padding:2px 7px;font-size:12px;font-weight:700;text-align:center}.suggestion-badge[hidden]{display:none}.category-icon{display:inline-flex!important;align-items:center;justify-content:center;width:36px;height:36px;border-radius:11px;margin:0 10px 10px 0;vertical-align:middle;flex-shrink:0}.category-icon svg{width:22px;height:22px}.title>.category-icon{margin-bottom:0}.stat,.quick{overflow-wrap:anywhere}.entity-index{display:grid;gap:8px}.entity-row{display:flex;align-items:center;gap:12px;width:100%;text-align:left;background:#fff;color:#111827;border:1px solid #dfe5ef;padding:14px}.entity-row strong{flex:1;min-width:0;overflow-wrap:anywhere}.entity-row span{font-size:12px;color:#667085}.entity-row span:last-child{font-size:24px;color:#126ee8}.entity-editor{max-width:900px;margin-inline:auto}.services.entity-editor{grid-template-columns:minmax(0,1fr)}.entity-back{margin-block:12px}.entity-mode>.two-col{display:none}.entity-mode .filterbar,.entity-mode #resellerTotal,.entity-mode #resellerDeleteFiltered{display:none}.entity-mode .reseller-card>summary{cursor:default;font-size:20px}.entity-mode .reseller-body .code-actions{flex-wrap:wrap;justify-content:flex-start}.entity-mode .reseller-body{overflow-wrap:anywhere}.entity-mode #resellerDetails{margin-top:20px}.entity-mode .reseller-card{max-width:900px;margin-inline:auto}[hidden]{display:none!important}@media(max-width:480px){.entity-row{flex-wrap:wrap}.entity-row strong{flex-basis:70%}.entity-row span:nth-child(2){order:3;flex-basis:100%}.entity-mode .code-actions button{flex:1 1 140px}.entity-mode .reseller-card>summary{font-size:17px}}@media(min-width:1200px){.content{max-width:1440px;margin-inline:auto}}

[data-page="suggestions"] .card{padding:clamp(16px,3vw,28px)}
[data-page="suggestions"] details{margin:20px 0;padding:16px;background:#f4f8ff;border-radius:14px}
[data-page="suggestions"] summary{cursor:pointer;font-weight:650;color:#184b94}
#suggestionList,#noticeList{display:grid;gap:16px;margin:18px 0}
#suggestionList .audit-line,#noticeList article{padding:16px;border:1px solid #dce5f1;border-radius:16px;overflow-wrap:anywhere;background:white}
#suggestionList p,#noticeList p{margin:12px 0;line-height:1.55;white-space:pre-wrap}
#suggestionList .toolbar{margin:0;display:flex;flex-wrap:wrap;gap:10px}
#suggestionList .toolbar button{flex:1 1 200px;white-space:normal}
#suggestionList .small{color:#285692;font-weight:650}
@media(max-width:600px){[data-page="suggestions"] .mobile-stack{display:grid;grid-template-columns:minmax(0,1fr);gap:12px}}
</style>
<style>
/* Console d'administration */
:root{--bg:#f2f5fa;--blue:#115ed9;--blue-2:#114ba8;--muted:#55667f;--line:#dce4ef;--shadow:0 3px 10px #142e5107}
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;font-size:15px;color:#132743}
.login-page{background:radial-gradient(ellipse at 70% 2%,#2261ae55,transparent 70%),#0d203b;padding:clamp(14px,4vw,32px)}
.login-card{min-width:0;border-radius:22px;padding:clamp(20px,5vw,36px);box-shadow:0 25px 65px #05142555}
.sidebar{background:#0d203b;overflow-y:auto;scrollbar-width:thin;height:100dvh}
.side-brand{padding-bottom:22px}.side-brand strong{font-size:17px;letter-spacing:-.45px}
.nav-label,.side-footer .small,.side-brand span{color:#a8bdd8}
.nav button{color:#d6e2f2;font-size:14px;font-weight:550;border-radius:10px;min-height:44px}
.nav button.active{background:#1562d9;box-shadow:0 3px 10px #04112729}
.topbar{background:#fff;border-color:var(--line);box-shadow:0 2px 6px #102d4f04}
.topbar h2,.title,.stat b,h3{letter-spacing:-.025em}
.card,.quick,.stat{min-width:0;border-radius:16px}
.card{padding:clamp(16px,2vw,26px)}
.card .title,.login-card .title{color:#133566;font-weight:750;font-size:clamp(17px,1.4vw,21px);line-height:1.3}
.card .small,.card .section-note{line-height:1.55}
.main .page>.card>.title:first-child{padding-bottom:14px;border-bottom:1px solid var(--line);margin-bottom:18px}
label{font-size:13px;line-height:1.45;font-weight:650}
input,select,textarea,button{border-radius:10px;max-width:100%;font-family:inherit}
input,select,textarea{border-color:#ccd7e6;font-size:14px}
textarea{line-height:1.5}input[type=checkbox]{accent-color:var(--blue)}
button{font-weight:700;line-height:1.35;overflow-wrap:anywhere}
button:focus-visible,summary:focus-visible,a:focus-visible{outline:3px solid #409dff;outline-offset:3px}
button:disabled{cursor:not-allowed;transform:none}
.page[data-page=dashboard]>.card:first-child{
 background:repeating-radial-gradient(circle at 87% -65px,transparent 0 21px,#ffffff0a 22px 23px),linear-gradient(112deg,#102947,#134483 70%,#1857a1);
 border:0;padding:clamp(15px,2vw,26px);border-radius:20px}
.page[data-page=dashboard]>.card:first-child .title{color:white;font-size:clamp(18px,1.65vw,24px)}
.page[data-page=dashboard]>.card:first-child .small{color:#d7e8ff}
#stats .stat{background:#fff;display:grid;grid-template-columns:1fr auto;align-items:center;gap:6px;border:0;padding:clamp(12px,1.4vw,22px);border-radius:12px}
#stats .category-icon{grid-area:1/2;margin:0;width:32px;height:32px;border-radius:10px}
#stats .category-icon svg{width:19px;height:19px}
#stats .stat b{grid-area:1/1;color:#112a49;font-variant-numeric:tabular-nums;min-width:0}
#stats .stat span{grid-column:1/-1;font-weight:600;align-self:start;line-height:1.45}
#statsLoading:empty,#statsResetInfo:empty,.status:empty{display:none}
.quick{background:#fff;border-radius:12px;line-height:1.45}
.quick b{color:#112e54}.quick span{font-size:13px}
.entity-row:hover,.quick:hover{border-color:#95baf0;background:#f6faff}
.page[data-page=update]>.card>p{font-size:14px;line-height:1.55;color:#445a78}
.page[data-page=update] .switch{background:#f5f8fd;padding:12px;border:1px solid #e0e8f4;border-radius:10px;gap:10px;cursor:pointer}
.page[data-page=update] .switch:has(:checked){background:#eaf3ff;border-color:#8db9fa;color:#0e4fae}
.page[data-page=update] .switch input{height:18px;width:18px;flex-shrink:0;margin:0}
.page[data-page=update] [role=status]:not(:empty){font-size:14px;line-height:1.5;margin-top:12px;overflow-wrap:anywhere}
.page[data-page=update] h3{margin-top:24px;border-top:1px solid var(--line);padding-top:20px}
#noticeList article{background:#f9fbfe;border-radius:12px}
#noticeFile{background:#f8fbff;border:1px dashed #8daace}
#noticeBody{font-family:inherit;min-height:115px}
#noticeSend{width:100%;min-height:46px}
#shareUrl{margin-bottom:12px}
@media(min-width:1120px){
 .page.active[data-page=update]{display:grid;grid-template-columns:minmax(0,1.18fr) minmax(0,1fr);gap:18px;align-items:start}
 .page[data-page=update]>.card{margin:0}
 .page[data-page=update]>.card:first-child{grid-row:span 3}
}
@media(max-width:1140px){
 .page[data-page=dashboard]>.card:first-child>.row{display:grid;grid-template-columns:minmax(0,1fr);gap:14px}
 .page[data-page=dashboard]>.card:first-child .toolbar{justify-content:start!important}
}
@media(max-width:760px){
 .content{padding:14px 12px 32px}
 .card{padding:16px;margin-bottom:14px}
 .page[data-page=dashboard]>.card:first-child{padding:14px}
 #stats{gap:9px;grid-template-columns:repeat(2,minmax(0,1fr))}
 #stats .stat{padding:12px}
 .page[data-page=dashboard] .toolbar button{min-width:0;flex:1 1 110px;font-size:11px;padding:10px 6px}
 .page[data-page=dashboard] .toolbar button.danger{flex-grow:1.7}
 .page[data-page=update]>.card>button{width:100%;min-height:44px}
 input,select,#noticeBody{font-size:16px}
 .quick{display:grid;grid-template-columns:auto 1fr;align-items:center;column-gap:12px}
 .quick .category-icon{grid-row:span 2;margin:0}
 .quick b{margin:0}
}
@media(min-width:761px){
 .topbar .mobile-only{display:none}
 .quick-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
 .quick{display:flex;align-items:flex-start;flex-direction:column}
 .quick button{margin-top:auto}
}
@media(min-width:1310px){.quick-grid{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(max-width:760px){.app-shell:not(.menu-open) .sidebar{box-shadow:none}}
</style>
</head>
<body>
<div id="loginCard" class="login-page"><section class="login-card"><div class="brand-lockup"><div class="brand-mark"><svg viewBox="0 0 72 72" role="img" aria-label="Logo Barka Tunnel"><path d="M62 9C47 0 24 2 11 16C-1 29 1 50 15 62C29 74 51 70 63 56" fill="none" stroke="#126ee8" stroke-width="5" stroke-linecap="round"/><path d="M22 16V58M22 16H40C51 16 57 22 57 30C57 36 52 40 47 41C54 42 59 47 59 54C59 63 51 67 40 67H22" fill="none" stroke="#111827" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg></div><div><h1>Barka Tunnel Admin</h1><p>Console de gestion sécurisée</p></div></div><div class="title">Connexion administrateur</div><label>Mot de passe administrateur</label><input id="adminToken" type="password" autocomplete="current-password" placeholder="Mot de passe"><div style="height:10px"></div><button style="width:100%" onclick="login()">OUVRIR LE PANEL</button><div id="loginStatus" class="status">Le mot de passe reste seulement dans cette session du navigateur.</div></section></div>
<div id="app" class="app-shell hidden">
<div class="overlay" onclick="toggleMenu(false)"></div>
<aside class="sidebar"><div class="side-brand"><div class="brand-mark"><svg viewBox="0 0 72 72" role="img" aria-label="Logo Barka Tunnel"><path d="M62 9C47 0 24 2 11 16C-1 29 1 50 15 62C29 74 51 70 63 56" fill="none" stroke="#126ee8" stroke-width="5" stroke-linecap="round"/><path d="M22 16V58M22 16H40C51 16 57 22 57 30C57 36 52 40 47 41C54 42 59 47 59 54C59 63 51 67 40 67H22" fill="none" stroke="#111827" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg></div><div><strong>Barka Tunnel</strong><span>Administration</span></div></div><div class="nav-label">Navigation</div><nav class="nav"><button class="active" data-page="dashboard" onclick="showPage('dashboard',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg></span>Tableau de bord</button><button data-page="subscriptions" onclick="showPage('subscriptions',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><rect x="2" y="4" width="20" height="16" rx="3"/><path d="M2 9h20M6 15h4"/></svg></span>Abonnements</button><button data-page="codes" onclick="showPage('codes',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="M3 8h18v4H3zM5 12v9h14v-9M12 8v13M12 8H7.5A2.5 2.5 0 1 1 10 5.5L12 8Zm0 0h4.5A2.5 2.5 0 1 0 14 5.5L12 8Z"/></svg></span>Codes Redeem</button><button data-page="resellers" onclick="showPage('resellers',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><circle cx="9" cy="7" r="3"/><path d="M3 21v-3a6 6 0 0 1 12 0v3M16 4a3 3 0 0 1 0 6M18 13a5 5 0 0 1 3 5v3"/></svg></span>Sous-panels</button><button data-page="pricing" onclick="showPage('pricing',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 13 11 22 2 13V3h10l8 8a1.5 1.5 0 0 1 0 2Z"/><circle cx="7" cy="8" r="1.5"/></svg></span>Gestion des tarifs</button><button data-page="vpn" onclick="showPage('vpn',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6l8-3Z"/><path d="m8 12 3 3 5-6"/></svg></span>Services VPN</button><button data-page="suggestions" onclick="showPage('suggestions',this)"><span class="nav-icon" style="color:#60a5fa">💬</span>Suggestions<span id="suggestionBadge" class="suggestion-badge" hidden aria-live="polite"></span></button><button data-page="update" onclick="showPage('update',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="M12 16V3m-5 5 5-5 5 5M4 15v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5"/></svg></span>Mise à jour APK</button></nav><div class="nav-label">Outils</div><nav class="nav"><button onclick="window.open('/docs','_blank')"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="m8 7-5 5 5 5m8-10 5 5-5 5m-3-14-2 18"/></svg></span>API / Documentation</button><button onclick="refreshPage()"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="M20 7v5h-5M4 17v-5h5M6 6a8 8 0 0 1 13 3M18 18A8 8 0 0 1 5 15"/></svg></span>Actualiser les données</button></nav><div class="side-footer"><div id="installPanel" hidden style="margin-bottom:8px">
<button id="installButton" type="button" style="width:100%;background:#126ee8;color:#fff">Installer le panel</button>
<p id="installHint" hidden role="status" style="color:white;line-height:1.45;font-size:13px">Dans Chrome, ouvrez ⋮ puis « Ajouter à l’écran d’accueil » ou « Installer l’application ». Sur iPhone, utilisez Partager puis « Sur l’écran d’accueil ».</p>
</div><button class="ghost" style="width:100%" onclick="logout()">Se déconnecter</button><div class="small" style="margin-top:10px;text-align:center">Barka Tunnel Admin</div></div></aside>
<main class="main"><header class="topbar"><div class="topbar-main"><button class="ghost icon-btn mobile-only" onclick="toggleMenu()" aria-label="Ouvrir le menu"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="M4 6h16M4 12h16M4 18h16"/></svg></button><div class="topbar-copy"><h2 id="topTitle">Tableau de bord</h2><p id="topSubtitle">Vue générale de Barka Tunnel</p></div></div><div class="top-actions"><button id="seasonButton" class="ghost icon-btn" type="button" onclick="openSeason()" title="Décor du bouton VPN" aria-label="Décor du bouton VPN" aria-haspopup="dialog"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M10 3L12 10L19 12L12 14L10 21L8 14L1 12L8 10Z M19 2V8M16 5H22M19 16V22M16 19H22"/></svg></button><dialog id="seasonDialog" style="width:min(340px,90vw);border:0;border-radius:18px;padding:20px;color:#182235" aria-labelledby="seasonTitle"><strong id="seasonTitle">Décor du bouton VPN</strong><p class="small">Visible dans l’application à la prochaine synchronisation.</p><select id="seasonChoice" aria-label="Fête"><option value="off">Désactivé</option><option value="christmas">Noël</option><option value="ramadan">Ramadan</option></select><p id="seasonStatus" role="status"></p><button class="ghost" onclick="$('seasonDialog').close()">Fermer</button> <button id="seasonSave" onclick="applySeason()">Appliquer</button></dialog><button class="ghost icon-btn" onclick="refreshPage()" title="Actualiser" aria-label="Actualiser"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="M20 7v5h-5M4 17v-5h5M6 6a8 8 0 0 1 13 3M18 18A8 8 0 0 1 5 15"/></svg></button><button class="secondary desktop-only" onclick="showPage('codes')">+ Nouveau code</button></div></header><div class="content">
<section class="page active" data-page="dashboard"><section class="card"><div class="row mobile-stack"><div><div class="title" style="margin:0">Aperçu en temps réel</div><div class="small">Données fournies par le backend Barka Tunnel</div></div><div class="toolbar" style="justify-content:flex-end"><button class="secondary" onclick="refreshPage()">ACTUALISER</button><button class="danger" onclick="resetStats()">RÉINITIALISER LES STATISTIQUES</button></div></div><div id="stats" class="grid" style="margin-top:14px" aria-busy="true"><div class="stat"><b>—</b><span>Utilisateurs uniques</span></div><div class="stat"><b>—</b><span>En ligne</span></div><div class="stat"><b>—</b><span>Abonnements actifs</span></div><div class="stat"><b>—</b><span>Essais actifs</span></div><div class="stat"><b>—</b><span>Redeem actifs</span></div><div class="stat"><b>—</b><span>Utilisations Redeem</span></div><div class="stat"><b>—</b><span>Paiements confirmés</span></div><div class="stat"><b>—</b><span>Services actifs</span></div></div><div id="statsLoading" class="small" role="status" aria-live="polite" style="min-height:1.5em;margin-top:8px">Chargement des statistiques…</div><div id="statsResetInfo" class="small" style="margin-top:12px;min-height:3em"></div></section><section class="card"><div class="title">ACTIONS RAPIDES</div><div class="quick-grid"><div class="quick"><b>Abonnements</b><span>Générer et gérer les abonnements individuels.</span><div style="height:10px"></div><button class="secondary" onclick="showPage('subscriptions')">GÉRER LES ABONNEMENTS</button></div><div class="quick"><b>Codes Redeem</b><span>Générer et gérer les codes gratuits multi-utilisateurs.</span><div style="height:10px"></div><button class="secondary" onclick="showPage('codes')">GÉRER LES CODES</button></div><div class="quick"><b>Services VPN</b><span>Configurer Moov, Orange et Telecel.</span><div style="height:10px"></div><button class="secondary" onclick="showPage('vpn')">OUVRIR LES SERVICES</button></div><div class="quick"><b>Mise à jour APK</b><span>Publier une nouvelle version de l'application.</span><div style="height:10px"></div><button class="secondary" onclick="showPage('update')">GÉRER L'APK</button></div></div></section><section class="card"><div class="title">Support WhatsApp</div><label>Numéro international sans + ni espaces</label><input id="supportNumber" inputmode="numeric" maxlength="15" oninput="this.dataset.dirty='true'"><button onclick="saveSupport()">ENREGISTRER LE SUPPORT</button><div id="supportStatus" role="status"></div></section></section>
<section class="page" data-page="subscriptions"><div class="two-col"><section class="card"><div class="title">Générer un abonnement individuel</div><label>Offre</label><select id="subscriptionPlan" onchange="toggleCustomDays()"><option value="24h">24 heures</option><option value="1w">1 semaine</option><option value="2w">2 semaines</option><option value="1m">1 mois</option><option value="3m">3 mois</option><option value="custom">Durée personnalisée</option><option value="unlimited">Illimité</option></select><div id="customDaysField" class="hidden"><label for="subscriptionDays">Nombre de jours</label><input id="subscriptionDays" type="number" min="1" max="3650" step="1" value="1"><div class="small">1 à 3650 jours. La durée commence à la première activation.</div></div><div style="height:10px"></div><button onclick="generateSubscriptionCode()">GÉNÉRER 1 CODE</button><div id="subscriptionGenerated"></div></section><section class="card"><div class="title">Règle</div><div class="muted-box">Chaque abonnement est individuel. Une fois utilisé, il reste lié à un seul appareil. Les abonnements créés après paiement apparaissent également dans cette section.</div></section></div><section class="card"><div class="row"><div><div class="title" style="margin:0">Abonnements</div><div class="small">Désactiver gèle l'accès aux trois opérateurs. Supprimer retire le temps restant associé.</div></div><button class="ghost" onclick="refreshPage()">RECHARGER</button></div><div id="codeFreshness" class="small" role="status"></div><div class="filterbar"><input id="subscriptionSearch" placeholder="Rechercher un code, une offre ou un statut..." oninput="renderAccessLists()"><select id="subscriptionStatus" style="max-width:190px" onchange="renderAccessLists()"><option value="">Tous les statuts</option><option value="issued">Disponibles</option><option value="redeemed">Actifs / utilisés</option><option value="expired">Expirés</option><option value="revoked">Désactivés</option></select></div><button id="subscriptionDeleteFiltered" class="danger bulk-action hidden" onclick="deleteFiltered('subscription')">SUPPRIMER TOUS LES RÉSULTATS DU FILTRE</button><div id="subscriptions"></div></section></section>
<section class="page" data-page="codes"><div class="two-col"><section class="card"><div class="title">Générer des Codes Redeem gratuits</div><div class="row mobile-stack"><div><label>Durée accordée (heures)</label><input id="redeemDurationHours" type="number" min="0.25" max="8760" step="0.25" value="24"></div><div><label>Nombre maximum d'utilisateurs</label><input id="redeemMaxUsers" type="number" min="1" max="100000" value="1"></div><div><label>Quantité de codes</label><input id="redeemCount" type="number" min="1" max="100" value="1"></div></div><div style="height:10px"></div><button onclick="generateRedeemCodes()">GÉNÉRER</button><div id="generated"></div></section><section class="card"><div class="title">Fonctionnement</div><div class="muted-box">Chaque code peut être partagé à plusieurs utilisateurs jusqu'à la limite choisie. Chaque appareil ne peut utiliser le même code qu'une seule fois. Désactiver bloque les nouvelles activations. Supprimer retire le code et le temps restant qu'il a accordé.</div></section></div><section class="card"><div class="row"><div><div class="title" style="margin:0">Codes Redeem gratuits</div><div class="small">Un code devient rouge lorsque tous les temps accordés sont terminés. Il est EXPIRÉ quand toutes ses places sont aussi utilisées. Le temps ajouté après un abonnement existant peut se terminer plus tard que la durée calculée depuis la création du code.</div></div><button class="ghost" onclick="refreshPage()">RECHARGER</button></div><div class="filterbar"><input id="codeSearch" placeholder="Rechercher un code ou un statut..." oninput="renderAccessLists()"><select id="codeStatus" style="max-width:190px" onchange="renderAccessLists()"><option value="">Tous les statuts</option><option value="active">Actifs</option><option value="expired">Expirés</option><option value="revoked">Désactivés</option></select></div><button id="codeDeleteFiltered" class="danger bulk-action hidden" onclick="deleteFiltered('redeem')">SUPPRIMER TOUS LES RÉSULTATS DU FILTRE</button><div id="codes"></div></section></section>
<section class="page" data-page="resellers"><div class="two-col"><section class="card"><div class="title">Créer un sous-panel</div><label>Nom d'utilisateur</label><input id="resellerUsername" maxlength="200" placeholder="mike cooper larson" autocomplete="off"><label>Quota mensuel</label><select id="resellerQuota"><option value="30">30 codes / mois</option><option value="70">70 codes / mois</option></select><label>Date et heure d'expiration</label><input id="resellerExpiry" type="datetime-local"><div style="height:10px"></div><button onclick="createReseller()">CRÉER LE SOUS-PANEL</button><div id="resellerCredentials"></div></section><section class="card"><div class="title">Permissions verrouillées</div><div class="muted-box">Le revendeur peut uniquement générer un abonnement individuel (24 h, 1 semaine, 2 semaines ou 1 mois) ou un test individuel de 2 h. Il n'a aucun accès aux VPN, mises à jour, statistiques, paiements ni Codes Redeem.</div><div class="status">Adresse du panel : <span class="code">/reseller</span></div></section></div><section class="card"><div class="row mobile-stack"><div><div class="title" style="margin:0">Sous-panels revendeurs</div><div class="small">Les identifiants sont consultables avec le bouton IDENTIFIANTS. Le gel manuel conserve les codes déjà créés. À l’expiration du sous-panel, ses codes sont bloqués et leur durée continue de s’écouler jusqu’au réabonnement. La suppression retire tous les codes du sous-panel et leurs accès associés.</div></div><button class="ghost" onclick="refreshPage()">RECHARGER</button></div><div class="filterbar"><input id="resellerSearch" maxlength="200" placeholder="Rechercher un nom, un identifiant ou un statut..." oninput="renderResellers()"><select id="resellerStatus" onchange="renderResellers()"><option value="all">Tous les statuts</option><option value="expired">Expirés</option><option value="active">Actifs</option><option value="frozen">Gelés</option></select></div><button id="resellerDeleteFiltered" class="danger bulk-action hidden" onclick="deleteFilteredResellers()">SUPPRIMER TOUS LES RÉSULTATS DU FILTRE</button><div id="resellerTotal" class="status" role="status">Total des sous-panels : …</div><div id="resellers"></div><div id="resellerDetails" class="hidden" style="margin-top:18px"></div></section></section>
<section class="page" data-page="suggestions"><section class="card"><div class="row mobile-stack"><div class="title">Réception des messages</div></div><div class="row mobile-stack"><div id="suggestionState" role="status">Chargement…</div><button id="suggestionToggle" disabled onclick="toggleSuggestions()">Chargement…</button></div><p class="small">Fermer les envois conserve toutes les suggestions déjà reçues.</p></section><section class="card"><div class="row mobile-stack"><div id="suggestionTotal" class="title"></div><button id="suggestionReset" class="danger" onclick="resetSuggestions()">RÉINITIALISER LES SUGGESTIONS</button></div><details><summary>Utilisateurs bloqués — gérer les déblocages</summary><button class="ghost" onclick="loadModeration(0)">ACTUALISER</button><div id="moderationList"></div><div class="toolbar"><button onclick="loadModeration(Math.max(0,moderationOffset-50))">PRÉCÉDENT</button><button onclick="loadModeration(moderationOffset+50)">SUIVANT</button></div></details><div id="suggestionList"></div><div class="toolbar"><button id="suggestionPrev" class="secondary" onclick="loadSuggestions(suggestionOffset-50)">PRÉCÉDENT</button><button id="suggestionNext" class="secondary" onclick="loadSuggestions(suggestionOffset+50)">SUIVANT</button></div></section></section>
<section class="page" data-page="pricing"><section class="card"><div class="title">Passerelle de paiement</div><label for="paymentGateway">Passerelle active</label><select id="paymentGateway" disabled onchange="gatewayDirty=true"><option value="saspay">SASPAY</option><option value="alphapay">ALPHAPAY</option><option value="disabled">Désactiver les paiements</option></select><div class="toolbar"><button id="gatewaySave" type="button" onclick="saveGateway()" disabled>APPLIQUER</button></div><div id="gatewayStatus" class="status" role="status">Chargement…</div></section><form id="pricingForm" onsubmit="event.preventDefault();savePricing()"><section class="card"><div class="title">Autorisation des paiements</div><label class="switch"><input id="subscriptionPayments" type="checkbox" disabled onchange="pricingDirty=true"> Paiements des abonnements</label><label class="switch"><input id="resellerPayments" type="checkbox" disabled onchange="pricingDirty=true"> Achats et renouvellements des sous-panels</label><button id="paymentControlsSave" type="button" disabled onclick="savePaymentControls()">ENREGISTRER L’AUTORISATION DES ACHATS</button><p id="paymentControlsStatus" class="section-note" role="status"></p><p class="section-note">Bloque les nouveaux paiements. Les paiements déjà engagés et les accès acquis sont conservés.</p></section><div class="two-col"><section class="card"><div class="title">Abonnements</div><div><label for="price-24h">24 heures — XOF</label><input id="price-24h" type="number" inputmode="numeric" min="1" max="10000000" step="1" required disabled oninput="pricingDirty=true"></div><div><label for="price-1w">1 semaine — XOF</label><input id="price-1w" type="number" inputmode="numeric" min="1" max="10000000" step="1" required disabled oninput="pricingDirty=true"></div><div><label for="price-2w">2 semaines — XOF</label><input id="price-2w" type="number" inputmode="numeric" min="1" max="10000000" step="1" required disabled oninput="pricingDirty=true"></div><div><label for="price-1m">1 mois — XOF</label><input id="price-1m" type="number" inputmode="numeric" min="1" max="10000000" step="1" required disabled oninput="pricingDirty=true"></div><div><label for="price-3m">3 mois — XOF</label><input id="price-3m" type="number" inputmode="numeric" min="1" max="10000000" step="1" required disabled oninput="pricingDirty=true"></div></section><section class="card"><div class="title">Devenir Revendeur</div><div><label for="price-reseller_1m">30 codes / mois — XOF</label><input id="price-reseller_1m" type="number" inputmode="numeric" min="1" max="10000000" step="1" required disabled oninput="pricingDirty=true"></div><div><label for="price-reseller_2m">70 codes / mois — XOF</label><input id="price-reseller_2m" type="number" inputmode="numeric" min="1" max="10000000" step="1" required disabled oninput="pricingDirty=true"></div></section></div><section class="card"><p class="section-note">Les nouveaux tarifs s’actualisent automatiquement dans les applications compatibles connectées. Les paiements déjà engagés conservent leur montant.</p><div class="toolbar"><button id="pricingSave" type="submit" disabled>ENREGISTRER LES TARIFS</button><button type="button" class="ghost" onclick="refreshPage()">RECHARGER</button></div><div id="pricingStatus" class="status" role="status">Chargement des tarifs…</div></section></form></section>
<section class="page" data-page="vpn"><section class="card"><div class="title">Profils opérateurs</div><div class="section-note">Choisissez le protocole dans chaque fiche, enregistrez et publiez le profil voulu. La validation globale publie tous les brouillons.</div><button type="button" class="ghost" onclick="toggleAllJson(this)" aria-expanded="false">AFFICHER TOUS LES JSON</button><div id="services" class="services"></div><div style="margin-top:20px"><p class="small">Enregistrer sauvegarde uniquement le profil concerné. Valider et appliquer publie tous les brouillons enregistrés. Les modifications non enregistrées restent dans leur formulaire.</p><button id="vpnApply" onclick="applyServices()" disabled>VALIDER ET APPLIQUER LES MODIFICATIONS</button><div id="vpnStatus" class="status" role="status">Chargement des profils…</div></div></section></section>
<section class="page" data-page="update"><section class="card">
<div class="title">Notifications aux utilisateurs</div>
<p>Chaque annonce est proposée pendant 7 jours et affichée une fois par installation. Le retrait prend effet à la prochaine synchronisation des appareils compatibles. Ne partagez aucune donnée privée.</p>
<label for="noticeTitle">Titre</label><input id="noticeTitle" maxlength="80" placeholder="Barka Tunnel">
<label for="noticeBody">Message</label><textarea id="noticeBody" rows="4" maxlength="500" style="width:100%;box-sizing:border-box;resize:vertical" placeholder="Votre message aux utilisateurs"></textarea>
<label class="switch"><input type="checkbox" id="noticeHome" onchange="noticeMode()"> Afficher le message sur l’accueil</label>
<label class="switch"><input type="checkbox" id="noticePhoto" onchange="noticeMode()"> Ajouter une affiche sur l’accueil</label>
<div id="noticeMedia" hidden>
<label for="noticeFile">Photo ou affiche · Jusqu’à 20 Mo · Conversion automatique en image fixe</label>
<input id="noticeFile" type="file" accept="image/jpeg,image/png,image/webp,image/avif,image/gif,image/bmp,image/heic,image/heif" onchange="preparePoster()">
<img hidden id="noticePreview" alt="Aperçu de l’affiche" style="max-width:100%;max-height:280px;margin-top:8px">
</div>
<p class="small" id="noticeMode" aria-live="polite">Aucune case cochée. Notification Android uniquement.</p>
<button type="button" id="noticeSend" onclick="publishNotice()">ENVOYER À TOUS</button>
<div id="noticeStatus" role="status" aria-live="polite"></div>
<h3>Annonces en cours</h3><div id="noticeList" aria-live="polite"></div></section>
<section class="card"><div class="title">Lien de partage de l’application</div><label>Lien HTTPS partagé depuis l’application</label><input id="shareUrl" type="url" maxlength="1000" oninput="this.dataset.dirty='true'"><button onclick="saveShareUrl()">ENREGISTRER LE LIEN</button><div id="shareUrlStatus" role="status"></div></section><section class="card"><div class="title">Indicateur IP Orange</div><label class="switch"><input id="orangeIpIndicator" type="checkbox" disabled> Afficher les couleurs et les avertissements IP pour Orange BF, Orange BF V2 et Orange BF V3</label><div class="small">Désactivé : la carte IP reste neutre et le message « IP incompatible » est masqué. La recherche IP Finder et les configurations VPN restent inchangées. Application au prochain contrôle de synchronisation des applications compatibles.</div><div style="height:10px"></div><button id="orangeIpSave" onclick="saveOrangeIpIndicator()" disabled>ENREGISTRER CE RÉGLAGE</button><div id="orangeIpStatus" class="status" role="status"></div></section><section class="card"><div class="title">Paramètres de publication</div><div class="row"><label class="switch"><input id="updEnabled" type="checkbox"> Activer les mises à jour</label><label class="switch"><input id="updMandatory" type="checkbox"> Mise à jour obligatoire</label></div><div class="row mobile-stack"><div><label>Version code</label><input id="updCode" type="number" min="1"></div><div><label>Version affichée</label><input id="updName" placeholder="1.1.0"></div></div><label class="switch"><input id="updInternal" type="checkbox"> Télécharger et installer dans l’application (lien direct APK)</label><label>Lien de téléchargement (HTTPS)</label><input id="updUrl" type="url" maxlength="1000" value="https://apkpure.com/p/com.barkatunnel.app"><div class="small">Modifiez ce lien puis enregistrez. L’application utilisera ce lien au prochain contrôle de mise à jour.</div><label>Ou téléverser directement un APK</label><input id="apkFile" type="file" accept=".apk,application/vnd.android.package-archive"><div style="height:8px"></div><button id="apkUploadButton" class="secondary" onclick="uploadApk()">TÉLÉVERSER L'APK</button><label>Message affiché aux utilisateurs</label><textarea id="updMessage" style="min-height:100px"></textarea><div style="height:10px"></div><div class="toolbar"><button onclick="saveUpdate()">ENREGISTRER LA MISE À JOUR</button><button class="danger" onclick="removeUpdate()">RETIRER LA MISE À JOUR</button></div><div id="updateStatus" class="status"></div></section></section>
</div></main></div><div id="toast" class="toast"></div>
<script>
function creationDate(v){if(!v)return '—';const d=new Date(v);if(Number.isNaN(d.getTime()))return '—';return '<span style="display:inline-block;vertical-align:top">'+d.toLocaleDateString('fr-FR',{timeZone:'Africa/Ouagadougou'})+'<br>'+d.toLocaleTimeString('fr-FR',{timeZone:'Africa/Ouagadougou',hour12:false})+'</span>'}

const IS_RESELLER=false;

const listLimit={code:60,subscription:60};
function listFiltered(key){
 return !!($(key+'Search').value.trim()||$(key+'Status').value);
}
function listTarget(key){
 return listFiltered(key)?Infinity:listLimit[key];
}
function showListMore(key,more){
 const container=$(key==='subscription'?'subscriptions':'codes');
 let button=$(key+'More');
 if(!button){
  button=document.createElement('button');button.type='button';button.id=key+'More';
  button.className='secondary';button.textContent='AFFICHER PLUS';
  button.style.marginTop='12px';container.after(button);
  button.onclick=()=>{
   if(button.disabled)return;
   listLimit[key]+=100;button.disabled=true;
   reloadList(key).finally(()=>{button.disabled=false});
  };
 }
 button.dataset.complete=more?'0':'1';
 button.hidden=!more;button.style.display=more?'':'none';
}
function watchList(key){
 let timer;
 const changed=()=>{
  clearTimeout(timer);
  const button=$(key+'More');
  if(button&&button.dataset.complete==='1')return;
  if(button)button.style.display=listFiltered(key)?'none':'';
  const state=$(key==='subscription'?'codeFreshness':'syncState');
  if(state)state.textContent='Recherche dans tous les codes…';
  timer=setTimeout(()=>{
   if(TOKEN&&document.querySelector('.page.active')?.dataset.page===(key==='subscription'?'subscriptions':'codes'))
    void reloadList(key);
  },320);
 };
 $(key+'Search').addEventListener('input',changed);
 $(key+'Status').addEventListener('change',changed);
}
function reloadList(key){
 const page=key==='subscription'?'subscriptions':'codes';
 sectionLoads.delete(page);
 return loadCodes(page).catch(e=>{codeRefreshError();toast(e.message)});
}
async function loadAllCodes(path,seq,preview){
 const key=path.endsWith('/codes')?'subscription':'code';
 const cap=listTarget(key),rows=[];
 for(let offset=0;seq===codeRead;offset+=200){
  const limit=Math.min(200,cap+1-offset);
  const batch=await api(path+'?limit='+limit+'&offset='+offset);
  if(seq!==codeRead)return;
  if(!Array.isArray(batch))throw Error('Liste des codes indisponible.');
  rows.push(...batch);
  if(batch.length<limit||rows.length>cap){
   showListMore(key,rows.length>cap);
   return rows.slice(0,cap);
  }
  if(!offset&&preview)preview(rows.slice());
 }
}
document.addEventListener('DOMContentLoaded',()=>{watchList('subscription');watchList('code')});
function codeMatches(c,q,st,redeem=false){return (!st||c.status===st)&&(!q||(redeem?[c.code,c.status]:[c.code,c.plan_id,c.status,c.redeemed_device_id,c.source_type,c.reseller_username,c.code_type]).some(v=>String(v||'').toLowerCase().includes(q)))}
let bulkBusy=false;
async function deleteFiltered(kind){if(bulkBusy)return;const prefix=IS_RESELLER?'code':kind==='redeem'?'code':'subscription';const selected=$(prefix+'Status').value;if(!selected){alert('Choisissez un statut avant de supprimer les résultats du filtre.');return}const body={kind,status:selected,query:$(prefix+'Search').value.trim()};const base=IS_RESELLER?'/v1/reseller/codes':'/v1/admin/codes';bulkBusy=true;try{const preview=await api(base+'/filter-preview',{method:'POST',body:JSON.stringify(body)});if(!preview.count){alert('Aucun code correspondant à supprimer.');return}if(!confirm('Supprimer les '+preview.count+' codes du filtre « '+statusLabel(selected)+' »'+(body.query?' (recherche : '+body.query+')':'')+' ? Le temps restant associé sera retiré. Les autres codes seront conservés.'))return;const result=await api(base+'/delete-filtered',{method:'POST',body:JSON.stringify({...body,fingerprint:preview.fingerprint})});alert(result.message);if(IS_RESELLER){['subscriptionResult','testResult'].forEach(id=>{$(id).classList.add('hidden');$(id).dataset.code=''});await loadCodesAndStats()}else{$('subscriptionGenerated').textContent='';$('generated').textContent='';await loadCodes();await loadStats()}}catch(e){alert(e.message)}finally{bulkBusy=false}}

let TOKEN=sessionStorage.getItem('barkaAdminToken')||'';
let latestCodes=[];
let latestRedeems=[];
let latestResellers=[];
// A single editor is visible at a time; original forms and actions are retained.
let selectedServiceId=null,selectedResellerId=null,resellerExtraHomes=[];
function makeBackButton(label,action){const b=document.createElement('button');b.type='button';b.className='ghost entity-back';b.textContent='← '+label;b.onclick=action;return b}
function serviceViews(){
 const host=$('services');if(!host)return;
 let index=$('serviceIndex');
 if(!index){index=document.createElement('div');index.id='serviceIndex';index.className='entity-index';host.before(index);host.before(makeBackButton('Tous les services',closeServicePage));host.previousElementSibling.id='serviceBack'}
 index.replaceChildren();
 host.querySelectorAll('.service').forEach(card=>{
  const b=document.createElement('button');b.type='button';b.className='entity-row';b.dataset.entityId=card.dataset.id;
  const title=document.createElement('strong');title.textContent=card.querySelector('.row b').textContent;
  const state=document.createElement('span');state.textContent=card.querySelector('.protocol').value+' • '+(card.querySelector('.maintenance').checked?'Maintenance':card.querySelector('.enabled').checked?'Actif':'Inactif');
  const arrow=document.createElement('span');arrow.textContent='›';arrow.setAttribute('aria-hidden','true');
  b.append(title,state,arrow);b.onclick=()=>openServicePage(card.dataset.id);index.append(b);
 });
 if(selectedServiceId&&!Array.from(host.querySelectorAll('.service')).some(c=>c.dataset.id===selectedServiceId))selectedServiceId=null;
 applyServiceView();
}
function applyServiceView(){
 const host=$('services');const active=selectedServiceId!==null;
 host.querySelectorAll('.service').forEach(c=>c.hidden=active?c.dataset.id!==selectedServiceId:true);
 $('serviceIndex').hidden=active;$('serviceBack').hidden=!active;
 host.classList.toggle('entity-editor',active);
}
function openServicePage(id){selectedServiceId=id;applyServiceView();$('serviceBack').focus();$('serviceBack').scrollIntoView({block:'start',behavior:'smooth'})}
function closeServicePage(){const id=selectedServiceId;selectedServiceId=null;applyServiceView();Array.from($('serviceIndex').children).find(b=>b.dataset.entityId===id)?.focus()}
function parkResellerExtras(){
 if(!resellerExtraHomes.length){for(const id of ['resellerCredentials','resellerDetails']){const el=$(id);if(!el)continue;const marker=document.createComment(id);el.before(marker);resellerExtraHomes.push({el,marker})}}
 resellerExtraHomes.forEach(({el,marker})=>marker.after(el));
}
function resellerViews(){
 const host=$('resellers');if(!host)return;
 const cards=Array.from(host.querySelectorAll('.reseller-card'));
 if(selectedResellerId!==null&&!cards.some(c=>c.dataset.id===String(selectedResellerId)))selectedResellerId=null;
 const page=host.closest('.page');page.classList.toggle('entity-mode',selectedResellerId!==null);
 let back=$('resellerBack');if(!back){back=makeBackButton('Tous les sous-panels',closeResellerPage);back.id='resellerBack';host.before(back)}
 back.hidden=selectedResellerId===null;
 cards.forEach(card=>{
  const active=card.dataset.id===String(selectedResellerId);
  card.hidden=selectedResellerId!==null&&!active;card.open=active;
  const summary=card.querySelector('summary');summary.onclick=e=>{e.preventDefault();openResellerPage(card.dataset.id)};
  const close=card.querySelector('.reseller-close');if(close)close.onclick=closeResellerPage;
  if(active){for(const {el} of resellerExtraHomes)card.querySelector('.reseller-body').append(el)}
 });
}
function openResellerPage(id){if(selectedResellerId===String(id)){closeResellerPage();return}parkResellerExtras();if(selectedResellerId!==String(id)){closeResellerDetails();credentialsRequest++;$('resellerCredentials').replaceChildren()}selectedResellerId=String(id);resellerViews();$('resellerBack').focus();$('resellerBack').scrollIntoView({block:'start',behavior:'smooth'})}
function closeResellerPage(){const id=selectedResellerId;parkResellerExtras();closeResellerDetails();credentialsRequest++;$('resellerCredentials').replaceChildren();selectedResellerId=null;resellerViews();Array.from($('resellers').querySelectorAll('summary')).find(s=>s.parentElement.dataset.id===id)?.focus()}

const APKPURE_URL='https://apkpure.com/p/com.barkatunnel.app';

function clearPanelView(){try{sessionStorage.removeItem('barka_admin_view')}catch{}}
function savePanelView(){
 if(!TOKEN||$('app').classList.contains('hidden'))return;
 const page=document.querySelector('.page.active')?.dataset.page||'dashboard';
 try{sessionStorage.setItem('barka_admin_view',JSON.stringify({page,service:selectedServiceId,reseller:selectedResellerId,y:window.scrollY}))}catch{}
}
function restorePanelView(){
 if(!TOKEN)return;
 let state;try{state=JSON.parse(sessionStorage.getItem('barka_admin_view')||'null')}catch{return}
 if(!state||!Object.prototype.hasOwnProperty.call(pageMeta,state.page))return;
 showPage(state.page);
 const savedSelection=()=>{
  if(document.querySelector('.page.active')?.dataset.page!==state.page)return;
  if(state.page==='vpn'&&typeof state.service==='string'&&selectedServiceId===null){selectedServiceId=state.service;serviceViews()}
  if(state.page==='resellers'&&typeof state.reseller==='string'&&selectedResellerId===null){selectedResellerId=state.reseller;resellerViews()}
 };
 savedSelection();
 const pending=['vpn','resellers'].includes(state.page)&&sectionLoads.get(state.page);
 if(pending)pending.then(ok=>{if(ok&&!stopped)savedSelection()});
 const y=Number.isFinite(state.y)?Math.max(0,state.y):0;
 // Restore after asynchronous content grows; user interaction immediately takes over.
 let stopped=false,observer,timer;
 const stop=()=>{stopped=true;observer?.disconnect();clearTimeout(timer);['wheel','touchstart','pointerdown','keydown'].forEach(e=>window.removeEventListener(e,stop))};
 const scroll=()=>{if(!stopped)window.scrollTo({top:y,behavior:'instant'})};
 observer=typeof ResizeObserver==='function'?new ResizeObserver(scroll):null;observer?.observe(document.querySelector('.content'));
 ['wheel','touchstart','pointerdown','keydown'].forEach(e=>window.addEventListener(e,stop,{passive:true}));
 requestAnimationFrame(scroll);timer=setTimeout(stop,5000);
}
window.addEventListener('pagehide',savePanelView);
window.addEventListener('beforeunload',savePanelView);
const pageMeta={suggestions:['Suggestions','Retours des clients et contrôle des envois'],pricing:['Gestion des tarifs','Abonnements et comptes revendeurs'],dashboard:['Tableau de bord','Vue générale de Barka Tunnel'],subscriptions:['Abonnements','Accès individuels et paiements utilisateurs'],codes:["Codes Redeem",'Codes gratuits multi-utilisateurs'],resellers:['Sous-panels','Comptes revendeurs à permissions limitées'],vpn:['Services VPN','Profils dynamiques des opérateurs'],update:["Mise à jour APK","Publication de l'application"]};
const $=id=>document.getElementById(id);
function toggleMenu(force){const app=$('app');if(!app)return;const next=typeof force==='boolean'?force:!app.classList.contains('menu-open');app.classList.toggle('menu-open',next)}
async function openSeason(){
 const box=$('seasonDialog'), select=$('seasonChoice'), save=$('seasonSave');
 box.showModal();select.disabled=save.disabled=true;$('seasonStatus').textContent='Chargement…';
 try{const data=await api('/v1/season');select.value=data.theme;
 select.disabled=save.disabled=false;$('seasonStatus').textContent=''}
 catch(e){$('seasonStatus').textContent='Chargement impossible. Réessayez.'}
}
async function applySeason(){
 const select=$('seasonChoice'),save=$('seasonSave');select.disabled=save.disabled=true;
 try{const data=await api('/v1/admin/season',{method:'PUT',body:JSON.stringify({theme:select.value})});
 if(data.theme!==select.value)throw Error();$('seasonStatus').textContent='Décor enregistré.'}
 catch(e){$('seasonStatus').textContent='Enregistrement non confirmé. Vérifiez le réglage.'}
 finally{select.disabled=save.disabled=false}
}
function showPage(name,btn){$('seasonButton').style.display=name==='dashboard'?'':'none';document.querySelectorAll('.page').forEach(p=>p.classList.toggle('active',p.dataset.page===name));document.querySelectorAll('.nav button[data-page]').forEach(b=>b.classList.toggle('active',b.dataset.page===name));const meta=pageMeta[name]||pageMeta.dashboard;$('topTitle').textContent=meta[0];$('topSubtitle').textContent=meta[1];toggleMenu(false);if(TOKEN&&pageMeta[name])void loadPanelSection(name);window.scrollTo({top:0,behavior:'instant'})}
function toast(msg){const el=$('toast');if(!el)return;el.textContent=msg;el.classList.add('show');clearTimeout(toast.t);toast.t=setTimeout(()=>el.classList.remove('show'),2200)}
function esc(v){return String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]))}
// Share only pending reads from this session. Never cache a completed
// response or reuse an in-flight read across a mutation.
const panelReads=new Map();
async function api(path,opt={}){
 if((opt.method||'GET')!=='GET'||opt.body){
  panelReads.clear();
  try{return await sendPanelRequest(path,opt)}finally{panelReads.clear()}
 }
 if(Object.keys(opt).length)return sendPanelRequest(path,opt);
 const previous=panelReads.get(path);
 if(previous&&previous.session===TOKEN)return previous.task;
 const entry={session:TOKEN,task:sendPanelRequest(path,opt)};
 panelReads.set(path,entry);
 try{return await entry.task}finally{if(panelReads.get(path)===entry)panelReads.delete(path)}
}
async function sendPanelRequest(path,opt){const headers={'Accept':'application/json','X-Admin-Token':TOKEN,...(opt.headers||{})};if(opt.body)headers['Content-Type']='application/json';const timeout=opt.timeoutMs??((opt.method||'GET')==='GET'?15000:60000);
 const safe=(opt.method||'GET')==='GET'&&!opt.body;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
 let r,data={};
 try{
  const read=()=>fetch(path,{...opt,headers,cache:'no-store',signal:controller.signal});
  const session=TOKEN;
  try{r=await read()}catch(err){if(!safe||controller.signal.aborted||!(err instanceof TypeError))throw err}
  if(safe&&(!r||([502,503,504].includes(r.status)&&!r.headers?.get('Retry-After')))){
   if(r?.body)await r.body.cancel().catch(()=>{});
   await new Promise(resolve=>setTimeout(resolve,250));
   if(controller.signal.aborted||session!==TOKEN)throw Error();
   r=await read();
  }
  if(r.status!==204)try{data=await r.json()}catch(err){if(controller.signal.aborted)throw err;if(r.ok)throw Error('Réponse incomplète. Actualisez cette rubrique.')}
 }catch(err){
  if(controller.signal.aborted){
   if(path==='/v1/admin/session')throw Error('Le serveur tarde à répondre. Réessayez la connexion.');
   if(safe)throw Error('Chargement interrompu. Réessayez avec Actualiser.');
   throw Error('Résultat non confirmé. Vérifiez la rubrique avant de recommencer.');
  }
  throw err;
 }finally{clearTimeout(timer)}
 if(!r.ok){const e=new Error(data.detail||('HTTP '+r.status));e.status=r.status;throw e}return data}
async function login(){
 if(loginBusy)return;
 clearTimeout(autoLoginTimer);
 TOKEN=$('adminToken').value.trim();
 if(!TOKEN)return;
 loginBusy=true;
 $('loginStatus').textContent='Connexion…';
 try{
  const session=await api('/v1/admin/session');
  if(session.authenticated!==true)throw Error('Connexion non confirmée. Réessayez.');
  sessionStorage.setItem('barkaAdminToken',TOKEN);
  $('loginStatus').textContent='';
  $('loginCard').classList.add('hidden');
  $('app').classList.remove('hidden');
  void refreshAll();
 }catch(e){$('loginStatus').innerHTML='<span class="bad">'+esc(e.message)+'</span>';TOKEN=''}
 finally{loginBusy=false}
}
function logout(){clearPanelView();sessionStorage.removeItem('barkaAdminToken');TOKEN='';location.reload()}
let dashboardRefreshing=false;
async function refreshPage(){
  if(pricingBusy||vpnBusy||dashboardRefreshing)return;
  const page=document.querySelector('.page.active')?.dataset.page||'dashboard';
  if(page==='update'){
    if(updatePending||apkUploading||updateSaving)return;
    try{await loadUpdate()}catch(e){toast(e.message)}
    return;
  }
  if(page==='dashboard'){
    dashboardRefreshing=true;
    const buttons=document.querySelectorAll('[onclick="refreshPage()"]');
    buttons.forEach(button=>{button.disabled=true;button.setAttribute('aria-busy','true')});
    try{await Promise.all([loadStats(),loadSupport()])}
    catch(e){if(String(e.message).includes('refusé'))logout();else alert(e.message)}
    finally{dashboardRefreshing=false;buttons.forEach(button=>{button.disabled=false;button.removeAttribute('aria-busy')})}
    return;
  }
  if(page!=='vpn'){
    toggleMenu(false);
    await loadPanelSection(page);
    return;
  }
  if(typeof vpnDirty!=='undefined'&&vpnDirty.size){toast('Enregistrez vos modifications avant d’actualiser.');return}
  sessionStorage.setItem('barkaAdminRefreshPage',page);
  toggleMenu(false);
  document.querySelectorAll('[onclick="refreshPage()"]').forEach(button=>{button.disabled=true;button.setAttribute('aria-busy','true')});
  toast('Actualisation en cours…');
  window.location.reload();
}
const sectionLoads=new Map();
function loadPanelSection(name,quiet=false){
 const codes=['subscriptions','codes','redeem'].includes(name);
 if(codes)for(const other of ['subscriptions','codes','redeem'])if(other!==name)sectionLoads.delete(other);
 if(sectionLoads.has(name))return sectionLoads.get(name);
 if(name==='subscriptions'||name==='resellers')void refreshOfferPrices();
 const get={
  dashboard:()=>Promise.all([loadStats(),loadSupport().catch(e=>{$('supportStatus').textContent=e.message})]),
  pricing:loadPricing, suggestions:()=>loadSuggestions(quiet?suggestionOffset:0),
  vpn:loadServices,update:loadUpdate,resellers:loadResellers
 }[name];
 if(!get&&!codes)return;
 const task=codes?loadCodes(name):get();
 const pending=task.catch(e=>{
  if(name==='dashboard'&&e.status===401){logout();return}
  if(codes)codeRefreshError();
  if(name==='pricing')$('pricingStatus').textContent=e.message;
  if(!quiet)toast(e.message);
 }).finally(()=>{if(sectionLoads.get(name)===pending)sectionLoads.delete(name)});
 sectionLoads.set(name,pending);
 return pending;
}
async function refreshAll(){
 if(!TOKEN)return;
 void refreshSuggestionBadge().catch(()=>{});
 return loadPanelSection('dashboard',true);
}
async function loadSupport(){const d=await api('/v1/admin/support/config');if(!$('supportNumber').dataset.dirty)$('supportNumber').value=d.whatsapp_number}
async function saveSupport(){const number=$('supportNumber').value.trim();if(!/^[1-9][0-9]{7,14}$/.test(number)){$('supportStatus').textContent='Numéro international invalide.';return}try{await api('/v1/admin/support/config',{method:'PUT',body:JSON.stringify({whatsapp_number:number})});delete $('supportNumber').dataset.dirty;$('supportStatus').textContent='Support enregistré.'}catch(e){$('supportStatus').textContent=e.message}}
async function openResellerPanel(id){const tab=window.open('about:blank','_blank');if(!tab){alert('Autorisez cette fenêtre pour ouvrir le panel.');return}tab.sessionStorage.clear();tab.opener=null;try{const d=await api('/v1/admin/resellers/'+id+'/session',{method:'POST'});if(tab.closed)return;tab.sessionStorage.setItem('barka_reseller_token',d.token);tab.location.replace('/reseller')}catch(e){tab.close();alert(e.message)}}
let suggestionOffset=0,suggestionsEnabled=false,suggestionRequest=0;
function renderSuggestionSwitch(enabled){suggestionsEnabled=enabled;$('suggestionState').textContent=enabled?'Envoi des suggestions ouvert':'Envoi des suggestions fermé';$('suggestionToggle').textContent=enabled?'BLOQUER LES ENVOIS':'DÉBLOQUER LES ENVOIS';$('suggestionToggle').className=enabled?'danger':'secondary'}
async function loadSuggestions(offset=0){const request=++suggestionRequest;$('suggestionToggle').disabled=true;try{const d=await api('/v1/admin/suggestions?limit=50&offset='+Math.max(0,offset));if(request!==suggestionRequest||document.querySelector('.page.active')?.dataset.page!=='suggestions')return;suggestionOffset=Math.max(0,offset);renderSuggestionSwitch(d.enabled);$('suggestionTotal').textContent=d.total+' suggestion(s)';$('suggestionList').replaceChildren();for(const item of d.items){const row=document.createElement('div');row.className='audit-line';const meta=document.createElement('div');meta.className='small';meta.textContent=(item.sender_name||'Ancienne suggestion sans nom')+' • '+fullDate(item.created_at);const body=document.createElement('p');body.style.whiteSpace='pre-wrap';body.style.overflowWrap='anywhere';body.textContent=item.message;row.append(meta,body,moderationButtons(item));$('suggestionList').appendChild(row)}if(!d.items.length)$('suggestionList').textContent='Aucune suggestion sur cette page.';$('suggestionPrev').disabled=suggestionOffset===0;$('suggestionNext').disabled=suggestionOffset+d.items.length>=d.total;$('suggestionToggle').disabled=false;
  delete $('suggestionToggle').dataset.retry;
  ++suggestionBadgeRequest;
  if(Number.isInteger(d.unread))renderSuggestionBadge(d.unread);
  const ids=d.items.filter(item=>item.read_at==null).map(item=>item.id);
  if(ids.length)void markVisibleSuggestions(ids,request);
 }catch(e){
  if(request!==suggestionRequest)return;
  $('suggestionState').textContent=e.message;
  const button=$('suggestionToggle');
  button.dataset.retry=String(Math.max(0,offset));
  button.textContent='RÉESSAYER';
  button.disabled=false;
 }
}
async function markVisibleSuggestions(ids,request){
 try{
  const result=await api('/v1/admin/suggestions/read',{method:'POST',body:JSON.stringify({ids})});
  if(request!==suggestionRequest)return;
  ++suggestionBadgeRequest;
  renderSuggestionBadge(result.unread);
 }catch{
  if(request===suggestionRequest)$('suggestionState').textContent='Messages chargés. Lecture non confirmée.';
 }
}
let moderationOffset=0;
function moderationButtons(item){
 const box=document.createElement('div');box.className='toolbar';
 for(const [scope,label] of [['app','L’APPLICATION'],['suggestions','LES SUGGESTIONS']]){
  const blocked=!!item[scope+'_blocked'];const button=document.createElement('button');
  button.type='button';button.className=blocked?'secondary':'danger';button.textContent=(blocked?'DÉBLOQUER ':'BLOQUER ')+label;
  button.onclick=async()=>{
   const detail=scope==='app'
    ?(blocked?'Le blocage de l’application sera levé. Les autres restrictions et les dates d’abonnement resteront inchangées.':'Accès à l’application et au VPN. Les droits d’abonnement ne seront pas supprimés.')
    :'Envoi des suggestions uniquement. Cette action ne modifie ni le blocage de l’application ni les droits VPN.';
   if(!confirm(button.textContent+' pour cet utilisateur ? '+detail))return;
   button.disabled=true;
   try{await api('/v1/admin/moderation',{method:'PUT',body:JSON.stringify({device_id:item.device_id,scope,blocked:!blocked})});await loadSuggestions(suggestionOffset);await loadModeration(moderationOffset)}
   catch(e){alert(e.message)}finally{button.disabled=false}
  };box.appendChild(button);
 }return box;
}
async function loadModeration(offset=0){
 try{const d=await api('/v1/admin/moderation?limit=50&offset='+offset);moderationOffset=offset;const list=$('moderationList');list.replaceChildren();
  for(const item of d.items){const row=document.createElement('div');row.className='audit-line';const label=document.createElement('p');label.textContent=item.sender_name||'Utilisateur sans nom';row.append(label,moderationButtons(item));list.appendChild(row)}
  if(!d.items.length)list.textContent='Aucun blocage sur cette page.';
 }catch(e){$('moderationList').textContent=e.message}
}
function renderSuggestionBadge(count){const badge=$('suggestionBadge');badge.hidden=count===0;badge.textContent=count>99?'99+':String(count);badge.setAttribute('aria-label',count+' suggestions non lues')}
let suggestionBadgeRequest=0;
async function refreshSuggestionBadge(){const request=++suggestionBadgeRequest;const d=await api('/v1/admin/suggestions/unread');if(request===suggestionBadgeRequest)renderSuggestionBadge(d.unread)}
async function resetSuggestions(){if(!confirm('Supprimer définitivement toutes les suggestions et remettre leur compteur à zéro ?'))return;$('suggestionReset').disabled=true;++suggestionRequest;try{await api('/v1/admin/suggestions/reset',{method:'POST',body:JSON.stringify({confirmation:'SUPPRIMER'})});await loadSuggestions(0);toast('Suggestions réinitialisées')}catch(e){alert(e.message)}finally{$('suggestionReset').disabled=false}}
async function toggleSuggestions(){
 const retry=$('suggestionToggle').dataset.retry;
 if(retry!==undefined)return loadSuggestions(Number(retry));
 const enabled=!suggestionsEnabled;$('suggestionToggle').disabled=true;try{const d=await api('/v1/admin/suggestions/config',{method:'PUT',body:JSON.stringify({enabled})});renderSuggestionSwitch(d.enabled);toast(d.enabled?'Suggestions ouvertes':'Suggestions fermées')}catch(e){alert(e.message)}finally{$('suggestionToggle').disabled=false}}
let statsRequest=0;
async function loadStats(initialStats){
  const request=++statsRequest;
  $('stats').setAttribute('aria-busy','true');
  $('statsLoading').textContent='Actualisation en cours…';
  try{
    const s=initialStats??await api('/v1/admin/stats');
    if(request!==statsRequest)return;
    const online=Object.prototype.hasOwnProperty.call(s,'vpn_online');
    const items=[['Utilisateurs uniques',s.devices],[online?'En ligne':'Connexions uniques',online?s.vpn_online:s.users],['Abonnements actifs',s.active_subscriptions],['Essais actifs',s.active_trials],['Redeem actifs',s.redeem_codes_active],['Utilisations Redeem',s.redeem_usages],['Paiements confirmés',s.payments_paid],['Services actifs',s.vpn_services_enabled]];
    $('stats').innerHTML=items.map(x=>'<div class="stat"><b>'+esc(x[1]??'—')+'</b><span>'+esc(x[0])+'</span></div>').join('');
    $('statsResetInfo').textContent=s.stats_reset_at?'Statistiques comptées depuis le '+new Date(s.stats_reset_at).toLocaleString('fr-FR')+'. Les abonnements, codes, paiements et appareils reconnus sont conservés.':'Historique complet depuis la mise en service.';
    $('statsLoading').textContent='';
  }catch(e){
    if(request!==statsRequest)return;
    $('statsLoading').textContent='Actualisation impossible. Les valeurs affichées sont conservées. Réessayez avec ACTUALISER.';
    throw e;
  }finally{if(request===statsRequest)$('stats').setAttribute('aria-busy','false')}
}
async function resetStats(){if(!confirm('Réinitialiser uniquement les compteurs du tableau de bord ? Les abonnements, codes, paiements, profils VPN et appareils reconnus seront conservés.'))return;const confirmation=prompt('Confirmation de sécurité : tapez exactement oui');if(confirmation===null)return;if(confirmation!=='oui'){alert('Confirmation incorrecte. Aucune statistique n’a été modifiée.');return}try{const d=await api('/v1/admin/stats/reset',{method:'POST',body:JSON.stringify({confirmation})});await loadStats();alert(d.message)}catch(e){alert(e.message)}}
function toggleCustomDays(){$('customDaysField').classList.toggle('hidden',$('subscriptionPlan').value!=='custom');$('subscriptionPlan').classList.toggle('unlimited-selected',$('subscriptionPlan').value==='unlimited')}
let subscriptionGenerating=false;
async function generateSubscriptionCode(){if(subscriptionGenerating)return;const plan=$('subscriptionPlan').value;const days=Number($('subscriptionDays').value);if(plan==='custom'&&(!Number.isInteger(days)||days<1||days>3650)){alert('Indiquez un nombre entier de jours entre 1 et 3650.');return}subscriptionGenerating=true;try{const d=await api(plan==='custom'?'/v1/admin/codes/custom':'/v1/admin/codes',{method:'POST',body:JSON.stringify(plan==='custom'?{days}:{plan_id:plan,count:1})});$('subscriptionGenerated').innerHTML='<div class="status ok">'+d.codes.map(c=>'<div class="code">'+esc(c)+' <button class="secondary" style="padding:6px" onclick="copyText(\''+c+'\')">COPIER</button></div>').join('')+'</div>';void Promise.all([loadCodes(),loadStats()]).catch(e=>alert('Code créé ; actualisation de la liste impossible : '+e.message))}catch(e){alert(e.message)}finally{subscriptionGenerating=false}}
let redeemGenerating=false;
async function generateRedeemCodes(){if(redeemGenerating)return;const duration=Number($('redeemDurationHours').value||0);const maxUsers=Number($('redeemMaxUsers').value||0);const count=Number($('redeemCount').value||1);if(duration<=0||maxUsers<1||count<1){alert('Durée, limite utilisateurs ou quantité invalide.');return}redeemGenerating=true;try{const d=await api('/v1/admin/redeem-codes',{method:'POST',body:JSON.stringify({duration_hours:duration,max_users:maxUsers,count})});$('generated').innerHTML='<div class="status ok">'+d.codes.map(c=>'<div class="code">'+esc(c)+' <button class="secondary" style="padding:6px" onclick="copyText(\''+c+'\')">COPIER</button></div>').join('')+'</div>';void Promise.all([loadCodes(),loadStats()]).catch(e=>alert('Codes créés ; actualisation de la liste impossible : '+e.message))}catch(e){alert(e.message)}finally{redeemGenerating=false}}
async function copyText(t){try{await navigator.clipboard.writeText(t);toast('Copié')}catch{alert('Copie impossible : sélectionnez le texte et copiez-le manuellement.')}}
let redeemExpiryTimer;
function scheduleRedeemRefresh(){
  clearTimeout(redeemExpiryTimer);
  if(!TOKEN||document.hidden||!document.querySelector('.page.active[data-page="codes"]'))return;
  const now=Date.now();
  const times=latestRedeems.filter(c=>c.status==='active'&&!c.all_users_finished).map(c=>Date.parse(c.last_expires_at)).filter(t=>Number.isFinite(t)&&t>now);
  const next=times.reduce((a,b)=>Math.min(a,b),Infinity);
  if(next-now<=60000)redeemExpiryTimer=setTimeout(()=>loadCodes().catch(()=>{}),next-now+150);
}
let codeRead=0;
function codeRefreshError(){if($('codeFreshness'))$('codeFreshness').textContent='Synchronisation impossible. Statuts à confirmer.'}
document.addEventListener('visibilitychange',()=>{
 if(!document.hidden&&TOKEN&&['subscriptions','codes','redeem'].includes(document.querySelector('.page.active')?.dataset.page))void loadPanelSection(document.querySelector('.page.active').dataset.page,true)
});
async function loadCodes(page=document.querySelector?.('.page.active')?.dataset.page){
 const seq=++codeRead;
 const subs=page!=='codes'&&page!=='redeem',redeem=page!=='subscriptions';
 if(subs&&$('codeFreshness'))$('codeFreshness').textContent='Vérification en cours…';
 let results;
 try{results=await Promise.all([subs?loadAllCodes('/v1/admin/codes',seq,rows=>{
  if(!latestCodes.length){latestCodes=rows;renderAccessLists(page)}
 }):null,redeem?loadAllCodes('/v1/admin/redeem-codes',seq,rows=>{
  if(!latestRedeems.length){latestRedeems=rows;renderAccessLists(page)}
 }):null])}catch(e){if(seq===codeRead)throw e;return}
 if(seq!==codeRead)return;
if(subs&&$('codeFreshness'))$('codeFreshness').textContent='Vérifié à '+new Date().toLocaleTimeString('fr-FR');
if(subs)latestCodes=results[0];if(redeem)latestRedeems=results[1];renderAccessLists(page);scheduleRedeemRefresh()}
function formatDate(v){if(!v)return '—';const d=new Date(v);if(Number.isNaN(d.getTime()))return '—';return String(d.getUTCDate()).padStart(2,'0')+'-'+String(d.getUTCMonth()+1).padStart(2,'0')+'-'+d.getUTCFullYear()}
function formatDurationSeconds(v){const total=Math.max(0,Number(v||0));if(total%86400===0)return (total/86400)+' j';if(total%3600===0)return (total/3600)+' h';const hours=Math.round(total/3600*100)/100;return hours+' h'}
function statusLabel(v){return v==='active'?'Actif':v==='issued'?'Disponible':v==='redeemed'?'Actif / utilisé':v==='expired'?'EXPIRÉ':v==='revoked'?'Désactivé':v==='frozen'?'GELÉ (sous-panel expiré)':v}
function actionButtons(c){if(c.status==='expired')return '<button class="danger" onclick="deleteCode(\''+c.code+'\')">SUPPRIMER</button>';if(c.status==='revoked')return '<button class="secondary" onclick="reactivateCode(\''+c.code+'\')">RÉACTIVER</button><button class="danger" onclick="deleteCode(\''+c.code+'\')">SUPPRIMER</button>';return '<button class="ghost" onclick="revokeCode(\''+c.code+'\')">DÉSACTIVER</button><button class="danger" onclick="deleteCode(\''+c.code+'\')">SUPPRIMER</button>'}
function renderCodeRows(list,emptyText){return list.length?list.map(c=>{const expired=c.status==='expired';const plan=c.plan_id==='unlimited'?'Illimité':c.code_type==='test'?'TEST 2H':(/^custom_[0-9]+d$/.test(c.plan_id)?c.plan_id.slice(7,-1)+' jours':c.plan_id);const source=c.reseller_username?'Revendeur : '+c.reseller_username:(c.source_type==='PAIEMENT'?'Paiement':'Généré dans le panel');return '<div class="code-row '+(expired?'expired':c.status==='redeemed'||(c.plan_id==='unlimited'&&c.status==='issued')?'in-use':'')+'"><div class="row mobile-stack"><div><div class="code">'+esc(c.code)+'</div><div class="small">'+(c.plan_id==='unlimited'?'<span class="unlimited-label">'+esc(plan)+'</span>':esc(plan))+' • <span class="'+(expired?'expired-label':'')+'">'+esc(statusLabel(c.status))+'</span> • '+esc(source)+'</div><div class="small">Créé : '+creationDate(c.created_at)+' • Expire : '+(c.plan_id==='unlimited'?'<span class="unlimited-label">Illimité</span>':formatDate(c.expires_at))+'</div></div><div class="code-actions">'+actionButtons(c)+'</div></div></div>'}).join(''):'<div class="status">'+esc(emptyText)+'</div>'}
function redeemActionButtons(c){if(c.status==='expired')return '<button class="danger" onclick="deleteRedeem(\''+c.code+'\')">SUPPRIMER</button>';if(c.status==='revoked')return '<button class="secondary" onclick="reactivateRedeem(\''+c.code+'\')">RÉACTIVER</button><button class="danger" onclick="deleteRedeem(\''+c.code+'\')">SUPPRIMER</button>';return '<button class="ghost" onclick="revokeRedeem(\''+c.code+'\')">DÉSACTIVER</button><button class="danger" onclick="deleteRedeem(\''+c.code+'\')">SUPPRIMER</button>'}
function renderRedeemRows(list,emptyText){return list.length?list.map(c=>{const expired=c.status==='expired';const label=expired?'EXPIRÉ':c.status==='active'&&c.usage_count>=c.max_users?'COMPLET — TEMPS EN COURS':statusLabel(c.status);return '<div class="code-row '+(expired?'expired':c.unfinished_usage_count>0?'in-use':'')+'"><div class="row mobile-stack"><div><div class="code">'+esc(c.code)+'</div><div class="small"><span class="'+(expired?'expired-label':'')+'">'+esc(label)+'</span> • Durée : '+esc(formatDurationSeconds(c.duration_seconds))+'</div><div class="small">Utilisations : '+esc(c.usage_count)+' / '+esc(c.max_users)+(c.all_users_finished?' • Tous les utilisateurs ont terminé':Number.isInteger(c.unfinished_usage_count)?' • '+esc(c.usage_count-c.unfinished_usage_count)+' terminé(s) • '+esc(c.unfinished_usage_count)+' temps non terminé(s)'+(c.waiting_usage_count?' dont '+esc(c.waiting_usage_count)+' en attente après du temps déjà acquis':''):'')+' • Créé : '+creationDate(c.created_at)+((c.activation_dates||[]).length?'<details><summary>Activations : '+esc(c.activation_dates.length)+'</summary>'+c.activation_dates.map((date,i)=>'Utilisateur '+(i+1)+' : '+creationDate(date)).join('<br>')+'</details>':' • Pas encore activé')+'</div></div><div class="code-actions">'+redeemActionButtons(c)+'</div></div></div>'}).join(''):'<div class="status">'+esc(emptyText)+'</div>'}
function renderAccessLists(page){const cq=($('codeSearch')?.value||'').trim().toLowerCase();const cs=$('codeStatus')?.value||'';const sq=($('subscriptionSearch')?.value||'').trim().toLowerCase();const ss=$('subscriptionStatus')?.value||'';$('codeDeleteFiltered').classList.toggle('hidden',!cs);$('subscriptionDeleteFiltered').classList.toggle('hidden',!ss);const subscriptionMatches=(c,q,st)=>(!st||c.status===st)&&(!q||[c.code,c.plan_id,c.status,c.redeemed_device_id,c.source_type,c.reseller_username,c.code_type].some(v=>String(v||'').toLowerCase().includes(q)));const redeemMatches=(c,q,st)=>(!st||c.status===st)&&(!q||[c.code,c.status].some(v=>String(v||'').toLowerCase().includes(q)));const subscriptions=latestCodes.filter(c=>subscriptionMatches(c,sq,ss));const redeems=latestRedeems.filter(c=>redeemMatches(c,cq,cs));if(page!=='subscriptions'&&$('codes'))$('codes').innerHTML=renderRedeemRows(redeems,'Aucun code Redeem correspondant.');if(page!=='codes'&&$('subscriptions'))$('subscriptions').innerHTML=renderCodeRows(subscriptions,'Aucun abonnement correspondant.')}
async function revokeCode(code){if(!confirm('Désactiver cet accès ? L’utilisateur ne pourra plus se connecter à MOOV, Orange ni Telecel.'))return;const d=await api('/v1/admin/codes/revoke',{method:'POST',body:JSON.stringify({code})});alert(d.message);await loadCodes();await loadStats()}
async function reactivateCode(code){if(!confirm('Réactiver cet accès ?'))return;const d=await api('/v1/admin/codes/reactivate',{method:'POST',body:JSON.stringify({code})});alert(d.message);await loadCodes();await loadStats()}
async function deleteCode(code){if(!confirm('Supprimer cet accès ? Le temps restant provenant de ce code sera retiré.'))return;const d=await api('/v1/admin/codes/delete',{method:'POST',body:JSON.stringify({code})});alert(d.message);if(d.success){latestCodes=latestCodes.filter(c=>c.code!==code)}renderAccessLists();await loadStats()}
async function revokeRedeem(code){if(!confirm('Désactiver ce code Redeem ? Les nouvelles activations seront bloquées.'))return;const d=await api('/v1/admin/redeem-codes/revoke',{method:'POST',body:JSON.stringify({code})});alert(d.message);await loadCodes();await loadStats()}
async function reactivateRedeem(code){if(!confirm('Réactiver ce code Redeem ?'))return;const d=await api('/v1/admin/redeem-codes/reactivate',{method:'POST',body:JSON.stringify({code})});alert(d.message);await loadCodes();await loadStats()}
async function deleteRedeem(code){if(!confirm('Supprimer ce code Redeem ? Le temps restant qu’il a accordé sera retiré aux utilisateurs concernés.'))return;const d=await api('/v1/admin/redeem-codes/delete',{method:'POST',body:JSON.stringify({code})});alert(d.message);await loadCodes();await loadStats()}

function showResellerCredentials(d){const expiry=new Date(d.expires_at).toLocaleString('fr-FR',{timeZone:'Africa/Ouagadougou'})+' (Burkina Faso)';const fields=[['🔗 Lien du panel',d.panel_url],['👤 Identifiant',d.username],['🔑 Mot de passe',d.password],['📅 Expiration',expiry],['Groupe WhatsApp des revendeurs','https://chat.whatsapp.com/CmsqtcjJKF08hdslcUgoc5?s=cl&p=a&iam=2']].filter(([,value])=>value!=null);const block='🏷️ BARKA TUNNEL — ACCÈS REVENDEUR\n\n'+fields.map(([label,value])=>label+' :\n'+value).join('\n\n')+'\n\n🔒 Conservez vos identifiants en lieu sûr.';const target=$('resellerCredentials');target.replaceChildren();const card=document.createElement('div');card.className='credentials';const title=document.createElement('h3');title.textContent='Identifiants du sous-panel';card.appendChild(title);const close=document.createElement('button');close.className='ghost';close.textContent='FERMER';close.onclick=()=>{credentialsRequest++;target.replaceChildren()};card.appendChild(close);const grid=document.createElement('div');grid.className='credentials-grid';for(const [label,value] of fields){const row=document.createElement('div');row.className='credential-line';const text=document.createElement('div');const heading=document.createElement('div');heading.textContent=label;const content=document.createElement('strong');content.textContent=value;text.append(heading,content);const button=document.createElement('button');button.className='secondary';button.textContent='📋 Copier';button.onclick=()=>copyText(value);row.append(text,button);grid.appendChild(row)}card.appendChild(grid);const join=document.createElement('a');join.href='https://chat.whatsapp.com/CmsqtcjJKF08hdslcUgoc5?s=cl&p=a&iam=2';join.target='_blank';join.rel='noopener noreferrer';join.textContent='REJOINDRE LA TEAM DES REVENDEURS';join.style.display='block';join.style.marginTop='12px';card.appendChild(join);const copy=document.createElement('button');copy.textContent='📋 COPIER TOUTES LES INFORMATIONS';copy.style.marginTop='12px';copy.onclick=()=>copyText(block);card.appendChild(copy);const note=document.createElement('p');note.className='small';note.textContent=d.password_reset_required?'Ancien mot de passe non récupérable. Régénérez-le uniquement si nécessaire.':'Vous pouvez consulter et recopier ces identifiants depuis ce compte.';card.appendChild(note);if(d.password_reset_required){const reset=document.createElement('button');reset.className='danger';reset.textContent='RÉGÉNÉRER LE MOT DE PASSE';reset.onclick=()=>resetResellerPassword(d.id);card.appendChild(reset)}target.appendChild(card);target.scrollIntoView({behavior:'smooth',block:'start'})}
const eventLabels={quota_reset:'Quota réinitialisé',quota_customized:'Quota personnalisé',password_reset:'Mot de passe régénéré',renewed:'Abonnement prolongé',login_success:'✅ Connexion réussie',login_failed:'⛔ Connexion refusée',code_created:'🎟️ Code créé',code_deleted:'🗑️ Code supprimé',stats_reset:'Compteurs réinitialisés',panel_deleted:'Sous-panel et codes supprimés'};
function fullDate(v){return v?new Date(v).toLocaleString('fr-FR',{timeZone:'Africa/Ouagadougou'}):'—'}
let detailsRequest=0;
function closeResellerDetails(){detailsRequest++;$('resellerDetails').replaceChildren();$('resellerDetails').classList.add('hidden')}
async function showResellerDetails(id){const request=++detailsRequest;const target=$('resellerDetails');target.classList.remove('hidden');target.textContent='Chargement de l’activité…';try{const d=await api('/v1/admin/resellers/'+id+'/details');if(request!==detailsRequest)return;const r=d.account;const stats=[['Codes créés (historique)',d.stats.created],['Codes utilisés (historique)',d.stats.used],['En utilisation',d.stats.active],['Non utilisés',d.stats.unused],['Expirés',d.stats.expired],['Désactivés',d.stats.disabled],['Supprimés',d.stats.deleted]];target.innerHTML='<button class="ghost" onclick="closeResellerDetails()">FERMER</button><div class="title">📊 '+esc(r.username)+' • <span class="'+(r.status==='active'?'ok':'bad')+'">'+esc(resellerStatus(r.status))+'</span></div><p class="small">Expiration : '+esc(fullDate(r.expires_at))+' • Heures du Burkina Faso</p><div class="grid">'+stats.map(([label,value])=>'<div class="stat"><b>'+esc(value)+'</b><span>'+esc(label)+'</span></div>').join('')+'<h3>🔒 Sécurité et activité récente</h3><p>'+esc(d.security.login_success)+' connexions réussies • '+esc(d.security.login_failed)+' connexions refusées</p><p class="small">Les connexions sont enregistrées à partir de cette mise à jour. Les 100 derniers événements sont affichés. IP : adresse transmise par le serveur.</p>'+ (d.events.length?d.events.map(e=>'<div class="audit-line"><b>'+esc(eventLabels[e.event]||e.event)+'</b><div class="small">'+esc(fullDate(e.occurred_at))+' • IP : '+esc(e.client_ip||'—')+(e.detail?' • '+esc(e.detail):'')+'</div></div>').join(''):'<div class="status">Aucun événement enregistré pour le moment.</div>')+'<h3>Derniers codes : historique disponible</h3>'+d.recent_codes.map(c=>'<div class="audit-line"><b>'+esc(c.plan_id)+'</b><div class="small">Création : '+esc(fullDate(c.created_at))+' • Utilisation : '+esc(fullDate(c.redeemed_at))+' • Suppression : '+esc(fullDate(c.deleted_at))+'</div></div>').join('');target.scrollIntoView({behavior:'smooth',block:'start'})}catch(e){if(request===detailsRequest)target.textContent=e.message}}

function localDateTime(v){const d=v?new Date(v):new Date(Date.now()+30*86400000);if(Number.isNaN(d.getTime()))return '';const local=new Date(d.getTime()-d.getTimezoneOffset()*60000);return local.toISOString().slice(0,16)}
function resellerMatches(r,query,status){return (status==='all'||r.status===status)&&(!query||[r.id,r.username,r.status,resellerStatus(r.status)].some(v=>String(v).toLowerCase().includes(query)))}
let resellerBulkBusy=false;
async function deleteFilteredResellers(){
  if(resellerBulkBusy)return;
  const body={status:$('resellerStatus').value,query:$('resellerSearch').value.trim()};
  if(body.status==='all'&&!body.query){alert('Choisissez un statut ou saisissez une recherche.');return}
  resellerBulkBusy=true;
  try{
    const preview=await api('/v1/admin/resellers/filter-preview',{method:'POST',body:JSON.stringify(body)});
    if(!preview.count){alert('Aucun sous-panel correspondant.');return}
    if(!confirm('Supprimer les '+preview.count+' sous-panels du filtre « '+(body.status==='all'?'Tous les statuts':resellerStatus(body.status))+' »'+(body.query?' (recherche : '+body.query+')':'')+' et TOUS leurs codes ? Leurs accès associés seront retirés. Les autres sous-panels seront conservés.'))return;
    const result=await api('/v1/admin/resellers/delete-filtered',{method:'POST',body:JSON.stringify({...body,fingerprint:preview.fingerprint})});
    closeResellerDetails();credentialsRequest++;$('resellerCredentials').textContent='';
    await Promise.all([loadResellers(),loadCodes(),loadStats()]);alert(result.message);
  }catch(e){alert(e.message)}finally{resellerBulkBusy=false}
}
const resellerRenewBusy=new Set();
async function extendReseller(id){
  if(resellerRenewBusy.has(id))return;
  const account=latestResellers.find(r=>r.id===id);if(!account)return;
  const raw=prompt('Nombre de mois à ajouter à '+account.username+' (1 à 120). Le quota sera remis à zéro ; les codes existants seront conservés.','1');
  if(raw===null)return;
  if(!/^[0-9]+$/.test(raw)||Number(raw)<1||Number(raw)>120){alert('Indiquez entre 1 et 120 mois.');return}
  if(!confirm('Prolonger '+account.username+' de '+Number(raw)+' mois et réinitialiser son quota ?'))return;
  resellerRenewBusy.add(id);
  try{
    const result=await api('/v1/admin/resellers/'+id+'/renew',{method:'POST',body:JSON.stringify({confirmation:'oui',months:Number(raw),expected_expires_at:account.expires_at})});
    const input=$('reseller-expiry-'+id);if(input)delete input.dataset.dirty;
    await loadResellers();toast('Abonnement prolongé • Quota réinitialisé : '+result.quota.remaining+' / '+result.quota.limit+' places disponibles');
  }catch(e){alert(e.message)}finally{resellerRenewBusy.delete(id)}
}
function resellerStatus(v){return v==='active'?'Actif':v==='frozen'?'Inactif • Gelé':v==='expired'?'Inactif • Expiré':'Inactif'}
let resellerReadSeq=0;
async function loadResellers(){
 const seq=++resellerReadSeq;
 const rows=await api('/v1/admin/resellers');
 if(seq!==resellerReadSeq)return;
 if(!Array.isArray(rows))throw new Error('Liste des revendeurs indisponible.');
 latestResellers=rows;renderResellers();
}
function renderResellers(){
  const el=$('resellers');if(!el)return;
  parkResellerExtras();
  const query=($('resellerSearch')?.value||'').trim().toLowerCase();
  const status=$('resellerStatus')?.value||'all';
  const filtered=latestResellers.filter(r=>resellerMatches(r,query,status));
  $('resellerTotal').textContent=filtered.length+' résultat(s) / '+latestResellers.length+' sous-panels';
  $('resellerDeleteFiltered')?.classList.toggle('hidden',!filtered.length||(status==='all'&&!query));
  const opened=new Set(Array.from(el.querySelectorAll('details[open]')).map(d=>d.dataset.id));
  const edits=new Map(Array.from(el.querySelectorAll('input[data-dirty="true"]')).map(i=>[i.id,i.value]));
  if(!filtered.length){el.innerHTML='<div class="status">Aucun sous-panel correspondant.</div>';resellerViews();return}
  el.innerHTML=filtered.map(r=>{
    const expired=r.status==='expired';
    const state='<span class="reseller-state '+(r.status==='active'?'ok':'bad')+'">'+esc(resellerStatus(r.status))+'</span>';
    const toggle=r.status==='active'?'<button class="ghost" onclick="freezeReseller('+r.id+')">GELER</button>':(!expired?'<button class="secondary" onclick="reactivateReseller('+r.id+')">RÉACTIVER</button>':'');
    return '<details class="reseller-card" data-id="'+r.id+'" '+(opened.has(String(r.id))?'open':'')+'><summary><b>'+esc(r.username)+'</b>'+state+'</summary><div class="reseller-body"><div class="small">Créé : '+creationDate(r.created_at)+'</div><div class="small">Expire : '+esc(fullDate(r.expires_at))+' • Panel : '+esc(r.panel_url)+'</div><div class="code-actions"><button class="secondary" onclick="openResellerPanel('+r.id+')">OUVRIR LE PANEL</button><button class="secondary" onclick="viewResellerCredentials('+r.id+')">IDENTIFIANTS</button><button class="secondary" onclick="viewResellerCodes('+r.id+')">SES CODES</button><button class="secondary" onclick="showResellerDetails('+r.id+')">ACTIVITÉ / SÉCURITÉ</button><button class="secondary" onclick="customizeResellerQuota('+r.id+')">PERSONNALISER LE QUOTA</button><button class="danger" onclick="resetResellerQuota('+r.id+')">RÉINITIALISER LE QUOTA</button>'+toggle+'<button class="danger" onclick="deleteReseller('+r.id+')">SUPPRIMER</button></div><div class="row mobile-stack"><div><label>Nouvelle date et heure d’expiration</label><input id="reseller-expiry-'+r.id+'" type="datetime-local" oninput="this.dataset.dirty=\'true\'" value="'+localDateTime(r.expires_at)+'"></div><div style="flex:0 0 auto;align-self:flex-end"><button class="secondary" onclick="changeResellerExpiry('+r.id+')">MODIFIER L’EXPIRATION</button><button class="secondary" onclick="extendReseller('+r.id+')">PROLONGER + RÉINITIALISER LE QUOTA</button></div></div><button class="ghost reseller-close" onclick="this.closest(\'details\').open=false">FERMER</button></div></details>'
  }).join('');
  for(const [id,value] of edits){const input=$(id);if(input){input.value=value;input.dataset.dirty='true'}}
  resellerViews();
}
const quotaBusy=new Set();
async function customizeResellerQuota(id){if(quotaBusy.has(id))return;quotaBusy.add(id);try{const q=await api('/v1/admin/resellers/'+id+'/quota');const value=prompt('Quota total du cycle en cours (0 à 100000). Consommés : '+q.used+'. Cette modification conserve les codes et la date de renouvellement. Au prochain cycle, le forfait habituel reprend.',String(q.limit));if(value===null)return;if(!/^[0-9]+$/.test(value)||Number(value)>100000){alert('Saisissez un entier entre 0 et 100000.');return}const d=await api('/v1/admin/resellers/'+id+'/quota',{method:'PUT',body:JSON.stringify({limit:Number(value)})});toast(d.remaining+' codes restants sur '+d.limit)}catch(e){alert(e.message)}finally{quotaBusy.delete(id)}}
async function resetResellerQuota(id){if(quotaBusy.has(id))return;quotaBusy.add(id);try{const q=await api('/v1/admin/resellers/'+id+'/quota');if(!confirm('Remettre le compteur du quota à zéro et rouvrir toutes les places ? Les codes existants gardent leur date d’expiration. Le plafond de '+q.limit+' codes reste en vigueur.'))return;const d=await api('/v1/admin/resellers/'+id+'/quota/reset',{method:'POST',body:JSON.stringify({confirmation:'oui'})});toast('Quota réinitialisé : '+d.remaining+' places disponibles')}catch(e){alert(e.message)}finally{quotaBusy.delete(id)}}
let credentialsRequest=0;
async function viewResellerCredentials(id){const request=++credentialsRequest;try{const d=await api('/v1/admin/resellers/'+id+'/credentials');if(request===credentialsRequest)showResellerCredentials(d)}catch(e){alert(e.message)}}
async function resetResellerPassword(id){const confirmation=prompt('Remplacer le mot de passe et fermer les sessions de ce revendeur ? Tapez exactement oui.');if(confirmation!=='oui')return;try{const d=await api('/v1/admin/resellers/'+id+'/password',{method:'POST',body:JSON.stringify({confirmation})});showResellerCredentials(d)}catch(e){alert(e.message)}}
async function viewResellerCodes(id,offset=0){const request=++detailsRequest;const target=$('resellerDetails');target.classList.remove('hidden');target.textContent='Chargement des codes…';try{const list=await api('/v1/admin/resellers/'+id+'/codes?limit=100&offset='+offset);if(request!==detailsRequest)return;target.replaceChildren();const close=document.createElement('button');close.className='ghost';close.textContent='FERMER';close.onclick=closeResellerDetails;target.appendChild(close);const title=document.createElement('h3');title.textContent='Codes de '+(latestResellers.find(r=>r.id===id)?.username||'ce revendeur');target.appendChild(title);if(!list.length)target.appendChild(document.createTextNode('Aucun code sur cette page.'));for(const c of list){const row=document.createElement('div');row.className='code-row '+(c.status==='expired'?'expired':c.status==='redeemed'?'in-use':'');const value=document.createElement('strong');value.className='code';value.textContent=c.code;const detail=document.createElement('p');detail.className='small';detail.textContent=c.plan_id+' • '+statusLabel(c.status)+' • Créé : '+fullDate(c.created_at)+' • '+(c.expires_at?'Expire : '+formatDate(c.expires_at):'Durée démarrée à la première activation');const copy=document.createElement('button');copy.className='secondary';copy.textContent='COPIER';copy.onclick=()=>copyText(c.code);row.append(value,detail,copy);target.appendChild(row)}for(const [label,next] of [['PRÉCÉDENT',offset-100],['SUIVANT',offset+100]]){if(next<0||(next>offset&&list.length<100))continue;const b=document.createElement('button');b.textContent=label;b.onclick=()=>viewResellerCodes(id,next);target.appendChild(b)}target.scrollIntoView({behavior:'smooth',block:'start'})}catch(e){if(request===detailsRequest)target.textContent=e.message}}
async function createReseller(){const username=$('resellerUsername').value.trim();const raw=$('resellerExpiry').value;if(!username||!raw){alert('Indique le nom d’utilisateur et la date d’expiration.');return}try{const d=await api('/v1/admin/resellers',{method:'POST',body:JSON.stringify({username,expires_at:new Date(raw).toISOString(),quota_limit:Number($('resellerQuota').value)})});showResellerCredentials(d);$('resellerUsername').value='';await loadResellers()}catch(e){alert(e.message)}}
async function freezeReseller(id){if(!confirm('Geler ce sous-panel ? Ses sessions seront fermées, mais ses codes déjà créés resteront valides.'))return;try{await api('/v1/admin/resellers/'+id+'/freeze',{method:'POST'});await loadResellers()}catch(e){alert(e.message)}}
async function reactivateReseller(id){if(!confirm('Réactiver ce sous-panel ?'))return;try{await api('/v1/admin/resellers/'+id+'/reactivate',{method:'POST'});await loadResellers()}catch(e){alert(e.message)}}
async function changeResellerExpiry(id){const raw=$('reseller-expiry-'+id).value;if(!raw){alert('Choisis une date d’expiration.');return}try{const result=await api('/v1/admin/resellers/'+id+'/expiry',{method:'POST',body:JSON.stringify({expires_at:new Date(raw).toISOString()})});delete $('reseller-expiry-'+id).dataset.dirty;await loadResellers();toast(result.quota_reset?'Expiration prolongée • Quota réinitialisé : '+result.quota.remaining+' / '+result.quota.limit+' places disponibles':'Expiration modifiée • Quota conservé')}catch(e){alert(e.message)}}
async function deleteReseller(id){const username=latestResellers.find(r=>r.id===id)?.username||'ce revendeur';const confirmation=prompt('Supprimer le sous-panel '+username+' et TOUS ses codes ? Les accès associés seront retirés et les sessions concernées coupées au prochain contrôle serveur. Les autres panels sont conservés. Tapez exactement oui pour valider.');if(confirmation===null)return;if(confirmation!=='oui'){alert('Confirmation incorrecte. Aucune suppression.');return}try{const d=await api('/v1/admin/resellers/'+id,{method:'DELETE',body:JSON.stringify({confirmation})});detailsRequest++;$('resellerDetails').classList.add('hidden');$('resellerCredentials').textContent='';await Promise.all([loadResellers(),loadCodes(),loadStats()]);alert(d.message)}catch(e){alert(e.message)}}
let vpnRevision=null,vpnBusy=false,vpnPending=0,vpnDirty=new Set(),vpnSaved=new Map();
function canonical(value){if(Array.isArray(value))return value.map(canonical);if(value&&typeof value==='object')return Object.fromEntries(Object.keys(value).sort().map(k=>[k,canonical(value[k])]));return value}
function serviceValue(el){return {protocol:el.querySelector('.protocol').value,enabled:el.querySelector('.enabled').checked,maintenance:el.querySelector('.maintenance').checked,priority:Number(el.querySelector('.priority').value),config:JSON.parse(el.querySelector('.config').value||'{}')}}
function serviceSignature(el){try{return JSON.stringify(canonical(serviceValue(el)))}catch{return null}}
function draftLabel(id){
 return id==='moov_tiktok'&&heldSni?'Brouillon enregistré • SNI non couvert. Confirmation requise à la publication.':'Brouillon enregistré • non appliqué';
}
function markServiceDirty(el,event){const raw=el.querySelector('.config');if(raw.validationMessage){el.querySelector('.service-note').textContent=raw.validationMessage;vpnDirty.add(el.dataset.id);return}const id=el.dataset.id;const signature=serviceSignature(el);const dirty=signature===null||signature!==vpnSaved.get(id);if(dirty)vpnDirty.add(id);else vpnDirty.delete(id);el.querySelector('.service-note').textContent=dirty?'Modifications non enregistrées':(el.dataset.pending==='true'?draftLabel(id):'Configuration publiée')}
let heldSni='';
function vpnState(data){
 if(Array.isArray(data.profiles)){
  const saved=data.profiles.find(p=>p.network_id==='moov_tiktok'&&p.pending&&p.sni_uncovered);
  heldSni=saved?.config?.sni||'';
 }
 vpnRevision=data.revision;vpnPending=data.pending_count;$('vpnApply').disabled=vpnBusy||!data.pending_count;$('vpnStatus').textContent=data.pending_count?data.pending_count+' profil(s) enregistré(s), en attente de validation.':'Aucun brouillon en attente.'}
function vpnLock(busy){vpnBusy=busy;document.querySelectorAll('#services select,#services input,#services textarea,#services button,#vpnApply').forEach(el=>el.disabled=busy)}
async function loadServices(){
 if(vpnBusy||vpnDirty.size)return;
 const previous=vpnRevision;
 const data=await api('/v1/admin/vpn/drafts');
 if(vpnBusy||vpnDirty.size||previous!==vpnRevision||document.activeElement?.closest('#services'))return;
 if(!previous||data.revision!==previous)renderServices(data);
}
function renderServices(data){const byId=new Map(data.profiles.map(p=>[p.network_id,p]));
const families=['moov_bf','orange_bf'];
const list=data.profiles.flatMap(p=>{
 const id=p.network_id;
 if(families.includes(id))return [p,byId.get(id+'_v2'),byId.get(id+'_v3')].filter(Boolean);
 if(families.some(base=>byId.has(base)&&(id===base+'_v2'||id===base+'_v3')))return [];
 return [p];
});vpnDirty.clear();vpnSaved.clear();vpnState(data);
$('services').innerHTML=list.map(p=>{const cfg=p.config||{};const slowMissing=p.protocol==='SLOWDNS'&&!(cfg.dns_public_key||cfg.dnstt_public_key||cfg.public_key||cfg.publicKey);const warning=slowMissing?'<div class="status bad"><b>Configuration incomplète :</b> ajoute la clé <code>dns_public_key</code> fournie par ton serveur SlowDNS.</div>':'';const globalHint=p.network_id==='global_world'?'<div class="small">Host WebSocket modifiable dans les champs ci-dessous : <code class="global-host-note">'+esc(cfg.host||'')+'</code> • Proxy HTTP → VLESS WebSocket TLS. Vérifiez le serveur avant activation.</div>':'';return '<div class="service" oninput="markServiceDirty(this,event)" data-pending="'+!!p.pending+'" data-id="'+esc(p.network_id)+'"><div class="row"><b>'+esc(p.network_id==='telecel_bf'?'UDP MONDIAL':p.network_id==='global_world'?p.display_name.replace(' 🌍',''):p.display_name)+'</b><span class="pill">'+esc(p.protocol)+'</span></div><label class="switch"><input class="enabled" type="checkbox" '+(p.enabled?'checked':'')+'> Service actif</label><label class="switch"><input class="maintenance" type="checkbox" '+(p.maintenance?'checked':'')+'> Maintenance</label><label>Priorité</label><input class="priority" type="number" min="1" max="1000" value="'+esc(p.priority??1)+'"><label>Protocole</label><select class="protocol" onchange="switchProtocol(this)">'+['SLOWDNS','VLESS','UDP','SSH_TLS'].map(x=>'<option value="'+x+'" '+(p.protocol===x?'selected':'')+'>'+(x==='SSH_TLS'?'SSL/TLS → SSH':x)+'</option>').join('')+'</select><button class="ghost" onclick="newProtocolConfig(this)">NOUVELLE CONFIGURATION</button><div class="protocol-fields"></div><button type="button" class="ghost json-toggle" onclick="toggleJson(this)" aria-expanded="false">AFFICHER LE JSON</button><label class="json-label" hidden>Configuration JSON avancée</label><textarea class="config" hidden readonly oninput="syncJsonFields(this)">'+esc(JSON.stringify(cfg,null,2))+'</textarea>'+globalHint+warning+'<div class="service-note">'+(p.pending?draftLabel(p.network_id):'Configuration publiée')+'</div><div class="small service-version">Version serveur : '+esc(p.version)+' • '+esc(p.updated_at)+'</div><div style="height:9px"></div><button data-network="'+esc(p.network_id)+'" data-name="'+esc(p.network_id==='global_world'?p.display_name.replace(' 🌍',''):p.display_name)+'" data-protocol="'+esc(p.protocol)+'" onclick="saveService(this.dataset.network,this.dataset.name,this.dataset.protocol)">ENREGISTRER</button><button type="button" class="ghost" onclick="publishOne(this.parentElement)">PUBLIER CE PROFIL SEUL</button></div>'}).join('')
document.querySelectorAll('#services .service').forEach(el=>{el.currentProtocol=el.querySelector(".protocol").value;el.protocolDrafts=new Map();refreshProtocolFields(el);vpnSaved.set(el.dataset.id,serviceSignature(el))});
serviceViews();
}
function setJsonVisibility(el,visible){const input=el.querySelector('.config');input.hidden=!visible;input.readOnly=!visible;el.querySelector('.json-label').hidden=!visible;const button=el.querySelector('.json-toggle');button.textContent=visible?'MASQUER LE JSON':'AFFICHER LE JSON';button.setAttribute('aria-expanded',String(visible))}
function toggleJson(button){const el=button.closest('.service');setJsonVisibility(el,el.querySelector('.config').hidden)}
function toggleAllJson(button){const show=button.getAttribute('aria-expanded')!=='true';document.querySelectorAll('#services .service').forEach(el=>setJsonVisibility(el,show));button.setAttribute('aria-expanded',String(show));button.textContent=show?'MASQUER TOUS LES JSON':'AFFICHER TOUS LES JSON'}
function syncJsonFields(input){const el=input.closest('.service');el.resetSshTlsCheck?.();try{const value=JSON.parse(input.value);if(!value||typeof value!=='object'||Array.isArray(value))throw new Error();input.setCustomValidity('');refreshProtocolFields(el)}catch{input.setCustomValidity('JSON invalide : les derniers champs valides sont conservés.');el.querySelector('.service-note').textContent='JSON invalide — corrigez avant enregistrement.'}markServiceDirty(el)}
// Keep URI options, legacy keys and advanced settings when editing individual fields.
function vlessUri(cfg){if(!cfg.uri)return null;const uri=new URL(cfg.uri);if(uri.protocol!=='vless:')throw new Error('URI VLESS invalide');return uri}
const uriKeys={network:'type',path:'path',security:'security',host:'host',sni:'sni',encryption:'encryption',fingerprint:'fp'};
function readConfigField(cfg,key,aliases,fallback){
 const uri=vlessUri(cfg);
 if(uri){if(key==='address')return uri.hostname;if(key==='port')return uri.port;if(key==='uuid')return decodeURIComponent(uri.username);
  if(uriKeys[key]){const q=uri.searchParams;return q.get(uriKeys[key])??q.get(key)??(key==='host'?uri.hostname:key==='sni'?(q.get('host')||uri.hostname):fallback)}}
 const existing=[key,...aliases].find(k=>cfg[k]!==undefined&&cfg[k]!==null&&cfg[k]!=='');return existing?cfg[existing]:fallback;
}
function writeConfigField(cfg,key,value,aliases){
 if(key==='host'&&cfg.verify_cert_name===readConfigField(cfg,'host',[],''))cfg.verify_cert_name=value;
 const uri=vlessUri(cfg);
 if(uri&&(uriKeys[key]||['address','port','uuid'].includes(key))){
  if(key==='address')uri.hostname=value;else if(key==='port')uri.port=String(value);else if(key==='uuid')uri.username=value;
  else uri.searchParams.set(uriKeys[key],String(value));cfg.uri=uri.toString();
  if(Object.hasOwn(cfg,key)||(cfg.proxy_host&&(key==='network'||key==='security')))cfg[key]=value;
  return;
 }
 const existing=[key,...aliases].find(k=>cfg[k]!==undefined&&cfg[k]!==null&&cfg[k]!=='')||key;
 if(['proxy_host','proxy_port','ip','fingerprint','pinned_cert_sha256'].includes(key)&&value===''){delete cfg[existing];if(key==='proxy_host'){delete cfg.proxy_port;delete cfg.proxy_headers}return}
 cfg[existing]=value;
 if(key==='proxy_host'&&value&&uri){cfg.network=readConfigField(cfg,'network',[],'ws');cfg.security=readConfigField(cfg,'security',[],'none')}
}
function addSshTlsCheck(el,box){
 const button=document.createElement('button'),result=document.createElement('div');
 button.type='button';button.className='ssh-tls-check';button.textContent='Tester TLS et SSH';
 result.className='small ssh-tls-result';result.setAttribute('role','status');
 result.style.cssText='white-space:pre-line;overflow-wrap:anywhere;min-width:0;user-select:text';
 const initial='Test sans identifiants SSH. Le serveur TLS indique où se connecter. MOOV PASS TIKTOK accepte la publication après confirmation si le SNI est non couvert. Android vérifiera le certificat à la connexion. Pour *.vpn.example.org, saisissez video.vpn.example.org sans astérisque. Enregistrer teste TLS et SSH puis propose l’empreinte. Pour un certificat autosigné, ajoutez son certificat public dans tls_self_signed_pem et son empreinte vérifiée séparément. Ne collez jamais de clé privée.';
 const input=k=>box.querySelector('[data-config-key="'+k+'"]');
 const field=k=>input(k).value.trim();
 const action=(name,text,run)=>{
  const b=document.createElement('button');b.type='button';b.className=name;b.textContent=text;
  b.style.cssText='max-width:100%;white-space:normal;overflow-wrap:anywhere;margin-top:8px';
  b.onclick=()=>{if(!vpnBusy&&!pending&&b.isConnected)run()};
  result.append(document.createElement('br'),b);
 };
 function offerServerName(){
  const host=field('host');
  if(host.toLowerCase()!==field('sni').toLowerCase()&&/^[a-z0-9.-]+\.[a-z][a-z0-9-]*$/i.test(host))
   action('ssh-test-domain','Tester le domaine du serveur',()=>test(true));
 }
 function fill(key,value){
  const control=input(key);
  control.value=value;control.dispatchEvent(new Event('input',{bubbles:true}));
  result.textContent='Champ renseigné. Relancez le test avant d’enregistrer.';
  offerServerName();
 }
 let pending=null;
 el.resetSshTlsCheck=()=>{
  pending?.abort();pending=null;button.disabled=vpnBusy;
  result.textContent=initial;offerServerName();
 };
 async function test(useHost){
  if(vpnBusy||pending)return;
  const raw=el.querySelector('.config');
  let cfg;try{cfg=JSON.parse(raw.value)}catch{result.textContent='Corrigez le JSON avant le test.';return}
  const host=field('host'),sni=useHost?host:field('sni'),port=Number(field('port'));
  if(!host||!sni||!Number.isInteger(port)||port<1||port>65535){
   result.textContent='Renseignez le serveur, le port TLS et le domaine du certificat.';offerServerName();return;
  }
  const controller=new AbortController();pending=controller;
  const timer=setTimeout(()=>controller.abort(),13000);
  button.disabled=true;result.textContent='Vérification en cours…';
  try{
   const target={host,port,sni};
   if(Object.hasOwn(cfg,'tls_self_signed_pem')){
    target.tls_self_signed_pem=cfg.tls_self_signed_pem;
    target.tls_cert_sha256=field('tls_cert_sha256');
   }
   const data=await api('/v1/admin/vpn/test-ssh-tls',{method:'POST',signal:controller.signal,body:JSON.stringify(target)});
   if(pending!==controller||!button.isConnected)return;
   if(!/^[0-9a-f]{64}$/.test(data.tls_cert_sha256)||typeof data.ssh!=='boolean')throw new Error('Réponse de test invalide.');
   const pin=field('tls_cert_sha256').replace(/^sha-?256\s+fingerprint\s*=\s*/i,'').replaceAll(':','').toLowerCase();
   const match=pin===data.tls_cert_sha256;
   result.textContent=(useHost?'Test séparé • SNI du profil inchangé.\n':'')+'SNI couvert par le certificat • '+sni+'\n'+
    (data.ssh?'Certificat valide • service SSH détecté.':'Certificat valide • service SSH non confirmé.')+
    '\nIdentifiants SSH non testés.'+
    (pin?(match?'\nEmpreinte identique.':'\nAttention, l’empreinte du profil est différente. La connexion sera refusée avec cette empreinte.'):'')+
    '\nExpiration UTC • '+data.expires+'\nSHA-256\n'+data.tls_cert_sha256;
   if(data.ssh&&useHost){
    action('ssh-use-domain','Utiliser ce SNI',()=>fill('sni',sni));
   }else if(data.ssh&&!match){
    action('ssh-use-pin',pin?'Remplacer l’empreinte':'Renseigner l’empreinte',()=>{
     if(confirm('Comparez cette empreinte avec celle de votre VPS. Après renouvellement du certificat, il faudra la mettre à jour. Continuer ?'))
      fill('tls_cert_sha256',data.tls_cert_sha256);
    });
   }
   return data.ssh?data.tls_cert_sha256:null;
  }catch(e){
   if(pending===controller){
    const reason=controller.signal.aborted?'Délai du test dépassé.':e.message;
    const uncovered=reason.startsWith('SNI non couvert •')||reason.startsWith('Le certificat ne couvre pas le nom SNI.');
    result.textContent=(useHost?'Test séparé • SNI du profil inchangé.\n':'')+
     (uncovered?'SNI non couvert • '+sni+'\nLe certificat ne couvre pas le nom SNI.'+
      (!useHost&&el.dataset.id==='moov_tiktok'?' Vous pouvez enregistrer et confirmer la publication. Android refusera la connexion tant que ce nom ne sera pas couvert.':''):
     'Couverture du SNI non vérifiée • '+sni+'\n'+reason);
    offerServerName();
    if(uncovered&&!useHost&&el.dataset.id==='moov_tiktok')return 'draft-only';
   }
  }finally{
   clearTimeout(timer);if(pending===controller){pending=null;button.disabled=vpnBusy}
  }
 }
 el.checkApproval=async()=>{
  const candidate=await test(false);
  if(!candidate||!button.isConnected)return false;
  if(candidate==='draft-only')return true; // Server verifies independently and holds the draft.
  const old=field('tls_cert_sha256').replace(/^sha-?256\s+fingerprint\s*=\s*/i,'').replaceAll(':','').toLowerCase();
  if(old===candidate)return true;
  const warning=old?'Certificat différent. Remplacer l’empreinte de ce brouillon ?\nAncienne empreinte\n'+old+'\n':'';
  if(!confirm(warning+'Comparez avec votre VPS avant d’approuver pour '+field('host')+':'+field('port')+' • '+field('sni')+'\nNouvelle empreinte\n'+candidate))return false;
  fill('tls_cert_sha256',candidate);
  return true;
 };
 button.onclick=()=>test(false);
 box.append(button,result);
 el.resetSshTlsCheck();
}
function refreshProtocolFields(el){
 el.resetSshTlsCheck?.();el.resetSshTlsCheck=null;
 const box=el.querySelector('.protocol-fields');let cfg;
 try{cfg=JSON.parse(el.querySelector('.config').value||'{}')}catch{return}
 if(!cfg||typeof cfg!=='object'||Array.isArray(cfg))return;
 const hostNote=el.querySelector('.global-host-note');if(hostNote)hostNote.textContent=readConfigField(cfg,'host',[],'');
 box.replaceChildren();
 const protocol=el.querySelector('.protocol').value;
 if(el.dataset.id==='orange_bf_v3'&&protocol==='VLESS'){
  const button=document.createElement('button');button.type='button';button.textContent='Importer un lien VLESS';
  button.onclick=()=>importOrangeV3(el);box.appendChild(button);
 }
 if(el.dataset.id==='global_world'&&cfg.global_profiles){
  const label=document.createElement('label');label.textContent='Configuration GLOBAL MONDIAL';
  const select=document.createElement('select');select.className='global-profile-select';
  const names={darkness_export:'DARKNESS — configuration fournie',fp_events:'FP EVENTS — Mux',am2_d3:'AM2 D3 — sans Mux',previous:'Dernière configuration du panel',draft:'Brouillon conservé'};
  for(const key of Object.keys(cfg.global_profiles)){const o=document.createElement('option');o.value=key;o.textContent=names[key]||key;select.appendChild(o)}
  select.value=cfg.active_global_profile;
  select.addEventListener('change',()=>{const current=JSON.parse(el.querySelector('.config').value);const {global_profiles:bank,active_global_profile,...fields}=current;bank[active_global_profile]=fields;
   el.querySelector('.config').value=JSON.stringify({...bank[select.value],global_profiles:bank,active_global_profile:select.value},null,2);refreshProtocolFields(el);markServiceDirty(el)});
  label.appendChild(select);box.appendChild(label);
 }

 const credentials=[['username','Utilisateur SSH'],['password','Mot de passe SSH','password']];
 const gateway=[['udpgw_host','Serveur UDPGW','text','127.0.0.1'],['udpgw_port','Port UDPGW','number',7300]];
 const fields=protocol==='SSH_TLS'?[['host','Serveur TLS (domaine ou IP)','text','',['ssl_host']],['port','Port TLS','number',443,['ssl_port']],['sni','SNI (nom de domaine)','text','',['ssl_sni']],['tls_cert_sha256','SHA-256 obligatoire • vérifier à chaque renouvellement','text','',['ssl_cert_sha256']],...credentials,...gateway]:
 protocol==='SLOWDNS'?[['host','Adresse du serveur','text','',['server_ip']],['ssh_domain','Domaine SSH','text','',['ssh_host']],['ssh_port','Port SSH','number',22,['port']],...credentials,['dns','Résolveur DNS','text','1.1.1.1',['dns_server','dns_resolver']],['nameserver','Name Server / domaine du tunnel','text','',['name_server','ns','tunnel_domain']],['dns_public_key','Clé publique DNS','text','',['dnstt_public_key','public_key','publicKey']]]:
 protocol==='UDP'?[['host','Adresse du serveur SSH','text','',['server_ip']],['ssh_domain','Domaine SSH (facultatif)','text','',['ssh_host']],['port','Port SSH','number',22,['ssh_port']],...credentials,...gateway]:
 protocol==='VLESS'?[['address','Serveur cible'],['port','Port cible','number',443],['uuid','UUID VLESS','password'],['network','Transport','network','ws'],['security','Sécurité','security','tls'],['path','Chemin WebSocket','text','/'],['sni','SNI TLS'],['host','Host WebSocket — domaine à remplacer'],['ip','IP de connexion (facultatif)','text','',['server_ip']],['encryption','Chiffrement VLESS','encryption','none'],['fingerprint','Empreinte TLS (facultatif)'],['pinned_cert_sha256','Empreinte SHA-256 du certificat (facultatif)'],['verify_cert_name','Nom attendu dans le certificat TLS (distinct du SNI)'],['proxy_host','Adresse du proxy HTTP (facultatif)'],['proxy_port','Port du proxy HTTP','number','']]:[];
 if(!fields.length)return;
 const note=document.createElement('p');note.className='small';note.textContent='Modifiez les champs, enregistrez ce profil puis validez en bas. Les autres paramètres sont conservés. Les ports doivent être compris entre 1 et 65535.';box.appendChild(note);
 for(const [key,title,type='text',fallback='',aliases=[]] of fields){
  if(['orange_bf','orange_bf_v2','orange_bf_v3'].includes(el.dataset.id)&&['verify_cert_name','proxy_host','proxy_port'].includes(key))continue;
  const label=document.createElement('label');label.textContent=title;
  const choices={network:['ws'],security:['tls','none'],encryption:['none']}[type];
  const input=document.createElement(choices?'select':'input');
  let value;try{value=readConfigField(protocol==='VLESS'?cfg:{...cfg,uri:null},key,aliases,fallback)}catch{note.textContent='URI VLESS invalide : corrigez-la dans la configuration avancée.';return}
  if(choices){for(const option of new Set([...choices,...(value?[String(value)]:[])])){const o=document.createElement('option');o.value=option;o.textContent=option;input.appendChild(o)}}else input.type=type;
  input.value=value;input.autocomplete='off';input.spellcheck=false;input.dataset.configKey=key;
  if(type==='number'){input.min='1';input.max='65535';input.step='1'}
  input.addEventListener('input',()=>{try{const current=JSON.parse(el.querySelector('.config').value||'{}');
   if(!current||typeof current!=='object'||Array.isArray(current))throw new Error();
   const value=type==='number'&&input.value!==''?Number(input.value):input.value;
   if(protocol==='VLESS'){
    writeConfigField(current,key,value,aliases);
    if(key==='host'){
     const cert=box.querySelector('[data-config-key="verify_cert_name"]');
     if(cert)cert.value=current.verify_cert_name||'';
     const hint=el.querySelector('.global-host-note');if(hint)hint.textContent=value;
    }
   }
   else if(protocol==='SSH_TLS'){
    el.resetSshTlsCheck?.();
    if(key==='host'&&current.ssl_ssh_host===(current.host??current.ssl_host))delete current.ssl_ssh_host;
    for(const alias of aliases)delete current[alias];
    if(key==='tls_cert_sha256'&&!value.trim())delete current[key];else current[key]=value;
   }
   else {const existing=[key,...aliases].find(k=>current[k]!==undefined&&current[k]!==null&&current[k]!=='')||key;current[existing]=value}
   el.querySelector('.config').value=JSON.stringify(current,null,2);input.setCustomValidity('');markServiceDirty(el)
  }catch{input.setCustomValidity('Configuration invalide : vérifiez le JSON ou l’adresse.')}});
  label.appendChild(input);box.appendChild(label);
 }
 if(protocol==='SSH_TLS')addSshTlsCheck(el,box);
 if(protocol==='VLESS'&&!['orange_bf','orange_bf_v2','orange_bf_v3'].includes(el.dataset.id)){
  const ml=document.createElement('label');ml.textContent='Mux';const mux=document.createElement('input');mux.type='checkbox';mux.checked=cfg.mux===true;
  mux.addEventListener('change',()=>{const c=JSON.parse(el.querySelector('.config').value);c.mux=mux.checked;el.querySelector('.config').value=JSON.stringify(c,null,2);markServiceDirty(el)});ml.appendChild(mux);box.appendChild(ml);
  const rl=document.createElement('label');rl.textContent='Payload CONNECT complet (prioritaire sur les en-têtes)';const raw=document.createElement('textarea');raw.dataset.configKey='proxy_payload';raw.value=cfg.proxy_payload||'';
  raw.addEventListener('input',()=>{const c=JSON.parse(el.querySelector('.config').value);if(raw.value)c.proxy_payload=raw.value;else delete c.proxy_payload;el.querySelector('.config').value=JSON.stringify(c,null,2);markServiceDirty(el)});rl.appendChild(raw);box.appendChild(rl);
  const label=document.createElement('label');label.textContent='En-têtes du proxy HTTP (un Nom: valeur par ligne)';
  const input=document.createElement('textarea');input.dataset.configKey='proxy_headers';input.value=Object.entries(cfg.proxy_headers||{}).map(([k,v])=>k+': '+v).join('\n');
  input.addEventListener('input',()=>{try{const current=JSON.parse(el.querySelector('.config').value||'{}');const entries=input.value.split(/\r?\n/).filter(x=>x.trim()).map(line=>{const i=line.indexOf(':');if(i<1)throw new Error();return [line.slice(0,i).trim(),line.slice(i+1).trim()]});
   if(entries.length>12||entries.some(([k,v])=>! /^[A-Za-z0-9-]{1,40}$/.test(k)||v.length>200)||new Set(entries.map(x=>x[0].toLowerCase())).size!==entries.length)throw new Error();
   if(entries.length)current.proxy_headers=Object.fromEntries(entries);else delete current.proxy_headers;
   el.querySelector('.config').value=JSON.stringify(current,null,2);input.setCustomValidity('');markServiceDirty(el)
  }catch{input.setCustomValidity('Utilisez Nom: valeur, sans doublon, avec au maximum 12 en-têtes.')}});label.appendChild(input);box.appendChild(label);
 }
}
function protocolTemplates(){return {SSH_TLS:{host:'',port:443,sni:'',username:'',password:'',udpgw_host:'127.0.0.1',udpgw_port:7300},UDP:{host:'',port:22,username:'',password:'',udpgw_host:'127.0.0.1',udpgw_port:7300},SLOWDNS:{host:'',ssh_domain:'',ssh_port:22,username:'',password:'',dns:'1.1.1.1',nameserver:'',dns_public_key:''},VLESS:{address:'',port:443,uuid:'',network:'ws',path:'/',security:'tls',host:'',sni:''}}}
function newProtocolConfig(button){const el=button.closest('.service');if(!confirm('Remplacer le JSON de cette carte par un modèle ? Enregistrez puis validez pour publier.'))return;const templates=protocolTemplates();el.querySelector('.config').value=JSON.stringify(templates[el.querySelector('.protocol').value],null,2);el.querySelector('.enabled').checked=false;refreshProtocolFields(el);markServiceDirty(el)}
function switchProtocol(select){
 const el=select.closest('.service'),config=el.querySelector('.config'),enabled=el.querySelector('.enabled');
 if(select.value===el.currentProtocol)return;
 el.protocolDrafts.set(el.currentProtocol,{raw:config.value,enabled:enabled.checked});
 const saved=el.protocolDrafts.get(select.value);
 let template=protocolTemplates()[select.value];
 if(!saved&&el.dataset.id==='global_world'){
  try{
   const old=JSON.parse(config.value),bank=old.global_profiles;
   if(bank){
    const key='protocol_'+select.value;
    if(!bank[key]&&Object.keys(bank).length>=10)throw new Error();
    const fields=bank[key]||template;
    template={...fields,global_profiles:{...bank,[key]:fields},active_global_profile:key};
   }
  }catch{select.value=el.currentProtocol;alert('Vérifiez le JSON et les emplacements GLOBAL disponibles.');return}
 }
 config.value=saved?saved.raw:JSON.stringify(template,null,2);
 enabled.checked=saved?saved.enabled:false;
 el.currentProtocol=select.value;
 refreshProtocolFields(el);markServiceDirty(el);
 if(!saved)toast('Renseignez le nouveau protocole et cochez Activer avant publication.');
}
function importOrangeV3(el){
 const raw=prompt('Collez le lien VLESS ou le JSON contenant le lien Orange V3.');
 if(!raw||!raw.trim())return;
 try{
  const text=raw.trim(),data=text.startsWith('{')?JSON.parse(text):{uri:text};
  if(!data||Object.keys(data).length!==1||typeof data.uri!=='string')throw new Error();
  const u=vlessUri({uri:data.uri.trim()}),q=u.searchParams;
  if(!u.hostname||!Number(u.port)||u.password||!/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(u.username)||
   (q.get('type')||q.get('network'))!=='ws'||!['tls','none'].includes(q.get('security'))||
   (q.get('encryption')||'none')!=='none'||q.get('flow')||
   ['allowInsecure','insecure'].some(k=>!['0','false','1','true',''].includes((q.get(k)||'').toLowerCase()))||
   Array.from(q.keys()).some(k=>q.getAll(k).length>1))throw new Error();
  if(['allowInsecure','insecure'].some(k=>['1','true'].includes((q.get(k)||'').toLowerCase()))){
   if(q.get('security')!=='tls'||!confirm('Ce lien demande de désactiver la vérification du certificat. Importer avec la vérification TLS active ?'))return;
   q.delete('allowInsecure');q.delete('insecure');
  }
  if(!confirm('Remplacer le brouillon Orange V3, y compris les anciennes IP, options proxy et empreintes de certificat ? Vérifiez les paramètres avant validation.'))return;
  el.querySelector('.config').value=JSON.stringify({uri:u.href},null,2);
  refreshProtocolFields(el);markServiceDirty(el);
 }catch{alert('Vérifiez le lien VLESS, son UUID, son port et le transport WebSocket. Pour un JSON complet avec plusieurs champs, utilisez directement l’éditeur JSON.')}
}
async function saveService(id,name,protocol){
  if(vpnBusy||!vpnRevision)return;
  const el=document.querySelector('.service[data-id="'+id+'"]');let config;
  for(const input of el.querySelectorAll('input,select,textarea')){if(!input.checkValidity()){if(input.classList.contains('config'))setJsonVisibility(el,true);input.reportValidity();return}}
  try{config=JSON.parse(el.querySelector('.config').value||'{}')}catch{alert('JSON invalide');return}
  if(!config||Array.isArray(config)||typeof config!=='object'){alert('La configuration doit être un objet JSON.');return}
  if(id==='orange_bf_v3'&&el.querySelector('.protocol').value==='VLESS'){
   const override=config.ip||config.server_ip;
   if(override&&override!==readConfigField(config,'address',[],'')&&!confirm('Une IP forcée est prioritaire sur le serveur Orange V3. Conserver cette IP ? Annulez pour la corriger.'))return;
  }
  if(el.querySelector('.protocol').value==='SSH_TLS'&&el.querySelector('.enabled').checked){
   if(!el.checkApproval||!await el.checkApproval())return;
   config=JSON.parse(el.querySelector('.config').value);
  }
  const priority=Number(el.querySelector('.priority').value||1);
  if(!Number.isInteger(priority)||priority<1||priority>1000){alert('La priorité doit être un entier de 1 à 1000.');return}
  const profile={network_id:id,display_name:name,protocol:el.querySelector('.protocol').value,enabled:el.querySelector('.enabled').checked,maintenance:el.querySelector('.maintenance').checked,priority,config};
  vpnLock(true);
  try{const data=await api('/v1/admin/vpn/drafts',{method:'PUT',body:JSON.stringify({revision:vpnRevision,profile})});vpnSaved.set(id,serviceSignature(el));el.dataset.pending='true';vpnState(data);markServiceDirty(el);toast(id==='moov_tiktok'&&heldSni?draftLabel(id):'Profil sauvegardé. Validez en bas pour l’appliquer.')}
  catch(e){$('vpnStatus').textContent=e.message}
  finally{vpnLock(false);$('vpnApply').disabled=!vpnRevision||!vpnPending}
}
function publishOne(card){
 markServiceDirty(card);
 if(vpnDirty.has(card.dataset.id)||card.dataset.pending!=='true'){alert('Enregistrez les modifications de ce profil avant publication.');return}
 if((card.dataset.id==='moov_tiktok'&&heldSni)||confirm('Publier uniquement ce profil ?'))return applyServices(card.dataset.id);
}
async function applyServices(onlyId=null){
  if(vpnBusy||!vpnRevision)return;
  document.querySelectorAll('#services .service').forEach(markServiceDirty);
  // Only confirm the saved name, never an unsaved form value.
  const publication={revision:vpnRevision};
  if(onlyId)publication.network_ids=[onlyId];
  if(heldSni&&(!onlyId||onlyId==='moov_tiktok')){
   const scope=onlyId?'Publier ce profil seul':'Publier tous les brouillons enregistrés';
   if(!confirm(scope+' ?\n\nMOOV PASS TIKTOK • SNI non couvert\n'+heldSni+
    '\n\nCe nom sera envoyé tel quel aux appareils. Android refusera la connexion à ce profil si le certificat ne couvre toujours pas ce nom.'))return;
   publication.confirm_uncovered_sni=heldSni;
  }
  vpnLock(true);
  try{const data=await api('/v1/admin/vpn/apply',{method:'POST',body:JSON.stringify(publication)});vpnState(data);for(const p of data.profiles){const el=document.querySelector('.service[data-id="'+p.network_id+'"]');if(el){el.dataset.pending=String(!!p.pending);el.querySelector('.service-version').textContent='Version serveur : '+p.version+' • '+fullDate(p.updated_at);markServiceDirty(el)}}
    serviceViews();$('vpnStatus').textContent=(publication.confirm_uncovered_sni?'MOOV PASS TIKTOK • SNI publié sans couverture confirmée. Vérification TLS maintenue sur Android. ':'')+(data.applied_count?'Modifications appliquées le '+fullDate(data.applied_at)+'. Synchronisation automatique dans l’application.':'Aucun brouillon à appliquer.')+(vpnDirty.size?' '+vpnDirty.size+' profil(s) ont encore des changements non enregistrés, conservés dans leur formulaire.':'');await loadStats().catch(()=>{})}
  catch(e){$('vpnStatus').textContent=e.message}
  finally{vpnLock(false);$('vpnApply').disabled=!vpnPending}
}
let apkUploading=false;
async function transferApk(f,digest,status){
 const base='/v1/admin/app-update/uploads',key='apk-transfer-'+digest;
 let start=null,offset=0;
 if(digest){
  let last;
  try{last=JSON.parse(sessionStorage.getItem(key))}catch{}
  if(last&&/^[a-f0-9]{32}$/.test(last.upload_id)&&Number.isInteger(last.chunk_bytes)&&last.chunk_bytes>0){
   const state=await api(base+'/'+last.upload_id).catch(()=>null);
   if(state&&state.size===f.size&&Number.isInteger(state.offset)&&state.offset>=0&&state.offset<=f.size){
    start=last;offset=state.offset;
   }
  }
 }
 if(!start){
  start=await api(base,{method:'POST',body:JSON.stringify({size:f.size})});
  if(digest)try{sessionStorage.setItem(key,JSON.stringify(start))}catch{}
 }
 const path=base+'/'+start.upload_id;
 while(offset<f.size){
  let end=Math.min(offset+start.chunk_bytes,f.size);
  for(let attempt=0;attempt<3;attempt++){
   status((attempt?'Reprise':'Téléversement')+' · '+Math.floor(offset*100/f.size)+' %');
   const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),90000);
   try{
    const response=await fetch(path+'?offset='+offset,{method:'PUT',headers:{'X-Admin-Token':TOKEN,'Content-Type':'application/octet-stream'},body:f.slice(offset,end),signal:controller.signal});
    if(response.status===413&&end-offset>524288&&attempt<2){
     start.chunk_bytes=524288;
     end=offset+start.chunk_bytes;
     continue;
    }
    const data=await response.json();
    if(!response.ok||data.offset!==end)throw Error(data.detail||'Bloc non confirmé.');
    break;
   }catch(err){
    const state=await api(path);
    if(state.offset===end)break;
    if(state.offset!==offset||attempt===2)throw err;
   }finally{clearTimeout(timer)}
  }
  offset=end;
 }
 status('Vérification de l’APK…');
 const result=await api(path+'/finish',{method:'POST'});
 if(digest)try{sessionStorage.removeItem(key)}catch{}
 return result;
}
async function uploadApk(){
 if(apkUploading||updateSaving)return;const f=$('apkFile').files[0];
 const input=$('apkFile'),button=$('apkUploadButton');
 if(!f){alert('Choisis un APK.');return}
 if(f.size>300*1024*1024){alert('300 Mo maximum.');return}
 apkUploading=true;button.disabled=input.disabled=true;
 const label=button.textContent;
 const status=text=>{button.textContent=text;$('updateStatus').textContent=text};
 try{
  let digest='',result;
  status('Identification de l’APK…');
  if(f.size<=96*1024*1024&&globalThis.crypto?.subtle&&f.arrayBuffer){
   try{
    const hash=await crypto.subtle.digest('SHA-256',await f.arrayBuffer());
    digest=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('');
   }catch{}
  }
  if(digest){
   const found=await api('/v1/admin/app-update/reuse',{method:'POST',body:JSON.stringify({size:f.size,sha256:digest})});
   if(found.reuse!==false)result=found;
  }
  const reused=!!result;
  if(!result)result=await transferApk(f,digest,status);
  if(!result.success||!result.apk_url||result.size_bytes!==f.size||(digest&&result.sha256!==digest))throw Error('APK non conforme. Import interrompu.');
  updateEdited=true;$('updUrl').value=result.apk_url;$('updCode').value=result.version_code;$('updName').value=result.version_name;$('updInternal').checked=true;
  $('updateStatus').textContent=(reused?'APK vérifié, déjà sur le serveur. Aucun envoi nécessaire. ':'APK téléversé et vérifié. ')+result.version_name+' (code '+result.version_code+'). Enregistrez la mise à jour pour publier.';
 }catch(e){
  $('updateStatus').textContent=e instanceof TypeError||e.name==='AbortError'
   ?'Connexion interrompue. Relancez le téléversement avec le même fichier.'
   :e.message;
 }finally{apkUploading=false;input.disabled=button.disabled=false;button.textContent=label}
}
async function loadShareUrl(){try{const d=await api('/v1/share-link');if(!$('shareUrl').dataset.dirty)$('shareUrl').value=d.url}catch(e){$('shareUrlStatus').textContent=e.message}}
async function saveShareUrl(){try{const d=await api('/v1/admin/share-link',{method:'PUT',body:JSON.stringify({url:$('shareUrl').value.trim()})});$('shareUrl').value=d.url;delete $('shareUrl').dataset.dirty;$('shareUrlStatus').textContent='Lien enregistré.'}catch(e){$('shareUrlStatus').textContent=e.message}}
async function saveOrangeIpIndicator(){
 const button=$('orangeIpSave'),toggle=$('orangeIpIndicator'),status=$('orangeIpStatus');
 if(button.disabled)return;button.disabled=true;toggle.disabled=true;
 status.textContent='Enregistrement…';
 try{const result=await api('/v1/admin/app-update/orange-ip-indicator',{method:'POST',body:JSON.stringify({enabled:toggle.checked})});
 toggle.checked=result.enabled;status.textContent=result.enabled?'Indicateur IP Orange activé • enregistré.':'Indicateur IP Orange désactivé • affichage neutre enregistré.';
 }catch(e){status.textContent='Non enregistré : '+e.message}
 finally{button.disabled=false;toggle.disabled=false}
}
let updatePending=false,updateSaving=false,updateEdited=false,orangeEdited=false;
async function loadUpdate(){
 if(updatePending||updateSaving)return;
 updatePending=true;
 if(!updateEdited)$('updateStatus').textContent='Chargement…';
 const seq=++noticeRead;
 try{
  const data=await api('/v1/admin/app-update/overview');
  if(data.update){
   if(seq===noticeRead)renderNotices(data,seq);
   if(!$('shareUrl').dataset.dirty)$('shareUrl').value=data.share_url||APKPURE_URL;
  }
  const u=data.update||data;
  if(!Number.isInteger(u.latest_version_code))throw Error('Réponse de mise à jour invalide.');
  if(!orangeEdited){
   $('orangeIpIndicator').checked=u.orange_ip_indicator_enabled!==false;
   $('orangeIpIndicator').disabled=false;
   $('orangeIpSave').disabled=false;
  }
  if(!updateEdited&&!updateSaving)applyUpdate(u);
 }catch(e){
  if(!updateEdited)$('updateStatus').textContent='Chargement impossible. Réessayez.';
  throw e;
 }finally{updatePending=false}
}
function applyUpdate(u){$('updEnabled').checked=u.enabled;
 $('updMandatory').checked=u.mandatory;$('updInternal').checked=u.download_in_app;$('updCode').value=u.latest_version_code;$('updName').value=u.latest_version_name;$('updUrl').value=u.apk_url||APKPURE_URL;$('updMessage').value=u.message;$('updateStatus').textContent='Dernière modification : '+u.updated_at}
let noticeRead=0,noticePending=null,previewObserver;
const noticeImages=new Map();
function rememberImage(id,promise){
 noticeImages.set(id,promise);
 if(noticeImages.size>6)noticeImages.delete(noticeImages.keys().next().value);
}
function previewNotice(img,seq){
 const id=Number(img.dataset.notice);
 let image=noticeImages.get(id);
 if(!image){
  image=api('/v1/announcements/'+id+'/poster',{priority:'low'}).then(data=>{
   if(!data.poster)throw Error();
   return data.poster;
  });
  rememberImage(id,image);
 }
 image.then(poster=>{
  if(seq===noticeRead)img.src='data:image/png;base64,'+poster;
 }).catch(()=>{
  if(noticeImages.get(id)===image)noticeImages.delete(id);
  img.alt='Aperçu indisponible';
 });
}
function loadNotices(force=false){
 if(!force&&noticePending)return noticePending;
 const seq=++noticeRead;
 const read=api('/v1/announcements?include_home=true').then(data=>{
  if(seq===noticeRead)renderNotices(data,seq);
 }).catch(()=>{if(seq===noticeRead)$('noticeList').textContent='Chargement des annonces impossible.'})
 .finally(()=>{if(noticePending===read)noticePending=null});
 noticePending=read;
 return read;
}
function renderNotices(data,seq){
  const list=$('noticeList');
  const signature=JSON.stringify(data.messages);
  if(list.noticeSignature===signature&&list.querySelector('button:disabled'))return;
  list.noticeSignature=signature;
  previewObserver?.disconnect();
  previewObserver=typeof IntersectionObserver==='function'?new IntersectionObserver(entries=>{
   if(seq!==noticeRead)return;
   for(const e of entries)if(e.isIntersecting){
    previewObserver.unobserve(e.target);
    previewNotice(e.target,seq);
   }
  },{rootMargin:'180px'}):null;
  const active=new Set(data.messages.filter(item=>item.has_poster).map(item=>item.id));
  for(const id of noticeImages.keys())if(!active.has(id))noticeImages.delete(id);
  list.replaceChildren();
  if(!data.messages.length)list.textContent='Aucune annonce en cours.';
  for(const item of data.messages.slice().reverse()){
   const card=document.createElement('article'),title=document.createElement('strong'),body=document.createElement('p'),button=document.createElement('button');
   title.textContent=item.title+(item.show_home?' • Accueil':' • Notification')+(item.has_poster?' • Affiche':'');
   body.textContent=item.message;
   card.append(title,body);
   if(item.has_poster){
    const preview=document.createElement('img');
    preview.alt='Affiche de l’annonce';
    preview.style.cssText='display:block;max-width:100%;max-height:210px;margin:8px auto';
    card.append(preview);
    preview.dataset.notice=item.id;preview.decoding='async';
    if(previewObserver)previewObserver.observe(preview);else previewNotice(preview,seq);
   }
   const again=document.createElement('button');
   again.type=button.type='button';again.textContent='REPUBLIER';
   button.className='danger';button.textContent='RETIRER';
   async function change(repost){
    if(again.disabled||button.disabled)return;
    if(!confirm(repost?'Afficher cette annonce une nouvelle fois à tous, sur le même canal, pendant 7 jours ?':
      'Retirer cette annonce ?'+(item.has_poster?' Son image sera également supprimée du serveur.':'')))return;
    again.disabled=button.disabled=true;
    try{
     $('noticeStatus').textContent=repost?'Republication en cours…':'Retrait en cours…';
     const result=await api('/v1/admin/announcements/'+item.id+(repost?'/republish':''),{method:repost?'POST':'DELETE'});
     const cached=noticeImages.get(item.id);
     noticeImages.delete(item.id);
     if(repost&&result.id&&cached)rememberImage(result.id,cached);
     $('noticeStatus').textContent=repost?'Annonce republiée.':'Annonce retirée.';
    }catch(e){$('noticeStatus').textContent=e.message}
    finally{again.disabled=button.disabled=false;void loadNotices(true)}
   }
   again.onclick=()=>change(true);button.onclick=()=>change(false);
   const actions=document.createElement('div');
   actions.style.cssText='display:flex;gap:8px;flex-wrap:wrap';actions.append(again,button);
   card.append(actions);list.appendChild(card);
  }
}
let pendingNotice,posterData='',posterVersion=0;
function noticeMode(){
 const photo=$('noticePhoto').checked;
 $('noticeMedia').hidden=!photo;
 if(!photo){
  posterVersion++;posterData='';$('noticeFile').value='';
  $('noticePreview').hidden=true;$('noticePreview').removeAttribute('src');
  $('noticeSend').disabled=false;
  if(!$('noticePhoto').disabled)$('noticeStatus').textContent='';
 }
 $('noticeMode').textContent=photo||$('noticeHome').checked?
   'Accueil uniquement, une fois par installation compatible.'+(photo?' Le message est facultatif.':''):
   'Aucune case cochée. Notification Android uniquement.';
}
async function preparePoster(){
 const seq=++posterVersion,file=$('noticeFile').files[0],info=$('noticeStatus'),preview=$('noticePreview');
 posterData='';preview.hidden=true;preview.removeAttribute('src');info.textContent='';
 const send=$('noticeSend');
 send.disabled=false;
 if(!file||!$('noticePhoto').checked)return;
 const formats={jpg:'jpeg',jpeg:'jpeg',jfif:'jpeg',png:'png',webp:'webp',avif:'avif',gif:'gif',bmp:'bmp',heic:'heic',heif:'heif'};
 const type=(!file.type||file.type==='application/octet-stream')?
  'image/'+formats[file.name.split('.').pop().toLowerCase()]:file.type;
 if(!Object.values(formats).some(format=>type==='image/'+format)||!file.size||file.size>20*1024*1024){
  $('noticeFile').value='';info.textContent=file.size>20*1024*1024?'Fichier trop lourd. Maximum 20 Mo.':'Choisissez une photo valide, par exemple JPG, PNG ou WebP.';return;
 }
 send.disabled=true;
 info.textContent='Préparation de l’affiche…';
 try{
  // The admin page allows data: images, but blocks blob: URLs.
  const url=await new Promise((resolve,reject)=>{
   const reader=new FileReader();
   reader.onload=()=>resolve(reader.result);
   reader.onerror=reader.onabort=reject;
   reader.readAsDataURL(file.slice(0,file.size,type));
  });
  if(seq!==posterVersion)return;
  const image=new Image();image.src=url;await image.decode();
  if(seq!==posterVersion)return;
  const w=image.naturalWidth,h=image.naturalHeight,canvas=document.createElement('canvas');
  if(!w||!h||w*h>40000000)throw Error();
  for(let scale=Math.min(1,1600/Math.max(w,h));;scale*=0.8){
   canvas.width=Math.max(1,Math.round(w*scale));canvas.height=Math.max(1,Math.round(h*scale));
   canvas.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);
   const data=canvas.toDataURL('image/png');
   if(data.startsWith('data:image/png;base64,')&&data.length<=800022){
    preview.src=data;await preview.decode();
    if(seq!==posterVersion)return;
    posterData=data.split(',')[1];preview.hidden=false;
    info.textContent='Affiche prête.';break;
   }
   if(Math.max(canvas.width,canvas.height)<320)throw Error();
  }
 }catch{
  if(seq===posterVersion){
   $('noticeFile').value='';preview.removeAttribute('src');
   info.textContent='Image trop grande ou illisible dans ce navigateur. Essayez une version JPG ou PNG de 40 mégapixels maximum.';
  }
 }finally{if(seq===posterVersion)send.disabled=false}
}
function sendNotice(payload,request_id,info,asJson=false){
 return new Promise((resolve,reject)=>{
  const xhr=new XMLHttpRequest();
  const binary=!asJson&&payload.poster?.length>65536;
  const base='/v1/admin/announcements';
  const session=TOKEN;
  xhr.open('POST',binary?base+'/poster':base);
  xhr.responseType='json';
  xhr.timeout=90000;
  xhr.setRequestHeader('X-Admin-Token',session);
  xhr.setRequestHeader('Content-Type',binary?'image/png':'application/json');
  let body;
  if(binary){
   const meta=JSON.stringify({title:payload.title,message:payload.message,request_id});
   xhr.setRequestHeader('X-Notice-Meta',btoa(String.fromCharCode(...new TextEncoder().encode(meta))));
   body=Uint8Array.from(atob(payload.poster),c=>c.charCodeAt(0));
  }else body=JSON.stringify({...payload,request_id});
  let done=false,timer;
  function finish(result,error){
   if(done)return;
   done=true;clearTimeout(timer);
   if(error)reject(error);else resolve(result);
  }
  function valid(data){return Number.isSafeInteger(data?.id)&&data.id>0}
  // A delayed POST response must not hide an already committed announcement.
  async function checkReceipt(){
   if(done||session!==TOKEN)return;
   try{
    const receipt=await api(base+'/receipt/'+request_id,{timeoutMs:8000});
    if(done||session!==TOKEN)return;
    if(valid(receipt)){finish(receipt);return}
   }catch{}
   if(!done&&session===TOKEN)timer=setTimeout(checkReceipt,8000);
  }
  xhr.upload.onprogress=e=>{
   if(!done&&e.lengthComputable)info.textContent='Envoi · '+Math.floor(e.loaded*100/e.total)+' %';
  };
  xhr.upload.onload=()=>{
   if(done)return;
   info.textContent='Publication en cours…';
  };
  xhr.onload=()=>{
   if(xhr.status===200&&valid(xhr.response))return finish(xhr.response);
   const reasons={400:'Requête incorrecte.',401:'Session expirée. Reconnectez-vous.',403:'Publication refusée. Vérifiez votre session.',404:'Service de publication introuvable.',409:'Annonce déjà traitée ou remplacée.',413:'Image trop volumineuse.',415:'Format non accepté.',422:'Image ou texte non valide.',429:'Trop de tentatives. Patientez avant de réessayer.',500:'Erreur interne du serveur.',502:'Service inaccessible.',503:'Service temporairement indisponible.',504:'Le serveur a dépassé le délai de réponse.'};
   const detail=xhr.response?.detail;
   const reason=xhr.status===422&&typeof detail==='string'?detail.slice(0,180):(reasons[xhr.status]||'Réponse inattendue.');
   finish(null,Object.assign(Error(reason+' (HTTP '+xhr.status+')'),{status:xhr.status}));
  };
  xhr.onerror=xhr.onabort=()=>finish(null,Error('Connexion interrompue.'));
  xhr.ontimeout=()=>finish(null,Error('Délai d’envoi dépassé.'));
  xhr.send(body);
  // Some mobile browsers defer upload events until the response arrives.
  if(!done)timer=setTimeout(checkReceipt,5000);
 });
}
async function submitNotice(payload,id,info){
 const session=TOKEN;
 for(let attempt=0;attempt<2;attempt++){
  try{return await sendNotice(payload,id,info,attempt===1)}
  catch(error){
   if(session!==TOKEN)throw Error('Session modifiée. Actualisez le panel.');
   const alternate=attempt===0&&payload.poster?.length>65536;
   if(alternate&&[404,405,415,431].includes(error.status))continue;
   if(error.status>=400&&error.status<500&&error.status!==408)throw error;
   info.textContent='Recherche de l’annonce sur le serveur…';
   let receipt;
   try{receipt=await api('/v1/admin/announcements/receipt/'+id,{timeoutMs:10000})}
   catch{throw Error(error.message+' État inconnu. Réessayez sans modifier l’annonce.')}
   if(Number.isSafeInteger(receipt?.id)&&receipt.id>0)return receipt;
   // One fallback only, with the original key, after an explicit negative receipt.
   if(alternate&&session===TOKEN&&receipt?.id===null&&navigator.onLine!==false){
    info.textContent='Reprise de l’envoi…';
    continue;
   }
   throw Error(error.message+' Réessayez sans modifier l’annonce.');
  }
 }
}
async function publishNotice(){
 const button=$('noticeSend'),info=$('noticeStatus'),t=$('noticeTitle'),m=$('noticeBody');
 if(button.disabled)return;
 const photo=$('noticePhoto').checked,show_home=photo||$('noticeHome').checked;
 const title=t.value.trim()||(photo?'Barka Tunnel':''),message=m.value.trim();
 if(photo&&!posterData){
  if($('noticeFile').files.length)await preparePoster();
  else if(!info.textContent)info.textContent='Choisissez une affiche avant l’envoi.';
  return;
 }
 if(!title||(!message&&!photo)){info.textContent='Saisissez un titre et un message.';return}
 if(!photo&&!confirm((show_home?'Afficher sur l’accueil uniquement':'Envoyer une notification Android')+' à tous les utilisateurs ?\n\n'+title+'\n'+message))return;
 const payload={title,message,show_home,...(photo?{poster:posterData}:{})};
 const fingerprint=JSON.stringify(payload);
 if(pendingNotice?.fingerprint!==fingerprint){
   const request_id=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
   pendingNotice={fingerprint,request_id};
 }
 const fields=[button,t,m,$('noticeHome'),$('noticePhoto'),$('noticeFile')];
 fields.forEach(field=>field.disabled=true);
 info.textContent=photo?'Envoi de l’affiche…':'Publication en cours…';
 try{
   const id=pendingNotice.request_id;
   const result=await submitNotice(payload,id,info);
   if(result.withdrawn){
    pendingNotice=null;
    info.textContent='Cette annonce a déjà été retirée ou remplacée. Vérifiez la liste avant un nouvel envoi.';
    void loadNotices(true);return;
   }
   info.textContent='Annonce publiée. Réception à la prochaine synchronisation.';
   t.value=m.value='';$('noticeHome').checked=$('noticePhoto').checked=false;
   if(photo)rememberImage(result.id,Promise.resolve(payload.poster));
   noticeMode();pendingNotice=null;void loadNotices(true);
 }catch(error){
  info.textContent=error.message||'Envoi interrompu. Vérifiez les annonces en cours.';
  void loadNotices(true);
 }
 finally{fields.forEach(field=>field.disabled=false)}
}
async function saveUpdate(){if(updatePending){toast('Chargement en cours…');return}if(updateSaving||apkUploading)return;const body={download_in_app:$('updInternal').checked,enabled:$('updEnabled').checked,mandatory:$('updMandatory').checked,latest_version_code:Number($('updCode').value||1),latest_version_name:$('updName').value.trim(),apk_url:$('updUrl').value.trim(),message:$('updMessage').value.trim()};updateSaving=true;$('updateStatus').textContent='Enregistrement en cours…';try{const u=await api('/v1/admin/app-update',{method:'POST',body:JSON.stringify(body)});updateEdited=false;$('updUrl').value=u.apk_url||APKPURE_URL;$('updateStatus').innerHTML='<span class="ok">Mise à jour enregistrée • '+esc(u.updated_at)+'</span>'}catch(e){$('updateStatus').innerHTML='<span class="bad">'+esc(e.message)+'</span>'}finally{updateSaving=false}}
async function removeUpdate(){if(updatePending){toast('Chargement en cours…');return}if(updateSaving||apkUploading||!confirm('Retirer la mise à jour ? Les utilisateurs ne recevront plus ce message ni cette notification.'))return;updateSaving=true;$('updateStatus').textContent='Retrait en cours…';try{const u=await api('/v1/admin/app-update',{method:'DELETE'});$('updEnabled').checked=u.enabled;$('updMandatory').checked=u.mandatory;$('updInternal').checked=u.download_in_app;$('updateStatus').innerHTML='<span class="ok">Mise à jour retirée • '+esc(u.updated_at)+'</span>'}catch(e){$('updateStatus').innerHTML='<span class="bad">'+esc(e.message)+'</span>'}finally{updateSaving=false}}

const pricingKeys=['24h','1w','2w','1m','3m','reseller_1m','reseller_2m'];
const pricingLabels={'24h':'24 heures','1w':'1 semaine','2w':'2 semaines','1m':'1 mois','3m':'3 mois'};
let savedPricing=null;
let pricingRevision=null,pricingDirty=false,pricingBusy=false;
const quotaOffers={'30':'reseller_1m','70':'reseller_2m'};
let offerRequest=0,offerRevision=-1,offerTime=0;
function renderOfferPrices(data){
  if(data&&(data.revision<offerRevision||(data.revision===offerRevision&&data.server_time<offerTime)))return;
  if(data){offerRevision=data.revision;offerTime=data.server_time}
  const label=(title,key)=>{
    const amount=data?.prices?.[key];
    return Number.isInteger(amount)&&amount>0?title+' — '+amount.toLocaleString('fr-FR')+' XOF':title;
  };
  for(const option of $('subscriptionPlan').options){
    if(pricingLabels[option.value])option.textContent=label(pricingLabels[option.value],option.value);
  }
  for(const option of $('resellerQuota').options){
    const key=quotaOffers[option.value];
    if(key)option.textContent=label(option.value+' codes / mois',key);
  }
}
async function refreshOfferPrices(){
  const request=++offerRequest, token=TOKEN;
  try{
    const data=await api('/v1/admin/pricing');
    if(request===offerRequest&&TOKEN===token)renderOfferPrices(data);
  }catch(e){
    if(request===offerRequest&&TOKEN===token)renderOfferPrices(null);
  }
}
document.addEventListener('visibilitychange',()=>{
  if(TOKEN&&!document.hidden&&['subscriptions','resellers'].includes(document.querySelector('.page.active')?.dataset.page))void refreshOfferPrices();
});
function renderPricing(data){
  renderOfferPrices(data);
  if(pricingDirty||pricingBusy)return;
  savedPricing=data;pricingRevision=data.revision;
  $('subscriptionPayments').checked=data.subscription_payments_enabled!==false;
  $('resellerPayments').checked=data.reseller_payments_enabled!==false;
  $('subscriptionPayments').disabled=false;$('resellerPayments').disabled=false;$('paymentControlsSave').disabled=false;
  $('paymentControlsStatus').textContent=data.subscription_payments_enabled?'Achats dans l’application : AUTORISÉS':'Achats dans l’application : BLOQUÉS';
  for(const key of pricingKeys){
    const price=$('price-'+key);price.value=(data.base_prices||data.prices)[key];price.disabled=false;
    let box=$('promo-'+key);if(!box){box=document.createElement('div');box.id='promo-'+key;box.className='muted-box';
      box.innerHTML='<label class="switch"><input type="checkbox" class="promo-enabled"> Promotion programmée</label><label>Prix promotionnel — XOF<input class="promo-amount" type="number" min="1" max="10000000" step="1"></label><label>Début (heure locale du navigateur)<input class="promo-start" type="datetime-local"></label><label>Fin (heure locale du navigateur)<input class="promo-end" type="datetime-local"></label>';
      box.addEventListener('input',()=>{pricingDirty=true});const remove=document.createElement('button');remove.type='button';remove.className='secondary';remove.textContent='RETIRER LA PROMOTION';remove.onclick=()=>{if(pricingBusy)return;box.querySelector('.promo-enabled').checked=false;pricingDirty=true;$('pricingStatus').textContent='Promotion retirée du formulaire. Cliquez sur ENREGISTRER pour confirmer.'};box.appendChild(remove);
      const apply=document.createElement('button');apply.type='button';apply.textContent='ENREGISTRER CETTE OFFRE';
      apply.onclick=()=>savePricing(key);box.appendChild(apply);price.parentElement.appendChild(box)}
    const promo=(data.promotions||{})[key];box.querySelector('.promo-enabled').checked=!!promo;
    box.querySelector('.promo-amount').value=promo?.amount||'';
    box.querySelector('.promo-start').value=promo?localDateTime(new Date(promo.starts_at*1000)):'';
    box.querySelector('.promo-end').value=promo?localDateTime(new Date(promo.ends_at*1000)):'';
  }
  $('pricingSave').disabled=false;
  $('pricingStatus').textContent='Tarifs actuels en XOF. Modifiez puis enregistrez.';
}
async function savePaymentControls(){
  if(pricingBusy||pricingRevision===null)return;
  pricingBusy=true;$('paymentControlsSave').disabled=true;
  $('subscriptionPayments').disabled=true;$('resellerPayments').disabled=true;
  try{
    const data=await api('/v1/admin/pricing',{method:'PUT',body:JSON.stringify({revision:pricingRevision,prices:savedPricing.base_prices,promotions:savedPricing.promotions,subscription_payments_enabled:$('subscriptionPayments').checked,reseller_payments_enabled:$('resellerPayments').checked})});
    savedPricing=data;pricingRevision=data.revision;
    $('paymentControlsStatus').textContent=data.subscription_payments_enabled?'Achats dans l’application : AUTORISÉS':'Achats dans l’application : BLOQUÉS';
  }catch(e){$('paymentControlsStatus').textContent=e.message}
  finally{pricingBusy=false;$('paymentControlsSave').disabled=false;$('subscriptionPayments').disabled=false;$('resellerPayments').disabled=false}
}
let gatewayBusy=false,gatewayDirty=false;
async function loadGateway(){if(gatewayBusy||gatewayDirty)return;const d=await api('/v1/admin/payment-gateway');if(gatewayBusy||gatewayDirty)return;$('paymentGateway').value=d.provider;$('paymentGateway').disabled=false;$('gatewaySave').disabled=false;$('gatewayStatus').textContent='Actif : '+d.provider+(d.alphapay_ready?'':' • AlphaPay non configuré');}
async function saveGateway(){if(gatewayBusy)return;const provider=$('paymentGateway').value;if(!confirm('Appliquer cette passerelle aux nouveaux paiements ?'))return;gatewayBusy=true;$('gatewaySave').disabled=true;$('paymentGateway').disabled=true;try{const d=await api('/v1/admin/payment-gateway',{method:'PUT',body:JSON.stringify({provider})});$('paymentGateway').value=d.provider;gatewayDirty=false;$('gatewayStatus').textContent='Passerelle enregistrée : '+d.provider;}catch(e){$('gatewayStatus').textContent=e.message}finally{gatewayBusy=false;$('gatewaySave').disabled=false;$('paymentGateway').disabled=false;}}
async function loadPricing(){
 await Promise.all([api('/v1/admin/pricing').then(renderPricing),loadGateway().catch(e=>{$('gatewayStatus').textContent=e.message})])
}
async function reloadPricing(){if(pricingBusy)return;if(pricingDirty&&!confirm('Abandonner les modifications non enregistrées ?'))return;pricingDirty=false;try{await loadPricing()}catch(e){$('pricingStatus').textContent=e.message}}
function promotionTimestamp(field,saved){
  if(saved!=null && field.value===localDateTime(new Date(saved*1000)))return saved;
  return Date.parse(field.value)/1000;
}
async function savePricing(onlyKey=null){
  if(pricingBusy||pricingRevision===null)return;
  const keys=onlyKey?[onlyKey]:pricingKeys;
  const prices={...savedPricing.base_prices},promotions={...savedPricing.promotions};
  for(const key of keys){
    const price=$('price-'+key), box=$('promo-'+key);
    const label=price.labels[0].textContent;
    const invalid=(field,message)=>{ $('pricingStatus').textContent=label+' — '+message;field.focus(); };
    prices[key]=Number(price.value);
    if(!Number.isInteger(prices[key])||prices[key]<1||prices[key]>10000000){
      invalid(price,'Entrez un tarif entier entre 1 et 10 000 000 XOF.');return;
    }
    if(!box.querySelector('.promo-enabled').checked){delete promotions[key];continue;}
    const amountField=box.querySelector('.promo-amount'), start=box.querySelector('.promo-start'), end=box.querySelector('.promo-end');
    const amount=Number(amountField.value), previous=savedPricing.promotions?.[key];
    const starts_at=promotionTimestamp(start,previous?.starts_at),ends_at=promotionTimestamp(end,previous?.ends_at);
    if(!Number.isInteger(amount)||amount<1||amount>=prices[key]){invalid(amountField,'Le prix promotionnel doit être compris entre 1 et '+(prices[key]-1)+' XOF.');return;}
    if(!Number.isInteger(starts_at)||starts_at<0){invalid(start,'Renseignez la date de début.');return;}
    if(!Number.isInteger(ends_at)||ends_at<=starts_at){invalid(end,'La fin doit être postérieure au début.');return;}
    promotions[key]={amount,starts_at,ends_at};
  }
  pricingBusy=true;$('subscriptionPayments').disabled=true;$('resellerPayments').disabled=true;document.querySelectorAll('[id^="promo-"] input').forEach(el=>el.disabled=true);$('pricingSave').disabled=true;for(const key of pricingKeys)$('price-'+key).disabled=true;
  try{const data=await api('/v1/admin/pricing',{method:'PUT',body:JSON.stringify({revision:pricingRevision,prices,promotions,subscription_payments_enabled:onlyKey?savedPricing.subscription_payments_enabled:$('subscriptionPayments').checked,reseller_payments_enabled:onlyKey?savedPricing.reseller_payments_enabled:$('resellerPayments').checked})});pricingBusy=false;
    if(onlyKey){++offerRequest;renderOfferPrices(data);savedPricing=data;pricingRevision=data.revision;$('pricingStatus').textContent='Offre enregistrée. Les autres champs du formulaire sont conservés.'}
    else{pricingDirty=false;renderPricing(data);$('pricingStatus').textContent='Tarifs enregistrés. Synchronisation automatique dans l’application.'}}
  catch(e){$('pricingStatus').textContent=e.message}
  finally{pricingBusy=false;$('subscriptionPayments').disabled=false;$('resellerPayments').disabled=false;document.querySelectorAll('[id^="promo-"] input').forEach(el=>el.disabled=false);$('pricingSave').disabled=false;for(const key of pricingKeys)$('price-'+key).disabled=false}
}

$('resellerExpiry').value=localDateTime().slice(0,10)+'T00:00';

document.querySelector('.page[data-page="update"]').addEventListener('input',e=>{
 if(e.target.id.startsWith('upd')){
  updateEdited=true;
  if(updatePending)$('updateStatus').textContent='Modifications non enregistrées.';
 }
 if(e.target.id==='orangeIpIndicator')orangeEdited=true;
});
if(TOKEN){$('loginCard').classList.add('hidden');$('app').classList.remove('hidden');restorePanelView();
 if(document.querySelector('.page.active')?.dataset.page==='dashboard')refreshAll().catch(()=>logout());
 else void refreshSuggestionBadge().catch(()=>{})}
setInterval(()=>{if(TOKEN&&!loginBusy&&!document.hidden)refreshSuggestionBadge().catch(()=>{})},15000);
function syncVisiblePanel(returning=false){
 if(!TOKEN||document.hidden||$('app').classList.contains('hidden')||dashboardRefreshing||pricingBusy||vpnBusy)return;
 const page=document.querySelector('.page.active')?.dataset.page;
 if(page==='update'&&(updatePending||updateSaving||apkUploading||$('noticeSend').disabled))return;
 if(!page||page==='suggestions'||(page==='vpn'&&!returning))return;
 if(returning&&['subscriptions','codes','redeem'].includes(page))return;
 if(page==='resellers'&&selectedResellerId)return;
 if(document.activeElement?.matches('input,textarea,select,[contenteditable=true]'))return;
 void loadPanelSection(page,true);
}
document.addEventListener('visibilitychange',()=>syncVisiblePanel(true));
setInterval(()=>syncVisiblePanel(),30000);

// Submit after typing settles, once per edited value; cap automatic attempts.
let loginBusy=false,autoLoginTimer=null,autoLoginLast='',autoLoginAttempts=[];
function scheduleAutoLogin(event){
  clearTimeout(autoLoginTimer);
  if(event?.isComposing||document.hidden||!$('app').classList.contains('hidden'))return;
  const fields=["adminToken"].map(id=>$(id));
  if(fields.some(field=>!field.value.trim()))return;
  const signature=JSON.stringify(fields.map(field=>field.value));
  autoLoginAttempts=autoLoginAttempts.filter(time=>Date.now()-time<300000);
  if(loginBusy||signature===autoLoginLast||autoLoginAttempts.length>=3)return;
  autoLoginTimer=setTimeout(()=>{
    if(!document.hidden&&!loginBusy&&signature!==autoLoginLast&&signature===JSON.stringify(fields.map(field=>field.value))&&$('app').classList.contains('hidden')){
      autoLoginLast=signature;autoLoginAttempts.push(Date.now());login();
    }
  },1800);
}
["adminToken"].forEach(id=>{
  ['input','change','compositionend'].forEach(event=>$(id).addEventListener(event,scheduleAutoLogin));
  $(id).addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.isComposing){event.preventDefault();login()}});
});
window.addEventListener('pageshow',scheduleAutoLogin);
// Some password managers change values without emitting input/change events.
let observedLoginValues='';
setInterval(()=>{
  if(document.hidden||!$('app').classList.contains('hidden'))return;
  const signature=JSON.stringify(["adminToken"].map(id=>$(id).value));
  if(signature!==observedLoginValues){observedLoginValues=signature;scheduleAutoLogin()}
},500);

</script>
<script>
// Decorative SVG icons: labels remain readable without color or images.
(function(){
 const paths={signal:'M3 20v-3m6 3v-7m6 7V9m6 11V4',receipt:'M5 3h14v18l-3-2-4 2-4-2-3 2zM8 8h8M8 12h8',list:'M8 5h13M8 12h13M8 19h13M3 5h1M3 12h1M3 19h1',key:'M14 10a5 5 0 1 1-4-4M10 10 3 17v4h4v-3h3l4-4',server:'M3 3h18v7H3zM3 14h18v7H3zM6 6h1M6 17h1',people:'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M16 3a4 4 0 0 1 0 8M22 21v-2a4 4 0 0 0-3-3.87M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0',shield:'m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6l8-3m-4 9 3 3 5-6',clock:'M12 8v4l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',card:'M3 5h18v14H3zM3 10h18M7 15h3',gift:'M3 8h18v4H3zM5 12v9h14v-9M12 8v13M12 8H8a3 3 0 1 1 3-3l1 3m0 0h4a3 3 0 1 0-3-3l-1 3',up:'M12 16V3m-5 5 5-5 5 5M4 15v6h16v-6',check:'m5 12 4 4L19 6',chat:'M3 3h18v14H8l-5 4zM7 7h10M7 11h7'};
 function choose(text){const t=text.toLowerCase();
 if(/ligne|connexions uniques/.test(t))return ['signal','#15803d','#ecfdf3'];
 if(/paiements confirm/.test(t))return ['receipt','#0f766e','#f0fdfa'];
 if(/services actifs/.test(t))return ['server','#475569','#f1f5f9'];
 if(/utilisations redeem|actifs \/ utilisés/.test(t))return ['check','#15803d','#ecfdf3'];
 if(/total des codes/.test(t))return ['list','#1d4ed8','#eff6ff'];
 if(/codes disponibles/.test(t))return ['key','#7c3aed','#f5f3ff'];
 if(/expir|désactiv|supprim/.test(t))return ['clock','#be123c','#fff1f2'];if(/ligne|vpn|services/.test(t))return ['shield','#15803d','#ecfdf3'];if(/paiement|abonnement/.test(t))return ['card','#7c3aed','#f5f3ff'];if(/redeem|codes|création/.test(t))return ['gift','#b45309','#fffbeb'];if(/essai|test/.test(t))return ['clock','#0369a1','#f0f9ff'];if(/apk|mise à jour/.test(t))return ['up','#1d4ed8','#eff6ff'];if(/support|récent/.test(t))return ['chat','#0f766e','#f0fdfa'];return ['people','#1d4ed8','#eff6ff']}
 function decorate(){document.querySelectorAll('.page[data-page="dashboard"] .stat,.page[data-page="dashboard"] .quick,.page[data-page="dashboard"] .title').forEach(el=>{if(el.querySelector(':scope > .category-icon'))return;const label=(el.classList.contains('quick')?el.querySelector('b'):el.querySelector('span'))?.textContent||el.textContent;const [kind,color,bg]=choose(label);const icon=document.createElement('i');icon.className='category-icon';icon.setAttribute('aria-hidden','true');icon.style.color=color;icon.style.backgroundColor=bg;icon.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[kind]+'"/></svg>';el.prepend(icon)})}
 decorate();let queued=false;new MutationObserver(()=>{if(queued)return;queued=true;queueMicrotask(()=>{queued=false;decorate()})}).observe(document.querySelector('.content'),{childList:true,subtree:true});
})();

</script></body></html>"""
