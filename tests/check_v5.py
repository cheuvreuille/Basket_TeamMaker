"""Browser checks for both interfaces. Pass --screenshots DIR to capture the V5 release views."""

import argparse
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from basket_testing import select_backup, upload_backup, wait_for_import


ROOT = Path(__file__).resolve().parents[1]
APP = 'basket-equipes-autonome.html'
BASELINE = '618a0ce'
TODAY = datetime(2026, 12, 9, 10, tzinfo=timezone.utc)
SESSION_DATES = ['2026-10-28', '2026-11-04', '2026-11-09', '2026-11-12', '2026-11-17',
                 '2026-11-23', '2026-11-26', '2026-12-02', '2026-12-07']
ROSTER_NAMES = [
    'Élodie Martin', 'Alexandre Nguyen', 'Benjamin Laurent', 'Camille Lefèvre', 'David Moreau',
    'Farah Bernard', 'Gabriel Petit', 'Hugo Richard', 'Inès Robert',
    'Jules Fontaine', 'Léa Duval', 'Malik Simon', 'Nathan Garcia', 'Samira Roux', 'Zoé Thomas',
]
SKILLS = ['creation', 'shooting', 'rebound', 'speed', 'defense', 'stamina']


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def make_backup():
    squads = [dict(id='senior', name='Seniors loisirs'), dict(id='u18', name='U18')]
    roster = [
        dict(id=f'p{i}', name=name, height=162 + (i * 13) % 38,
             level=2 + i % 4, gender='female' if i in (0, 3, 5, 8, 10, 13, 14) else 'male',
             primaryPosition=i % 5 + 1, secondaryPositions=[(i + 2) % 5 + 1],
             skills={key: 1 + (i + point * (i % 3 + 1)) % 5 for point, key in enumerate(SKILLS)},
             teamwork=i % 3 - 1, licenseStatus='inProgress' if i in (2, 8) else 'completed',
             squadIds=['senior'], presentSquadIds=['senior'] if i < 13 else [])
        for i, name in enumerate(ROSTER_NAMES)
    ]
    sessions = []
    for i, (date, count) in enumerate(zip(SESSION_DATES, (9, 11, 8, 7, 13, 9, 12, 10, 14))):
        others = list(range(3 + i, 15)) + list(range(3, 3 + i))
        rest = others[:count - (3 if i < 3 else 2)]
        selected = ([0] if i < 3 else []) + [1, 2] + rest
        teams = [
            dict(id=f'{i}-1', name='Équipe 1', color='#171717', playerIds=[f'p{j}' for j in selected if j % 2]),
            dict(id=f'{i}-2', name='Équipe 2', color='#ffffff', playerIds=[f'p{j}' for j in selected if j % 2 == 0]),
        ]
        sessions.append(dict(id=f's{i}', squadId='senior', date=date, players=[roster[j] for j in selected],
                             compositions=[dict(id=f'c{i}', source='local', teams=teams, bench=[])]))
    matches = [
        dict(id=f'm{i}', squadId='senior', date=date, opponent=opponent, players=roster[2:10],
             starters=[p['id'] for p in roster[2:7]], substitutes=[p['id'] for p in roster[7:10]])
        for i, (date, opponent) in enumerate([('2026-11-15', 'Les Lynx'), ('2026-12-06', 'Les Aigles')])
    ]
    youth = [dict(id=f'y{i}', name=name, height=174 + i, level=3, primaryPosition=1,
                  squadIds=['u18'], presentSquadIds=['u18'], licenseStatus='completed')
             for i, name in enumerate(('Andrea Colin', 'Bilal Roy', 'Maé Vidal', 'Sacha Leduc'))]
    return dict(version=2, squads=squads, players=roster + youth, sessions=sessions, matches=matches,
                statisticsWeekdays=list(range(7)))


def store_snapshot(page):
    return page.evaluate('''() => Object.fromEntries([
        'basket-balancer-v1','basket-squads-v1','basket-sessions-v2','basket-matches-v1','basket-statistics-weekdays'
    ].map(key => [key,localStorage.getItem(key)]))''')


def select_appearance(page, *, version=None, palette=None, mode=None):
    page.locator('#configTab').click()
    for field, value in (('interfaceVersion', version), ('appearancePalette', palette), ('appearanceMode', mode)):
        if value is not None:
            page.locator('#' + field).select_option(value)


def open_tab(page, name):
    page.locator(f'#{name}Tab').click()


def training_step(page, step):
    page.locator(f'.training-steps [data-training-step="{step}"]').click()
    expect(page.locator('#trainingPanel')).to_have_attribute('data-step', step)


