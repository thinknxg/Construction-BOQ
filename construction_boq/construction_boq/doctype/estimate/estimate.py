import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from construction_boq.utils import estimate_calc, estimate_feed, works_profile


class Estimate(Document):
	def before_validate(self):
		# A Work with a Product Design but no Work Title takes the design's Default Finished Item
		for w in self.works:
			if w.get("product_design") and not w.get("work_title"):
				w.work_title = frappe.db.get_value("Product Design", w.product_design, "finished_item") or None

	def validate(self):
		work_totals = {}
		only = [w.work_title for w in self.works if w.work_title]
		if len(only) == 1:
		        for comp in self.components:
		                if not comp.work_title:
		                        comp.work_title = only[0]
		# Works Profile: group rates, Total LM / Perimeter, automatic Fasteners & Gaskets / Silicone qty,
		# project colour amounts (see utils/works_profile.py)
		works_profile.sync_estimate(self)
		areas = {}
		for w in self.works:
		        w.area = flt(w.width) * flt(w.height) / 10000
		        areas[w.work_title] = w.area
		for comp in self.components:
		        if "glass" in (comp.item_name or "").lower() and areas.get(comp.work_title) and not comp.get("engineering_qty"):
		                comp.qty = areas[comp.work_title]
		for comp in self.components:
			weight = flt(comp.weight)
			qty = flt(comp.qty)
			comp.colour_amount = flt(comp.colour_amount) if comp.colour else 0
			rate = flt(comp.rate) + flt(comp.colour_amount)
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

			built_net = work.total_mat + work.oh_amount + profit
			if work.use_costing_rate and flt(work.costing_price) <= 0:
				frappe.throw(_("Works row {0}: there is no cost sheet price to use. Run Costing Prices first or untick Use Costing Rate.").format(work.idx))
			work.costing_variance = estimate_calc.costing_variance(built_net, work.qty, work.costing_price)
			work.net_amount = estimate_calc.costing_net(built_net, work.qty, work.costing_price, work.use_costing_rate)
			work.amount = work.net_amount
			work.unit_rate = estimate_calc.unit_rate(work.net_amount, work.qty)
			grand_total += work.net_amount

		self.grand_total = grand_total
		self.warn_costing_differences()

	def warn_costing_differences(self):
		"""Rows that keep their built-up rate but differ from the cost sheet price by more than the BOQ Settings %."""
		limit = flt(frappe.db.get_single_value("BOQ Settings", "costing_variance_percent"))
		rows = [w for w in self.works if not w.use_costing_rate and estimate_calc.exceeds_threshold(w.costing_variance, limit)]
		if rows:
			frappe.msgprint("<br>".join(_("{0}: unit rate differs from the {1} cost sheet price by {2}%").format(
				w.work_title or w.idx, w.price_tier or "", w.costing_variance) for w in rows),
				title=_("Estimate differs from Costing (more than {0}%)").format(limit), indicator="orange")

	@frappe.whitelist()
	def apply_template(self, template, replace=1):
		"""Load a Works Profile Template into this estimate (copy by value; the template is untouched)."""
		works_profile.apply_template(self, template, replace=bool(int(replace)))
		works_profile.sync_estimate(self)

	@frappe.whitelist()
	def save_as_template(self, template_name):
		"""Store this estimate's structure and project group rates as a new reusable template."""
		return works_profile.template_from_estimate(self, template_name).name

	@frappe.whitelist()
	def apply_engineering(self, price_list=None, replace=1):
		"""Set the component quantities of every Work that has a Product Design from its engineering (cutting, glass build-up, hardware,
		beading, gaskets, spacers, edge Items): per-unit bill of materials x the Work quantity. Typed rows are never changed.
		Rows made earlier by this step are updated; with Replace on, those no longer needed are removed. The Estimate is not saved."""
		from construction_boq.utils import product_costing
		by_title = {}
		for w in self.works:
			if not (w.get("product_design") and w.work_title and flt(w.qty) > 0):
				continue
			t = by_title.setdefault(w.work_title, {"design": w.product_design, "qty": 0.0})
			if t["design"] != w.product_design:
				frappe.throw(_("Work title {0} is used with two different Product Designs ({1}, {2}); give each design its own work title.").format(w.work_title, t["design"], w.product_design))
			t["qty"] += flt(w.qty)
		if not by_title:
			frappe.throw(_("No Works row has a Product Design and a quantity"))
		report = {"updated": 0, "added": 0, "removed": 0, "kept_manual": [], "no_rate": []}
		for title, t in by_title.items():
			bom = product_costing.materials_for_design(t["design"])
			rates = product_costing._list_prices(price_list, bom) if price_list else {}
			names = {r.name: r.item_name for r in frappe.get_all("Item", filters={"name": ["in", [b["item_code"] for b in bom] or [""]]}, fields=["name", "item_name"])}
			plan = estimate_feed.plan([{"name": c.name, "item_code": c.item_code, "work_title": c.work_title, "engineering_qty": c.get("engineering_qty")} for c in self.components],
				title, bom, t["qty"], bool(int(replace)))
			rows = {c.name: c for c in self.components}
			for name, qty in plan["update"]:
				rows[name].qty, rows[name].engineering_qty = qty, 1
				report["updated"] += 1
			for name in plan["remove"]:
				self.remove(rows[name])
				report["removed"] += 1
			for a in plan["add"]:
				row = {"item_code": a["item_code"], "item_name": names.get(a["item_code"]), "qty": a["qty"], "uom": a["uom"], "work_title": title, "engineering_qty": 1}
				if a["item_code"] in rates:
					row["rate"] = rates[a["item_code"]]
				elif price_list:
					report["no_rate"].append(a["item_code"])
				self.append("components", row)
				report["added"] += 1
			report["kept_manual"] += ["{0}: {1}".format(title, c) for c in plan["kept_manual"]]
		return report
