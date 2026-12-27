import sys,os,subprocess,time,tempfile,secrets,urllib.request,socket
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path.cwd()
sys.path.insert(0,str(root))
import scripts.e2e_browser_verify as legacy
tag=sys.argv[1]
out=root/'review'/tag
out.mkdir(exist_ok=True,parents=True)
run=Path(tempfile.mkdtemp(dir=root,prefix='isolated-'))
port=5393 if 'legacy' in tag else 5392
url=f'http://127.0.0.1:{port}'
os.environ.update(FOODGUARD_DB_PATH=str(run/'test.db'),FOODGUARD_UPLOAD_DIR=str(run/'uploads'),FOODGUARD_PORT=str(port),FOODGUARD_SECRET_KEY=secrets.token_hex(32),FOODGUARD_ADMIN_ID='',FOODGUARD_ADMIN_PASSWORD='')
with socket.socket() as s:s.bind(('127.0.0.1',port))
with open(run/'server.log','w') as log:
 proc=subprocess.Popen([sys.executable,'-m','backend.app'],stdout=log,stderr=log)
 try:
  for i in range(90):
   if proc.poll()!=None:raise RuntimeError(run)
   try:urllib.request.urlopen(url,timeout=2);break
   except OSError:time.sleep(1)
  if 'legacy' in tag:
   legacy.SCREENSHOT_DIR=out
   legacy.run_phase25_demo(url)
   print('Legacy passed')
   sys.exit()
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='msedge',headless=True)
   p=browser.new_page(viewport={'width':1440,'height':900})
   p.set_default_timeout(16000)
   errors=[]
   p.on('pageerror',lambda err:errors.append(str(err)))
   def shot(name):
    p.wait_for_timeout(450)
    p.screenshot(path=out/(name+'.png'))
    print(name,p.url.split('#')[-1],p.locator('h1').all_text_contents()[:1],flush=True)
   def click(name):p.get_by_role('button',name=name,exact=True).first.click()
   def tab(name):p.get_by_role('tab',name=name).click()
   def fill(label,value):p.get_by_placeholder(label,exact=True).fill(value)
   def logout():
    p.get_by_label('Account menu').click()
    click('Sign out')
    p.get_by_text('Consumer Sign In',exact=True).first.wait_for()
   def nav(i):legacy._nav_click(p,i)
   def modules(role):
    for i in range(15):
     nav(i)
     p.wait_for_timeout(620)
     p.wait_for_function("() => document.querySelector('main')?.innerText.trim().length > 0")
     print(role,i,p.url.split('#')[-1],flush=True)
     if i==0:shot(role)
    nav(0)
    p.wait_for_timeout(850)
    click('Return to Home')
    p.locator('#portal-access').wait_for()
    assert not p.locator('#portal-access form').count()
    click('Return to Dashboard')
    p.set_viewport_size({'width':390,'height':844})
    for i in range(15):
     click('Toggle navigation menu')
     p.locator(f'[data-mobile-index="{i}"]').click()
     p.wait_for_timeout(750)
     p.wait_for_function("() => document.querySelector('main')?.innerText.trim().length > 0")
     print('mobile',role,i,p.url.split('#')[-1],p.evaluate("() => document.querySelector('main').scrollWidth-document.querySelector('main').clientWidth"))
     if i==0:shot(role+'-mobile')
    p.set_viewport_size({'width':1440,'height':900})
    nav(0)
    p.wait_for_timeout(850)
   p.goto(url,wait_until='networkidle')
   shot('home')
   p.get_by_label('Toggle theme').click()
   shot('alternate')
   p.get_by_label('Toggle theme').click()
   for lang in ['te','hi','en']:
    p.get_by_label('Interface language').select_option(lang)
    p.set_viewport_size({'width':390,'height':844})
    shot('mobile-'+lang)
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
   p.set_viewport_size({'width':1440,'height':900})
   key=secrets.token_urlsafe(16)+'Ab9!'
   tab('Admin Portal')
   for label,value in zip(['Admin ID','Full Name','Admin Email','Strong Password (min 10 chars)','Confirm Password'],['qa_admin','QA Reviewer','qa@example.org',key,key]):fill(label,value)
   click('Initialize Administrator Account')
   if tag in ['evidence','reject']:nav(0)
   else:modules('admin')
   click('Pause Automation')
   click('Resume Automation')
   p.get_by_role('button',name='Pause Automation').wait_for()
   assert not p.get_by_text('Save Policy Changes').count()
   nav(14)
   click('Automation Settings')
   panel=p.locator('.policy-panel')
   panel.wait_for()
   assert panel.locator('input[type=checkbox]').count()==9
   assert panel.locator('input[type=number]').count()==3
   shot('policies')
   risk=p.get_by_label('Escalation Risk Score Threshold')
   original=risk.input_value()
   risk.fill('71')
   panel.locator('input[type=checkbox]').first.uncheck()
   with p.expect_response('**/api/admin/automation/policies') as change:click('Save Policy Changes')
   assert change.value.ok
   p.reload()
   click('Automation Settings')
   panel.wait_for()
   assert risk.input_value()=='71' and not panel.locator('input[type=checkbox]').first.is_checked()
   risk.fill(original)
   panel.locator('input[type=checkbox]').first.check()
   with p.expect_response('**/api/admin/automation/policies') as policy:click('Save Policy Changes')
   assert policy.value.ok
   assert policy.value.json()['policies']['automation_enabled']
   p.set_viewport_size({'width':390,'height':844})
   shot('policies-mobile')
   assert panel.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
   click('Diagnostics')
   p.get_by_text('SQLite Database',exact=True).wait_for()
   p.set_viewport_size({'width':1440,'height':900})
   nav(0)
   p.get_by_label('Collapse sidebar').click()
   p.wait_for_timeout(400)
   assert p.locator('aside').first.bounding_box()['width']<=80
   p.get_by_label('Expand sidebar').click()
   p.wait_for_timeout(400)
   p.get_by_label('Resize sidebar width').press('ArrowRight')
   p.wait_for_timeout(450)
   shot('resized')
   logout()
   tab('Register')
   for label,value in zip(['Full name','e.g. ananya_k','you@domain.com','10-digit mobile'],['Demo Consumer','demo_test','demo@example.org','9876543210']):fill(label,value)
   for field in p.locator("input[type=password]").all():field.fill(key)
   with p.expect_response('**/api/auth/register') as registration:click('Request Account Activation')
   status=registration.value.json()['status']
   print('registration',status)
   p.get_by_text('Consumer Sign In',exact=True).first.wait_for()
   tab('Admin Portal')
   fill('Admin ID','qa_admin')
   fill('Password',key)
   click('Sign in as Administrator')
   nav(1)
   if status=='Pending':click('Approve & Activate')
   else:assert status=='Active'
   p.wait_for_timeout(600)
   logout()
   fill('Enter your user ID or email','demo_test')
   fill('Enter your password',key)
   click('Sign in to Consumer Portal')
   if tag in ['evidence','reject']:nav(0)
   else:modules('consumer')
   p.set_viewport_size({'width':390,'height':844})
   shot('phone')
   p.set_viewport_size({'width':1440,'height':900})
   nav(1)
   fill('e.g. Full Cream Milk - 500ml','Sample Fresh Bread - 400g')
   fill('e.g. BREAD001','BREAD001')
   p.locator("input[type=date]").nth(0).fill("2026-12-09")
   p.locator("input[type=date]").nth(2).fill("2026-12-05")
   click('Next: Complaint Details')
   p.locator('textarea').first.fill('I bought this bread after the expiry date printed on the label. Please review the attached invoice and label.')
   click('Next: Attach Evidence')
   if tag!='evidence':p.locator("input[type=file]").set_input_files([root/'sample_inputs'/f for f in ['bread_label.png','bread_invoice.pdf']])
   click('Preview Complaint')
   click('Submit Complaint')
   p.wait_for_selector("text=Complaint Registered",timeout=50000)
   nav(8)
   p.locator('.step').first.wait_for()
   shot('tracker')
   p.wait_for_function("""() => Array.from(document.querySelectorAll('.step')).slice(3).some(x=>x.dataset.state!='Pending') || document.querySelector('.step[data-state=Attention]')""",timeout=180000)
   shot('outcome')
   print('timeline',p.locator('.step').all_inner_texts())
   if tag=='reject':
    p.locator('main textarea').first.fill('Please refer this dispute to a human reviewer.')
    click('Reject Resolution')
    p.locator('.step[data-state=Review],.step[data-state=Attention]').first.wait_for()
    shot('referred')
   elif tag=='evidence':
    p.get_by_text('Action Requested',exact=True).wait_for()
    p.locator('main input[type=file][multiple]').set_input_files(root/'sample_inputs'/'milk_invoice.pdf')
    with p.expect_response('**/upload',timeout=45000) as up:p.locator('main form button[type=submit]').last.click()
    assert up.value.ok
    p.get_by_text('Replace File',exact=True).first.wait_for()
    with p.expect_response('**/replace',timeout=45000) as repl:p.locator('main label:has-text("Replace File") input').first.set_input_files(root/'sample_inputs'/'bread_invoice.pdf')
    assert repl.value.ok
    p.wait_for_timeout(2500)
    shot('replaced')
    with p.expect_response('**/withdraw',timeout=45000) as withdrawal:click('Withdraw')
    assert withdrawal.value.ok
    p.wait_for_timeout(1500)
    shot('withdrawn')
   elif p.get_by_role('button',name='Accept Resolution',exact=True).count():
    click('Accept Resolution')
    p.wait_for_timeout(2000)
    shot('accepted')
    print('accepted',p.locator('.step').all_inner_texts())
    assert p.locator('.step').last.get_attribute('data-state')=='Complete'
    assert p.locator('.step').nth(3).get_attribute('data-state')=='Skipped'
    p.reload()
    p.locator('.step').last.wait_for()
    assert p.locator('.step').last.get_attribute('data-state')=='Complete'
   with p.expect_download(timeout=60000) as dl:p.locator('main a[href*="pdf"], main a[href*="report"]').first.click()
   assert dl.value.path().read_bytes().startswith(b'%PDF')
   print('PDF verified')
   logout()
   assert not errors,errors
   print('Smoke passed')
 finally:
  proc.terminate()
  proc.wait()

