import frappe
from frappe.model.document import Document
from frappe.utils import flt


class Estimate(Document):
	def validate(self):
		work_totals = {}
		only = [w.work_title for w in self.works if w.work_title]
		if len(only) == 1:
		        for comp in self.components:
		                if not comp.work_title:
		                        comp.work_title = only[0]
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
			comp.variant_amount = (flt(comp.variant_amount) or flt(frappe.db.get_value("Estimate Variant", comp.variant, "amount"))) if comp.variant else 0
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
			grand_total += work.net_amount

		self.grand_total = grand_total
