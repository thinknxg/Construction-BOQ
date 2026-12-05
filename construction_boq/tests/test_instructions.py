import unittest

from construction_boq.utils.instructions import format_instructions as fi

ENG = {"cutting": [{"profile": "FR", "piece": "Top", "length_mm": 2000, "qty": 2, "angle_1": 45, "angle_2": 45, "joint_type": "Mitre"}],
	"glass": [{"ref": "C1R1", "glass_type": "G6", "width_mm": 885, "height_mm": 1340, "qty": 1}],
	"hardware": [{"item_code": "ROLLER", "qty": 4, "refs": "C1R1, C2R1"}]}


class TestInstructions(unittest.TestCase):
	def test_scaled_by_card_quantity(self):
		self.assertIn("FR | Top | 2000 | 6 | 45/45 | Mitre", fi("Cutting List", ENG, 3))
		self.assertIn("C1R1 | G6 | 885 | 1340 | 3", fi("Glass List", ENG, 3))
		self.assertIn("ROLLER | 12 |", fi("Hardware List", ENG, 3))

	def test_empty_and_unknown(self):
		self.assertEqual(fi("Cutting List", {}), "")
		self.assertEqual(fi("Other", ENG), "")
