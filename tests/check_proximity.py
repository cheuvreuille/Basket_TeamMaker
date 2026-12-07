"""Run: python3 tests/check_proximity.py (Playwright + Chromium)."""
from datetime import date, timedelta
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from math import hypot
from pathlib import Path
from threading import Thread
import json

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


players = [
    dict(id=id, name=name, height=180, level=3, positions=[1])
    for id, name in [
        ('p', 'Pierre M.'), ('d', 'David'), ('o', 'Élodie'), ('b', 'Jules'),
        ('s', 'Sam'), ('n', 'Jamais présent'), ('x', 'Sans séance'),
    ]
]
by_id = {p['id']: p for p in players}


def composition(groups):
    return dict(
        teams=[dict(name=f'Équipe {i+1}', playerIds=ids) for i, ids in enumerate(groups)],
        bench=[id for id in ('p', 'd', 'o', 'b') if not any(id in ids for ids in groups)],
    )


first = date(2026, 10, 5)
sessions = []
for index in range(24):
    ids = ['p', 'd'] if index < 13 else ['d']
    if index == 0:
        ids += ['o', 'b']
    if index == 23:
        ids += ['s']
    item = dict(date=(first + timedelta(days=index)).isoformat(), players=[by_id[id] for id in ids], teams=[])
    if index == 0:
        item['compositions'] = [composition(groups) for groups in [
            [['p', 'd'], ['o']], [['p'], ['d', 'o']], [['p', 'd']],
        ]]
    if index == 1:
        item['teams'] = composition([['p'], ['d']])['teams']
    sessions.append(item)

