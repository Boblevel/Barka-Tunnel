from __future__ import annotations


RESELLER_PANEL_HTML = r"""<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
  <meta name="theme-color" content="#0f172a">
  <title>Barka Tunnel — Revendeur</title>
<link rel="manifest" href="/reseller/manifest.webmanifest">
<link rel="apple-touch-icon" href="/reseller/icon-192.png">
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
  if('serviceWorker' in navigator)navigator.serviceWorker.register('/reseller/sw.js',{scope:'/reseller'}).catch(()=>{});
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
    :root{--blue:#126ee8;--blue2:#0b60d1;--navy:#0f172a;--navy2:#182235;--muted:#667085;--line:#e2e8f0;--bg:#f4f7fb;--surface:#fff;--bad:#dc2626;--ok:#16a34a;--warn:#d97706;--shadow:0 12px 35px rgba(15,23,42,.08)}
    *{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--navy)}button,input,select{font:inherit}.hidden{display:none!important}.mobile-only{display:none}.desktop-only{display:inline-flex}
    .login-page{min-height:100vh;display:grid;place-items:center;padding:24px;background:radial-gradient(circle at top right,#dbeafe 0,transparent 35%),linear-gradient(135deg,#f8fbff,#eef4ff)}.login-card{width:min(450px,100%);background:#fff;border:1px solid var(--line);border-radius:28px;padding:28px;box-shadow:0 24px 70px rgba(15,23,42,.12)}
    .brand-lockup{display:flex;align-items:center;gap:13px;margin-bottom:24px}.brand-mark{width:48px;height:48px;border-radius:16px;display:grid;place-items:center;background:#fff;box-shadow:0 10px 24px rgba(18,110,232,.18);border:1px solid #dbeafe;overflow:hidden}.brand-mark svg{width:88%;height:88%;display:block}.brand-lockup h1{font-size:21px;margin:0}.brand-lockup p{margin:3px 0 0;color:var(--muted);font-size:13px}
    .app-shell{min-height:100vh;display:grid;grid-template-columns:255px minmax(0,1fr)}.sidebar{position:sticky;top:0;height:100vh;height:100dvh;overflow-y:auto;background:linear-gradient(180deg,#0d1729,#111d31);color:#fff;padding:18px 14px;display:flex;flex-direction:column;z-index:30}.side-brand{display:flex;align-items:center;gap:11px;padding:8px 8px 20px;border-bottom:1px solid rgba(255,255,255,.08);margin-bottom:14px}.side-brand .brand-mark{width:40px;height:40px;border-radius:13px}.side-brand strong{display:block}.side-brand span{display:block;color:#9fb0c9;font-size:11px;margin-top:2px}.nav-label{color:#72839f;font-size:10px;font-weight:800;letter-spacing:.12em;padding:11px 10px 7px;text-transform:uppercase}.nav{display:grid;gap:5px}.nav button{width:100%;display:flex;align-items:center;gap:11px;border:0;background:transparent;color:#b9c5d7;padding:11px 12px;border-radius:12px;text-align:left;font-weight:750;cursor:pointer}.nav button:hover{background:rgba(255,255,255,.07);color:#fff}.nav button.active{background:linear-gradient(90deg,rgba(18,110,232,.28),rgba(18,110,232,.12));color:#fff;box-shadow:inset 3px 0 0 #4da0ff}.nav-icon{width:24px;text-align:center;font-size:16px}.side-footer{margin-top:auto;padding:12px 8px;border-top:1px solid rgba(255,255,255,.08)}.side-footer .small{color:#7f91ac}
    .main{min-width:0}.topbar{height:72px;position:sticky;top:0;z-index:20;background:rgba(244,247,251,.92);backdrop-filter:blur(16px);border-bottom:1px solid rgba(226,232,240,.85);display:flex;align-items:center;justify-content:space-between;padding:0 28px;gap:12px}.topbar-main{display:flex;align-items:center;gap:10px;min-width:0;flex:1}.topbar-copy{min-width:0}.topbar h2{font-size:19px;margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.topbar p{font-size:12px;color:var(--muted);margin:2px 0 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.top-actions{display:flex;align-items:center;gap:8px;flex:0 0 auto}.content{padding:24px 28px 40px;max-width:1440px;margin:auto}.page{display:none}.page.active{display:block}.page-head{display:flex;justify-content:space-between;gap:18px;align-items:flex-start;margin-bottom:18px}.page-head h1{font-size:25px;margin:0 0 5px}.page-head p{color:var(--muted);margin:0;font-size:13px}
    .card{background:var(--surface);border:1px solid var(--line);border-radius:20px;padding:20px;margin-bottom:18px;box-shadow:var(--shadow)}.title{font-weight:850;font-size:18px;margin-bottom:12px;color:var(--blue2)}.small{font-size:11px;color:var(--muted)}.section-note{color:var(--muted);font-size:12px;margin:-5px 0 14px}.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.stat{border:1px solid var(--line);border-radius:17px;padding:16px;background:#fbfdff;min-width:0}.stat b{display:block;font-size:26px;line-height:1;color:var(--navy);margin-bottom:8px}.stat span{font-size:12px;color:var(--muted);font-weight:700}.stat.expired-stat{background:#fff1f2;border-color:#fecdd3}.stat.expired-stat b,.stat.expired-stat span{color:#b91c1c}.two-col{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(280px,.75fr);gap:18px}.quick-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.quick{border:1px solid var(--line);border-radius:16px;padding:15px;background:#fbfdff}.quick b{display:block;margin-bottom:4px}.quick span{display:block;font-size:12px;color:var(--muted);min-height:34px}.quick button{margin-top:12px;width:100%}
    label{display:block;font-size:12px;font-weight:750;margin:10px 0 6px;color:#344054}input,select{width:100%;border:1px solid #cfd7e6;border-radius:12px;padding:11px 12px;background:#fff;color:#111827;outline:none;transition:.18s}input:focus,select:focus{border-color:#69a7f5;box-shadow:0 0 0 4px rgba(18,110,232,.09)}button{border:0;border-radius:12px;padding:11px 14px;background:var(--blue);color:#fff;font-weight:800;font-size:13px;cursor:pointer;transition:.18s}button:hover{filter:brightness(.98);transform:translateY(-1px)}button.secondary{background:#eef4ff;color:#0b60d1}button.ghost{background:#fff;color:#344054;border:1px solid var(--line)}button.danger{background:#fff1f2;color:#be123c;border:1px solid #fecdd3}.icon-btn{width:40px;height:40px;padding:0;display:grid;place-items:center}.row{display:flex;gap:10px;align-items:center}.row>*{flex:1}.status{font-size:13px;margin:10px 0;padding:11px 12px;border-radius:12px;background:#f2f4f7}.ok{color:var(--ok)}.bad{color:var(--bad)}.result{margin-top:14px;padding:14px;border:1px solid #86efac;background:#f0fdf4;border-radius:14px}.code{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-weight:850;letter-spacing:.3px;overflow-wrap:anywhere}.code-row{border-top:1px solid #eef1f6;padding:11px 0}.code-row.expired{background:#fff1f2;border:1px solid #fecdd3;border-radius:14px;margin:8px 0;padding:11px}.expired-label{color:#b91c1c;font-weight:900}.code-actions{display:flex;gap:7px;justify-content:flex-end;flex:0 0 auto}.code-actions button{flex:0 0 auto;padding:8px 10px}.filterbar{display:flex;gap:10px;align-items:center;margin:12px 0}.filterbar input{flex:1}.filterbar select{max-width:200px}.account-card{display:flex;align-items:center;justify-content:space-between;gap:18px}.account-name{font-size:21px;font-weight:850}.account-expiry{background:#eef4ff;color:#0b60d1;border-radius:14px;padding:12px 14px;text-align:right}.account-expiry b{display:block;font-size:13px}.account-expiry span{font-size:12px}.overlay{display:none}
    @media(max-width:980px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.quick-grid{grid-template-columns:1fr}.two-col{grid-template-columns:1fr}}
    @media(max-width:760px){.mobile-only{display:grid}.desktop-only{display:none!important}.app-shell{display:block}.sidebar{position:fixed;left:0;top:0;width:min(285px,86vw);transform:translateX(-105%);transition:transform .22s ease}.app-shell.menu-open .sidebar{transform:translateX(0)}.overlay{display:block;position:fixed;inset:0;background:rgba(15,23,42,.46);z-index:25;opacity:0;pointer-events:none;transition:opacity .22s}.app-shell.menu-open .overlay{opacity:1;pointer-events:auto}.topbar{padding:0 14px;height:66px}.content{padding:18px 14px 34px}.page-head h1{font-size:22px}.account-card{align-items:flex-start;flex-direction:column}.account-expiry{width:100%;text-align:left}.row.mobile-stack{align-items:flex-start;flex-direction:column}.row.mobile-stack>*{width:100%}.code-actions{width:100%;justify-content:flex-end}.filterbar{align-items:stretch;flex-direction:column}.filterbar select{max-width:none}.top-actions .ghost:not(.icon-btn){display:none}.login-page{padding:max(18px,env(safe-area-inset-top)) 14px max(18px,env(safe-area-inset-bottom))}.login-card{padding:22px}.content{padding-bottom:max(34px,env(safe-area-inset-bottom))}}
    @media(max-width:430px){.grid{grid-template-columns:1fr 1fr}.stat{padding:14px}.stat b{font-size:23px}.page-head{display:block}.card{padding:16px;border-radius:18px}.code-actions button{width:100%}}
  .code-row.in-use{background:#f0fdf4;border:1px solid #bbf7d0;border-radius:14px;margin:8px 0;padding:11px}.code-row.in-use .code,.code-row.in-use .small{color:#166534}.code-row.expired .code,.code-row.expired .small{color:#b91c1c}.code-actions{flex-wrap:wrap}.credentials-grid{display:grid;gap:10px}.credential-line{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:12px;background:white;border-radius:12px}.credential-line>div{min-width:0;overflow-wrap:anywhere}.credential-line button{flex-shrink:0}.audit-line{border-top:1px solid var(--line);padding:10px 0;overflow-wrap:anywhere}.bulk-action{margin-bottom:12px}
.quota-box{display:flex;align-items:center;gap:16px;padding:14px 20px;background:var(--card,#fff);border-radius:16px;margin:12px 0;color:#64748b}.quota-box.active{color:#15803d}.quota-box.empty{color:#b91c1c}.quota-ring{width:76px;height:76px;flex-shrink:0}.quota-ring circle{fill:none;stroke-width:7}.quota-ring .track{stroke:#e5e7eb}.quota-ring .value{stroke:currentColor;stroke-linecap:round;transform:rotate(-90deg);transform-origin:50% 50%;transition:stroke-dashoffset .5s ease,stroke .3s}.quota-ring text{fill:currentColor;font-size:20px;font-weight:700;text-anchor:middle;dominant-baseline:central}@media(prefers-reduced-motion:reduce){.quota-ring .value{transition:none}}.category-icon{display:inline-flex!important;align-items:center;justify-content:center;width:36px;height:36px;border-radius:11px;margin:0 10px 10px 0;vertical-align:middle;flex-shrink:0}.category-icon svg{width:22px;height:22px}.title>.category-icon{margin-bottom:0}.stat,.quick{overflow-wrap:anywhere}.entity-index{display:grid;gap:8px}.entity-row{display:flex;align-items:center;gap:12px;width:100%;text-align:left;background:#fff;color:#111827;border:1px solid #dfe5ef;padding:14px}.entity-row strong{flex:1;min-width:0;overflow-wrap:anywhere}.entity-row span{font-size:12px;color:#667085}.entity-row span:last-child{font-size:24px;color:#126ee8}.entity-editor{max-width:900px;margin-inline:auto}.services.entity-editor{grid-template-columns:minmax(0,1fr)}.entity-back{margin-block:12px}.entity-mode>.two-col{display:none}.entity-mode .filterbar,.entity-mode #resellerTotal,.entity-mode #resellerDeleteFiltered{display:none}.entity-mode .reseller-card>summary{cursor:default;font-size:20px}.entity-mode .reseller-body .code-actions{flex-wrap:wrap;justify-content:flex-start}.entity-mode .reseller-body{overflow-wrap:anywhere}.entity-mode #resellerDetails{margin-top:20px}.entity-mode .reseller-card{max-width:900px;margin-inline:auto}[hidden]{display:none!important}@media(max-width:480px){.entity-row{flex-wrap:wrap}.entity-row strong{flex-basis:70%}.entity-row span:nth-child(2){order:3;flex-basis:100%}.entity-mode .code-actions button{flex:1 1 140px}.entity-mode .reseller-card>summary{font-size:17px}}@media(min-width:1200px){.content{max-width:1440px;margin-inline:auto}}
</style>
</head>
<body>
  <section id="loginCard" class="login-page">
    <div class="login-card">
      <div class="brand-lockup"><div class="brand-mark"><svg viewBox="0 0 72 72" role="img" aria-label="Logo Barka Tunnel"><path d="M62 9C47 0 24 2 11 16C-1 29 1 50 15 62C29 74 51 70 63 56" fill="none" stroke="#126ee8" stroke-width="5" stroke-linecap="round"/><path d="M22 16V58M22 16H40C51 16 57 22 57 30C57 36 52 40 47 41C54 42 59 47 59 54C59 63 51 67 40 67H22" fill="none" stroke="#111827" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg></div><div><h1>Barka Tunnel</h1><p>panel revendeur revendeur sécurisé</p></div></div>
      <div class="title">Connexion revendeur</div><div class="section-note">Utilisez les coordonnées remises par l'administrateur.</div>
      <label>Nom d'utilisateur</label><input id="username" autocomplete="username" maxlength="200">
      <label>Mot de passe</label><input id="password" type="password" autocomplete="current-password" maxlength="200">
      <div style="height:14px"></div><button style="width:100%" onclick="login()">SE CONNECTER</button><div id="loginStatus"></div>
    </div>
  </section>

  <div id="app" class="app-shell hidden">
    <aside class="sidebar">
      <div class="side-brand"><div class="brand-mark"><svg viewBox="0 0 72 72" role="img" aria-label="Logo Barka Tunnel"><path d="M62 9C47 0 24 2 11 16C-1 29 1 50 15 62C29 74 51 70 63 56" fill="none" stroke="#126ee8" stroke-width="5" stroke-linecap="round"/><path d="M22 16V58M22 16H40C51 16 57 22 57 30C57 36 52 40 47 41C54 42 59 47 59 54C59 63 51 67 40 67H22" fill="none" stroke="#111827" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg></div><div><strong>Barka Tunnel</strong><span>Panel revendeur</span></div></div>
      <div class="nav-label">Navigation</div>
      <nav class="nav">
        <button class="active" data-page="dashboard" onclick="showPage('dashboard',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg></span>Tableau de bord</button>
        <button data-page="subscription" onclick="showPage('subscription',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><rect x="2" y="4" width="20" height="16" rx="3"/><path d="M2 9h20M6 15h4"/></svg></span>ABONNEMENTS</button>
        <button data-page="test" onclick="showPage('test',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M9 2h6M12 2v3m6 1 2-2"/></svg></span>ESSAI GRATUITS</button>
        <button data-page="codes" onclick="showPage('codes',this)"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="M3 8h18v4H3zM5 12v9h14v-9M12 8v13M12 8H7.5A2.5 2.5 0 1 1 10 5.5L12 8Zm0 0h4.5A2.5 2.5 0 1 0 14 5.5L12 8Z"/></svg></span>Mes codes</button>
      </nav>
      <div class="nav-label">Compte</div>
      <nav class="nav"><button onclick="refreshAll()"><span class="nav-icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="M20 7v5h-5M4 17v-5h5M6 6a8 8 0 0 1 13 3M18 18A8 8 0 0 1 5 15"/></svg></span>Actualiser les données</button></nav>
      <div class="side-footer"><div id="installPanel" hidden style="margin-bottom:8px">
<button id="installButton" type="button" style="width:100%;background:#126ee8;color:#fff">Installer le panel</button>
<p id="installHint" hidden role="status" style="color:white;line-height:1.45;font-size:13px">Dans Chrome, ouvrez ⋮ puis « Ajouter à l’écran d’accueil » ou « Installer l’application ». Sur iPhone, utilisez Partager puis « Sur l’écran d’accueil ».</p>
</div><button class="ghost" style="width:100%" onclick="logout()">Se déconnecter</button><div class="small" style="margin-top:10px;text-align:center">Permissions revendeur limitées</div></div>
    </aside>
    <div class="overlay" onclick="toggleMenu(false)"></div>

    <main class="main">
      <header class="topbar"><div class="topbar-main"><button class="icon-btn secondary mobile-only" onclick="toggleMenu()" aria-label="Ouvrir le menu"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="M4 6h16M4 12h16M4 18h16"/></svg></button><div class="topbar-copy"><h2 id="topTitle">Tableau de bord</h2><p id="topSubtitle">Vue générale de votre activité</p></div></div><div class="top-actions"><button class="icon-btn ghost" onclick="refreshAll()" aria-label="Actualiser"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" style="display:block;margin:auto"><path d="M20 7v5h-5M4 17v-5h5M6 6a8 8 0 0 1 13 3M18 18A8 8 0 0 1 5 15"/></svg></button><button class="ghost desktop-only" onclick="logout()">SE DÉCONNECTER</button></div></header><div id="quotaBox" class="quota-box" role="status" aria-live="polite"><svg class="quota-ring" viewBox="0 0 80 80" aria-hidden="true"><circle class="track" cx="40" cy="40" r="33"/><circle id="quotaArc" class="value" cx="40" cy="40" r="33" stroke-dasharray="207.35" stroke-dashoffset="207.35"/><text id="quotaNumber" x="40" y="40">…</text></svg><div><b id="quotaText">Chargement du quota…</b><div id="quotaPeriod" class="small"></div><div id="quotaHelp" class="small"></div><div class="small">Toutes durées au choix • Tests hors quota</div></div></div>
      <div class="content">
        <section class="page active" data-page="dashboard">

          <section class="card account-card"><div><div class="small">COMPTE REVENDEUR</div><div class="account-name" id="accountName">—</div></div><div class="account-expiry"><b>EXPIRATION DU PANEL REVENDEUR</b><span id="accountExpiry">—</span></div></section>
          <div class="small" id="syncState" role="status"></div><div id="stats" class="grid"><div class="stat"><b>—</b><span>Chargement…</span></div></div>
          <div style="height:18px"></div>
          <section class="card"><div class="title">ACTIONS RAPIDES</div><div class="quick-grid"><div class="quick"><b>ABONNEMENTS</b><span>Créer un code individuel selon la durée choisie.</span><button onclick="showPage('subscription')">GÉNÉRER</button></div><div class="quick"><b>ESSAI GRATUITS</b><span>Créer un test individuel de 2, 3 ou 6 heures.</span><button onclick="showPage('test')">CRÉER UN TEST</button></div><div class="quick"><b>CONSULTER MES CODES</b><span>Rechercher, filtrer et supprimer uniquement vos propres codes.</span><button class="secondary" onclick="showPage('codes')">VOIR MES CODES</button></div></div></section>
          <section class="card"><button class="danger" onclick="resetStats()">RÉINITIALISER LES STATISTIQUES</button><div id="statsResetInfo" class="small"></div></section>
          <section class="card"><div class="row mobile-stack"><div><div class="title" style="margin:0">CODES RÉCENTS</div><div class="small">Vos cinq dernières créations.</div></div><button class="ghost" onclick="showPage('codes')">TOUT AFFICHER</button></div><div id="recentCodes"><div class="status">Chargement…</div></div></section>
        </section>

        <section class="page" data-page="subscription">
          <div class="page-head"><div><h1>Générer un abonnement</h1><p>Un code individuel utilisable par un seul utilisateur.</p></div></div>
          <div class="two-col"><section class="card"><div class="title">Code d'abonnement</div><label>Durée</label><select id="plan"><option value="1w">1 SEMAINE</option><option value="2w">2 SEMAINES</option><option value="1m">1 MOIS</option></select><div style="height:12px"></div><button id="generateSubscriptionButton" onclick="generateSubscription()">GÉNÉRER LE CODE</button><div id="subscriptionResult" class="hidden"></div></section><section class="card"><div class="title">Autorisation</div><div class="status">Cette page crée uniquement un abonnement individuel parmi les trois durées autorisées. Aucun autre réglage n'est accessible.</div></section></div>
        </section>

        <section class="page" data-page="test">
          <div class="page-head"><div><h1>Générer un test</h1><p>Un code d'essai individuel de 2, 3 ou 6 heures.</p></div></div>
          <div class="two-col"><section class="card"><div class="title">Test individuel</div><div class="status">Utilisation : <b>un seul utilisateur</b></div><label for="testHours">Durée du test</label><select id="testHours"><option value="2">2 HEURES</option><option value="3">3 HEURES</option><option value="6">6 HEURES</option></select><div style="height:12px"></div><button id="generateTestButton" onclick="generateTest()">GÉNÉRER LE TEST</button><div id="testResult" class="hidden"></div></section><section class="card"><div class="title">Autorisation</div><div class="status">Seules les durées de 2, 3 et 6 heures sont autorisées. Les réglages administrateur restent inaccessibles.</div></section></div>
        </section>

        <section class="page" data-page="codes">
          <div class="page-head"><div><h1>Mes codes</h1><p>Uniquement les codes générés depuis votre propre panel revendeur.</p></div></div>
          <section class="card"><div class="row mobile-stack"><div><div class="title" style="margin:0">Liste des codes</div><div class="small">Les codes arrivés à zéro apparaissent entièrement en rouge avec le statut EXPIRÉ.</div></div><button class="ghost" onclick="loadCodesAndStats()">ACTUALISER</button></div><div class="filterbar"><input id="codeSearch" placeholder="Rechercher un code, une durée ou un statut…" oninput="renderCodes()"><select id="codeStatus" onchange="renderCodes()"><option value="">Tous les statuts</option><option value="issued">Disponibles</option><option value="redeemed">Actifs / utilisés</option><option value="expired">Expirés</option><option value="revoked">Gelés</option></select></div><button id="codeDeleteFiltered" class="danger bulk-action hidden" onclick="deleteFiltered('subscription')">SUPPRIMER LES CODES FILTRÉS</button><p id="codeDeleteInfo" class="small hidden">Supprime les codes correspondant au filtre et retire leur temps restant. Une confirmation est demandée. La suppression ne libère pas le quota avant expiration.</p><div id="codeCount" class="small"></div><div id="codes"><div class="status">Chargement…</div></div></section>
        </section>
      </div>
    </main>
  </div>

<script>
function creationDate(v){if(!v)return '—';const d=new Date(v);if(Number.isNaN(d.getTime()))return '—';return '<span style="display:inline-block;vertical-align:top">'+d.toLocaleDateString('fr-FR',{timeZone:'Africa/Ouagadougou'})+'<br>'+d.toLocaleTimeString('fr-FR',{timeZone:'Africa/Ouagadougou',hour12:false})+'</span>'}

const IS_RESELLER=true;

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
let listView='',codeGeneration=0, accountGeneration=0, loadingCodes=false, lastOverview=0;
document.addEventListener('DOMContentLoaded',()=>watchList('code'));
function reloadList(){return loadCodesAndStats()}
function syncReseller(page,force=false){
 if(!TOKEN||document.hidden||generationBusy)return;
 if(page==='dashboard'||page==='codes'){
  if(listView!==page||(!loadingCodes&&(force||Date.now()-lastOverview>5000)))void loadCodesAndStats(true);
 }else if(!loadingCodes&&(force||Date.now()-lastOverview>3000))void refreshQuota();
}
async function loadAllCodes(path,current,first,cap){
 const rows=first.slice();
 while(current()&&rows.length<=cap&&rows.length%200===0&&rows.length){
  const limit=Math.min(200,cap+1-rows.length);
  const page=await api(path+'?limit='+limit+'&offset='+rows.length);
  if(!current())return;
  if(!Array.isArray(page))throw Error('Réponse du panel incomplète.');
  rows.push(...page);
  if(page.length<limit)break;
 }
 if(!current())return;
 latestCodes=rows.slice(0,cap);renderCodes();renderRecentCodes();
 showListMore('code',rows.length>cap);
}
function codeMatches(c,q,st,redeem=false){return (!st||c.status===st)&&(!q||(redeem?[c.code,c.status]:[c.code,c.plan_id,planLabel(c.plan_id),c.status,statusLabel(c.status),c.code_type]).some(v=>String(v||'').toLowerCase().includes(q)))}
let bulkBusy=false;
async function deleteFiltered(kind){if(bulkBusy)return;const prefix=IS_RESELLER?'code':kind==='redeem'?'code':'subscription';const selected=$(prefix+'Status').value||'all';const body={kind,status:selected,query:$(prefix+'Search').value.trim()};if(selected==='all'&&!body.query){alert('Choisissez un filtre avant de supprimer des codes.');return}const base='/v1/reseller/codes';bulkBusy=true;try{const preview=await api(base+'/filter-preview',{method:'POST',body:JSON.stringify(body)});if(!preview.count){alert('Aucun code correspondant à supprimer.');return}if(!confirm('Supprimer les '+preview.count+' codes du filtre « '+(selected==='all'?'Tous les statuts':statusLabel(selected))+' »'+(body.query?' (recherche : '+body.query+')':'')+' ? Le temps restant associé sera retiré. Les autres codes seront conservés.'))return;const result=await api(base+'/delete-filtered',{method:'POST',body:JSON.stringify({...body,fingerprint:preview.fingerprint})});alert(result.message);if(IS_RESELLER){['subscriptionResult','testResult'].forEach(id=>{$(id).classList.add('hidden');$(id).dataset.code=''});await loadCodesAndStats()}else{$('subscriptionGenerated').textContent='';$('generated').textContent='';await loadCodes();await loadStats()}}catch(e){alert(e.message)}finally{bulkBusy=false}}

const $=id=>document.getElementById(id);
let TOKEN=sessionStorage.getItem('barka_reseller_token')||'';
let latestCodes=[];

function clearPanelView(){try{sessionStorage.removeItem('barka_reseller_view')}catch{}}
function savePanelView(){
 if(!TOKEN||$('app').classList.contains('hidden'))return;
 const page=document.querySelector('.page.active')?.dataset.page||'dashboard';
 try{sessionStorage.setItem('barka_reseller_view',JSON.stringify({page,y:window.scrollY}))}catch{}
}
function restorePanelView(){
 if(!TOKEN)return;
 let state;try{state=JSON.parse(sessionStorage.getItem('barka_reseller_view')||'null')}catch{return}
 if(!state||!Object.prototype.hasOwnProperty.call(pageMeta,state.page))return;
 showPage(state.page);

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
const pageMeta={dashboard:['Tableau de bord','Vue générale de votre activité'],subscription:['ABONNEMENTS','Générer un code individuel'],test:['ESSAI GRATUITS','Générer un essai individuel'],codes:['Mes codes','Rechercher et gérer vos créations']};
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const formatDate=v=>{if(!v)return '—';const d=new Date(v);return Number.isNaN(d.getTime())?'—':d.toLocaleString('fr-FR')};
const planLabel=v=>v==='24h'?'24 HEURES':v==='1w'?'1 SEMAINE':v==='2w'?'2 SEMAINES':v==='1m'?'1 MOIS':v==='test_2h'?'TEST 2 H':v==='test_3h'?'TEST 3 H':v==='test_6h'?'TEST 6 H':v;
const statusLabel=v=>v==='issued'?'Disponible':v==='redeemed'?'Actif / utilisé':v==='expired'?'EXPIRÉ':v==='revoked'?'GELÉ':v==='frozen'?'GELÉ — PANEL EXPIRÉ':v;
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
async function sendPanelRequest(path,opt){const headers={'Accept':'application/json',...(opt.headers||{})};if(TOKEN)headers.Authorization='Bearer '+TOKEN;if(opt.body)headers['Content-Type']='application/json';const timeout=opt.timeoutMs??((opt.method||'GET')==='GET'?15000:60000);
 const safe=(opt.method||'GET')==='GET'&&!opt.body;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
 let r,d={};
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
  if(r.status!==204)try{d=await r.json()}catch(err){if(controller.signal.aborted)throw err;if(r.ok)throw Error('Réponse incomplète. Actualisez cette rubrique.')}
 }catch(err){
  if(controller.signal.aborted){
   if(path==='/v1/reseller/login')throw Error('Le serveur tarde à répondre. Réessayez la connexion.');
   if(safe)throw Error('Chargement interrompu. Réessayez avec Actualiser.');
   throw Error('Résultat non confirmé. Vérifiez la rubrique avant de recommencer.');
  }
  throw err;
 }finally{clearTimeout(timer)}
 if(!r.ok){const e=new Error(d.detail||('Erreur HTTP '+r.status));e.status=r.status;throw e}return d}
function toggleMenu(force){const app=$('app');if(!app)return;const next=typeof force==='boolean'?force:!app.classList.contains('menu-open');app.classList.toggle('menu-open',next)}
function showPage(name,btn){document.querySelectorAll('.page').forEach(p=>p.classList.toggle('active',p.dataset.page===name));document.querySelectorAll('.nav button[data-page]').forEach(b=>b.classList.toggle('active',b.dataset.page===name));const meta=pageMeta[name]||pageMeta.dashboard;$('topTitle').textContent=meta[0];$('topSubtitle').textContent=meta[1];toggleMenu(false);syncReseller(name);window.scrollTo({top:0,behavior:'instant'})}
function showLoggedIn(on){$('loginCard').classList.toggle('hidden',on);$('app').classList.toggle('hidden',!on)}
async function login(){if(loginBusy)return;clearTimeout(autoLoginTimer);const username=$('username').value.trim(),password=$('password').value;if(!username||!password)return;loginBusy=true;$('loginStatus').innerHTML='<div class="status">Connexion…</div>';try{const d=await api('/v1/reseller/login',{method:'POST',body:JSON.stringify({username,password})});lastQuota=null;TOKEN=d.token;sessionStorage.setItem('barka_reseller_token',TOKEN);$('password').value='';$('loginStatus').innerHTML='';showLoggedIn(true);void refreshAll(d.account)}catch(e){$('loginStatus').innerHTML='<div class="status bad">'+esc(e.message)+'</div>'}finally{loginBusy=false}}
async function logout(){lastOverview=0;listView='';listLimit.code=60;++codeGeneration;++accountGeneration;++quotaGeneration;loadingCodes=quotaPending=false;latestCodes=[];renderCodes();renderRecentCodes();clearPanelView();try{if(TOKEN)await api('/v1/reseller/logout',{method:'POST'})}catch{}TOKEN='';sessionStorage.removeItem('barka_reseller_token');showLoggedIn(false);toggleMenu(false)}
async function refreshAll(loginAccount){
 if(loginAccount?.username&&loginAccount.expires_at)renderAccount(loginAccount);
 if(!loadingCodes)return loadCodesAndStats();
}
function renderAccount(account){
 for(const option of $('plan').options)option.textContent=planLabel(option.value);
 $('accountName').textContent=account.username;$('accountExpiry').textContent=formatDate(account.expires_at)}
async function resetStats(){const confirmation=prompt('Réinitialiser uniquement vos compteurs ? Vos codes, abonnements et journaux sont conservés. Tapez exactement oui pour valider.');if(confirmation===null)return;if(confirmation!=='oui'){alert('Confirmation incorrecte. Aucune modification.');return}try{const d=await api('/v1/reseller/stats/reset',{method:'POST',body:JSON.stringify({confirmation})});await loadCodesAndStats();alert(d.message)}catch(e){alert(e.message)}}
function renderStats(stats){if(stats.quota)renderQuota(stats.quota);$('statsResetInfo').textContent=stats.stats_reset_at?'Compteurs depuis le '+formatDate(stats.stats_reset_at)+'. Vos codes et leur historique sont conservés.':'Historique complet.';const items=[['Total des codes',stats.total],['Codes disponibles',stats.available],['Actifs / utilisés',stats.active],['Codes expirés',stats.expired]];$('stats').innerHTML=items.map((item,index)=>'<div class="stat '+(index===3?'expired-stat':'')+'"><b>'+esc(item[1])+'</b><span>'+esc(item[0])+'</span></div>').join('')}
function codeRow(c){const expired=c.status==='expired';return '<div class="code-row '+(expired?'expired':c.status==='redeemed'?'in-use':'')+'"><div class="row mobile-stack"><div><div class="code">'+esc(c.code)+'</div><div class="small">'+esc(planLabel(c.plan_id))+' • <span class="'+(expired?'expired-label':'')+'">'+esc(statusLabel(c.status))+'</span></div><div class="small">Créé : '+creationDate(c.created_at)+' • Expire : '+formatDate(c.expires_at)+'</div></div><div class="code-actions">'+(c.status==='issued'||c.status==='redeemed'||c.status==='revoked'?'<button class="secondary" onclick="setCodeFrozen(\''+c.code+'\','+(c.status!=='revoked')+')">'+(c.status==='revoked'?'RÉACTIVER':'GELER')+'</button>':'')+'<button class="danger" onclick="deleteCode(\''+c.code+'\')">SUPPRIMER</button></div></div></div>'}
function renderRecentCodes(){$('recentCodes').innerHTML=latestCodes.length?latestCodes.slice(0,5).map(codeRow).join(''):'<div class="status">Aucun code généré.</div>'}
function renderCodes(){const q=($('codeSearch')?.value||'').trim().toLowerCase();const selected=$('codeStatus')?.value||'';const filtered=!!(q||selected);$('codeDeleteFiltered').classList.toggle('hidden',!filtered);$('codeDeleteInfo').classList.toggle('hidden',!filtered);const list=latestCodes.filter(c=>codeMatches(c,q,selected));$('codeCount').textContent=list.length+' code'+(list.length>1?'s':'')+' affiché'+(list.length>1?'s':'');$('codes').innerHTML=list.length?list.map(codeRow).join(''):'<div class="status">Aucun code correspondant.</div>'}
async function loadCodesAndStats(quiet=false){
 if(!TOKEN)return;
 const token=TOKEN,id=++codeGeneration;
 const current=()=>TOKEN===token&&codeGeneration===id;
 loadingCodes=true;
 const quotaRead=++quotaGeneration;quotaPending=true;
 try{
  const page=document.querySelector('.page.active')?.dataset.page||'dashboard';
  if(page==='codes'&&listView!==page){
   const more=$('codeMore');if(more)more.dataset.complete='0';
   $('syncState').textContent='Vérification en cours…';
  }
  listView=page;
  const cap=page==='codes'?listTarget('code'):5;
  const limit=page==='codes'?Math.min(200,cap+1):5;
  const data=await api('/v1/reseller/overview?limit='+limit);
  if(!current())return;
  if(!Array.isArray(data.codes)||!data.account||!data.stats||!data.quota)throw Error('Réponse du panel incomplète.');
  renderAccount(data.account);renderStats(data.stats);
  if(quotaRead===quotaGeneration)renderQuota(data.quota);
  if(page==='codes')await loadAllCodes('/v1/reseller/codes',current,data.codes,cap);
  else {latestCodes=data.codes.slice(0,5);renderRecentCodes()}
  if(current()){
   lastOverview=Date.now();
   $('syncState').textContent='À jour à '+new Date().toLocaleTimeString('fr-FR');
  }
 }catch(e){
  if(!current())return;
  if(e.status===401){await logout();$('loginStatus').innerHTML='<div class="status bad">'+esc(e.message)+'</div>'}
  else { listView='';$('syncState').textContent='Actualisation impossible. Réessayez.';if(!quiet)alert(e.message) }
 }finally{if(id===codeGeneration)loadingCodes=false;if(quotaRead===quotaGeneration)quotaPending=false}
}
function showResult(targetId,label,code){const target=$(targetId);target.classList.remove('hidden');target.className='result';target.dataset.code=code;target.innerHTML='<div class="title">'+esc(label)+'</div><div class="code">'+esc(code)+'</div><div style="height:9px"></div><button class="secondary" onclick="copyText(\''+code+'\')">COPIER LE CODE</button>'}
async function copyText(text){try{await navigator.clipboard.writeText(text)}catch{const t=document.createElement('textarea');t.value=text;document.body.appendChild(t);t.select();document.execCommand('copy');t.remove()}}
let generationBusy=false,lastQuota=null;
function renderQuota(q){if(lastQuota&&(q.starts_at<lastQuota.starts_at||(q.starts_at===lastQuota.starts_at&&((q.revision||0)<(lastQuota.revision||0)||((q.revision||0)===(lastQuota.revision||0)&&q.used<lastQuota.used)))))return;lastQuota=q;$('quotaBox').classList.toggle('empty',q.remaining===0);$('quotaBox').classList.toggle('active',q.used>0&&q.remaining>0);$('quotaNumber').textContent=q.used;$('quotaText').textContent=q.used+' / '+q.limit+' codes utilisés';$('quotaPeriod').textContent=q.ends_at?'Expiration du compte et du quota : '+formatDate(new Date(q.ends_at*1000).toISOString()):'Abonnement terminé';$('quotaHelp').textContent=q.remaining===0?'Quota plein : génération bloquée jusqu’à ce qu’une place soit disponible ou que l’administrateur modifie le quota.':q.remaining+' place(s) disponible(s).';$('quotaArc').style.strokeDashoffset=String(207.35*(1-(q.limit?Math.min(1,q.used/q.limit):0)));$('generateSubscriptionButton').disabled=generationBusy||q.remaining===0}
let quotaGeneration=0, quotaPending=false;
async function refreshQuota(force=false){
 if(!TOKEN||document.hidden||(quotaPending&&!force))return;
 const token=TOKEN,id=++quotaGeneration;quotaPending=true;
 try{const quota=await api('/v1/reseller/quota');if(token===TOKEN&&id===quotaGeneration)renderQuota(quota)}
 catch(e){if(e.status===401&&token===TOKEN&&id===quotaGeneration)await logout()}
 finally{if(id===quotaGeneration)quotaPending=false}
}
function generationId(){if(typeof crypto.randomUUID==='function')return crypto.randomUUID();const bytes=new Uint8Array(16);crypto.getRandomValues(bytes);bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128;const hex=Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');return hex.slice(0,8)+'-'+hex.slice(8,12)+'-'+hex.slice(12,16)+'-'+hex.slice(16,20)+'-'+hex.slice(20)}
const pendingGenerations=new Map();
function forgetGeneration(key){pendingGenerations.set(key,null);try{sessionStorage.removeItem(key)}catch{}}
function generationRequest(kind,payload){const key='barka_generation_'+TOKEN.slice(-12)+'_'+kind;let pending=pendingGenerations.get(key);if(!pendingGenerations.has(key)){try{pending=JSON.parse(sessionStorage.getItem(key)||'null')}catch{}}const recovering=!!pending&&JSON.stringify(pending.payload)!==JSON.stringify(payload);if(!pending)pending={payload,request_id:generationId()};pendingGenerations.set(key,pending);try{sessionStorage.setItem(key,JSON.stringify(pending))}catch{}return {key,recovering,body:{...pending.payload,request_id:pending.request_id}}}
async function generateCode(kind,payload){if(generationBusy)return;generationBusy=true;const button=$(kind==='subscription'?'generateSubscriptionButton':'generateTestButton');button.disabled=true;let pending;try{pending=generationRequest(kind,payload);const d=await api('/v1/reseller/codes/'+kind,{method:'POST',body:JSON.stringify(pending.body)});forgetGeneration(pending.key);if(pending.recovering){if(kind==='subscription')$('plan').value=pending.body.plan_id;else $('testHours').value=String(pending.body.duration_hours);alert('La génération précédente a été récupérée sans doublon. Sa durée est sélectionnée ci-dessous. Vous pouvez ensuite choisir une autre durée.')}showResult(kind==='subscription'?'subscriptionResult':'testResult',kind==='subscription'?'Code d’abonnement créé':'Test créé',d.code);renderQuota(d.quota);void loadCodesAndStats()}catch(e){if(pending&&e.status>=400&&e.status<500)forgetGeneration(pending.key);alert(e.message);void refreshQuota()}finally{generationBusy=false;button.disabled=false;if(lastQuota)renderQuota(lastQuota)}}
async function generateSubscription(){await generateCode('subscription',{plan_id:$('plan').value})}
async function generateTest(){await generateCode('test',{duration_hours:Number($('testHours').value)})}
setInterval(()=>{
 if(!TOKEN||document.hidden||generationBusy||loadingCodes||quotaPending)return;
 const page=document.querySelector('.page.active')?.dataset.page;
 // Overview already carries an up-to-date quota. Keep closer polling on the issuance form.
 if(page!=='dashboard'&&page!=='codes')void refreshQuota();
},5000);
function resumeReseller(){syncReseller(document.querySelector('.page.active')?.dataset.page,true)}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)resumeReseller()});
document.defaultView?.addEventListener('pageshow',e=>{if(e.persisted)resumeReseller()});
const codeStateBusy=new Set();
async function setCodeFrozen(code,frozen){
  if(codeStateBusy.has(code))return;
  const message=frozen?'Geler ce code comme dans le panel administrateur ? L’accès sera bloqué ; sa date d’expiration reste inchangée.':'Réactiver ce code ? Les autres blocages éventuels restent applicables.';
  if(!confirm(message))return;
  codeStateBusy.add(code);
  try{const d=await api('/v1/reseller/codes/'+(frozen?'revoke':'reactivate'),{method:'POST',body:JSON.stringify({code})});if(!d.success)throw new Error(d.message);await loadCodesAndStats()}
  catch(e){alert(e.message)}finally{codeStateBusy.delete(code)}
}
async function deleteCode(code){if(!confirm('Supprimer ce code ? S’il est déjà utilisé, son temps restant sera retiré.'))return;try{const d=await api('/v1/reseller/codes/delete',{method:'POST',body:JSON.stringify({code})});if(!d.success)throw new Error(d.message);['subscriptionResult','testResult'].forEach(id=>{const el=$(id);if((el.dataset.code||'')===code){el.classList.add('hidden');el.dataset.code=''}});await loadCodesAndStats()}catch(e){alert(e.message)}}
async function restore(){if(!TOKEN)return;showLoggedIn(true);restorePanelView();await refreshAll()}
setInterval(()=>{
 if(!TOKEN||document.hidden||loadingCodes||Date.now()-lastOverview<20000)return;
 const page=document.querySelector('.page.active')?.dataset.page;
 if(page==='dashboard'||page==='codes')syncReseller(page,true);
},25000);
restore();

// Submit after typing settles, once per edited value; cap automatic attempts.
let loginBusy=false,autoLoginTimer=null,autoLoginLast='',autoLoginAttempts=[];
function scheduleAutoLogin(event){
  clearTimeout(autoLoginTimer);
  if(event?.isComposing||document.hidden||!$('app').classList.contains('hidden'))return;
  const fields=["username", "password"].map(id=>$(id));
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
["username", "password"].forEach(id=>{
  ['input','change','compositionend'].forEach(event=>$(id).addEventListener(event,scheduleAutoLogin));
  $(id).addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.isComposing){event.preventDefault();login()}});
});
window.addEventListener('pageshow',scheduleAutoLogin);
// Some password managers change values without emitting input/change events.
let observedLoginValues='';
setInterval(()=>{
  if(document.hidden||!$('app').classList.contains('hidden'))return;
  const signature=JSON.stringify(["username", "password"].map(id=>$(id).value));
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

</script></body>
</html>"""
