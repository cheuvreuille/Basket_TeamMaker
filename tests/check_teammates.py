"""Run: python3 tests/check_teammates.py (Playwright and Chromium)."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
class QuietHandler(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(ROOT)))
Thread(target=server.serve_forever,daemon=True).start()
people=[dict(id=id,name=name,height=180,level=3,positions=[1]) for id,name in [('a','Alex'),('b','Bob'),('c','Camille'),('d','Dany'),('e','Evan'),('f','Fran')]]
def session(day,groups):
 assigned=sum(groups,[])
 return dict(id=f's{day}',date=f'2026-11-{day}',players=people[:5],teams=[dict(id=f't{i}',name=f'Équipe {i}',color='#2563eb',playerIds=ids) for i,ids in enumerate(groups)],bench=[p['id'] for p in people[:5] if p['id'] not in assigned])
package=dict(version=1,players=people,sessions=[session(10,[['a','b','d'],['c']]),session(11,[['a','b','c'],['d']]),session(12,[['a','b','c'],['d']])])
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
  page=browser.new_page(viewport=dict(width=1280,height=960));errors=[]
  page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(f'http://127.0.0.1:{server.server_port}/basket-equipes-autonome.html')
  def upload(data):
   page.locator('#importFile').set_input_files(dict(name='basket.json',mimeType='application/json',buffer=json.dumps(data).encode()))
   page.wait_for_function('document.getElementById("importFile").value===""')
  profile=page.locator('#playerHistory')
  def teammates(id):
   page.locator('#rosterTab').click()
   page.locator(f'[data-open-player="{id}"]').click()
   return profile.locator('li').all_text_contents()
  upload(package)
  assert teammates('a')==['Bob · 3 séances ensemble','Camille · 2 séances ensemble','Dany · 1 séance ensemble']
  assert teammates('b')==['Alex · 3 séances ensemble','Camille · 2 séances ensemble','Dany · 1 séance ensemble']
  assert teammates('d')==['Alex · 1 séance ensemble','Bob · 1 séance ensemble']
  assert teammates('e')==teammates('f')==[]
  # An archived teammate still appears in the current player's card.
  archived=dict(package,players=[p for p in people if p['id']!='b'])
  upload(archived)
  assert teammates('a')[0]=='Bob · 3 séances ensemble'
  page.locator('#historyTab').click()
  assert page.locator('#historyPanel').get_by_role('heading',name='Coéquipiers les plus fréquents').count()==0
  page.locator('#historyDay').select_option('s10')
  page.locator('[data-history-player="d"] .history-assignment').select_option('t1')
  page.locator('#saveHistoryEdits').click()
  expected=['Bob · 3 séances ensemble','Camille · 2 séances ensemble']
  assert teammates('a')==expected
  page.reload()
  with page.expect_download() as event:page.locator('#exportBtn').click()
  saved=json.loads(Path(event.value.path()).read_text());upload(saved)
  assert teammates('a')==expected
  many=[dict(id=f'p{i}',name=f'Joueur {i}',height=180,level=3,positions=[1]) for i in range(25)]
  ids=[p['id'] for p in many]
  large=dict(version=1,players=many,sessions=[dict(id='large',date='2026-11-13',players=many,teams=[dict(id='one',name='Une équipe',color='#ffffff',playerIds=ids)],bench=[])])
  upload(large)
  top_five=teammates('p0')
  assert len(top_five)==5 and all('Joueur 0 ·' not in row for row in top_five)
  for width in [390,1280]:
   page.set_viewport_size(dict(width=width,height=960))
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  hostile=json.loads(json.dumps(package));hostile['players'][0]['name']='<img src=x onerror="window.bad=1">'
  hostile['players'][1]['name']='Bob <script>window.bad=1</script>'
  upload(hostile)
  assert 'Bob <script>' in teammates('a')[0]
  assert not page.evaluate('window.bad||false')
  assert profile.locator('img,script').count()==0
  # Open the editable card and use the same attendance history as the statistics tab.
  extra_session=dict(date='2026-11-17',players=[people[1]],teams=[])
  upload(dict(package,statisticsWeekdays=[1,2],sessions=package['sessions']+[extra_session]))
  page.locator('#rosterTab').click()
  card=page.get_by_role('button',name='Ouvrir la fiche de Alex',exact=True)
  card.locator('.details').click()
  profile=page.locator('#playerHistory')
  assert card.get_attribute('aria-current')=='true'
  assert page.locator('#editorTitle').inner_text()=='Alex' and page.locator('#playerName').input_value()=='Alex'
  assert profile.locator('dt').all_text_contents()==['Total','Mardi','Mercredi']
  assert [value.replace('\xa0',' ') for value in profile.locator('dd').all_text_contents()]==['3','1 (50 %)','1 (100 %)']
  assert profile.locator('time').get_attribute('datetime')=='2026-11-12'
  assert profile.locator('li').all_text_contents()==['Bob · 3 séances ensemble','Camille · 2 séances ensemble','Dany · 1 séance ensemble']
  page.locator('#playerName').fill('Alex Martin')
  page.locator('#saveBtn').click()
  updated=page.get_by_role('button',name='Ouvrir la fiche de Alex Martin',exact=True)
  assert updated.evaluate('button=>document.activeElement===button')
  updated.press('Enter')
  assert page.locator('#playerName').input_value()=='Alex Martin' and profile.locator('li').count()==3
  page.locator('#historyTab').click()
  page.locator('#historyDay').select_option('s12')
  page.once('dialog',lambda dialog:dialog.accept());page.locator('#deleteSession').click()
  page.locator('#rosterTab').click()
  assert profile.locator('.player-history-total dd').inner_text()=='2'
  assert profile.locator('time').get_attribute('datetime')=='2026-11-11'
  assert profile.locator('li').all_text_contents()==['Bob · 2 séances ensemble','Camille · 1 séance ensemble','Dany · 1 séance ensemble']
  page.locator('[data-open-player="f"]').click()
  assert profile.locator('.player-history-total dd').inner_text()=='0'
  assert 'Aucune participation' in profile.inner_text() and profile.locator('li').count()==0
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')

  assert not errors,errors
  browser.close()
finally:server.shutdown()
print('PASS: player cards, training teammate counts, archived players, history updates, mobile, escaped labels.')
