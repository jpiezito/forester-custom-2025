import importlib.util
from pathlib import Path
import unittest
import tempfile
import json
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'forester_diagnostics.py'
if not SOURCE.exists():
  SOURCE = HERE.parent / 'forester_diagnostics.py'
spec = importlib.util.spec_from_file_location('forester_diagnostics', SOURCE)
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class TestForesterDiagnostics(unittest.TestCase):
  def test_pressure_order_and_scale(self):
    self.assertEqual(d.decode(d.TPMS, bytes.fromhex('8687838f')),
                     {'psi': [26.8, 27.0, 28.6, 26.2]})

  def test_cvt_conversion(self):
    self.assertEqual(d.decode(d.CVT, bytes([90])),
                     {'raw': 90, 'celsius': 40, 'fahrenheit': 104.0})

  def test_complete_can_responses(self):
    self.assertEqual(d.decode_can(1, 0x75B, bytes.fromhex('076210228687838f'))[0], d.TPMS)
    self.assertEqual(d.decode_can(1, 0x7E9, bytes.fromhex('046210175a000000'))[1]['celsius'], 40)

  def test_ignore_invalid_frames(self):
    for bus, addr, data in [(128, 0x75B, '076210228687838f'),
                            (192, 0x75B, '076210228687838f'),
                            (1, 0x75A, '076210228687838f'),
                            (1, 0x75B, '076210238687838f'),
                            (1, 0x75B, '07621022868783'),
                            (1, 0x7E9, '037f223100000000'),
                            (1, 0x7E9, '04621017'),
                            (1, 0x75B, '1007621022868783')]:
      with self.subTest(bus=bus, addr=addr, data=data):
        self.assertIsNone(d.decode_can(bus, addr, bytes.fromhex(data)))

  def test_request_and_expected_response(self):
    requests = []
    def query(address, request, expected):
      requests.append((address, request.hex(), expected.hex()))
      return bytes.fromhex('8687838f') if address == 0x753 else bytes([90])
    self.assertEqual(d.read_query(query, d.TPMS)[1]['psi'][2], 28.6)
    self.assertEqual(d.read_query(query, d.CVT)[1]['fahrenheit'], 104)
    self.assertEqual(requests, [(0x753, '221022', '621022'), (0x7E1, '221017', '621017')])

  def test_missing_and_malformed_response(self):
    for result in (None, b'', b'\x01\x02'):
      for definition in d.DEFINITIONS:
        self.assertIsNone(d.read_query(lambda *args: result, definition))
    with self.assertRaises(ValueError):
      d.read_query(lambda *args: self.fail('Unexpected request'), (0x123, 0x456))

  def test_publish_and_timestamp(self):
    state = {}
    d.record(state, (d.CVT, d.decode(d.CVT, b'\x5a')), 100.5)
    with tempfile.TemporaryDirectory() as directory:
      target = Path(directory) / 'diagnostics.json'
      with patch.object(d, 'STATE', target):
        d.publish(state)
      self.assertEqual(json.loads(target.read_text())['cvt']['sample_monotonic'], 100.5)
      self.assertFalse(target.with_suffix('.tmp').exists())


if __name__ == '__main__':
  unittest.main()