def change_team_count(page, count):
    page.locator(f'.team-segments label:has(input[value="{count}"])').click()
    expect(page.locator('#teamCount')).to_have_value(str(count))


def export(page):
    with page.expect_download() as downloaded:
        page.locator('#exportBtn').click()
    return json.loads(Path(downloaded.value.path()).read_text())


def no_overflow(page):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (
        page.viewport_size, page.locator('[role=tab][aria-selected=true]').get_attribute('id'),
        page.evaluate('document.documentElement.scrollWidth'),
    )


def capture(page, directory, name, locator=None, full_page=True):
    if directory is None:
        return
    page.evaluate('()=>{document.activeElement?.blur();window.scrollTo(0,0)}')
    if locator:
        page.locator(locator).screenshot(path=directory / name, animations='disabled',
                                         style='header { position: static!important }')
    else:
        page.screenshot(path=directory / name, full_page=full_page, animations='disabled')


def verify_engine_source():
    previous = subprocess.check_output(['git', 'show', f'{BASELINE}:{APP}'], cwd=ROOT, text=True)
    current = (ROOT / APP).read_text()
    def engines(source):
        return source[source.index('const ENGINE_V1='):source.index("$(\'engineVersion\').innerHTML")]
    assert engines(previous) == engines(current)
    return previous


def compare_classic(browser, url, previous, backup, directory):
    # The version badge is the only intentional visual change outside Configuration.
    for width in (1440, 390):
        screens = []
        for source in (previous, None):
            page = browser.new_page(viewport=dict(width=width, height=960), timezone_id='Europe/Paris')
            page.clock.set_fixed_time(TODAY)
            if source:
                page.route(url, lambda route: route.fulfill(body=source, content_type='text/html; charset=utf-8'))
            page.goto(url)
            upload_backup(page, backup)
            if width == 1440:
                capture(page, directory, '01-v4-avant.png' if source else '02-v4-apres.png')
            page.locator('#appVersion').evaluate("badge=>badge.textContent='Version 4.0.2'")
            shots = []
            for name in ('roster', 'training', 'training-composition', 'match', 'history', 'history-match'):
                open_tab(page, name.split('-')[0])
                if name == 'training-composition':
                    page.evaluate('''() => {
                        const originalRandom = Math.random;
                        let seed = 437;
                        Math.random = () => (seed = Math.imul(seed, 1664525) + 1013904223 >>> 0) / 4294967296;
                        try { document.getElementById('generateBtn').click(); }
                        finally { Math.random = originalRandom; }
                    }''')
                if name == 'history-match':
                    page.locator('#statisticsMode').select_option('match')
                page.evaluate('window.scrollTo(0,0)')
                shots.append(page.screenshot(full_page=True, animations='disabled'))
            screens.append(shots)
            page.close()
        labels = ('effectif', 'entraînement', 'composition', 'match', 'statistiques entraînement', 'statistiques match')
        for label, old, updated in zip(labels, *screens):
            assert old == updated, f'Différence visuelle V4 ({width} px, {label})'
        print(f'PASS: exact V4 rendering at {width} px outside the version badge and Configuration.')


def check_preferences(page, url):
    root = page.locator('html')
    history = page.locator('#proximityPanel')
    expect(page.locator('#appVersion')).to_have_text('Version 5.0.0')
    expect(page.locator('#homeTab')).to_be_hidden()
    assert root.get_attribute('data-interface') == 'v4' and root.get_attribute('data-styled') is None
    page.emulate_media(color_scheme='dark')
    assert history.evaluate('panel=>getComputedStyle(panel).getPropertyValue("--map-bg").trim()') == '#0d2030'
    before = store_snapshot(page)
    for version in ('v4', 'v5'):
        for palette in ('classic', 'sport'):
            for mode in ('light', 'dark', 'auto'):
                page.emulate_media(color_scheme='dark')
                select_appearance(page, version=version, palette=palette, mode=mode)
                assert root.get_attribute('data-interface') == version and root.get_attribute('data-palette') == palette
                assert root.get_attribute('data-theme') == ('light' if mode == 'light' else 'dark')
                expect(page.locator('#configTab')).to_have_attribute('aria-selected', 'true')
                if mode == 'auto':
                    page.emulate_media(color_scheme='light')
                    expect(root).to_have_attribute('data-theme', 'light')
    select_appearance(page, version='v5', palette='sport', mode='dark')
    page.reload()
    expect(page.locator('#homeTab')).to_have_attribute('aria-selected', 'true')
    assert root.get_attribute('data-palette') == 'sport' and root.get_attribute('data-theme') == 'dark'
    open_tab(page, 'config')
    page.locator('#resetAppearance').click()
    expect(page.locator('#interfaceVersion')).to_have_value('v4')
    expect(page.locator('#appearancePalette')).to_have_value('classic')
    expect(page.locator('#appearanceMode')).to_have_value('historical')
    assert root.get_attribute('data-theme') is None
    assert store_snapshot(page) == before
    page.goto(url)
    expect(page.locator('#rosterTab')).to_have_attribute('aria-selected', 'true')


