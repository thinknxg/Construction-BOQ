import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from construction_boq.utils import product_design as svc
from construction_boq.utils import product_edit


class ProductDesign(Document):
	def validate(self):
		if svc.is_combo(self):
			svc.resolve_combo(self)
		if flt(self.width) <= 0 or flt(self.height) <= 0:
			frappe.throw(_("Width and Height must be greater than zero"))
		mat = frappe.db.get_value("Profile System", self.profile_system, "material_type")
		if mat and mat != self.material_type:
			frappe.throw(_("Profile System {0} is a {1} system").format(self.profile_system, mat))
		before = self.get_doc_before_save()
		if before and before.status == "Approved" and svc.geometry_signature(before) != svc.geometry_signature(self):
			frappe.throw(_("This design is Approved. Create a new revision to change it."))
		svc.resolve(self)
		problems = svc.opening_problems(self)
		if problems:
			frappe.msgprint("<br>".join(problems), title=_("Opening Type rules"), indicator="orange")

	@frappe.whitelist()
	def quick_layout(self, columns=2, rows=1, opening_type="Fixed"):
		"""Replace the layout with an equal grid of columns x rows panels."""
		columns, rows = int(columns), int(rows)
		if not (1 <= columns <= 12 and 1 <= rows <= 12):
			frappe.throw(_("Columns and rows must be between 1 and 12"))
		self.set("columns", [{"column_no": i} for i in range(1, columns + 1)])
		self.set("cells", [{"column_no": c, "row_no": r, "opening_type": opening_type or "Fixed"}
			for c in range(1, columns + 1) for r in range(1, rows + 1)])
		if flt(self.width) > 0 and flt(self.height) > 0:
			svc.resolve(self)

	@frappe.whitelist()
	def move_divider(self, divider, delta):
		"""Drag a mullion / transom: the two neighbouring sizes trade, nothing else changes. Returns the new drawing."""
		return svc.move_divider(self, frappe.parse_json(divider), flt(delta))

	@frappe.whitelist()
	def split_panel(self, ref, direction, parts=2):
		return svc.edit_design(self, lambda c, x, s: (c,) + product_edit.split(x, s, ref, direction, int(parts)))

	@frappe.whitelist()
	def unsplit_panel(self, ref):
		return svc.edit_design(self, lambda c, x, s: (c,) + product_edit.unsplit(x, s, ref))

	@frappe.whitelist()
	def set_panel(self, ref, values):
		"""Change opening type, direction, glass, hardware set, handle and lock of one panel."""
		return svc.edit_design(self, lambda c, x, s: (c,) + product_edit.set_attrs(x, s, ref, frappe.parse_json(values)))

	@frappe.whitelist()
	def preview(self):
		"""SVG of the current (possibly unsaved) layout."""
		svc.resolve(self)
		return svc.svg_for(self)

	@frappe.whitelist()
	def approve(self):
		if self.is_new():
			frappe.throw(_("Save the design first"))
		self.check_permission("write")
		svc.resolve(self)
		problems = svc.opening_problems(self)
		if problems:
			frappe.throw("<br>".join(problems), title=_("Fix these before approving"))
		self.db_set("status", "Approved")

	@frappe.whitelist()
	def new_revision(self):
		"""Copy this Approved design to a new Draft revision and mark this one Obsolete."""
		self.check_permission("write")
		if self.status != "Approved":
			frappe.throw(_("Only an Approved design needs a new revision; edit a Draft directly"))
		new = frappe.copy_doc(self)
		new.revision = (self.revision or 1) + 1
		new.previous_revision = self.name
		new.status = "Draft"
		new.insert()
		self.db_set("status", "Obsolete")
		return new.name
