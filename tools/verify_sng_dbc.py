#!/usr/bin/env python3
"""Check Subaru SnG/high-angle CAN signals in a generated 2017 DBC (not a hardware test)."""
import argparse
from pathlib import Path
import re

REQUIRED = {
    'Throttle': {'Throttle_Pedal'},
    'Steering_Torque': {'Steer_Torque_Sensor', 'Steer_Warning', 'Steer_Error_1'},
    'Brake_Pressure_L_R': {'Steering_Angle'},
    'Brake_Pedal': {'Speed'},
    'ES_Distance': {'Close_Distance', 'Cruise_Resume'},
    'CruiseControl': {'Cruise_Activated'},
}

def parse_dbc(text: str):
    signals = {}
    current = None
    for line in text.splitlines():
        msg = re.match(r'^BO_\s+(\d+)\s+([A-Za-z_0-9]+):\s+(\d+)\s+', line)
        if msg:
            name = msg.group(2)
            if name in signals:
                raise ValueError(f'duplicate DBC message: {name}')
            signals[name] = set()
            current = name
        elif current is not None:
            sig = re.match(r'^\s+SG_\s+([A-Za-z_0-9]+)\s*:', line)
            if sig:
                name = sig.group(1)
                if name in signals[current]:
                    raise ValueError(f'duplicate DBC signal: {current}.{name}')
                signals[current].add(name)
    return signals

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('generated_dbc', type=Path)
    args = parser.parse_args()
    found = parse_dbc(args.generated_dbc.read_text())
    failures = []
    for message, required in REQUIRED.items():
        missing = required - found.get(message, set())
        if missing:
            failures.append(f'{message}: missing {sorted(missing)}')
    if failures:
        raise SystemExit('Subaru DBC signal validation failed:\n' + '\n'.join(failures))
    print(f'PASS: {sum(map(len, REQUIRED.values()))} required signals across {len(REQUIRED)} Subaru messages; '
          'SnG and high-angle input schema present')

if __name__ == '__main__':
    main()