def verify_dashboard(page, backup, directory):
    select_appearance(page, version='v5', palette='classic', mode='light')
    open_tab(page, 'home')
    metric = lambda key: page.locator(f'[data-dashboard-metric="{key}"] dd')
    expect(metric('roster')).to_have_text('15')
    expect(metric('sessions')).to_have_text('9')
    expect(metric('matches')).to_have_text('2')
    expected_mean = sum(len(session['players']) for session in backup['sessions']) / len(backup['sessions'])
    assert abs(float(metric('mean').inner_text().replace(',', '.')) - expected_mean) < .051
    assert abs(float(metric('rate').inner_text().split()[0].replace(',', '.')) - 100 * expected_mean / 15) < .051
    expect(page.locator('#dashboardPeriod')).to_contain_text('28/10/2026')
    expect(page.locator('.dashboard-bars li')).to_have_count(8)
    expect(page.locator('.dashboard-bars time').last).to_have_attribute('datetime', '2026-12-07')
    expect(page.locator('#dashboardActivity')).to_contain_text('Les Aigles')
    expect(page.locator('#dashboardAttention')).to_contain_text('Élodie Martin')
    expect(page.locator('#dashboardAttention')).to_contain_text('licences à vérifier')
    expect(page.locator('#dashboardAttention')).to_contain_text('Binôme peu associé')
    capture(page, directory, '03-accueil-v5-classique.png')
    select_appearance(page, palette='sport', mode='dark')
    open_tab(page, 'home')
    capture(page, directory, '04-accueil-v5-sport-sombre.png')

    page.locator('#activeSquad').select_option('u18')
    expect(metric('roster')).to_have_text('4')
    expect(metric('sessions')).to_have_text('0')
    expect(page.locator('#dashboardAttention')).not_to_contain_text('Binôme peu associé')
    page.locator('#activeSquad').select_option('senior')
    page.locator('.dashboard-bars button').first.click()
    expect(page.locator('#historyDay')).to_have_value('s1')
    open_tab(page, 'home')
    page.locator('#dashboardActivity [data-dashboard-action="match-stats"]').click()
    expect(page.locator('#historyMatch')).to_have_value('m1')

    open_tab(page, 'home')
    with page.expect_download() as event:
        page.get_by_role('button', name='Exporter les données', exact=True).last.click()
    saved = json.loads(Path(event.value.path()).read_text())
    assert set(saved) == set(backup) and len(saved['sessions']) == 9
    return saved


def verify_drafts_and_editors(page):
    open_tab(page, 'match')
    page.locator('#matchDate').fill('2026-12-09')
    page.locator('#matchOpponent').fill('Les Panthères')
    for index in range(5):
        page.locator(f'[data-match-player="p{index}"]').check()
    page.locator('#matchStarter_1').select_option('p0')
    select_appearance(page, version='v4')
    select_appearance(page, version='v5', palette='classic', mode='light')
    open_tab(page, 'match')
    expect(page.locator('#matchOpponent')).to_have_value('Les Panthères')
    expect(page.locator('#matchStarter_1')).to_have_value('p0')
    for index in range(1, 5):
        page.locator(f'#matchStarter_{index+1}').select_option(f'p{index}')
    page.locator('#saveMatch').click()
    expect(page.locator('#matchStatus')).to_contain_text('Match enregistré')
    open_tab(page, 'home')
    expect(page.locator('[data-dashboard-metric="matches"] dd')).to_have_text('3')

    open_tab(page, 'history')
    page.locator('#statisticsMode').select_option('training')
    page.locator('#historyDay').select_option('s1')
    name = page.locator('#sessionEditor .history-player-name').first
    name.fill('Correction en cours')
    select_appearance(page, version='v4')
    select_appearance(page, version='v5')
    open_tab(page, 'history')
    expect(name).to_have_value('Correction en cours')
    assert all(p['name'] != 'Correction en cours' for s in export(page)['sessions'] for p in s['players'])

    open_tab(page, 'home')
    page.locator('[data-dashboard-action="add-player"]').click()
    expect(page.locator('#playerName')).to_be_focused()
    page.locator('#playerName').fill('Mica Robin')
    page.locator('#primaryPosition').select_option('2')
    page.locator('#saveBtn').click()
    card = page.get_by_role('button', name='Ouvrir la fiche de Mica Robin')
    card.click()
    page.locator('#licenseStatus').select_option('completed')
    select_appearance(page, palette='sport')
    open_tab(page, 'roster')
    expect(page.locator('#licenseStatus')).to_have_value('completed')
    page.locator('#saveBtn').click()
    card.click()
    page.once('dialog', lambda dialog: dialog.accept())
    page.locator('#deletePlayerBtn').click()
    expect(card).to_have_count(0)


