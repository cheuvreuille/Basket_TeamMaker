"""Run: python3 tests/check_squads.py (Playwright + Chromium)."""

from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json

from playwright.sync_api import sync_playwright
from basket_testing import select_backup, upload_backup, wait_for_import


ROOT = Path(__file__).resolve().parents[1]
DAY = '2026-12-07'


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def export(page):
    with page.expect_download() as downloaded:
        page.locator('#exportBtn').click()
    return json.loads(Path(downloaded.value.path()).read_text())


server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
Thread(target=server.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{server.server_port}/basket-equipes-autonome.html'
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
        page = browser.new_page(timezone_id='Europe/Paris', viewport=dict(width=1180, height=920))
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.clock.set_fixed_time(datetime(2026, 12, 7, 10, tzinfo=timezone.utc))
        page.goto(url)
        active = page.locator('#activeSquad')
        assert active.is_disabled()
        usual_color = page.locator('#trainingTab').evaluate('button=>getComputedStyle(button).backgroundColor')
        assert all(page.locator(tab).evaluate('button=>getComputedStyle(button).backgroundColor') != usual_color
                   for tab in ('#rosterTab', '#configTab'))
        page.locator('#configTab').click()
        for name in ('U18', 'Seniors'):
            page.locator('#squadName').fill(name)
            page.get_by_role('button', name='Créer une équipe').click()
        assert page.locator('#squadList li > span').all_text_contents() == ['U18', 'Seniors']
        u18, senior = active.locator('option').evaluate_all('options=>options.map(option=>option.value)')
        assert active.input_value() == u18

        page.locator('#rosterTab').click()
        player_squads = page.locator('#playerSquadOptions')
        license_select = page.locator('#licenseStatus')
        assert player_squads.get_by_role('checkbox', name='U18').is_checked()
        assert license_select.locator('option').all_text_contents() == ['Pas fait', 'En cours', 'Faite']

        for name, assigned in [('Alex', ('U18', 'Seniors')), ('Lou', ('U18', 'Seniors')),
                               ('Eli', ('U18', 'Seniors')), ('Mia', ('U18', 'Seniors')),
                               ('Sam', ('U18', 'Seniors')), ('Hugo', ('U18',)), ('Sara', ('Seniors',))]:
            page.locator('#playerName').fill(name)
            page.locator('#primaryPosition').select_option('1')
            for team in ('U18', 'Seniors'):
                player_squads.get_by_role('checkbox', name=team).set_checked(team in assigned)
            page.locator('#saveBtn').click()

        roster = page.locator('#roster')
        roster_filter = page.locator('#rosterSquad')
        roster_filter.select_option(senior)
        assert roster.locator('.name').all_text_contents() == ['Alex', 'Eli', 'Lou', 'Mia', 'Sam', 'Sara']
        roster.get_by_role('button', name='Ouvrir la fiche de Alex').click()
        assert license_select.input_value() == 'notStarted'
        assert player_squads.locator('input:checked').count() == 2
        license_select.select_option('inProgress')
        page.locator('#saveBtn').click()
        roster_filter.select_option(u18)
        assert 'Sara' not in roster.locator('.name').all_text_contents()
        assert 'Hugo' in roster.locator('.name').all_text_contents()
        roster_filter.select_option('')
        assert roster.locator('.name').count() == 7

        page.locator('#trainingTab').click()
        training_squad = page.locator('#trainingPanel [data-active-squad]')
        assert training_squad.inner_text() == 'U18'
        alex_attendance = page.get_by_role('checkbox', name='Présence de Alex')
        alex_attendance.uncheck()
        page.locator('#generateBtn').click()
        page.locator('#saveSessionBtn').click()
        first = export(page)['sessions'][0]
        assert first['squadId'] == u18 and first['date'] == DAY and len(first['players']) == 5
        assert 'Alex' not in [player['name'] for player in first['players']]
        active.select_option(senior)
        assert training_squad.inner_text() == 'Seniors'
        assert alex_attendance.is_checked() and page.locator('#saveSessionBtn').is_disabled()
        assert not page.get_by_role('checkbox', name='Présence de Hugo').count()
        page.locator('#generateBtn').click()
        page.locator('#saveSessionBtn').click()
        assert not page.locator('#sessionSaveDialog').is_visible()
        saved = export(page)['sessions']
        assert {session['squadId']: len(session['players']) for session in saved} == {u18: 5, senior: 6}
        assert all(session['date'] == DAY for session in saved)

        # A late generation requested for the preceding squad must not appear in the new squad.
        page.locator('#configTab').click()
        page.locator('#apiKey').fill('cle-de-test')
        page.locator('#trainingTab').click()
        page.evaluate('''()=>{
            window.originalOptimize=browserOptimize;
            browserOptimize=({players})=>new Promise(resolve=>{window.pendingAI={players,resolve}});
        }''')
        page.locator('#aiBtn').click()
        active.select_option(u18)
        page.evaluate('''()=>{
            const {players,resolve}=window.pendingAI,ids=players.map(p=>p.id);
            resolve({teams:[ids.slice(0,3),ids.slice(3)],bench:[]});
            browserOptimize=window.originalOptimize;
        }''')
        page.wait_for_function('()=>!document.getElementById("aiBtn").disabled')
        assert page.locator('#saveSessionBtn').is_disabled() and not page.locator('#teams .team').count()

        def save_match(team, opponent):
            active.select_option(team)
            page.locator('#matchTab').click()
            assert page.locator('#matchPanel [data-active-squad]').inner_text() == active.locator('option:checked').inner_text()
            page.locator('#matchOpponent').fill(opponent)
            player_inputs = page.locator('#matchRoster input')
            ids = player_inputs.evaluate_all('inputs=>inputs.map(input=>input.dataset.matchPlayer)')
            assert len(ids) == 6
            for index in range(5):
                player_inputs.nth(index).check()
                page.locator(f'#matchStarter_{index+1}').select_option(ids[index])
            page.locator('#saveMatch').click()
            assert 'Match enregistré.' in page.locator('#matchStatus').inner_text()

        save_match(u18, 'Lions')
        save_match(senior, 'Tigres')
        page.locator('#historyTab').click()
        statistics_mode = page.locator('#statisticsMode')
        assert page.locator('#sessionEditor [data-active-squad]').inner_text() == 'Seniors'
        assert page.locator('#attendanceData tbody td').all_text_contents() == ['07/12/2026', '6']
        assert 'Hugo' not in page.locator('#participationData').inner_text()
        assert 'Sara' in page.locator('#proximityScene').text_content()
        active.select_option(u18)
        assert page.locator('#attendanceData tbody td').all_text_contents() == ['07/12/2026', '5']
        assert 'Sara' not in page.locator('#proximityScene').text_content()
        page.locator('#newManualSession').click()
        assert 'Sara' not in page.locator('#historyAddPlayer option').all_text_contents()
        assert 'Alex' in page.locator('#historyAddPlayer option').all_text_contents()
        page.locator('#cancelManualSession').click()
        statistics_mode.select_option('match')
        assert 'Lions' in page.locator('#historyMatch').inner_text()
        active.select_option(senior)
        assert 'Tigres' in page.locator('#historyMatch').inner_text()
        assert page.locator('#matchHistoryDetails [data-active-squad]').inner_text() == 'Seniors'
        assert 'Lions' not in page.locator('#attendanceData').text_content()
        assert page.locator('#sessionCount').inner_text() == '1 match'

        backup = export(page)
        assert backup['version'] == 2 and len(backup['matches']) == 2
        alex = next(player for player in backup['players'] if player['name'] == 'Alex')
        assert alex['squadIds'] == [u18, senior] and alex['presentSquadIds'] == [senior]
        assert alex['licenseStatus'] == 'inProgress'
        page.reload()
        assert active.input_value() == senior
        active.select_option(u18)
        page.locator('#trainingTab').click()
        assert not alex_attendance.is_checked()
        restored = browser.new_page()
        restored.goto(url)
        upload_backup(restored, backup)
        assert export(restored) == backup
        invalid = dict(backup, sessions=[dict(first, squadId='unknown-squad')])
        alerts = []
        restored.once('dialog', lambda alert: (alerts.append(alert.message), alert.dismiss()))
        upload_backup(restored, invalid)
        assert 'équipe inconnue' in alerts[0] and export(restored) == backup

        # A modern backup may contain both assigned and unassigned activities.
        incomplete = dict(backup, sessions=[dict(session) for session in backup['sessions']],
                          matches=[dict(match) for match in backup['matches']])
        next(session for session in incomplete['sessions'] if session['squadId'] == senior).pop('squadId')
        next(match for match in incomplete['matches'] if match['squadId'] == senior)['squadId'] = None
        select_backup(restored, incomplete)
        restored.locator('#legacyImportDialog').wait_for()
        assert '1 séance et 1 match' in restored.locator('#importSquadDescription').inner_text()
        restored.locator('#legacySquad').select_option(u18)
        restored.locator('#confirmLegacyImport').click()
        assert restored.locator('#legacyImportDialog').is_visible()
        assert 'déjà une séance' in restored.locator('#importSquadError').inner_text()
        restored.locator('#legacyImportDialog').get_by_role('button', name='Annuler').click()
        wait_for_import(restored)
        assert export(restored) == backup
        select_backup(restored, incomplete)
        restored.locator('#legacySquad').select_option(senior)
        restored.locator('#confirmLegacyImport').click()
        wait_for_import(restored)
        assert export(restored) == backup

        # A file without defined teams can create one for the activity history alone.
        empty_roster = browser.new_page()
        empty_roster.goto(url)
        only_match = dict(incomplete['matches'][0], squadId='')
        upload_backup(empty_roster, dict(version=2, squads=[], players=[], matches=[only_match]))
        imported = export(empty_roster)
        assert len(imported['squads']) == 1 and imported['players'] == []
        assert imported['matches'][0]['squadId'] == imported['squads'][0]['id']
        empty_roster.close()
        restored.close()

        # A legacy source can be cancelled or brought into a new squad without replacing other squads.
        old_players = [dict(id=f'old{i}', name=f'Ancien {i}', height=175, level=3) for i in range(5)]
        old_session = dict(id='old-session', date=DAY, players=old_players, teams=[])
        old_match = dict(id='old-match', date=DAY, opponent='Ours', players=old_players,
                         starters=[p['id'] for p in old_players], substitutes=[])
        old_backup = dict(version=1, players=old_players, sessions=[old_session], matches=[old_match])
        select_backup(page, old_backup)
        dialog = page.locator('#legacyImportDialog')
        dialog.get_by_role('button', name='Annuler').click()
        wait_for_import(page)
        assert export(page) == backup
        select_backup(page, old_backup)
        page.locator('#legacySquad').select_option('')
        page.locator('#legacySquadName').fill('Loisirs')
        page.locator('#confirmLegacyImport').click()
        wait_for_import(page)
        migrated = export(page)
        leisure = active.input_value()
        assert active.locator('option:checked').text_content() == 'Loisirs'
        assert len(migrated['players']) == 12 and len(migrated['squads']) == 3
        assert all(p['licenseStatus'] == 'notStarted' and p['squadIds'] == [leisure]
                   for p in migrated['players'] if p['id'].startswith('old'))
        assert {s['squadId'] for s in migrated['sessions']} == {u18, senior, leisure}
        assert {m['squadId'] for m in migrated['matches']} == {u18, senior, leisure}
        page.locator('#rosterTab').click()
        roster.get_by_role('button', name='Ouvrir la fiche de Ancien 0').click()
        license_select.select_option('completed')
        player_squads.get_by_role('checkbox', name='U18').check()
        page.locator('#saveBtn').click()
        updated = next(p for p in export(page)['players'] if p['id'] == 'old0')
        assert updated['primaryPosition'] is None and updated['licenseStatus'] == 'completed'
        assert updated['squadIds'] == [u18, leisure]

        # Earlier browser storage is upgraded even without a file import.
        prior = browser.new_page()
        prior.goto(url)
        prior.evaluate('''backup=>{
            localStorage.setItem('basket-balancer-v1',JSON.stringify(backup.players));
            localStorage.setItem('basket-sessions-v2',JSON.stringify(backup.sessions));
            localStorage.setItem('basket-matches-v1',JSON.stringify(backup.matches));
        }''', old_backup)
        prior.reload()
        local_upgrade = export(prior)
        assert len(local_upgrade['squads']) == 1
        historical = local_upgrade['squads'][0]['id']
        assert local_upgrade['sessions'][0]['squadId'] == local_upgrade['matches'][0]['squadId'] == historical
        assert all(p['squadIds'] == [historical] and p['licenseStatus'] == 'notStarted'
                   for p in local_upgrade['players'])
        prior.close()

        for width in (320, 390):
            page.set_viewport_size(dict(width=width, height=840))
            for tab in ('#configTab', '#rosterTab', '#trainingTab', '#matchTab', '#historyTab'):
                page.locator(tab).click()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('#configTab').click()
        before = export(page)
        page.once('dialog', lambda dialog: dialog.accept('U18'))
        page.get_by_role('button', name='Renommer Loisirs').click()
        assert 'déjà ce nom' in page.locator('#squadStatus').inner_text()
        page.once('dialog', lambda dialog: dialog.accept('Loisirs mixtes'))
        page.get_by_role('button', name='Renommer Loisirs').click()
        renamed = export(page)
        assert renamed == dict(before, squads=[dict(squad, name='Loisirs mixtes') if squad['id'] == leisure else squad
                                               for squad in before['squads']])
        assert active.input_value() == leisure and active.locator('option:checked').inner_text() == 'Loisirs mixtes'

        delete = page.get_by_role('button', name='Supprimer Loisirs mixtes')
        page.once('dialog', lambda dialog: dialog.dismiss())
        delete.click()
        assert export(page) == renamed
        page.evaluate('''()=>{
            const write=Storage.prototype.setItem;
            Storage.prototype.setItem=function(key,value){
                if(key==='basket-matches-v1'){
                    Storage.prototype.setItem=write;
                    throw Error('Échec simulé');
                }
                return write.call(this,key,value);
            };
        }''')
        page.once('dialog', lambda dialog: dialog.accept())
        delete.click()
        assert 'Échec simulé' in page.locator('#squadStatus').inner_text()
        page.reload()
        assert export(page) == renamed

        page.locator('#configTab').click()
        page.once('dialog', lambda dialog: dialog.accept())
        delete.click()
        result = export(page)
        assert active.input_value() == u18
        assert [squad['id'] for squad in result['squads']] == [u18, senior]
        assert result['sessions'] == backup['sessions'] and result['matches'] == backup['matches']
        assert len(result['players']) == len(renamed['players'])
        assert all(leisure not in p['squadIds'] and leisure not in p['presentSquadIds'] for p in result['players'])
        assert next(p for p in result['players'] if p['id'] == 'old0')['squadIds'] == [u18]
        assert next(p for p in result['players'] if p['id'] == 'old1')['squadIds'] == []
        page.reload()
        assert export(page) == result and active.input_value() == u18

        # A local read failure must preserve the stored bytes until a valid backup restores them.
        page.evaluate('localStorage.setItem("basket-balancer-v1", "illisible")')
        page.reload()
        page.locator('#playerName').fill('Nouveau joueur')
        page.locator('#primaryPosition').select_option('1')
        alerts = []
        page.once('dialog', lambda alert: (alerts.append(alert.message), alert.dismiss()))
        page.locator('#saveBtn').click()
        assert 'restaurer l’effectif' in alerts[0]
        assert page.evaluate('localStorage.getItem("basket-balancer-v1")') == 'illisible'
        upload_backup(page, result)
        assert export(page) == result
        assert not errors, errors
        browser.close()
finally:
    server.shutdown()

print('PASS: multi-team profiles and licenses, isolated attendance, same-day sessions, match and statistics scopes, migration, JSON round trip, mobile.')
