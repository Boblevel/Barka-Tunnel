const assert = require('node:assert/strict');
const vm = require('node:vm');
const path = require('node:path');
const fs = require('node:fs');
const src = fs.readFileSync(path.join(__dirname,'../app/admin_panel.py'),'utf8');
const page = src.split('<section class="page" data-page="suggestions">')[1].split('<section class="page"')[0];
assert.ok(page.includes('id="suggestionList"') && page.includes('id="suggestionToggle"'));
assert.ok(page.includes('id="moderationList"') && page.includes('id="suggestionNext"'));
assert.doesNotMatch(page, /YouTube|videoControls|videoSettings/i);
assert.doesNotMatch(src, /loadVideoGuides|saveVideoGuides/);
const start = src.indexOf("let codeRead=");
const end = src.indexOf("function formatDate(",start);
const ctx = vm.createContext({
    document:{addEventListener(){}},$:()=>null,renderAccessLists(){},scheduleRedeemRefresh(){},
    loadAllCodes:async()=>[],latestCodes:[],latestRedeems:[]
});
vm.runInContext(src.slice(start,end),ctx);
(async()=>{
  let release;
  const slow = new Promise(resolve=>{release=resolve});
  ctx.loadAllCodes=()=>slow;
  const first = ctx.loadCodes();
  ctx.loadAllCodes=async()=>[{status:'redeemed'}];
  await ctx.loadCodes();
  release([{status:'issued'}]);
  await first;
  assert.equal(ctx.latestCodes[0].status,'redeemed');
})().catch(e=>{console.error(e);process.exitCode=1;});