def verify_training(page, directory):
    page.set_viewport_size(dict(width=390, height=866))
    open_tab(page, 'home')
    page.locator('[data-dashboard-action="training"]').click()
    expect(page.locator('#presentCount')).to_have_text('13 / 15 présents')
    page.locator('#attendanceSearch').fill('elodie')
    expect(page.locator('#attendanceRoster label:visible')).to_have_count(1)
    page.get_by_role('checkbox', name='Présence de Élodie Martin').uncheck()
    expect(page.locator('#presentCount')).to_have_text('12 / 15 présents')
    page.get_by_role('checkbox', name='Présence de Élodie Martin').check()
    page.locator('#attendanceSearch').fill('')
    capture(page, directory, '05-presences-v5-mobile.png', full_page=False)

    page.get_by_role('button', name='Continuer vers la composition').click()
    expect(page.locator('#compositionHelp')).to_contain_text('7 / 6')
    page.locator('.team-segments input[value="2"]').focus()
    page.keyboard.press('ArrowRight')
    expect(page.locator('#teamCount')).to_have_value('3')
    expect(page.locator('#compositionHelp')).to_contain_text('5 / 4 / 4')
    training_step(page, 'attendance')
    expect(page.locator('#presentCount')).to_have_text('13 / 15 présents')
    training_step(page, 'composition')
    page.locator('#trainingAdvanced summary').click()
    for engine in ('1.0', '2.0', '3.0', '4.0'):
        training_step(page, 'composition')
        page.locator('#engineVersion').select_option(engine)
        for count in (2, 3, 4):
            training_step(page, 'composition')
            change_team_count(page, count)
            page.locator('#generateBtn').click()
            expect(page.locator('#trainingPanel')).to_have_attribute('data-step', 'validation')
            expect(page.locator('#teams .team')).to_have_count(count)
            expect(page.locator('#resultMeta')).to_contain_text('Moteur v' + engine)
            expect(page.locator('.team-plot-row')).to_have_count(8)
            assert page.evaluate('()=>new Set(lastResult.teams.flat()).size===13')

    training_step(page, 'composition')
    change_team_count(page, 2)
    page.locator('#generateBtn').click()
    page.locator('#teams [data-team="0"] .team-custom-color').fill('#2563ab')
    page.locator('#teams [data-team="1"] .team-palette').select_option('#ffffff')
    palette = page.locator('#teams [data-team="0"] .team-palette')
    expect(palette.locator('option:checked')).to_have_text('Personnalisée')
    assert palette.evaluate('select => select.clientWidth >= select.parentElement.clientWidth - 2')
    save_button = page.get_by_role('button', name='Enregistrer la composition')
    copy_button = page.get_by_role('button', name='Copier les équipes')
    assert save_button.bounding_box()['y'] == copy_button.bounding_box()['y']
    capture(page, directory, '06-deux-equipes-v5-mobile.png', full_page=False)
    before = page.locator('#teamComparisonBars').inner_text()
    page.locator('[data-team="0"] .move-player').first.select_option('1')
    assert page.locator('#teamComparisonBars').inner_text() != before
    expect(page.locator('#teamSummary')).to_contain_text('joueur')
    page.locator('#teamRadar summary').click()
    expect(page.locator('#teamRadarPlot .radar-series')).to_have_count(2)
    before = page.evaluate('JSON.stringify(lastResult)')
    select_appearance(page, version='v4', mode='dark')
    open_tab(page, 'training')
    expect(page.locator('#teams .team')).to_have_count(2)
    select_appearance(page, version='v5', mode='light')
    open_tab(page, 'training')
    assert page.evaluate('JSON.stringify(lastResult)') == before
    expect(page.locator('#teams [data-team="0"] .team-custom-color')).to_have_value('#2563ab')
    assert page.locator('#teams [data-team="0"]').evaluate('card=>getComputedStyle(card).borderTopColor') == 'rgb(37, 99, 171)'
    expect(page.locator('#teamRadar')).to_have_attribute('open', '')
    assert page.locator('#teamRadarPlot .radar-series').first.get_attribute('stroke-dasharray') != (
        page.locator('#teamRadarPlot .radar-series').last.get_attribute('stroke-dasharray'))

    page.set_viewport_size(dict(width=1440, height=1000))
    training_step(page, 'composition')
    change_team_count(page, 3)
    page.locator('#generateBtn').click()
    page.locator('#teams [data-team="2"] .team-palette').select_option('#9333ea')
    capture(page, directory, '07-trois-equipes-v5-desktop.png', full_page=False)
    capture(page, directory, '08-comparaison-v5.png', '#teamComparisonBars')
    capture(page, directory, '09-radar-v5.png', '#teamRadar')
    page.locator('#saveSessionBtn').click()
    expect(page.locator('#notice')).to_contain_text('Séance du 09/12/2026 enregistrée')
    open_tab(page, 'home')
    expect(page.locator('[data-dashboard-metric="sessions"] dd')).to_have_text('10')
    open_tab(page, 'config')
    capture(page, directory, '10-configuration-v5.png')
    page.reload()
    expect(page.locator('#homeTab')).to_have_attribute('aria-selected', 'true')
    expect(page.locator('#teamCount')).to_have_value('3')
    expect(page.locator('#engineVersion')).to_have_value('4.0')


