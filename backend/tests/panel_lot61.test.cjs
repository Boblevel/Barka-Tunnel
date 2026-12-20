const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=fs.readFileSync(__dirname+'/../app/admin_panel.py','utf8');
const cards=['orange_bf','moov_bf'].map(id=>({dataset:{id},hidden:false,priority:7}));
const fields={services:{querySelectorAll:()=>cards,classList:{toggle(){}}},serviceIndex:{children:cards.map(c=>({dataset:{entityId:c.dataset.id},focus(){}}))},serviceBack:{focus(){},scrollIntoView(){}}};
const ctx=vm.createContext({$:id=>fields[id],Array});
vm.runInContext('let selectedServiceId=null;'+src.slice(src.indexOf('function applyServiceView()'),src.indexOf('function parkResellerExtras()')),ctx);
ctx.applyServiceView();assert(cards.every(c=>c.hidden));
ctx.openServicePage('orange_bf');assert.equal(cards.filter(c=>!c.hidden).length,1);assert.equal(cards[0].hidden,false);
ctx.openServicePage('moov_bf');assert.equal(cards[0].hidden,true);assert.equal(cards[1].hidden,false);
ctx.closeServicePage();assert(cards.every(c=>c.hidden));assert.equal(fields.serviceIndex.hidden,false);
ctx.openServicePage('orange_bf');assert.equal(cards[0].priority,7);
let cleared=0,closed=0,parked=0;
fields.resellers={querySelectorAll:()=>[]};
fields.resellerCredentials={replaceChildren(){cleared++}};fields.resellerBack={focus(){},scrollIntoView(){}};
Object.assign(ctx,{parkResellerExtras(){parked++},closeResellerDetails(){closed++},resellerViews(){}});
vm.runInContext('let selectedResellerId=null,credentialsRequest=0;'+src.slice(src.indexOf('function openResellerPage('),src.indexOf('function clearPanelView(')),ctx);
ctx.openResellerPage(1);const request=vm.runInContext('credentialsRequest',ctx);
ctx.openResellerPage(1);assert.equal(cleared,2,'second click closes the selected account');assert.equal(vm.runInContext('selectedResellerId',ctx),null);
ctx.openResellerPage(2);assert.equal(cleared,3);assert.equal(closed,3);assert(vm.runInContext('credentialsRequest',ctx)>request,'late credentials from previous account ignored');
assert.equal(parked,3);
for(const name of ['admin','reseller']){
 const s=fs.readFileSync(__dirname+'/../app/'+name+'_panel.py','utf8');
 for(const match of s.matchAll(/<script>([\s\S]*?)<\/script>/g))new vm.Script(match[1]);
 assert.match(s,/if\(el.querySelector\(':scope > \.category-icon'\)\)return/);
}
console.log('LOT61: single editor, retained input, account isolation and all scripts parse OK');
const offers=values=>({options:values.map(value=>({value,textContent:value}))});
fields.subscriptionPlan=offers(['24h','1w','2w','1m','3m','custom','unlimited']);
fields.resellerQuota=offers(['30','70']);
vm.runInContext(src.slice(src.indexOf('const pricingLabels='),src.indexOf('async function refreshOfferPrices()')),ctx);
const prices={'24h':424,'1w':814,'2w':980,'1m':1577,'3m':3841,reseller_1m:4217,reseller_2m:7560};
ctx.renderOfferPrices({revision:2,server_time:100,prices});
ctx.renderOfferPrices({revision:1,server_time:105,prices:{}});
for(const option of fields.subscriptionPlan.options.slice(0,5)){
 assert.equal(option.textContent.split(' — ')[1],prices[option.value].toLocaleString('fr-FR')+' XOF');
}
assert.equal(fields.subscriptionPlan.options[5].textContent,'custom');
assert.equal(fields.subscriptionPlan.options[6].textContent,'unlimited');
for(const [index,amount] of [4217,7560].entries()){
 assert(fields.resellerQuota.options[index].textContent.endsWith(amount.toLocaleString('fr-FR')+' XOF'));
}
ctx.renderOfferPrices({revision:2,server_time:101,prices:{...prices,'1w':333}});
assert.equal(fields.subscriptionPlan.options[1].textContent,'1 semaine — 333 XOF');
