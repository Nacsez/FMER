# SPDX-License-Identifier: GPL-3.0-only
"""Browser V16 workflow rehearsal with real HTTP UI and mocked device jobs."""
from datetime import datetime,timezone
import json
from pathlib import Path
import threading
import traceback
from unittest.mock import patch

from playwright.sync_api import sync_playwright
import companion
from companion_http import CompanionHTTPServer
import sandbox


def main(help_images=False):
    out=sandbox.ROOT/'artifacts/companion-recovery'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')
    out.mkdir(parents=True);sandbox.OUTPUT=out/'renders'
    server=CompanionHTTPServer(('127.0.0.1',0),companion.handler_for(sandbox.find_executable('Release'),out/'isolated-library'))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    report=dict(hardware_access=False,checks=[],errors=[]);jobs={};requests=[];install_gate=False;install_attempt=0;verify_attempt=0;backup_id=None
    def passed(text):report['checks'].append(text);print(text,flush=True)
    def help_shot(name):
        if help_images:page.locator('#recoveryPanel').screenshot(path=str(sandbox.ROOT/'host/help'/('app-recovery-'+name+'.png')))
    try:
        with patch.object(companion.companion_device.hardware_bridge,'WinMM',side_effect=AssertionError('Hardware forbidden')),sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
            page=browser.new_page(viewport=dict(width=1440,height=1100));page.on('pageerror',lambda error:report['errors'].append(str(error)))
            page.route('**/api/presence',lambda route:route.fulfill(json=dict(inputs=['FM-1 Midi'],outputs=['FM-1 Midi'])))
            page.route('**/api/recovery',lambda route:route.fulfill(json=dict(operations=[dict(id=job['id'],created=job['created'],state=job['state'],status=job['result']['status']) for job in reversed(list(jobs.values()))])))
            def start(route):
                nonlocal install_attempt,verify_attempt,backup_id
                request=route.request.post_data_json;requests.append(request)
                assert request['action']=='recovery' and not {'target','path','raw'}&set(request)
                operation=request['operation'];identifier=f'{len(jobs)+1:032x}'
                result=dict(allowed_actions=[],target=dict(location='mock only',interface_sha256='a'*64))
                if operation=='usb_diagnosis':result.update(status='usb_recovery_diagnosis',usb_state='not_detected',hardware_commands_sent=False,flash_writes=False,message='No supported USB interface was found.',next_step='Check power and a data cable; no recovery command was sent.')
                elif operation=='identify':result.update(status='v16_identified',identity='FM-1_016',allowed_actions=['backup'],message='Original V16 identified.')
                elif operation=='backup':result.update(status='recovery_transfer_failed',allowed_actions=['recheck'],message='Recovery paused',next_step='Leave the unit powered on and connected, then select Recheck backup.',error='Windows error31')
                elif operation=='recheck':
                    backup_id=identifier
                    result.update(status='verified_source_double_dump',source_job=identifier,rom_sha256='b'*64,allowed_actions=['review'],message='Two complete ROM backups match.')
                elif operation=='review':result.update(status='migration_review_required',source_job=backup_id,install_qualified=install_gate,allowed_actions=['install'] if install_gate else [],required_confirmation='Replace V16 with FMER and initialize FMER storage',package_sha256='c'*64,message='Review the V16 migration before installing.')
                elif operation=='install':
                    install_attempt+=1
                    if install_attempt==1:result.update(status='recovery_transfer_failed',source_job=backup_id,allowed_actions=['diagnose'],message='Recovery paused',next_step='Download the original ROM and check the interrupted installation.',error='mock interruption')
                    else:result.update(status='verified_rom_migration_restart_required',source_job=backup_id,allowed_actions=['verify'],message='FMER was written and verified. A physical restart is required.')
                elif operation=='diagnose':result.update(status='migration_diagnosis_complete',source_job=backup_id,allowed_actions=['verify'],message='Read-only diagnosis completed; planned image is present.')
                elif operation=='verify':
                    verify_attempt+=1
                    result.update(status='fmer_verified',source_job=backup_id,identity='FM-1_736',installed_image_verified=True,fmer_startup_verified=True,
                                  startup_checks=dict(native_valid=True,storage_ready=True,audio_initialized=True,audio_running=True,clock_profile=True))
                    if verify_attempt==1:
                        result.update(status='fmer_installed_startup_unqualified',fmer_startup_verified=False,allowed_actions=['verify'])
                        result['startup_checks']['clock_profile']=False
                else:raise AssertionError(operation)
                from companion_recovery import presentation
                result.update(presentation(result))
                job=dict(id=identifier,action='recovery',operation=operation,state='failed' if result['status']=='recovery_transfer_failed' else 'complete',created=datetime.now(timezone.utc).isoformat(),message=result['message'],progress={},result=result)
                if job['state']=='failed':job['outcome']=dict(title=result['message'],explanation='The operation stopped; its records remain.',next_step=result['next_step'])
                jobs[identifier]=job;route.fulfill(json=dict(id=identifier))
            page.route('**/api/jobs',start)
            page.route('**/api/jobs/*',lambda route:route.fulfill(json=jobs[route.request.url.rsplit('/',1)[-1]]))
            page.route('**/recovery-backup/*',lambda route:route.fulfill(body=b'private fixture not a real ROM',content_type='application/octet-stream'))
            page.goto(f'http://127.0.0.1:{server.server_port}/');page.wait_for_function('!busy && !!catalog',timeout=120000)
            page.locator('[data-view=firmware]').click();page.wait_for_selector('#identifyRecovery')
            page.evaluate("inspection={product:'FM-1_736',release_profile:'fm1-compatible-to-736-r2',installable:true,inspection:'reviewed-fixture'};drawFirmware()")
            page.wait_for_selector('#identifyRecovery');assert not requests
            page.locator('#inspectRecoveryUSB').click();page.wait_for_function('!busy && recoveryJob?.result?.status==="usb_recovery_diagnosis"');assert page.locator('#backupRecovery').count()==0
            passed('Blank-unit USB inspection reports detection only and grants no backup or write action')
            page.locator('#identifyRecovery').click();page.wait_for_selector('#backupRecovery');page.wait_for_function('!busy')
            assert requests[-1]['operation']=='identify'
            before=len(requests);page.locator('#backupRecovery').click();page.locator('#confirm button[value=cancel]').click();page.wait_for_function('!busy');assert len(requests)==before
            page.locator('#backupRecovery').click();page.locator('#confirmApply').click();page.wait_for_selector('#recheckRecovery');page.wait_for_function('!busy')
            assert 'Leave the unit powered on' in page.locator('#jobNext').inner_text()
            assert requests[-1]['confirmation']=='Enter V16 recovery and back up this unit'
            passed('Identify and explicit backup confirmation; cancellation performs no operation; error31 exposes readable read-only Recheck')
            page.locator('#recheckRecovery').click();page.wait_for_selector('#reviewRecovery');page.wait_for_function('!busy')
            with page.expect_download() as download:page.locator('[data-recovery-download="original-rom.bin"]').click()
            assert download.value.suggested_filename=='FMER-V16-original-rom.bin'
            help_shot('backup')
            page.locator('#reviewRecovery').click();page.wait_for_function('!busy && recoveryJob?.result?.status==="migration_review_required"')
            assert page.locator('#installRecovery').count()==0
            assert 'not converted' in page.locator('#recoveryPanel').inner_text()
            passed('Verified backup downloads, archived-data warning and target qualification gate before installation')
            install_gate=True
            # Repeat an explicit read-only review from the verified source checkpoint.
            page.evaluate("id=>{recoveryJob=null;sessionStorage.setItem('fmerRecovery',id);refreshRecovery()}",backup_id)
            page.wait_for_selector('#reviewRecovery');page.locator('#reviewRecovery').click();page.wait_for_selector('#installRecovery');page.wait_for_function('!busy')
            help_shot('review')
            before=len(requests);page.locator('#installRecovery').click();page.locator('#confirm button[value=cancel]').click();page.wait_for_function('!busy');assert len(requests)==before
            page.locator('#installRecovery').click();page.locator('#confirmApply').click();page.wait_for_selector('#diagnoseRecovery');page.wait_for_function('!busy')
            assert requests[-1]['confirmation']=='Replace V16 with FMER and initialize FMER storage'
            assert page.locator('[data-recovery-download="original-rom.bin"]').is_visible()
            assert page.locator('#installRecovery').count()==0
            page.screenshot(path=str(out/'interrupted-write.png'),full_page=True)
            passed('Interrupted write retains original backup and offers diagnosis without a write retry button')
            page.locator('#diagnoseRecovery').click();page.wait_for_selector('#verifyRecovery');page.wait_for_function('!busy')
            page.reload();page.wait_for_function('!busy && !!catalog',timeout=120000);page.wait_for_selector('#verifyRecovery')
            assert page.locator('#recoveryPanel').inner_text().find('Read-only diagnosis')>=0
            page.locator('#verifyRecovery').click();page.wait_for_function('!busy && recoveryJob?.result?.status==="fmer_installed_startup_unqualified"')
            assert page.locator('#verifyRecovery').inner_text()=='Check startup again'
            assert page.locator('#recoveryLoadouts').count()==0 and page.locator('#installRecovery').count()==0
            assert page.locator('[data-recovery-download="original-rom.bin"]').is_visible()
            assert 'Startup clock: Needs attention' in page.locator('.recovery-checks').inner_text()
            assert 'startup check needed' in page.locator('#connection').inner_text()
            assert 'No firmware will be rewritten' in page.locator('#jobSafety').inner_text()
            page.screenshot(path=str(out/'startup-attention.png'),full_page=True)
            passed('Verified image with unqualified startup keeps backups, exposes readable clock status and only a read-only startup recheck')
            page.locator('#verifyRecovery').click();page.wait_for_selector('#recoveryLoadouts');page.wait_for_function('!busy')
            assert page.locator('#connection').inner_text()=='FMER connected'
            assert page.locator('#recoveryApplyBanks').is_visible()
            page.screenshot(path=str(out/'verified-recovery.png'),full_page=True)
            passed('Saved recovery selection survives reload; separate startup check unlocks familiar instrument loadout controls')
            page.evaluate("id=>{inspection={product:'FM-1_736',release_profile:'fm1-compatible-to-736-r2',installable:true,inspection:'reviewed-fixture'};recoveryJob=null;sessionStorage.setItem('fmerRecovery',id);drawFirmware()}",backup_id)
            page.wait_for_selector('#reviewRecovery');page.locator('#reviewRecovery').click();page.wait_for_selector('#installRecovery');page.wait_for_function('!busy')
            page.locator('#installRecovery').click();page.locator('#confirmApply').click();page.wait_for_selector('#verifyRecovery');page.wait_for_function('!busy')
            assert 'turn this unit off' in page.locator('#jobSafety').inner_text().lower()
            assert 'not finished until that check passes' in page.locator('#jobSafety').inner_text().lower()
            assert page.locator('#recoveryLoadouts').count()==0
            page.screenshot(path=str(out/'restart-required.png'),full_page=True)
            help_shot('restart')
            page.locator('#verifyRecovery').click();page.wait_for_selector('#recoveryLoadouts');page.wait_for_function('!busy')
            passed('Successful write remains Restart required until the separate normal-MIDI verification step')
            page.set_viewport_size(dict(width=390,height=844));page.screenshot(path=str(out/'recovery-mobile.png'),full_page=True)
            assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
            assert not report['errors'];passed('Recovery fits390px and emits no browser errors')
            report['status']='passed';report['requests']=requests;browser.close()
    except Exception:
        report['status']='failed';report['failure']=traceback.format_exc()
        try:report['visible_failure']=page.locator('#failure').inner_text();page.screenshot(path=str(out/'failure.png'),full_page=True)
        except Exception:pass
        raise
    finally:
        (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf8');server.shutdown();server.server_close();thread.join();print(out,flush=True)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--help-images',action='store_true');main(parser.parse_args().help_images)
