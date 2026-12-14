const assert=require('node:assert/strict');
const vm=require('node:vm'), fs=require('node:fs'), path=require('node:path');
const panel=fs.readFileSync(path.join(__dirname,'../app/admin_panel.py'),'utf8');
const extract=(from,to)=>panel.slice(panel.indexOf(from),panel.indexOf(to,panel.indexOf(from)));
const code=extract('function vlessUri(','const uriKeys=')+extract('function importOrangeV3(','async function saveService(');
const url='vless://00000000-0000-4000-8000-000000000001@mobile.third.example:443?path=%2Fvless&security=tls&encryption=none&insecure=1&host=third.example&fp=chrome&type=ws&allowInsecure=1&sni=third.example#';
function run(input,accept=true){
 const field={value:'untouched'};
 const context={URL,prompt:()=>input,confirm:()=>accept,alert:()=>{},refreshProtocolFields:()=>{},markServiceDirty:()=>{}};
 vm.runInNewContext(code,context);
 context.importOrangeV3({querySelector:()=>field});
 return field.value;
}
for(const input of [url, JSON.stringify({uri:url})]){
 const u=new URL(JSON.parse(run(input)).uri);
 assert.equal(u.hostname,'mobile.third.example');
 assert.equal(u.searchParams.get('security'),'tls');
 assert.equal(u.searchParams.get('path'),'/vless');
 assert.equal(u.searchParams.get('sni'),'third.example');
 assert.equal(u.searchParams.get('fp'),'chrome');
 assert.equal(u.searchParams.has('allowInsecure'),false);
 assert.equal(u.searchParams.has('insecure'),false);
 assert.equal(run(input,false),'untouched');
}
for(const bad of [url.replace('ws','tcp'),url.replace('fp=','type=ws&fp='),JSON.stringify({uri:url,ip:'192.0.2.11'})])
 assert.equal(run(bad),'untouched');
