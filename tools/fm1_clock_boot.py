"""Read-only opcode41 clock admission record. Import never opens hardware.

This retained record describes startup register configuration, not a measured
frequency or PLL lock. Pair it with the current boot's safe_mode diagnostic;
rescue intentionally preserves the previous startup record.
"""
# SPDX-License-Identifier: GPL-3.0-only
try:
    from . import fm1_native_state_v12 as native
except ImportError:
    import fm1_native_state_v12 as native

MAGIC = 0x434C4B31
FIELDS = ('magic', 'schema', 'status', 'error', 'stage', 'writes',
          'elapsed_ticks', 'input_system_hz', 'output_system_hz')
REGISTERS = ('div', 'gate', 'source', 'pll0', 'pll0_fraction', 'pll1',
             'pll1_fraction', 'sfc', 'spi', 'iomap', 'cache', 'timer')
STATUS = ('unchecked', 'already_360', 'normalized_360', 'refused', 'failed')
ERROR = ('none', 'profile', 'timer', 'cache', 'readback', 'preservation')


def request():
    return native.PREFIX + bytes([41, 247])


def _profile(snapshot, mhz):
    common = (snapshot['div'] & 0x30700 == 0x10200 and
              bool(snapshot['gate'] & 0x100) and
              snapshot['pll0'] == 0x45400203 and
              snapshot['pll0_fraction'] == 0x3F503026 and
              snapshot['timer'] & 15 == 9)
    return common and ((snapshot['source'] & 255, snapshot['pll1'],
                        snapshot['pll1_fraction']) ==
                       ((6, 0x0940022B, 0x0750310C) if mhz == 360 else (2, 0, 0)))


def parse(frame, *, safe_mode=None):
    if safe_mode is not None and type(safe_mode) is not bool:
        raise ValueError('Clock safe_mode must be a bool from the current boot')
    values = native._decimal_fields(frame, 41)
    if len(values) != 33:
        raise ValueError('Clock record extent')
    for value in values:
        native._integer(value, 0, 0xFFFFFFFF, 'clock field')
    result = dict(zip(FIELDS, values[:9]))
    result['before'] = dict(zip(REGISTERS, values[9:21]))
    result['after'] = dict(zip(REGISTERS, values[21:]))
    valid = values[0] == MAGIC and values[1] == 1
    if not valid and any(values):
        raise ValueError('Clock record magic/schema')
    # A reset can land after stage++ but before the MMIO write returns and
    # writes++. Preserve that incomplete rescue evidence without qualifying it.
    incomplete_write = values[2] == 0 and values[4] == values[5] + 1
    if valid and (values[2] >= len(STATUS) or values[3] >= len(ERROR) or
                  values[4] > 15 or values[5] > 15 or
                  values[4] != values[5] and not incomplete_write):
        raise ValueError('Clock record state/range')
    result['record_valid'] = valid
    result['status_name'] = STATUS[values[2]] if valid else 'unavailable'
    result['error_name'] = ERROR[values[3]] if valid else 'unavailable'
    before, after = result['before'], result['after']
    preserved = (not ((before['sfc'] ^ after['sfc']) & 0x7FFFFFFF) and
                 all(before[key] == after[key] for key in ('spi', 'iomap', 'timer')))
    common = valid and values[3] == 0 and values[8] == 360000000 and _profile(after, 360)
    no_op = (values[2] == 1 and values[4:6] == [0, 0] and
             values[7] == 360000000 and _profile(before, 360))
    normalized = (values[2] == 2 and values[4:6] == [15, 15] and
                  values[7] == 320000000 and _profile(before, 320))
    result['configured_360'] = bool(common and preserved and (no_op or normalized))
    result['current_boot_context_supplied'] = safe_mode is not None
    result['current_boot_qualified'] = result['configured_360'] and safe_mode is False
    result['retained_failure'] = valid and values[2] == 4
    result['elapsed_us'] = values[6] / 24 if valid else None
    return result


if __name__ == '__main__':
    # Explicit self-test only; no transport dependency or device action.
    before = [0x10200, 0x100, 2, 0x45400203, 0x3F503026, 0, 0, 0, 0, 0, 0x4000, 9]
    after = before.copy()
    after[2], after[5], after[6] = 6, 0x0940022B, 0x0750310C
    values = [MAGIC, 1, 2, 0, 15, 15, 27360, 320000000, 360000000] + before + after
    frame = native.PREFIX + bytes([41]) + ' '.join(map(str, values)).encode() + bytes([247])
    assert parse(frame, safe_mode=False)['current_boot_qualified']
    assert not parse(frame, safe_mode=True)['current_boot_qualified']
    assert not parse(frame)['current_boot_qualified']
    print('Clock diagnostic self-test passed; no hardware accessed')