server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
Thread(target=server.serve_forever, daemon=True).start()
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
        page = browser.new_page(viewport=dict(width=1280, height=960), reduced_motion='no-preference')
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(f'http://127.0.0.1:{server.server_port}/basket-equipes-autonome.html')
        page.locator('#importFile').set_input_files(dict(
            name='presence.json', mimeType='application/json',
            buffer=json.dumps(dict(version=1, players=players, sessions=sessions)).encode(),
        ))
        page.wait_for_function('document.querySelector("#importFile").value===""')
        page.locator('#historyTab').click()
        graph = page.locator('#proximityMap')
        details = page.locator('#proximityDetails')

        def relation(a, b):
            return page.evaluate('''([a,b])=>{
                const catalog=new Map(players.map(p=>[p.id,p]));
                return proximityStatistics.build(historyStore.exportSessions(),catalog).relation(a,b);
            }''', [a, b])

        def node(id):
            return graph.locator(f'[data-player-id="{id}"]')

        def values():
            return details.locator('dl div').evaluate_all(
                'rows=>Object.fromEntries(rows.map(row=>[row.querySelector("dt").textContent,row.querySelector("dd").textContent]))'
            )

        def position(id):
            transform = node(id).get_attribute('transform')
            return tuple(map(float, transform.removeprefix('translate(').removesuffix(')').split()))

        def distance_to_center(id):
            return hypot(*position(id))

        def distance(a, b):
            return hypot(*(x-y for x, y in zip(position(a), position(b))))

        pierre_david, david_pierre = relation('p', 'd'), relation('d', 'p')
        assert pierre_david == dict(
            attendedA=13, attendedB=24, common=13, usable=4, usableSessions=2,
            sameTeam=2, jaccard=13/24, share=1,
        )
        assert david_pierre['common'] == 13 and david_pierre['jaccard'] == pierre_david['jaccard']
        assert david_pierre['usableSessions'] == pierre_david['usableSessions']
        assert david_pierre['share'] == 13/24
        assert relation('p', 's')['common'] == relation('p', 's')['share'] == 0
        assert relation('p', 's')['sameTeam'] is None
        assert relation('p', 'o')['sameTeam'] == 0 and relation('p', 'o')['usable'] == 2
        assert relation('p', 'b')['common'] == 1 and relation('p', 'b')['usableSessions'] == 0
        assert relation('p', 'b')['sameTeam'] is None
        assert relation('x', 'n')['share'] is None and relation('x', 'n')['jaccard'] is None
        assert relation('n', 'p')['share'] is None and relation('p', 'n')['share'] == 0
        assert page.evaluate('''()=>{
            const p=proximityStatistics.mds([[0,3,4],[3,0,5],[4,5,0]]);
            const distance=(i,j)=>Math.hypot(p[i][0]-p[j][0],p[i][1]-p[j][1]);
            return Math.abs(distance(0,1)-3)<1e-6&&Math.abs(distance(0,2)-4)<1e-6&&Math.abs(distance(1,2)-5)<1e-6;
        }''')
        assert graph.locator('.proximity-node').count() == len(players)
        assert graph.locator('line,path,polyline,rect').count() == 0
        assert page.locator('#proximitySearch').count() == 0
        assert page.locator('#historyPanel').get_by_role('heading', name='Coéquipiers les plus fréquents').count() == 0
        assert distance('p', 'd') < min(distance('p', 'o'), distance('p', 's'))
        assert max(distance_to_center('p'), distance_to_center('d')) < min(
            distance_to_center('o'), distance_to_center('s'),
        )
        assert node('n').get_attribute('data-state') == 'unavailable'
        radius_p = float(node('p').locator('.proximity-bubble').get_attribute('r'))
        radius_d = float(node('d').locator('.proximity-bubble').get_attribute('r'))
        assert abs(radius_p**2/radius_d**2 - 13/24) < 1e-10
        original_positions = graph.locator('.proximity-node').evaluate_all('nodes=>nodes.map(n=>n.getAttribute("transform"))')
        page.locator('#proximityGlobalMetric').select_option('jaccard')
        assert distance('o', 'b') < distance('o', 's')
        assert distance_to_center('d') < distance_to_center('s')
        assert graph.locator('.proximity-node').evaluate_all('nodes=>nodes.map(n=>n.getAttribute("transform"))') != original_positions
        node('p').locator('.proximity-bubble').hover()
        assert 'Pierre M.' in page.locator('#proximityTooltip').inner_text()
        assert values()['Présences'] == '13'
        assert values()['Assiduité'].replace('\xa0', ' ') == '54,2 %'

        initial = graph.get_attribute('viewBox')
        page.locator('#proximityZoomIn').click()
        zoomed = graph.get_attribute('viewBox')
        assert float(zoomed.split()[2]) < float(initial.split()[2])
        bounds = graph.bounding_box()
        page.mouse.move(bounds['x'] + 22, bounds['y'] + 25)
        page.mouse.down()
        page.mouse.move(bounds['x'] + 80, bounds['y'] + 58, steps=4)
        page.mouse.up()
        assert graph.get_attribute('viewBox') != zoomed
        page.locator('#proximityReset').click()
        assert graph.get_attribute('viewBox') == initial

        node('p').press('Enter')
        assert page.locator('#proximityView').input_value() == 'orbit'
        assert node('p').get_attribute('data-center') is not None
        assert page.evaluate('''()=>{
            const menu=document.querySelector('#proximityOrbitMetric');
            menu.value='team'; menu.dispatchEvent(new Event('change'));
            const animated=document.querySelector('#proximityScene').getAnimations({subtree:true}).length>0;
            menu.value='share'; menu.dispatchEvent(new Event('change'));
            return animated;
        }''')
        assert graph.locator('.proximity-ring-label').all_text_contents() == [
            '0\xa0%', '25\xa0%', '50\xa0%', '75\xa0%', '100\xa0%',
        ]
        assert '100' in node('d').locator('.proximity-value').text_content()
        assert node('s').get_attribute('data-state') == 'zero'
        assert distance_to_center('d') < distance_to_center('o') < distance_to_center('s')
        node('d').press('Enter')
        assert node('d').get_attribute('data-center') is not None
        assert '54,2' in node('p').locator('.proximity-value').text_content()
        assert values()['Taux relatif à David'].replace('\xa0', ' ') == '54,2 %'
        assert values()['Même équipe'] == '2' and values()['Compositions exploitables'] == '4'
        page.locator('#proximityCenter').select_option('p')
        page.locator('#proximityOrbitMetric').select_option('team')
        assert graph.locator('.proximity-ring-label').all_text_contents() == ['0', '1', '2']
        assert node('d').locator('.proximity-ratio').text_content() == '2/2'
        assert node('o').locator('.proximity-ratio').text_content() == '0/1'
        node('d').focus()
        assert values()['Séances communes avec équipes'] == '2'
        page.locator('#proximityWeekday').select_option('0')
        assert node('d').locator('.proximity-ratio').text_content() == '2/1'
        page.locator('#proximityWeekday').select_option('')
        assert node('o').get_attribute('data-state') == 'zero'
        assert node('b').count() == node('s').count() == node('n').count() == 0
        assert graph.locator('[data-state=unavailable]').count() == 0
        assert distance_to_center('d') < distance_to_center('o')
        page.set_viewport_size(dict(width=390, height=900))
        page.emulate_media(color_scheme='dark')
        page.wait_for_function('document.querySelector("#proximityScene").getAnimations({subtree:true}).length===0')
        assert node('o').locator('.proximity-ratio').evaluate('''label=>{
            const {x,y,width,height}=label.getBBox();
            const radius=label.parentNode.querySelector('.proximity-bubble').r.baseVal.value;
            const furthestCorner=Math.hypot(Math.max(-x,x+width),Math.max(-y,y+height));
            return y<0&&y+height>0&&furthestCorner<radius;
        }''')
        page.locator('#proximityPanel').screenshot(path='/tmp/basket-proximity-orbit-390.png')
        page.locator('#proximityCenter').select_option('n')
        assert graph.locator('.proximity-node').count() == 1
        assert 'Aucune composition exploitable' in page.locator('#proximityStatus').inner_text()
        page.locator('#proximityOrbitMetric').select_option('share')
        assert node('p').get_attribute('data-state') == 'unavailable'

        page.locator('#proximityView').select_option('global')
        page.locator('#proximityFrom').fill('2026-10-05')
        page.locator('#proximityTo').fill('2026-10-07')
        assert '3 entraînements' in page.locator('#proximityStatus').inner_text()
        page.locator('#proximityMinimum').fill('2')
        assert graph.locator('.proximity-node').count() == 2
        page.locator('#proximityWeekday').select_option('0')
        assert graph.locator('.proximity-node').count() == 0
        page.locator('#proximityMinimum').fill('0')
        assert '1 entraînement' in page.locator('#proximityStatus').inner_text()
        assert graph.locator('.proximity-node[data-state=observed]').count() == 4
        node('o').press('Enter')
        assert graph.locator('.proximity-node').count() == len(players)
        assert node('o').get_attribute('data-center') is not None
        assert node('p').locator('.proximity-value').text_content() == '100\xa0%'
        page.locator('#proximityView').select_option('global')
        page.locator('#proximityTo').fill('2026-10-04')
        assert 'date de début' in page.locator('#proximityStatus').inner_text()
        for id in ('proximityFrom', 'proximityTo'):
            page.locator('#'+id).fill('')
        page.locator('#proximityWeekday').select_option('')
        for width, scheme in [(1280, 'light'), (768, 'light'), (390, 'dark'), (320, 'dark')]:
            page.emulate_media(color_scheme=scheme)
            page.set_viewport_size(dict(width=width, height=900))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#proximityPanel').screenshot(path=f'/tmp/basket-proximity-{width}.png')
        page.locator('#statisticsMode').select_option('match')
        assert page.locator('#proximityPanel').is_hidden() and page.locator('#matchRelationshipsPanel').is_visible()
        page.locator('#statisticsMode').select_option('training')
        assert page.locator('#proximityPanel').is_visible()
        with page.expect_download() as downloaded:
            page.locator('#exportBtn').click()
        backup = json.loads(Path(downloaded.value.path()).read_text())
        assert set(backup) == {'version', 'players', 'sessions', 'matches', 'statisticsWeekdays'}
        backup['players'] = [p for p in backup['players'] if p['id'] != 'o']
        page.locator('#importFile').set_input_files(dict(
            name='archives.json', mimeType='application/json', buffer=json.dumps(backup).encode(),
        ))
        page.wait_for_function('document.querySelector("#importFile").value===""')
        assert node('o').count() == 1
        before = graph.locator('.proximity-node').evaluate_all('nodes=>nodes.map(n=>n.getAttribute("transform"))')
        backup['sessions'] = [dict(date=session['date'], players=session['players'], teams=[]) for session in backup['sessions']]
        page.locator('#importFile').set_input_files(dict(
            name='presences-sans-equipes.json', mimeType='application/json', buffer=json.dumps(backup).encode(),
        ))
        page.wait_for_function('document.querySelector("#importFile").value===""')
        assert graph.locator('.proximity-node').evaluate_all('nodes=>nodes.map(n=>n.getAttribute("transform"))') == before
        assert not errors, errors
        browser.close()
finally:
    server.shutdown()

print('PASS: shared-session distances, attendance-centered layout, MDS, orbital metrics, filters, interaction, responsive and dark mode.')
