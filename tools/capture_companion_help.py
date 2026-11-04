"""Actual browser captures for the shipped handbook; isolated data, no MIDI."""
from pathlib import Path
from http.server import HTTPServer
from unittest.mock import patch
import argparse,hashlib,json,threading
from datetime import datetime,timezone
import companion,sandbox
from playwright.sync_api import sync_playwright
R=sandbox.ROOT
def main(catalog=None):
    import release_firmware
    original_catalog=release_firmware.CATALOG
    if catalog is not None:release_firmware.CATALOG=str(catalog.resolve(strict=True))
    root=R/'artifacts/development-736-r2/help-browser'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')
    root.mkdir(parents=True,exist_ok=True);sandbox.OUTPUT=root/'renders'
    server=HTTPServer(('127.0.0.1',0),companion.handler_for(sandbox.find_executable('Release'),root/'isolated-library'))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    errors=[]
    try:
        with patch.object(companion.companion_device.hardware_bridge,'WinMM',side_effect=AssertionError('No hardware in help capture')),sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
            page=browser.new_page(viewport=dict(width=1280,height=960),device_scale_factor=1)
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}');page.wait_for_selector('#newEditor')
            def view(name):
                page.locator('[data-view='+name+']').click();page.wait_for_function('!busy && !!catalog')
            def shot(name):page.screenshot(path=str(R/'host/help'/('app-'+name+'.png')),full_page=name not in ('firmware','transfer'))
            view('banks');shot('banks')
            page.locator('#bankArchive').click();page.wait_for_function('!busy')
            view('library');page.locator('[data-focus]').first.click();shot('library')
            page.evaluate("void reviewTransfers(banks.slots.slice(0,4).map((entry,i)=>({kind:'instrument',slot:i,entry})))")
            page.wait_for_selector('#transfer[open]');shot('transfer')
            page.locator('#transfer button[value=cancel]').click()
            view('editor');page.wait_for_function("document.querySelector('#editor').contentWindow.fmerLibrary?.ready()")
            shot('editor')
            inner=page.frame_locator('#editor');inner.locator('[aria-label="Engine"]').select_option('1');shot('editor-va')
            for name in ('unit','backups','feedback','firmware'):view(name);shot(name)
            page.locator('#bundledFirmware').click();page.wait_for_function('!busy')
            if page.locator('#failure').inner_text():raise ValueError(page.locator('#failure').inner_text())
            assert page.locator('#installFirmware').is_enabled();shot('firmware')
            if errors:raise ValueError(str(errors))
            browser.close()
    finally:
        server.shutdown();server.server_close();thread.join()
        (root/'report.json').write_text(json.dumps(dict(hardware_access=False,errors=errors,output='host/help/app-*.png',catalog_sha256=hashlib.sha256((R/release_firmware.CATALOG).read_bytes()).hexdigest(),scope='Actual browser; offline package admission only, not target or V16 migration qualification'),indent=2))
        release_firmware.CATALOG=original_catalog
        print(root)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--catalog',type=Path,help='Optional isolated qualified catalog; does not modify the bundled catalog');main(parser.parse_args().catalog)
