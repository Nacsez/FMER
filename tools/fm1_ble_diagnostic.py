"""Experimental FMER736 BLE packets and strict parsers; no device access.

Call only through an identity-verified FM-1_736 NativeBridge. This is a bench
interface, not proof of radio availability or a public pairing workflow.
"""
import fm1_native_state_v12 as native

FIELDS = ('schema','flags','session','rx_dropped','tx_dropped','rx_queued','tx_queued','peers',
          'events','rx_packets','tx_packets','acked','rx_errors','max_isr_ticks','connects','bad_rf_operation',
          'bbp_timeouts','spi_timeouts','calibration_scan_rc','calibration_trim_rc','arena_bytes','rf_operations',
          'central_state','central_failure','central_code','interval_1_25ms','timeout_10ms','rx_repeated',
          'late_instants','breadcrumb','previous_breadcrumb','previous_breadcrumb_address',
          'address0','address1','address2','address3','address4','address5','rng_valid','applied_rx','queued_tx','last_wire_timestamp')


def status_request():
    return native.PREFIX + bytes([34, 247])


MENU_FIELDS=('schema','available','state','error','mode','active_mode','row','count',
             'peer_valid','select_pending','own_suffix','peer_random',
             'peer_address0','peer_address1','peer_address2','peer_address3','peer_address4','peer_address5','request')


def menu_request():
    """Read actual panel session state; never bypasses menu actions or connects."""
    return native.PREFIX + bytes([34,9,247])


ESTABLISHMENT_FIELDS=('schema','available','connection_serial','role','init_hits','init_stale',
    'cind_accepted','cind_rejected','last_cind_reject','setup_us','anchor_adjust','anchor_adjust_max',
    'anchor_late','first_event','first_event_us','first_rx_event','first_rx_us','close_reason','close_by',
    'close_elapsed_us','stop_count','stop_path','stop_wait_us','stop_timeouts')
ESTABLISHMENT_V5_FIELDS=ESTABLISHMENT_FIELDS+('interval','win_size','win_offset','peripheral_setup_path',
    'peripheral_irq_setup_us','peripheral_rx_setup_us','event_irq_count','zero_event_count','first_zero_event_us')
ESTABLISHMENT_V6_FIELDS=ESTABLISHMENT_V5_FIELDS+('handoff_begin_us','state7_published_us','interval_published_us',
    'audio_halves_rx','audio_halves_begin','audio_halves_state7','audio_halves_interval','audio_halves_done',
    'audio_last_us_done')


def establishment_request():
    """Read scalar establishment observations; requires736r2 diagnostic extension.

    Does not connect, clear counters, retry, or change radio/MIDI settings.
    """
    return native.PREFIX + bytes([34,10,247])


def parse_establishment(frame):
    values=native._decimal_fields(frame,34)
    fields={4:ESTABLISHMENT_FIELDS,5:ESTABLISHMENT_V5_FIELDS,6:ESTABLISHMENT_V6_FIELDS}.get(values[0],()) if values else ()
    if not fields or len(values)!=len(fields):
        raise ValueError('BLE establishment schema/extent; requires diagnostic-enabled736r2 build')
    for value in values:native._integer(value,0,0xffffffff,'BLE establishment value')
    for index,limit in ((1,1),(3,2),(8,10),(10,65535),(11,65535),(13,65535),(15,65535),
                        (17,255),(18,6),(21,4)):
        native._integer(values[index],0,limit,'BLE establishment field')
    if values[0]>=5:
        for index,limit in ((24,3200),(25,8),(26,3200),(27,2)):
            native._integer(values[index],0,limit,'BLE establishment v5 field')
    result=dict(zip(fields,values))
    result['first_event_seen']=values[13]!=65535
    result['first_valid_rx_seen']=values[15]!=65535
    # V6 counts completed audio halves. Tick/counter reads stay preemptible;
    # do not infer exact interrupt scheduling from a boundary-crossing pair.
    # Missing UINT32_MAX observations are not zero preemptions.
    return result


def rx_observation_request():
    """Read retained raw advertising CB observations (736r2 selector11).

    Independent of selector10/schema6. No device access or radio changes here.
    """
    return native.PREFIX + bytes([34,11,247])


def audio_worst_request():
    """Read the same completed audio block associated with maximum duration."""
    return native.PREFIX + bytes([34,12,247])


