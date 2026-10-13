import frappe
from frappe.model.document import Document
from frappe.utils import flt


class RateAnalysis(Document):
	def validate(self):
		self.calculate()

	def calculate(self):
		material = labour = equipment = 0.0
		for row in self.rate_analysis_items:
			row.amount = flt(row.quantity) * flt(row.rate)
			if row.component_type == "Material":
				material += row.amount
			elif row.component_type == "Labour":
				labour += row.amount
			elif row.component_type == "Equipment":
				equipment += row.amount

		self.material_cost = material
		self.labour_cost = labour
		self.equipment_cost = equipment
		self.direct_cost = material + labour + equipment
		self.overhead_amount = self.direct_cost * flt(self.overhead_percent) / 100.0
		self.cost_rate = self.direct_cost + self.overhead_amount
		self.margin_amount = self.cost_rate * flt(self.margin_percent) / 100.0
		self.selling_rate = self.cost_rate + self.margin_amount
