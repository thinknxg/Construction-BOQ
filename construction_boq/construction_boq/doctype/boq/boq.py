import json

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, flt, nowdate

from construction_boq.utils.budget import cost_type_for_item, resolve_budget_head


class BOQ(Document):
	def validate(self):
		self.calculate_totals()

	def calculate_totals(self):
		total_estimated = total_selling = 0.0
		total_amount = 0.0
		total_material = total_labour = total_equipment = total_subcontract = 0.0

		for item in self.boq_items:
			item.required_qty = item.required_qty or item.quantity
			item.total_weight = (flt(item.length) * flt(item.weightkgm) * flt(item.quantity)) if (flt(item.length) and flt(item.weightkgm)) else 0
			item.amount = (flt(item.total_weight) * flt(item.rate)) if item.total_weight else (flt(item.quantity) * flt(item.rate))
			total_amount += item.amount

			unit_cost = (
				flt(item.material_cost)
				+ flt(item.labour_cost)
				+ flt(item.equipment_cost)
				+ flt(item.subcontract_cost)
				+ flt(item.overhead)
			)
			line_estimated = unit_cost * flt(item.quantity) if unit_cost else item.amount

			item.selling_amount = flt(item.quantity) * flt(item.selling_rate) if item.selling_rate else item.amount

			total_estimated += line_estimated
			total_selling += item.selling_amount
			total_material += flt(item.material_cost) * flt(item.quantity)
			total_labour += flt(item.labour_cost) * flt(item.quantity)
			total_equipment += flt(item.equipment_cost) * flt(item.quantity)
			total_subcontract += flt(item.subcontract_cost) * flt(item.quantity)

		self.total_amount = total_amount
		self.oh_amount = total_amount * flt(self.oh_percent) / 100
		self.total_cost = total_amount + self.oh_amount
		self.total_estimated_cost = total_estimated
		self.total_selling_amount = total_selling
		self.total_margin = total_selling - total_estimated
		self.total_material_cost = total_material
		self.total_labour_cost = total_labour
		self.total_equipment_cost = total_equipment
		self.total_subcontract_cost = total_subcontract

	def before_update_after_submit(self): self.calculate_totals()

	def on_update_after_submit(self): self.create_procurement_tracker_rows()

	def before_submit(self):
		if self.status == "Draft":
			self.status = "Submitted"

	def on_submit(self):
		self.create_procurement_tracker_rows()

	def on_cancel(self):
		self.status = "Cancelled"

	def create_procurement_tracker_rows(self):
		for item in self.boq_items:
			if frappe.db.exists("BOQ Procurement Tracker", {"boq": self.name, "boq_item": item.name}):
				continue
			frappe.get_doc({
				"doctype": "BOQ Procurement Tracker",
				"boq": self.name,
				"boq_item": item.name,
				"item_code": item.item_code,
				"required_qty": item.required_qty or item.quantity,
				"balance_qty": item.required_qty or item.quantity,
			}).insert(ignore_permissions=True)

	@frappe.whitelist()
	def create_material_request(self, item_rows=None):
		if isinstance(item_rows, str):
			item_rows = json.loads(item_rows)

		rows = [d for d in self.boq_items if not item_rows or d.name in item_rows]
		if not rows:
			frappe.throw("No BOQ items available to request")

		mr = frappe.new_doc("Material Request")
		mr.material_request_type = "Purchase"
		mr.company = self.company
		mr.schedule_date = add_days(nowdate(), 7)

		for row in rows:
			pending = flt(row.required_qty or row.quantity) - flt(row.requested_qty)
			if pending <= 0:
				continue
			mr_item = mr.append("items", {
				"item_code": row.item_code,
				"qty": pending,
				"uom": row.uom,
				"schedule_date": mr.schedule_date,
				"project": self.get("sub_project_link") or self.project,
				"project_revision": self.get("project_revision"),
			})
			mr_item.against_boq = self.name
			mr_item.against_boq_item = row.name
			mr_item.budget_head = resolve_budget_head(row.name, cost_type_for_item(row.item_code))

		if not mr.get("items"):
			frappe.throw("All BOQ items are already fully requested")

		mr.insert()
		return mr.name
