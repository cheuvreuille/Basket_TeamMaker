"""Import helpers for the browser checks."""

import json


def select_backup(page, data):
    page.locator('#importFile').set_input_files(dict(
        name='basket.json', mimeType='application/json', buffer=json.dumps(data).encode(),
    ))


def wait_for_import(page):
    page.wait_for_function('()=>document.getElementById("importFile").value === ""')


def upload_backup(page, data):
    select_backup(page, data)
    page.wait_for_function('()=>document.getElementById("legacyImportDialog").open || document.getElementById("importFile").value === ""')
    if page.locator('#legacyImportDialog').is_visible():
        page.locator('#confirmLegacyImport').click()
    wait_for_import(page)
