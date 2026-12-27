import subprocess,sys,time,urllib.request
from playwright.sync_api import sync_playwright
server=subprocess.Popen([sys.executable,'premium.py'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
 url='http://127.0.0.1:5310/'
 for _ in range(40):
  if server.poll()!=None:raise RuntimeError('preview did not launch')
  try:urllib.request.urlopen(url);break
  except OSError:time.sleep(.5)
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel='msedge',headless=True)
  p=b.new_page(reduced_motion='reduce')
  p.set_default_timeout(6000)
  p.goto(url,wait_until='networkidle')
  assert p.locator('h1').is_visible()
  for button in p.locator('#faq button').all():
   initial=button.get_attribute('aria-expanded')
   button.click()
   assert button.get_attribute('aria-expanded')!=initial
   button.click()
  for a in p.locator('header nav a').all():
   dest=a.get_attribute('href')
   a.click()
   assert p.locator(dest).count()==1
  p.get_by_label('Return to Home').click()
  p.get_by_label('Toggle theme').click()
  p.reload(wait_until='networkidle')
  assert 'dark' in p.locator('html').get_attribute('class')
  for width in [320,390,768,1024,1440]:
   p.set_viewport_size({'width':width,'height':900})
   for lang in ['hi','te','en']:
    p.get_by_label('Interface language').select_option(lang)
    for tab in p.locator('[role=tab]').all():
     tab.click()
     assert p.locator('#portal-access form').count()==1
     assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
     assert p.locator('#portal-access').evaluate('(el)=>el.scrollWidth<=el.clientWidth+1')
   print(width,'passed')
  print('FAQ, anchors, persistent dark theme, reduced-motion context and 45 form/width/language combinations passed')
finally:
 server.terminate()
 server.wait()