def verify_responsive(page):
    for width in (320, 375, 390, 430, 768, 1024, 1440, 1920):
        page.set_viewport_size(dict(width=width, height=870))
        for name in ('home', 'roster', 'config', 'match', 'history'):
            open_tab(page, name)
            no_overflow(page)
            assert page.locator('#activeSquad').is_visible()
        open_tab(page, 'training')
        training_step(page, 'attendance')
        no_overflow(page)
        training_step(page, 'composition')
        no_overflow(page)
        training_step(page, 'validation')
        no_overflow(page)

    page.set_viewport_size(dict(width=390, height=820))
    page.emulate_media(reduced_motion='reduce')
    page.locator('#homeTab').focus()
    page.keyboard.press('ArrowRight')
    expect(page.locator('#trainingTab')).to_be_focused()
    expect(page.locator('#trainingTab')).to_have_attribute('aria-selected', 'true')
    assert page.locator('#trainingTab').evaluate('button=>getComputedStyle(button).transitionDuration') == '0s'
    assert page.locator('#trainingTab').bounding_box()['height'] >= 44


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--screenshots', type=Path)
    directory = parser.parse_args().screenshots
    if directory is not None:
        directory.mkdir(parents=True, exist_ok=True)
    previous = verify_engine_source()
    backup = make_backup()
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}/{APP}'
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
            compare_classic(browser, url, previous, backup, directory)
            page = browser.new_page(viewport=dict(width=1440, height=1000), timezone_id='Europe/Paris')
            page.clock.set_fixed_time(TODAY)
            page.add_init_script('''window.policyErrors=[];
                document.addEventListener('securitypolicyviolation', event=>{
                    window.policyErrors.push(event.violatedDirective+' '+event.blockedURI);
                });''')
            errors = []
            policy_errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('console', lambda message: policy_errors.append(message.text)
                    if 'Content Security Policy' in message.text else None)
            page.goto(url)
            upload_backup(page, backup)
            check_preferences(page, url)
            normalized = verify_dashboard(page, backup, directory)
            verify_drafts_and_editors(page)
            verify_training(page, directory)
            open_tab(page, 'home')
            page.locator('[data-dashboard-action="generate"]').click()
            expect(page.locator('#trainingPanel')).to_have_attribute('data-step', 'validation')
            verify_responsive(page)
            select_appearance(page, palette='sport', mode='dark')
            select_backup(page, normalized['players'])
            expect(page.locator('#legacyImportDialog')).to_be_visible()
            assert page.locator('#legacyImportDialog').evaluate('dialog=>getComputedStyle(dialog).backgroundColor') == 'rgb(30, 41, 59)'
            page.locator('#legacyImportDialog').get_by_role('button', name='Annuler').click()
            wait_for_import(page)
            assert not page.evaluate('window.policyErrors'), page.evaluate('window.policyErrors')
            assert not policy_errors, policy_errors
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
    print('PASS: V5 dashboard, 12 appearance combinations, draft retention, all engines and team counts, responsive layouts, keyboard and CSP.')


if __name__ == '__main__':
    main()
