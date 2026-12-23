"""Browser regression checks using local fixtures, never a production panel."""
from pathlib import Path
import base64
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.admin_panel import ADMIN_PANEL_HTML
from app.main import admin_panel, _poster_bytes
from app.reseller_panel import RESELLER_PANEL_HTML
from playwright.sync_api import sync_playwright

profiles=[dict(network_id=k,display_name=n,protocol='SSH_TLS',enabled=True,maintenance=False,priority=1,config=dict(host='test.invalid',port=443,sni='test.invalid',username='fixture',password='fixture'),version=1,updated_at='2026-01-01',pending=False) for k,n in [('orange_bf','Orange BF'),('moov_bf','Moov BF')]]
resellers=[dict(id=i,username=n,status='active',created_at='2026-01-01T00:00:00Z',expires_at='2027-01-01T00:00:00Z',panel_url='/reseller') for i,n in [(1,'Vendeur A'),(2,'Vendeur B')]]
with sync_playwright() as pw:
 browser=pw.chromium.launch(args=['--no-sandbox'])
 for width,height in [(320,640),(393,873),(480,800),(760,1024),(761,1024),(768,1024),(800,1280),(1024,768),(1280,800)]:
  page=browser.new_page(viewport=dict(width=width,height=height));errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.route('https://panel.test/**',lambda r:r.fulfill(body=ADMIN_PANEL_HTML,content_type='text/html') if r.request.url.endswith('/admin') else r.fulfill(json={}))
  page.goto('https://panel.test/admin')
  page.evaluate("document.getElementById('app').classList.remove('hidden');document.getElementById('loginCard').classList.add('hidden')")
  assert page.locator('.page[data-page=dashboard] .quick > .category-icon').count()==4
  page.route('https://panel.test/v1/season',lambda r:r.fulfill(json={'theme':'off'}))
  page.route('https://panel.test/v1/admin/season',lambda r:r.fulfill(json=r.request.post_data_json))
  page.locator('#seasonButton').click(timeout=3000)
  assert page.locator('#seasonChoice option').evaluate_all('(xs)=>xs.map(x=>x.value)')==['off','christmas','ramadan']
  page.locator('#seasonChoice').select_option('christmas',timeout=3000)
  page.locator('#seasonSave').click()
  page.get_by_text('Décor enregistré.',exact=True).wait_for(timeout=3000)
  assert page.locator('#seasonDialog').bounding_box()['width']<=width
  page.locator('#seasonDialog button.ghost').click()
  page.evaluate('data=>{renderServices(data);showPage("vpn")}',dict(profiles=profiles,revision='fixture-1',pending_count=0))
  assert page.locator('#serviceIndex button').count()==2
  assert page.locator('#services .service:visible').count()==0
  page.locator('#serviceIndex button').first.click()
  assert page.locator('#services .service:visible').count()==1
  service=page.locator('#services .service:visible')
  requests=[]
  def mock_test(route):
   requests.append(route.request.post_data_json)
   if requests[-1]["sni"]=="other.invalid":
    route.fulfill(status=502,json={"detail":"Le certificat ne couvre pas le nom SNI."})
    return
   route.fulfill(json=dict(tls_cert_sha256="a"*64,expires="Jan 1 10:00:00 2027 GMT",ssh=True))
  page.route('https://panel.test/v1/admin/vpn/test-ssh-tls',mock_test)
  original=service.locator('.config').input_value()
  service.locator('.ssh-tls-check').click()
  service.locator('.ssh-tls-result').get_by_text("service SSH détecté",exact=False).wait_for(timeout=3000)
  assert requests==[dict(host="test.invalid",port=443,sni="test.invalid")]
  assert "a"*64 in service.locator('.ssh-tls-result').inner_text()
  assert service.locator('.config').input_value()==original and page.evaluate("vpnDirty.size")==0
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
  service.locator('[data-config-key=port]').fill('8443')
  assert "a"*64 not in service.locator('.ssh-tls-result').inner_text()
  service.locator('[data-config-key=tls_cert_sha256]').fill('b'*64)
  service.locator('.ssh-tls-check').click()
  service.locator('.ssh-tls-result').get_by_text("différente",exact=False).wait_for(timeout=3000)
  assert requests[-1]["port"]==8443
  service.locator('[data-config-key=tls_cert_sha256]').fill('')
  assert 'tls_cert_sha256' not in service.locator('.config').input_value()
  service.locator('[data-config-key=port]').fill('443')
  sni=service.locator('[data-config-key=sni]')
  sni.fill('second.invalid')
  service.locator('.ssh-tls-check').click()
  service.locator('.ssh-tls-result').get_by_text("service SSH détecté",exact=False).wait_for(timeout=5000)
  assert requests[-1]==dict(host='test.invalid',port=443,sni='second.invalid')
  assert sni.input_value()=='second.invalid'
  sni.fill('other.invalid')
  before=service.locator('.config').input_value()
  service.locator('.ssh-tls-check').click()
  service.locator('.ssh-tls-result').get_by_text('ne couvre pas le nom SNI',exact=False).wait_for(timeout=5000)
  service.locator('.ssh-test-domain').click()
  service.locator('.ssh-use-domain').wait_for(timeout=5000)
  assert requests[-1]==dict(host='test.invalid',port=443,sni='test.invalid')
  assert service.locator('.config').input_value()==before
  assert service.locator('.ssh-use-pin').count()==0
  service.locator('.ssh-use-domain').click()
  assert sni.input_value()=='test.invalid'
  assert service.locator('.ssh-use-domain').count()==0
  service.locator('.ssh-tls-check').click()
  page.once('dialog',lambda dialog:dialog.dismiss())
  service.locator('.ssh-use-pin').click()
  pin=service.locator('[data-config-key=tls_cert_sha256]')
  assert pin.input_value()==''
  page.once('dialog',lambda dialog:dialog.accept())
  service.locator('.ssh-use-pin').click()
  assert pin.input_value()=='a'*64
  assert service.locator('.ssh-use-pin').count()==0
  service.locator('.ssh-tls-check').click()
  service.locator('.ssh-tls-result').get_by_text('Empreinte identique',exact=False).wait_for(timeout=5000)
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
  pin.fill('')
  assert page.evaluate("vpnDirty.size")==0
  # The save preflight must not trust an unconfirmed candidate or overwrite a stale pin.
  if width==393:
   drafts=[]
   def post_draft(route):
    drafts.append(route.request.post_data_json)
    route.fulfill(json=dict(revision='fixture-2',pending_count=1))
   page.route('https://panel.test/v1/admin/vpn/drafts',post_draft)
   save='el=>saveService(el.dataset.id,"Orange BF","SSH_TLS")'
   service.locator('[data-config-key=port]').fill('8443')
   page.once('dialog',lambda dialog:dialog.dismiss())
   service.evaluate(save)
   assert not drafts and not pin.input_value()
   pin.fill('b'*64)
   warnings=[]
   def decline_change(dialog):
    warnings.append(dialog.message)
    dialog.dismiss()
   page.once('dialog',decline_change)
   service.evaluate(save)
   assert len(warnings)==1 and 'a'*64 in warnings[0] and 'b'*64 in warnings[0]
   assert not drafts and pin.input_value()=='b'*64
   pin.fill('')
   page.once('dialog',lambda dialog:dialog.accept())
   service.evaluate(save)
   assert len(drafts)==1 and drafts[0]['profile']['config']['tls_cert_sha256']=='a'*64
   assert requests[-1]==dict(host='test.invalid',port=8443,sni='test.invalid')
   pin.fill('b'*64)
   sni.fill('video.vpn.example.org')
   page.once('dialog',lambda dialog:dialog.accept())
   service.evaluate(save)
   assert len(drafts)==2 and drafts[-1]['profile']['config']['tls_cert_sha256']=='a'*64
   assert drafts[-1]['profile']['config']['sni']=='video.vpn.example.org'
   sni.fill('direct.vpn.example.org')
   service.evaluate(save)
   assert len(drafts)==3 and drafts[-1]['profile']['config']['sni']=='direct.vpn.example.org'
  page.locator('#services .service:visible .priority').fill('7')
  page.locator('#serviceBack').click()
  page.locator('#serviceIndex button').first.click()
  assert page.locator('#services .service:visible .priority').input_value()=='7'
  page.evaluate('data=>{latestResellers=data;renderResellers();showPage("resellers")}',resellers)
  page.evaluate("window.scrollTo({top:0,behavior:\"instant\"})")
  page.locator('#resellers summary').first.click()
  assert page.locator('#resellers .reseller-card:visible').count()==1
  assert page.locator('#resellers .reseller-body:visible').count()==1
  assert page.locator('#resellers summary:visible').inner_text().startswith('Vendeur A')
  page.locator('#reseller-expiry-1').fill('2027-02-01T12:00')
  page.evaluate('renderResellers()')
  assert page.locator('#reseller-expiry-1').input_value()=='2027-02-01T12:00'
  assert page.locator('#resellers .reseller-card:visible').count()==1
  page.locator('#resellers summary:visible').click()
  assert page.locator('#resellers .reseller-card:visible').count()==2
  assert page.locator('#resellers .reseller-body:visible').count()==0
  page.evaluate("TOKEN='fixture';showPage('resellers');openResellerPage('1')")
  page.evaluate("window.scrollTo({top:150,behavior:'instant'})")
  saved=page.evaluate('window.scrollY')
  page.evaluate("savePanelView();selectedResellerId=null;resellerViews();showPage('dashboard');restorePanelView()")
  page.wait_for_function('y=>Math.abs(window.scrollY-y)<=2',arg=saved,timeout=3000)
  assert page.locator('.page.active').get_attribute('data-page')=='resellers'
  assert page.locator('#resellers .reseller-card:visible').count()==1
  assert abs(page.evaluate('window.scrollY')-saved)<=2
  page.evaluate("clearPanelView();TOKEN=''")
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
  for button in page.locator('#resellers .reseller-card:visible .reseller-body button:visible').all():
   box=button.bounding_box();assert box and box['x']>=0 and box['x']+box['width']<=width,(width,button.inner_text(),box)
  ids=page.locator('[id]').evaluate_all('(nodes)=>nodes.map(n=>n.id)');assert len(ids)==len(set(ids))
  assert not errors,errors
  page.close()
  page=browser.new_page(viewport=dict(width=width,height=height));errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.route('https://panel.test/**',lambda r:r.fulfill(body=RESELLER_PANEL_HTML,content_type='text/html'))
  page.goto('https://panel.test/reseller')
  page.evaluate("document.getElementById('app').classList.remove('hidden');document.getElementById('loginCard').classList.add('hidden')")
  assert page.locator('.top-actions button[aria-label=Actualiser]').is_visible()
  assert page.locator('.page[data-page=dashboard] .quick > .category-icon').count()==3
  assert not errors,errors
  page.close()
 # Exercise the actual /admin image policy on mobile. A bare HTML fixture
 # misses CSP failures that prevent selecting a perfectly valid photo.
 page=browser.new_page(is_mobile=True,viewport=dict(width=393,height=873))
 page.set_default_timeout(8000)
 admin=admin_panel()
 sent=[]
 def notice_route(route):
  if route.request.url.endswith('/admin'):
   return route.fulfill(body=admin.body,headers=dict(admin.headers))
  if route.request.method=='POST' and route.request.url.endswith('/v1/admin/announcements'):
   sent.append(route.request.post_data_json)
   return route.fulfill(json={'id':len(sent)})
  return route.fulfill(json={'messages':[]})
 page.route('**/*',notice_route)
 page.on('dialog',lambda dialog:dialog.accept())
 page.goto('https://panel.test/admin')
 page.evaluate("""()=>{ $('app').classList.remove('hidden');$('loginCard').classList.add('hidden');
  const box=$('noticePhoto').closest('.page');box.style.display='block';box.classList.remove('hidden'); }""")
 page.locator('#noticePhoto').check()
 for mime,ext in [('image/png','png'),('image/jpeg','jpg'),('image/webp','webp')]:
  sample=page.evaluate("type=>document.createElement('canvas').toDataURL(type).split(',')[1]",mime)
  page.locator('#noticeFile').set_input_files(dict(name='test.'+ext,mimeType=mime,buffer=base64.b64decode(sample)))
  page.locator('#noticePreview').wait_for(state='visible')
  assert page.locator('#noticePreview').evaluate('img=>img.naturalWidth')>0
  assert page.locator('#noticeSend').is_enabled()
 page.locator('#noticeSend').click()
 page.locator('#noticePhoto:not(:checked)').wait_for()
 assert len(sent)==1 and sent[0]['show_home'] and not sent[0]['message']
 assert _poster_bytes(sent[0]['poster'])
 page.close()
 browser.close()
print('9 tailles : listes/fiches, retour, saisies conservées, icônes uniques, aucun débordement horizontal.')