def parse_audio_worst(frame):
    values=native._decimal_fields(frame,34)
    if len(values)!=10 or values[0]!=1:
        raise ValueError('Audio worst-block schema/extent; requires selector12 support')
    for value in values:native._integer(value,0,0xffffffff,'Audio worst-block word')
    native._integer(values[1],0,1,'Audio worst-block valid')
    flags=values[7]
    if flags&~0x0001ff7f or ((flags>>8)&255)>6:
        raise ValueError('Audio worst-block flags/voice/engine')
    if not values[1] and any(values[2:]):
        raise ValueError('Absent audio worst-block data must be zero')
    if values[1] and (not values[2] or sum(values[3:6])!=values[2]):
        raise ValueError('Audio worst-block phases do not account for total ticks')
    if not flags&1 and (values[3] or values[4]):
        raise ValueError('Paused audio block cannot claim event/DSP phases')
    names=('schema','valid','total_ticks','event_ticks','dsp_ticks','post_ticks','audio_half',
           'packed_flags','controls_requested','controls_applied')
    result=dict(zip(names,values))
    result.update(ticks_per_us=24,voices=(flags>>8)&255,engine=(flags>>16)&1)
    for bit,name in enumerate(('dsp_rendered','control_adopt_attempted','pattern_snapshot',
                               'native_snapshot','scope_published','usb_tap_called','usb_alt_and_go')):
        result[name]=bool(flags&(1<<bit))
    for part in ('total','event','dsp','post'):result[part+'_us']=result[part+'_ticks']/24
    # Post includes snapshots, scope/tap and DMA publication, plus any preemption.
    # USB alt/go is not a claim that a host received samples. These are paired
    # timestamps from ONE maximum-total block, not separate cumulative maxima.
    return result


def parse_rx_observation(frame):
    values=native._decimal_fields(frame,34)
    if len(values)!=16 or values[0]!=1:
        raise ValueError('BLE RX observation schema/extent; requires selector11 support')
    for value in values:native._integer(value,0,0xffffffff,'BLE RX observation word')
    for index,limit in ((1,1),(3,2),(4,3),(15,0)):
        native._integer(values[index],0,limit,'BLE RX observation field')
    if values[4] not in (0,2,3) or (values[3]!=1 and values[4]):
        raise ValueError('BLE RX observations require an adopted peripheral connection')
    if not values[2] and (values[3] or values[4]):
        raise ValueError('BLE RX observations lack connection serial')
    result=dict(zip(('schema','available','connection_serial','role','seen_mask'),values[:5]))
    result['reserved']=values[15]
    for stage,name in enumerate(('first_find','adoption')):
        words=values[5+stage*5:10+stage*5]
        if not values[4]&(1<<stage):
            if any(words):raise ValueError('Unobserved BLE RX fields must be zero')
            result[name]=None
            continue
        elapsed,tog,stat,length,adv=words
        found=tog>>25
        if found not in (1,2,3,4):raise ValueError('BLE RX found-rule/reserved bits')
        item=dict(raw_words=words,elapsed_us=elapsed,rxtog=tog&65535,
                  rxbufcntl=(tog>>16)&255,buffer=(tog>>24)&1,found_rule=found,
                  rxstat=stat&65535,rxahdr=stat>>16,rxdhdr=length&65535,
                  lastchmap=length>>16,advidx=adv&65535,ifscnt=adv>>16)
        item['good_status_type5_length34']=(item['rxstat']&15)==1 and (item['rxahdr']&15)==5 and (item['rxdhdr']>>8)==34
        result[name]=item
    # Adjacent CB values are preemptible DMA observations. In particular,
    # LASTCHMAP/ADVIDX/IFSCNT are raw, not decoded as an advertising channel.
    return result


def parse_menu(frame):
    values=native._decimal_fields(frame,34)
    if len(values)!=len(MENU_FIELDS) or values[0]!=3:
        raise ValueError('BLE menu schema/extent; requires menu-enabled736 build')
    limits=(3,1,8,8,2,2,7,8,1,1,65535,1,255,255,255,255,255,255,5)
    for value,limit in zip(values,limits):native._integer(value,0,limit,'BLE menu field')
    result=dict(zip(MENU_FIELDS,values))
    result['peer_address']=':'.join(f'{b:02X}' for b in reversed(values[12:18]))
    return result


