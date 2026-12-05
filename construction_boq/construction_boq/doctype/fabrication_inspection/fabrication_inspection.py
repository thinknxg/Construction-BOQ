import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class FabricationInspection(Document):
	def validate(self):
		if not self.readings:
			self.load_checklist()
		for r in self.readings:
			if r.check_type == "Measurement" and r.actual not in (None, "") and r.expected not in (None, "") and r.result != "Not Applicable":
				r.result = "Pass" if abs(flt(r.actual) - flt(r.expected)) <= flt(r.tolerance_mm) + 1e-9 else "Fail"
		if flt(self.rejected_qty) < 0 or flt(self.rejected_qty) > flt(self.inspected_qty):
			frappe.throw(_("Rejected Qty must be between 0 and the Inspected Qty"))
		results = [r.result for r in self.readings]
		if "Fail" in results:
			self.status = "Failed"
			if any(r.result == "Fail" and not r.corrective_action for r in self.readings):
				frappe.msgprint(_("Record a corrective action for every failed check."), indicator="orange", alert=True)
		elif results and all(x in ("Pass", "Not Applicable") for x in results):
			self.status = "Passed"
		else:
			self.status = "Open"

	@frappe.whitelist()
	def load_checklist(self):
		"""Fill the readings from the template; expected values come from the linked Product Design (mm)."""
		tpl = frappe.get_doc("QC Checklist Template", self.template)
		d = frappe.db.get_value("Product Design", self.product_design, ["width", "height"], as_dict=True) if self.product_design else None
		basis = {"Overall Width": d.width * 10 if d else None, "Overall Height": d.height * 10 if d else None, "Diagonal Difference": 0 if d else None}
		self.set("readings", [])
		for c in tpl.items:
			self.append("readings", {"check_name": c.check_name, "check_type": c.check_type, "tolerance_mm": c.tolerance_mm,
				"expected": basis.get(c.expected_basis) if c.check_type == "Measurement" else None})
