import unittest

from construction_boq.utils import project_rates as pr


def rows(*vals, new=()):
	return [{"is_new": i in new, "value": v} for i, v in enumerate(vals)]


class TestLabourTransport(unittest.TestCase):
	def test_change_applies_to_every_row(self):
		self.assertEqual(pr.propagate_rate(rows(125, 90, 125), 150, 125), [150.0, 150.0, 150.0])

	def test_unchanged_project_rate_keeps_row_edits(self):
		self.assertEqual(pr.propagate_rate(rows(125, 90), 125, 125), [125, 90])

	def test_new_rows_without_value_take_project_rate(self):
		self.assertEqual(pr.propagate_rate(rows(0, 90, 0, new=(0, 1)), 150, 150), [150.0, 90, 0])

	def test_first_value_on_unsaved_or_legacy_estimate(self):
		self.assertEqual(pr.propagate_rate(rows(1, 2), 140, None), [140.0, 140.0])
		self.assertEqual(pr.propagate_rate(rows(1, 2), 0, None), [1, 2])  # nothing set: leave rows alone
		self.assertEqual(pr.propagate_rate(rows(1, 2), 0, 0), [1, 2])     # legacy estimate, still no project rate

	def test_changing_to_zero_is_a_change(self):
		self.assertEqual(pr.propagate_rate(rows(125, 125), 0, 125), [0.0, 0.0])

	def test_template_rate(self):
		self.assertEqual(pr.template_rate(150, 125, True), 150.0)
		self.assertEqual(pr.template_rate(0, 125, True), 125)
		self.assertEqual(pr.template_rate(150, 140, False), 140)
		self.assertEqual(pr.template_rate(150, 0, False), 150.0)

	def test_projects_are_independent(self):
		template = {"labour_rate": 150}
		a = {"labour_rate": pr.template_rate(template["labour_rate"], 125, True)}
		b = {"labour_rate": pr.template_rate(template["labour_rate"], 125, True)}
		a["labour_rate"] = 200  # project A overrides
		self.assertEqual((b["labour_rate"], template["labour_rate"]), (150.0, 150))


class TestVariantRates(unittest.TestCase):
	def r(self, **kw):
		a = dict(variant="V", amount=0, manual=0, old=None, project_rates={}, old_project_rates={}, master_amount=40)
		a.update(kw)
		return pr.resolve_variant_amount(**a)

	def test_no_variant(self):
		self.assertEqual(self.r(variant=None, amount=9, manual=1), (0.0, 0))

	def test_new_row_project_rate_wins_over_master(self):
		self.assertEqual(self.r(project_rates={"V": 55}), (55.0, 0))

	def test_new_row_falls_back_to_master_once(self):
		self.assertEqual(self.r(), (40.0, 0))
		self.assertEqual(self.r(old={"variant": "V", "amount": 40}, amount=40), (40.0, 0))  # saved rows keep their value
		self.assertEqual(self.r(old={"variant": "V", "amount": 0}, amount=0), (0.0, 0))      # an intentional 0 stays 0

	def test_project_rate_edit_reaches_unedited_rows_only(self):
		old = {"variant": "V", "amount": 55}
		self.assertEqual(self.r(old=old, amount=55, project_rates={"V": 70}, old_project_rates={"V": 55}), (70.0, 0))
		self.assertEqual(self.r(old=old, amount=55, manual=1, project_rates={"V": 70}, old_project_rates={"V": 55}), (55.0, 1))

	def test_user_edit_becomes_manual_and_sticks(self):
		old = {"variant": "V", "amount": 55}
		self.assertEqual(self.r(old=old, amount=60, project_rates={"V": 55}, old_project_rates={"V": 55}), (60.0, 1))
		self.assertEqual(self.r(old={"variant": "V", "amount": 60}, amount=60, manual=1, project_rates={"V": 99}, old_project_rates={"V": 55}), (60.0, 1))

	def test_form_propagated_value_is_not_mistaken_for_a_manual_edit(self):
		old = {"variant": "V", "amount": 55}  # browser already set 70 from the new project rate
		self.assertEqual(self.r(old=old, amount=70, project_rates={"V": 70}, old_project_rates={"V": 55}), (70.0, 0))

	def test_changing_the_variant_resets_the_row(self):
		self.assertEqual(self.r(variant="W", amount=60, manual=1, old={"variant": "V", "amount": 60}, project_rates={"W": 33}), (33.0, 0))
		self.assertEqual(self.r(variant="W", amount=0, old={"variant": "V", "amount": 60}, master_amount=12), (12.0, 0))

	def test_legacy_row_without_project_rate_unchanged(self):
		self.assertEqual(self.r(old={"variant": "V", "amount": 25}, amount=25, manual=1), (25.0, 1))

	def test_rate_manual_rule(self):
		self.assertEqual(pr.rate_is_manual(10, 0, 8, 10), 0)   # equals the project rate: propagated, not typed
		self.assertEqual(pr.rate_is_manual(11, 0, 8, 10), 1)   # typed
		self.assertEqual(pr.rate_is_manual(8, 1, 8, 10), 1)
		self.assertEqual(pr.rate_is_manual(5, 0, None, 10), 0)


if __name__ == "__main__":
	unittest.main()