CRASH_FIELDS = ('schema','valid','magic','count','vector','pc','return_address','emu_flags',
                'debug_flags','stack_pointer','psr','icfg','uptime_ms','etm0','etm1','etm2',
                'etm3','early_crashes','reset_p33','reset_source','watchdog_control',
                'boot_magic','boot_pending','boot_failures')


def crash_request():
    """Read retained exception data; does not clear or retry hardware."""
    return native.PREFIX + bytes([36, 247])


def parse_crash(frame):
    values = native._decimal_fields(frame, 36)
    if len(values) != len(CRASH_FIELDS) or values[0] != 1:
        raise ValueError('Retained crash schema/extent')
    for value in values:
        native._integer(value, 0, 0xffffffff, 'Retained crash value')
    for index, limit in ((1,1),(18,255),(20,255),(22,1)):
        native._integer(values[index], 0, limit, 'Retained crash field')
    if values[1] and values[2] != 0x43525348:
        raise ValueError('Retained crash magic')
    return dict(zip(CRASH_FIELDS,values))


def peer_request(row):
    native._integer(row, 0, 7, 'BLE peer row')
    return native.PREFIX + bytes([34, row + 1, 247])


def action_request(action, value=0):
    native._integer(action, 0, 2, 'BLE action; use connect_request for reviewed peer')
    native._integer(value, 0, 1 if action == 2 else 0, 'BLE action value')
    return native.PREFIX + bytes([35, action, value, 247])


def connect_request(row, address, random_address):
    native._integer(row, 0, 7, 'BLE peer row')
    if type(random_address) is not bool:
        raise ValueError('BLE address-kind must be boolean')
    if not isinstance(address, str) or len(address) != 17 or address[2::3] != ':::::':
        raise ValueError('BLE address must contain six hexadecimal octets')
    if any(ch not in '0123456789abcdefABCDEF' for ch in address.replace(':','')):
        raise ValueError('BLE address must contain six hexadecimal octets')
    try:
        raw = bytes(int(part,16) for part in address.split(':'))
    except ValueError as error:
        raise ValueError('BLE address must contain six hexadecimal octets') from error
    nibbles = bytes(value for byte in reversed(raw) for value in (byte >> 4, byte & 15))
    return native.PREFIX + bytes([35,3,row,int(random_address)]) + nibbles + bytes([247])


def parse_status(frame):
    values = native._decimal_fields(frame, 34)
    if len(values) != len(FIELDS) or values[0] != 1:
        raise ValueError('BLE status schema/extent')
    for value in values:
        native._integer(value, 0, 0xffffffff, 'BLE status value')
    for index, limit in ((1,127),(5,64),(6,64),(7,8),(22,3),(23,8),(24,255),(38,1),(41,8191)):
        native._integer(values[index], 0, limit, 'BLE status field')
    for byte in values[32:38]:
        native._integer(byte, 0, 255, 'BLE address byte')
    result = dict(zip(FIELDS, values))
    result['address'] = ':'.join(f'{b:02X}' for b in reversed(values[32:38]))
    result['enabled'] = bool(values[1] & 4)
    result['ready'] = bool(values[1] & 16)
    return result


def parse_peer(frame):
    values = native._decimal_fields(frame, 34)
    if len(values) != 27 or values[0] != 2:
        raise ValueError('BLE peer schema/extent')
    native._integer(values[1], 0, 7, 'BLE peer row')
    for value in values[2:4]:
        native._integer(value, 0, 1, 'BLE peer flag')
    for value in values[4:]:
        native._integer(value, 0, 255, 'BLE peer byte')
    if values[-1] != 0:
        raise ValueError('BLE peer name termination')
    return dict(row=values[1], valid=bool(values[2]), random_address=bool(values[3]),
                address=':'.join(f'{b:02X}' for b in reversed(values[4:10])),
                name=bytes(values[10:]).split(b'\0', 1)[0].decode('latin1'))


def parse_action(frame):
    values = native._decimal_fields(frame, 35)
    if len(values) != 2:
        raise ValueError('BLE action extent')
    native._integer(values[0], 0, 3, 'BLE action')
    native._integer(values[1], 0, 32, 'BLE action result')
    return dict(action=values[0], result=values[1], accepted=values[1] == 0)
