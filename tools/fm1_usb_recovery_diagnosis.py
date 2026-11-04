# SPDX-License-Identifier: GPL-3.0-only
"""Noninvasive USB recovery inspection, including units without a prior job.

Reads Windows PnP/WinMM interface metadata only. Never opens a MIDI stream or
disk handle, sends a reset/ROM command, uploads RAM, or writes flash. A detected
ROM interface is not an installation or universal-unbrick qualification.
"""
import os
import fm1_flash_transport as flash

def inspect(*,midi_api=None,disk_api=None,annotator=None,platform=None):
    if (os.name if platform is None else platform)!='nt':
        return dict(status='usb_recovery_diagnosis',usb_state='unsupported_platform',
                    message='USB recovery inspection is currently available on Windows.',
                    allowed_actions=[],hardware_commands_sent=False,flash_writes=False)
    import hardware_bridge
    import fm1_rom_backup as backup
    import unit_endpoints
    errors=[];ports={'inputs':[],'outputs':[]};rom=[]
    try:
        midi_api=midi_api if midi_api is not None else hardware_bridge.WinMM()
        raw=midi_api.enumerate()
        selected={group:[row for row in raw[group] if flash.PORT_NAME.fullmatch(row['name'])]
                  for group in ('inputs','outputs')}
        ports=(annotator or unit_endpoints.annotate)(midi_api,selected)
    except (OSError,ValueError,RuntimeError) as exc:errors.append(dict(component='MIDI interface metadata',error=f'{type(exc).__name__}: {exc}'))
    try:
        disk_api=disk_api if disk_api is not None else backup.WindowsDiskAPI()
        rom=[candidate.public() for candidate in disk_api.enumerate()]
    except (OSError,ValueError,RuntimeError) as exc:errors.append(dict(component='ROM interface metadata',error=f'{type(exc).__name__}: {exc}'))
    inputs,outputs=ports['inputs'],ports['outputs']
    if rom and (len(rom)>1 or inputs or outputs):
        state='multiple_interfaces';message='More than one supported instrument or interface is present.'
        next_step='Connect only the unit being diagnosed, then inspect again. No device has been selected or changed.'
    elif len(rom)==1:
        state='rom_interface_detected';message='Windows detects an FM-1 ROM recovery interface.'
        next_step='If an earlier Companion recovery job exists, return to that job for its exact-unit backup and supported recheck. Without a matching prior record, this is diagnosis only: do not write an unrelated ROM or change the boot region. Export this inspection for support.'
    elif len(inputs)==1 and len(outputs)==1 and inputs[0].get('interface_sha256') and inputs[0].get('interface_sha256')==outputs[0].get('interface_sha256'):
        state='midi_interface_detected';message='Windows detects one matching FM-1 USB MIDI input and output.'
        next_step='Use Connect for normal firmware identification. If it reports Original V16, start the guided V16 backup and migration. This inspection has not sent any MIDI messages.'
    elif inputs or outputs:
        state='midi_interface_incomplete';message='FM-1 MIDI interfaces are present, but one matching pair was not established.'
        next_step='Connect only this unit directly to the computer with a data-capable cable, close other MIDI applications, then inspect again. An incomplete pair is not proof of damaged firmware.'
    elif errors:
        state='inspection_incomplete';message='Windows interface inspection did not complete.'
        next_step='Export the diagnostic record. No recovery command or firmware write was attempted.'
    else:
        state='not_detected';message='No supported FM-1 MIDI or ROM recovery interface is visible.'
        next_step='Check power, a data-capable USB cable and a direct computer USB port. A blank display or absent USB interface alone does not identify the cause. Companion cannot promise repair when the device does not enumerate; use the manufacturer recovery guidance or export this inspection for support.'
    return dict(status='usb_recovery_diagnosis',usb_state=state,message=message,next_step=next_step,
                midi=ports,rom_interfaces=rom,inspection_errors=errors,allowed_actions=[],
                hardware_commands_sent=False,flash_writes=False,automatic_repair=False,
                limitation='Interface metadata only; no installed-code attestation, device memory read, write admission or universal recovery claim.')
