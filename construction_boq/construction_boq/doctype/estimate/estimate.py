import frappe
from frappe.model.document import Document
from frappe.utils import flt

from construction_boq.utils import estimate_calc, works_profile


class Estimate(Document):
	def validate(self):
		work_totals = {}
		only = [w.work_title for w in self.works if w.work_title]
		if len(only) == 1:
		        for comp in self.components:
		                if not comp.work_title:
		                        comp.work_title = only[0]
		# Works Profile: group rates, Total LM / Perimeter, automatic Fasteners & Gaskets / Silicone qty,
		# project variant amounts (see utils/works_profile.py)
		works_profile.sync_estimate(self)
		areas = {}
		for w in self.works:
		        w.area = flt(w.width) * flt(w.height) / 10000
		        areas[w.work_title] = w.area
		for comp in self.components:
		        if "glass" in (comp.item_name or "").lower() and areas.get(comp.work_title):
		                comp.qty = areas[comp.work_title]
		for comp in self.components:
			weight = flt(comp.weight)
			qty = flt(comp.qty)
			comp.variant_amount = flt(comp.variant_amount) if comp.variant else 0
			rate = flt(comp.rate) + flt(comp.variant_amount)
			comp.amount = (weight * qty * rate) if weight else (qty * rate)
			work_totals[comp.work_title] = work_totals.get(comp.work_title, 0) + comp.amount

		grand_total = 0
		for work in self.works:
			work.mat_price = work_totals.get(work.work_title, 0)
			work.labour = flt(work.labour_qty) * flt(work.labour_rate)
			work.transport = flt(work.transport_qty) * flt(work.transport_rate)

			# Total Mat = Mat Price + Labour + Transport + Misc
			work.total_mat = work.mat_price + work.labour + work.transport + flt(work.misc)

			# OH and Profit are both a % of Total Mat
			work.oh_amount = work.total_mat * flt(work.oh_percent) / 100
			profit = work.total_mat * flt(work.profit_percent) / 100

			work.net_amount = work.total_mat + work.oh_amount + profit
			work.amount = work.net_amount
			work.unit_rate = estimate_calc.unit_rate(work.net_amount, work.qty)
			grand_total += work.net_amount

		self.grand_total = grand_total

	@frappe.whitelist()
	def apply_template(self, template, replace=1):
		"""Load a Works Profile Template into this estimate (copy by value; the template is untouched)."""
		works_profile.apply_template(self, template, replace=bool(int(replace)))
		works_profile.sync_estimate(self)

	@frappe.whitelist()
	def save_as_template(self, template_name):
		"""Store this estimate's structure and project group rates as a new reusable template."""
		return works_profile.template_from_estimate(self, template_name).name
