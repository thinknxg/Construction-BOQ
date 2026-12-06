import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from construction_boq.utils import glazing


class GlassType(Document):
	def validate(self):
		for f in ("thickness_mm", "cost_per_sqm", "selling_rate_per_sqm", "wastage_percent", "processing_charge_per_sqm"):
			if flt(self.get(f)) < 0:
				frappe.throw(_("{0} cannot be negative").format(self.meta.get_label(f)))
		for f in ("sheet_width_mm", "sheet_height_mm"):
			if flt(self.get(f)) < 0:
				frappe.throw(_("{0} cannot be negative").format(self.meta.get_label(f)))
		if bool(flt(self.sheet_width_mm)) != bool(flt(self.sheet_height_mm)):
			frappe.throw(_("Give both the sheet width and the sheet height, or neither"))
		self.validate_build_up()

	def validate_build_up(self):
		layers = [{"layer_type": l.layer_type, "glass_type": l.glass_type, "item": l.item, "thickness_mm": flt(l.thickness_mm), "inset_mm": flt(l.inset_mm)} for l in self.layers]
		for l, row in zip(layers, self.layers):             # a pane without its own thickness takes the component glass's
			if l["layer_type"] == "Pane" and l["glass_type"] and not l["thickness_mm"]:
				l["thickness_mm"] = row.thickness_mm = flt(frappe.db.get_value("Glass Type", l["glass_type"], "thickness_mm"))

		def lookup(name):
			if not frappe.db.exists("Glass Type", name):
				return None
			return {"has_layers": bool(frappe.db.count("Glass Type Layer", {"parent": name, "parenttype": "Glass Type"}))}

		try:
			self.build_thickness_mm = glazing.validate_layers(layers, self.name, lookup)
		except glazing.GlazingError as e:
			frappe.throw(_("Build-up: {0}").format(str(e)))
		if layers and not flt(self.thickness_mm):
			self.thickness_mm = self.build_thickness_mm
		if layers and frappe.db.exists("Glass Type Layer", {"glass_type": self.name, "parenttype": "Glass Type"}):
			frappe.throw(_("{0} is used as a pane inside another build-up, so it cannot have a build-up of its own").format(self.name))
