const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(__dirname+'/../app/reseller_panel.py','utf8');
const row=source.match(/^function codeRow\(c\).*$/m)[0];
const fn=source.slice(source.indexOf('const codeStateBusy='),source.indexOf('async function deleteCode(code)'));
let calls=[],refresh=0,confirmed=true,error=null;
const ctx=vm.createContext({esc:String,planLabel:String,statusLabel:String,creationDate:String,formatDate:String,
 confirm:()=>confirmed,alert:x=>{error=x},api:async(path,opt)=>{calls.push([path,JSON.parse(opt.body)]);return {success:true}},loadCodesAndStats:async()=>{refresh++}});
vm.runInContext(row+'\n'+fn,ctx);
for(const status of ['issued','redeemed','revoked','expired','frozen']){
 const html=ctx.codeRow({status,code:'ABC',plan_id:'1w'});
 assert.equal(html.includes('setCodeFrozen('),['issued','redeemed','revoked'].includes(status));
 if(status==='revoked')assert.ok(html.includes('RÉACTIVER'));
}
(async()=>{
 await ctx.setCodeFrozen('ABC',true);
 assert.deepEqual(calls.pop(),['/v1/reseller/codes/revoke',{code:'ABC'}]);
 await ctx.setCodeFrozen('ABC',false);
 assert.deepEqual(calls.pop(),['/v1/reseller/codes/reactivate',{code:'ABC'}]);
 assert.equal(refresh,2);
 confirmed=false;await ctx.setCodeFrozen('ABC',true);assert.equal(calls.length,0);
 confirmed=true;ctx.api=async()=>({success:false,message:'Refusé'});
 await ctx.setCodeFrozen('ABC',true);assert.equal(error,'Refusé');assert.equal(refresh,2);
 console.log('Panel gel/reactivation OK');
})().catch(e=>{console.error(e);process.exitCode=1});
