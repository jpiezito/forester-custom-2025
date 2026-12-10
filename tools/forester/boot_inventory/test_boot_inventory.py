import unittest
from boot_inventory import collect, screen

class InventoryTests(unittest.TestCase):
    def test_slots(self):
        for slot in ("_a","_b"):
            result=collect("quiet androidboot.slot_suffix="+slot, "13.1", "")
            self.assertEqual(result["active_slot"],slot)
            self.assertEqual(result["active_os"],"13.1")
            self.assertIsNone(result["inactive_os"])
            self.assertFalse(result["slot_switch_enabled"])

    def test_unknown(self):
        result=collect("quiet","invalid","")
        self.assertIsNone(result["active_slot"])
        self.assertIsNone(result["active_os"])
        self.assertFalse(result["independent_app_storage_verified"])

    def test_mount(self):
        result=collect("", "19.9", "37 21 8:2 / /data rw - ext4 /dev/example rw")
        self.assertEqual(result["data_mount"]["device"],"8:2")
        self.assertEqual(result["data_mount"]["filesystem"],"ext4")

    def test_screen(self):
        result=collect("androidboot.slot=b","19.9","")
        text=screen(result)
        self.assertIn("AGNOS 19.9",text)
        self.assertIn("Slot _b",text)
        self.assertIn("no boot actions",text)
        self.assertNotIn("<script",text)

if __name__ == "__main__":
    unittest.main()
