"""Actual Companion browser workflows with isolated files and blocked hardware."""
from datetime import datetime,timezone
from companion_http import CompanionHTTPServer
from pathlib import Path
import argparse,json,threading,traceback
from unittest.mock import patch
import companion,sandbox
from playwright.sync_api import sync_playwright

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-install',action='store_true',help='Run profile workflows while a new release package is still being built')
    args=parser.parse_args()
    out=sandbox.ROOT/'artifacts/development-736'/datetime.now(timezone.utc).strftime('loadout-browser-%Y%m%dT%H%M%S');out.mkdir(parents=True,exist_ok=True)
    sandbox.OUTPUT=out/'renders'
    server=CompanionHTTPServer(('127.0.0.1',0),companion.handler_for(sandbox.find_executable('Release'),out/'isolated-library'))
    threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
    report=dict(checks=[],errors=[],hardware_access=False);requests=[]
    def passed(s):report['checks'].append(s);print(s,flush=True)
    try:
        with patch.object(companion.companion_device.hardware_bridge,'WinMM',side_effect=AssertionError('Hardware blocked')),sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
            page=browser.new_page(viewport=dict(width=1440,height=1000));page.on('pageerror',lambda e:report['errors'].append(str(e)))
            def ready():
                page.wait_for_function('!busy && !!catalog',timeout=120000)
                assert not page.locator('#failure').inner_text(),page.locator('#failure').inner_text()
            page.goto(url);ready();page.locator('[data-view=loadouts]').click();page.wait_for_selector('#profileSelect')
            assert page.locator('[data-loadout-slot]').count()==64
            assert page.locator('#profileReplace').is_disabled()
            page.screenshot(path=str(out/'included.png'),full_page=True)
            assert page.evaluate('loadouts.included.length')==6
            assert page.evaluate('loadouts.sounds.length')==224
            passed('Five current flavors plus Classic; immutable originals and 64 ordered slots visible')
            page.locator('#profileTitle').fill('Night set');page.locator('#profileCopy').click();ready()
            page.wait_for_function('currentProfile().title === "Night set" && loadouts.slots.some(p=>p.id===loadoutId)')
            first=page.locator('[data-loadout-slot="0"] strong').inner_text();second=page.locator('[data-loadout-slot="1"] strong').inner_text()
            page.locator('#profileDown').click();ready();assert page.locator('[data-loadout-slot="1"] strong').inner_text()==first
            page.locator('#profileUndo').click();ready();assert page.locator('[data-loadout-slot="1"] strong').inner_text()==second
            passed('Save a copy, move and Undo preserve included data and exact slot order')
            page.locator('#profileReplace').click();page.wait_for_selector('.loadout-picker[open]')
            page.locator('#pickSearch').fill('Bass');assert page.locator('#pickSound option').count()>0
            chosen=page.locator('#pickSound').input_value();page.locator('#pickApply').click();ready();page.wait_for_selector('.loadout-picker',state='detached')
            passed('Search and replace an instrument from the included catalog into a saved profile')
            page.locator('#profileAudition').click();ready();assert '/audio/' in page.locator('#profileAudio').get_attribute('src')
            page.locator('#profileAudio').evaluate('(a)=>a.pause()')
            passed('Actual local renderer produces a playable profile audition')
            page.locator('#installProfile').select_option('A');page.locator('#installUserProfile').select_option('B')
            def paired_preview():
                page.wait_for_function('document.querySelector("#bankPairPreview").textContent.includes("14 shared slots replaced")',timeout=120000)
                assert page.locator('#bankPairPreview tbody tr').count()==14
            paired_preview()
            assert 'Bank A' in page.locator('#bankPairPreview').inner_text()
            page.locator('#installProfile').select_option('B');page.locator('#installUserProfile').select_option('A');paired_preview()
            assert 'Bank B' in page.locator('#bankPairPreview').inner_text()
            page.locator('#avoidSharedSounds').uncheck()
            page.wait_for_function('document.querySelector("#bankPairPreview").textContent.includes("14 shared instruments remain")',timeout=120000)
            assert page.locator('#bankPairPreview tbody tr').count()==0
            page.locator('#avoidSharedSounds').check();paired_preview()
            page.locator('#installProfile').select_option('A');page.locator('#installUserProfile').select_option('B');paired_preview()
            with page.expect_download() as exported:
                page.locator('#exportBankPair').click()
            export_path=out/'bank-pair.json';exported.value.save_as(export_path)
            pair=json.loads(export_path.read_text())
            assert len(pair['replacements'])==14 and pair['shared_after']==[]
            assert pair['banks']['default']['payload']['id'].startswith('paired-')
            assert pair['source_profiles']['default']['payload']['id']=='A'
            passed('Pairing replaces 14 exact Balanced slots in either bank; opt-out retains overlaps; exported native choices match preview')
            page.locator('#sendBankChoices').click();page.wait_for_selector('#confirm[open]')
            assert 'Balanced - paired' in page.locator('#confirmText').inner_text()
            assert 'Drums and Percussion' in page.locator('#confirmText').inner_text()
            assert pair['replacements'][0]['from_name'] in page.locator('#confirmText').inner_text()
            assert pair['replacements'][0]['to_name'] in page.locator('#confirmText').inner_text()
            page.locator('#confirm button[value=cancel]').click();ready()
            passed('Exact paired bank names and changes appear before confirmation; cancellation sends no hardware job')
            page.locator('#installUserProfile').select_option(page.evaluate('loadouts.slots.at(-1).id'))
            page.wait_for_function('document.querySelector("#bankPairPreview").textContent.includes("Custom and Classic")',timeout=120000)
            assert page.locator('#bankPairPreview tbody tr').count()==0
            passed('Saved custom snapshots retain their exact instruments; overlap is reported without silent rewriting')
            page.locator('#installUserProfile').select_option('B');paired_preview()
            page.screenshot(path=str(sandbox.ROOT/'host/help/app-loadouts.png'),full_page=True)
            if args.skip_install:
                report['install']='not run: release package still being built'
                assert not report['errors'],report['errors']
                browser.close();report['status']='profile-workflows-passed';return
            page.locator('[data-view=firmware]').click();page.locator('#bundledFirmware').click();ready();page.wait_for_selector('#installUserProfile:not([disabled])')
            assert page.locator('#installProfile').input_value()=='A';assert page.locator('#installUserProfile').input_value()=='B'
            page.screenshot(path=str(out/'install.png'),full_page=True)
            def job(route):
                requests.append(route.request.post_data_json);route.fulfill(json=dict(id='a'*32,state='running'))
            page.route('**/api/jobs',job)
            page.route('**/api/jobs/*',lambda r:r.fulfill(json=dict(id='a'*32,state='complete',message='Complete',operation='install',created=datetime.now(timezone.utc).isoformat(),result=dict(firmware='FM-1_736'))))
            page.locator('#installFirmware').click();page.wait_for_selector('#confirm[open]',timeout=120000);page.locator('#confirmApply').click();ready()
            sent=requests[-1];assert sent['loadout']['default']['payload']['id'].startswith('paired-') and sent['loadout']['user']['payload']['id']=='B'
            assert sent['loadout']['default']==pair['banks']['default']
            import companion_loadouts
            assert sent['loadout']['confirmation']==companion_loadouts.bank_assignment(sent['loadout'])['plan']['confirmation']
            passed('Install submits checksum-validated independent bank snapshots with exact destination confirmation')
            page.locator('[data-view=loadouts]').click();page.wait_for_selector('#profileSelect');page.screenshot(path=str(out/'profile.png'),full_page=True)
            page.locator('[data-view=firmware]').click();page.wait_for_selector('#installUserProfile');page.screenshot(path=str(out/'install-complete.png'),full_page=True)
            page.reload();ready();page.locator('[data-view=loadouts]').click();page.wait_for_selector('#profileSelect')
            assert 'Night set' in page.locator('#profileSelect').inner_text()
            page.locator('#profileSelect').select_option(page.evaluate('loadouts.slots.at(-1).id'))
            page.locator('#installProfile').select_option('A');page.locator('#installUserProfile').select_option('B')
            page.screenshot(path=str(sandbox.ROOT/'host/help/app-loadouts.png'),full_page=True)
            page.locator('[data-view=firmware]').click();page.locator('#bundledFirmware').click();ready();page.wait_for_selector('#installUserProfile:not([disabled])')
            page.screenshot(path=str(sandbox.ROOT/'host/help/app-install-loadouts.png'),full_page=True)
            assert not report['errors'],report['errors']
            passed('Saved profile survives page reload; browser has no script errors')
            browser.close();report['status']='passed'
    except Exception:
        report['status']='failed';report['failure']=traceback.format_exc()
        try:
            report['failure_message']=page.locator('#failure').inner_text()
            page.screenshot(path=str(out/'failure.png'),full_page=True)
        except Exception:pass
        raise
    finally:
        server.shutdown();server.server_close();(out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf8')

if __name__=='__main__':main()
