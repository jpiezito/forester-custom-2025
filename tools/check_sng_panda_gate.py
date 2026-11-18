#!/usr/bin/env python3
"""Check Panda Subaru SnG transmit allowlist (bench safety test, not road validation)."""
from opendbc.safety.tests.libsafety.libsafety_py import ffi, libsafety

SAFETY_SUBARU = 11
MSG_THROTTLE = 0x40
MSG_BRAKE_PEDAL = 0x139
MSG_ES_DISTANCE = 0x221


def tx_allowed(address: int, bus: int = 2) -> bool:
    packet = ffi.new('CANPacket_t *')
    packet.addr = address
    packet.bus = bus
    packet.data_len_code = 8
    return bool(libsafety.safety_tx_hook(packet))


def check(label: str, sp_param: int, subaru_param: int, expected: dict):
    libsafety.init_tests()
    libsafety.set_current_safety_param_sp(sp_param)
    result = libsafety.set_safety_hooks(SAFETY_SUBARU, subaru_param)
    assert result == 0, f'{label}: Panda rejected safety hook registration: {result}'
    actual = {name: tx_allowed(address, bus) for name, address, bus in expected}
    for name, address, bus in expected:
        wanted = expected[(name, address, bus)]
        assert actual[name] == wanted, f'{label}: {name}, got {actual[name]}, expected {wanted}'
    print(f'PASS {label}: ' + ', '.join(f'{k}={v}' for k, v in actual.items()))


def main():
    scenarios = [
        ('SnG off', 0, 0, {('throttle', MSG_THROTTLE, 2): False, ('brake', MSG_BRAKE_PEDAL, 2): False}),
        ('SnG on', 1, 0, {('throttle', MSG_THROTTLE, 2): True, ('brake', MSG_BRAKE_PEDAL, 2): True,
                         ('other ES_Distance', MSG_ES_DISTANCE, 2): False}),
        ('Gen2 mode', 1, 1, {('throttle', MSG_THROTTLE, 2): False, ('brake', MSG_BRAKE_PEDAL, 2): False}),
        ('Wrong CAN bus', 1, 0, {('throttle', MSG_THROTTLE, 0): False, ('brake', MSG_BRAKE_PEDAL, 0): False}),
    ]
    for label, sp_param, subaru_param, expected in scenarios:
        check(label, sp_param, subaru_param, expected)


if __name__ == '__main__':
    main()
