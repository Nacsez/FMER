'use strict';
let recoveryJob=null,recoveryRender=0;
const recoveryNames={v16_identified:'V16 identified',verified_source_double_dump:'Backup verified',migration_review_required:'Migration review',verified_rom_migration_restart_required:'Restart required',fmer_verified:'FMER ready',fmer_installed_startup_unqualified:'Startup needs attention',recovery_transfer_failed:'Needs attention',approval_pending:'Windows approval pending',approval_cancelled:'Approval cancelled',source_backup_layout_unsupported:'Backup ready; migration unavailable',migration_diagnosis_complete:'Read-only diagnosis complete',usb_recovery_diagnosis:'USB recovery state'};

async function refreshRecovery(){
 const serial=++recoveryRender,root=$('#recoveryPanel');if(!root)return;
 const history=await api('/api/recovery');if(serial!==recoveryRender||!root.isConnected)return;
 const selected=recoveryJob?.id||sessionStorage.getItem('fmerRecovery')||history.operations[0]?.id;
 if(selected){try{recoveryJob=await api('/api/jobs/'+selected);}catch(e){if(e.status!==404)throw e;recoveryJob=null;sessionStorage.removeItem('fmerRecovery');}}
 if(serial!==recoveryRender||!root.isConnected)return;
 drawRecovery(root,history.operations);
}
function drawRecovery(root,history=[]){
 const result=recoveryJob?.result||{},status=result.status,allowed=new Set(result.allowed_actions||[]);
 const phase=({v16_identified:1,verified_source_double_dump:2,migration_review_required:3,verified_rom_migration_restart_required:4,fmer_verified:5,fmer_installed_startup_unqualified:5})[status]??0;
 const packageReady=inspection?.installable&&inspection.release_profile==='fm1-compatible-to-736-r2';
 const canDownload=!!result.source_job;
 root.innerHTML=`<h2>Original V16 → FMER</h2><p>Use this guided route for Original V16. It reads and verifies two full-ROM backups before reviewing any write. V16 instruments and sequences are archived in that ROM; they are <strong>not converted</strong>. FMER initializes its own banks and projects. Boot code, device identity and calibration remain protected. ${help('firmware')}</p>
 <ol class="recovery-steps">${['Identify','Back up','Review','Install','Restart','Verify FMER'].map((label,i)=>`<li ${i===phase?'aria-current="step"':''}>${esc(label)}</li>`).join('')}</ol>
 <div class="bar"><button id="identifyRecovery">Identify V16 unit</button><button id="inspectRecoveryUSB">Inspect USB recovery state</button>${history.length?`<label class="grow">Saved recovery operation<select id="recoveryHistory">${history.map(item=>option(item.id,new Date(item.created).toLocaleString()+' · '+(recoveryNames[item.status]||item.status),recoveryJob?.id)).join('')}</select></label><button id="refreshRecovery">Refresh record</button>`:''}</div>
 <p>Connect only this unit and close music apps using its ports. Windows administrator approval is needed for recovery reads and writes. The reader is included; no separate Python installation is required.</p>
 ${status?`<div class="panel"><h3>${esc(recoveryNames[status]||'Recovery record')}</h3><p>${esc(result.message||recoveryJob.message)}</p><p>${esc(result.next_step||'')}</p>${result.diagnosis_scope?'<p>'+esc(result.diagnosis_scope)+'</p>':''}
 ${result.rom_sha256?`<details><summary>Verified original ROM checksum</summary><code>${esc(result.rom_sha256)}</code></details>`:''}
 ${result.startup_checks?`<ul class="recovery-checks">${Object.entries({native_valid:'Instrument state',storage_ready:'Instrument storage',audio_initialized:'Audio initialization',audio_running:'Audio running',clock_profile:'Startup clock'}).map(([key,label])=>`<li>${esc(label)}: <strong>${result.startup_checks[key]?'Ready':'Needs attention'}</strong></li>`).join('')}</ul>`:''}
 ${result.verification_error?'<p>The connection check could not finish. Keep the saved operation record; its technical details identify the interrupted step.</p>':''}
 ${status==='migration_review_required'?'<p><strong>Installing initializes new FMER instrument and project storage.</strong> Your V16 data stays in the downloadable original backup. This is not an import of your V16 songs or settings. Review the operation record for the exact protected and changed regions.</p>':''}
 ${status==='verified_rom_migration_restart_required'?'<p><strong>Turn off, unplug USB for five seconds, then turn on and reconnect to the same port.</strong> Do not select Verify until the FMER screen appears.</p>':''}
 <div class="bar">${allowed.has('cancel_approval')?'<button id="cancelRecoveryApproval">I cancelled the old Windows prompt</button>':''}${allowed.has('backup')?'<button id="backupRecovery" class="primary">Enter recovery &amp; back up…</button>':''}${allowed.has('recheck')?'<button id="recheckRecovery" class="primary">Recheck backup</button>':''}${allowed.has('review')?`<button id="reviewRecovery" class="primary" ${packageReady?'':'disabled'}>Review migration</button>`:''}${allowed.has('install')?`<button id="installRecovery" class="danger" ${packageReady?'':'disabled'}>Install reviewed FMER…</button>`:''}${allowed.has('diagnose')?'<button id="diagnoseRecovery">Check interrupted installation</button>':''}${allowed.has('verify')?`<button id="verifyRecovery" class="primary">${status==='fmer_installed_startup_unqualified'?'Check startup again':'Verify FMER after restart'}</button>`:''}${status==='fmer_verified'?'<button id="recoveryLoadouts" class="primary">Choose instrument loadouts</button><button id="recoveryApplyBanks">Review &amp; apply bank choices above…</button>':''}</div>
 ${allowed.has('review')&&!packageReady?'<p>Inspect the included FMER736 revision2 package above to prepare migration.</p>':''}
 ${canDownload?'<div class="bar"><button data-recovery-download="original-rom.bin">Download original ROM backup</button><button data-recovery-download="verification-rom.bin">Download verification copy</button><button data-recovery-download="readback-report.json">Download backup report</button></div><p class="muted">These files contain this unit’s private settings and identity. Keep them securely; do not upload them publicly or restore them to another unit.</p>':''}
 </div>`:''}
 <p class="muted">Recovery is never a force-flash. An unrecognized boot image, layout or interrupted write requires its own diagnosis. No automatic write retry is performed; a successful write still needs restart verification.</p>`;
 bind('#identifyRecovery',()=>recoveryAction('identify'));bind('#inspectRecoveryUSB',()=>recoveryAction('usb_diagnosis'));
 if($('#recoveryHistory')){$('#recoveryHistory').onchange=run(async()=>{sessionStorage.setItem('fmerRecovery',$('#recoveryHistory').value);recoveryJob=null;await refreshRecovery();});bind('#refreshRecovery',refreshRecovery);}
 if($('#cancelRecoveryApproval'))bind('#cancelRecoveryApproval',async()=>{if(await confirmAction('Cancel the saved pending approval?','Cancel any old Windows administrator prompt first. This marks that unstarted request cancelled so a later approval cannot start it. A running recovery worker cannot be cancelled here.'))await recoveryAction('cancel_approval','Cancel pending recovery approval');});
 if($('#backupRecovery'))bind('#backupRecovery',async()=>{if(await confirmAction('Enter V16 recovery and make a full backup?','This stops the stock application and reads the complete ROM twice. It does not write firmware. Approve the Windows administrator prompt, keep USB and power connected, and leave controls untouched. Returning to music may require turning the unit off and back on.'))await recoveryAction('backup','Enter V16 recovery and back up this unit');});
 if($('#recheckRecovery'))bind('#recheckRecovery',()=>recoveryAction('recheck'));
 if($('#reviewRecovery'))bind('#reviewRecovery',()=>recoveryAction('review'));
 if($('#installRecovery'))bind('#installRecovery',async()=>{if(await confirmAction('Replace V16 with FMER?','Your complete original ROM is backed up. FMER will initialize new instrument and project storage; V16 songs, instruments and settings are not converted. Boot code, calibration and device identity stay protected. Keep power and USB connected throughout. You will need to restart the unit and verify FMER afterwards.'))await recoveryAction('install',result.required_confirmation);});
 if($('#diagnoseRecovery'))bind('#diagnoseRecovery',()=>recoveryAction('diagnose'));
 if($('#verifyRecovery'))bind('#verifyRecovery',()=>recoveryAction('verify'));
 if($('#recoveryLoadouts')){bind('#recoveryLoadouts',()=>changeView('loadouts'));bind('#recoveryApplyBanks',sendBankChoices);}
 root.querySelectorAll('[data-recovery-download]').forEach(button=>button.onclick=run(async()=>{
  const name=button.dataset.recoveryDownload,response=await fetch('/api/jobs/'+recoveryJob.id+'/recovery-backup/'+name);
  if(!response.ok)throw Error((await response.json()).error||'Backup download failed');
  download('FMER-V16-'+name,new Uint8Array(await response.arrayBuffer()),name.endsWith('.json')?'application/json':'application/octet-stream');
 }));
}
async function recoveryAction(operation,confirmation){
 if(activeJob)throw Error('Wait for the current device operation');
 const request={action:'recovery',operation};
 if(!['identify','usb_diagnosis'].includes(operation))request.recovery=recoveryJob.id;
 if(['review','install'].includes(operation))request.inspection=inspection?.inspection;
 if(confirmation)request.confirmation=confirmation;
 const job=await api('/api/jobs',unitRequest(request));
 sessionStorage.setItem('fmerRecovery',job.id);
 try{return await waitJob(job.id);}finally{await refreshRecovery();}
}
function acceptRecoveryJob(job){
 recoveryJob=job;sessionStorage.setItem('fmerRecovery',job.id);
 if(view==='firmware')refreshRecovery().catch(fail);
}
