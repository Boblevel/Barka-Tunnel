const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
for(const panel of ['admin','reseller']){
 const src=fs.readFileSync(__dirname+'/../app/'+panel+'_panel.py','utf8');
 new vm.Script(src.split('<script>')[1].split('</script>')[0]);
 const ids=panel==='admin'?['adminToken']:['username','password'];
 const fields={};let visible=true,calls=0,clock=0,seq=0;
 const timers=new Map(),intervals=[];
 const $=id=>fields[id]??={value:'',listeners:{},classList:{contains:()=>visible},addEventListener(e,f){this.listeners[e]=f}};
 const ctx=vm.createContext({$,JSON,Date:{now:()=>clock},document:{hidden:false},window:{addEventListener(){}},login(){calls++},setInterval(f){intervals.push(f)},setTimeout(f,ms){const id=++seq;timers.set(id,{f,at:clock+ms});return id},clearTimeout(id){timers.delete(id)}});
 vm.runInContext(src.slice(src.indexOf('// Submit after typing settles'),src.indexOf('</script>',src.indexOf('// Submit after typing settles'))),ctx);
 const advance=ms=>{const end=clock+ms;while(clock<end){clock=Math.min(end,clock+100);if(clock%500===0)intervals.forEach(f=>f());for(const [id,t] of timers)if(t.at<=clock){timers.delete(id);t.f()}}};
 advance(2500);assert.equal(calls,0);
 ids.forEach(id=>$(id).value='complete-secret'); // Password-manager fill without an event.
 advance(3000);assert.equal(calls,1,panel+' silent autofill');
 advance(3000);assert.equal(calls,1,panel+' no repeated request');
 ids.forEach(id=>$(id).value='edited');ctx.scheduleAutoLogin();advance(1000);
 $(ids.at(-1)).value='still-typing';ctx.scheduleAutoLogin();advance(1000);assert.equal(calls,1);
 advance(2000);assert.equal(calls,2);
 $(ids.at(-1)).listeners.keydown({key:'Enter',preventDefault(){}});assert.equal(calls,3,'Enter still works');
 visible=false;ids.forEach(id=>$(id).value='hidden-form');advance(3000);assert.equal(calls,3);
 assert.match(src,/onclick="login\(\)"/);
 console.log(panel+': autofill, debounce, no duplicates, Enter and button preserved');
}
