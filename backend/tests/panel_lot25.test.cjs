const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(require('node:path').join(__dirname,'../app/admin_panel.py'),'utf8');
class E {constructor(){this.children=[];this.dataset={};this.events={}} appendChild(e){this.children.push(e)} replaceChildren(){this.children=[]} addEventListener(n,f){this.events[n]=f} setCustomValidity(){} querySelector(s){const key=s.match(/data-config-key="([^"]+)"/)[1];return this.children.flatMap(e=>e.children).find(e=>e.dataset.configKey===key)} }
const box=new E(),json=new E(),hint=new E(),protocol={value:'VLESS'};
const bank={fp_events:{host:'first.example',verify_cert_name:'first.example',mux:true},am2_d3:{host:'second.example',verify_cert_name:'second.example',mux:false}};
json.value=JSON.stringify({...bank.fp_events,global_profiles:bank,active_global_profile:'fp_events'});
const el={dataset:{id:'global_world'},querySelector:s=>({'.protocol-fields':box,'.config':json,'.protocol':protocol,'.global-host-note':hint}[s])};
const ctx=vm.createContext({URL,document:{createElement:()=>new E()},markServiceDirty:()=>{}});
vm.runInContext(source.slice(source.indexOf('function vlessUri('),source.indexOf('function newProtocolConfig(')),ctx);
ctx.refreshProtocolFields(el);
let host=box.children.flatMap(e=>e.children).find(e=>e.dataset.configKey==='host');host.value='edited.example';host.events.input();
assert.equal(JSON.parse(json.value).verify_cert_name,'edited.example');
assert.equal(hint.textContent,'edited.example');
assert.equal(box.querySelector('[data-config-key="verify_cert_name"]').value,'edited.example');
let select=box.children[0].children[0];select.value='am2_d3';select.events.change();
assert.equal(hint.textContent,'second.example');assert.equal(JSON.parse(json.value).host,'second.example');assert.equal(JSON.parse(json.value).mux,false);
select=box.children[0].children[0];select.value='fp_events';select.events.change();
assert.equal(JSON.parse(json.value).host,'edited.example');assert.equal(JSON.parse(json.value).mux,true);
console.log('Global profile switching and independent edits passed.');

const cert=box.querySelector('[data-config-key="verify_cert_name"]');cert.value='independent.example';cert.events.input();
host=box.querySelector('[data-config-key="host"]');host.value='new.example';host.events.input();
assert.equal(cert.value,'independent.example');assert.equal(JSON.parse(json.value).verify_cert_name,'independent.example');
// Orange editors must not expose Global controls or erase saved settings.
for(const id of ['orange_bf','orange_bf_v2','orange_bf_v3']){
 el.dataset.id=id;
 const original=JSON.stringify({...bank.am2_d3,proxy_host:'keep.example',proxy_port:8080,proxy_headers:{Test:'kept'},proxy_payload:'kept',mux:true});
 json.value=original;ctx.refreshProtocolFields(el);
 const inputs=box.children.flatMap(e=>e.children);
 for(const key of ['verify_cert_name','proxy_host','proxy_port','proxy_headers','proxy_payload'])assert.equal(inputs.find(e=>e.dataset.configKey===key),undefined);
 assert.equal(inputs.find(e=>e.type==='checkbox'),undefined);
 assert.equal(json.value,original);
 assert.ok(inputs.find(e=>e.dataset.configKey==='host'));
}
console.log('Orange and Orange V2 hide Global controls without changing saved JSON.');
