"""Refresh the report screenshots from a public benchmark case, without logging user inputs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'Manuscript_Router'))
import server

with (ROOT / 'Routing_Study/Benchmark/prompts.csv').open(encoding='utf8') as f:
    text = next(row['text'] for row in csv.DictReader(f) if row['id'] == '0-15-3')

with TemporaryDirectory() as temp, sync_playwright() as pw:
    server.LOG = Path(temp) / 'temp.jsonl'
    service = make_server('127.0.0.1', 0, server.app)
    threading.Thread(target=service.serve_forever, daemon=True).start()
    try:
        browser = pw.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page(viewport={'width': 1140, 'height': 1850}, device_scale_factor=2)
        page.set_default_timeout(135000)
        page.goto('http://127.0.0.1:' + str(service.server_port))
        page.fill('#text', text)
        page.select_option('#level', 'Low')
        # Warm the model and graph on the public case to match the report's online scope.
        with server.app.test_client() as client:
            warm = client.post('/route', json={'text': text, 'level': 'Low',
                                               'model': True, 'optimized': True})
            assert warm.status_code == 200
        page.click('#go')
        page.wait_for_selector('#confirm')
        assert 'Safety' in page.locator('#review').inner_text()
        top = page.locator('main > section').first.bounding_box()
        bottom = page.locator('#review').bounding_box()
        top['height'] = bottom['y'] + bottom['height'] - top['y']
        page.screenshot(path=HERE / 'request.png', clip=top)
        with page.expect_response(lambda r: r.url.endswith('/route')) as sent:
            page.click('#confirm')
        result = sent.value.json()
        assert result['path'] == ['V88', 'V66', 'U2', 'V2']
        assert [e['link'] for e in result['edges']] == ['VLC', 'RF', 'RF']
        page.wait_for_selector('#export')
        page.locator('#out section').first.screenshot(path=HERE / 'route.png')
        print(result['metrics'])
        print(page.locator('#review').inner_text())
        browser.close()
    finally:
        service.shutdown()
        service.server_close()
