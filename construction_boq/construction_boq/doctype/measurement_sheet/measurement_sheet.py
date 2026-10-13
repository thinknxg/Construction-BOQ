import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class MeasurementSheet(Document):
    def validate(self):
        self.refresh_contract_qty()
        self.calculate()
        self.check_quantities()

    def refresh_contract_qty(self):
        # While the sheet is a draft, keep Contract Qty in step with the BOQ (it may have been revised)
        if self.docstatus != 0:
            return
        for row in self.measurement_sheet_items:
            if row.boq_item:
                qty = frappe.db.get_value("BOQ Item", row.boq_item, "quantity")
                if qty is not None:
                    row.contract_qty = flt(qty)

    def calculate(self):
        total_progress = 0.0
        count = 0
        for row in self.measurement_sheet_items:
            row.cumulative_qty = flt(row.previous_qty) + flt(row.current_qty)
            if row.contract_qty:
                row.balance_qty = flt(row.contract_qty) - row.cumulative_qty
                row.progress_percent = (row.cumulative_qty / flt(row.contract_qty)) * 100.0
            count += 1
            total_progress += flt(row.progress_percent)
        self.total_progress_percent = (total_progress / count) if count else 0

    def check_quantities(self):
        for row in self.measurement_sheet_items:
            if flt(row.current_qty) < 0:
                frappe.throw(_("Row {0}: Current Qty cannot be negative").format(row.idx))
            if flt(row.contract_qty) and flt(row.cumulative_qty) > flt(row.contract_qty) + 0.000001:
                frappe.throw(_("Row {0}: Cumulative Qty {1} is more than the Contract Qty {2}. Raise a BOQ Revision first if the quantity really increased.").format(
                    row.idx, flt(row.cumulative_qty), flt(row.contract_qty)))

    def before_submit(self):
        # The BOQ must still hold the measured quantity this sheet started from
        for row in self.measurement_sheet_items:
            if not row.boq_item:
                continue
            measured = flt(frappe.db.get_value("BOQ Item", row.boq_item, "measured_qty"))
            if abs(measured - flt(row.previous_qty)) > 0.000001:
                frappe.throw(_("Row {0}: another sheet changed the measured quantity after this one was created. Click Fetch / Refresh BOQ Items and enter the quantities again.").format(row.idx))
        for row in self.measurement_sheet_items:
            if row.boq_item:
                frappe.db.set_value("BOQ Item", row.boq_item, "measured_qty", row.cumulative_qty)

    def before_cancel(self):
        later = frappe.db.exists("Measurement Sheet", {
            "boq": self.boq, "docstatus": 1, "creation": [">", self.creation], "name": ["!=", self.name]})
        if later:
            frappe.throw(_("Cancel the later Measurement Sheet {0} first").format(later))
        bill = frappe.db.get_value("RA Bill", {"measurement_sheet": self.name, "docstatus": 1}, "name")
        if bill:
            frappe.throw(_("RA Bill {0} is based on this sheet. Cancel it first").format(bill))

    def on_cancel(self):
        for row in self.measurement_sheet_items:
            if row.boq_item:
                frappe.db.set_value("BOQ Item", row.boq_item, "measured_qty", flt(row.previous_qty))

    @frappe.whitelist()
    def get_boq_items(self):
        if not self.boq:
            frappe.throw(_("Please select a BOQ first"))
        boq = frappe.get_doc("BOQ", self.boq)
        self.set("measurement_sheet_items", [])
        for item in boq.boq_items:
            self.append("measurement_sheet_items", {
                "boq_item": item.name,
                "item_code": item.item_code,
                "description": item.description,
                "uom": item.uom,
                "contract_qty": item.quantity,
                "previous_qty": flt(item.measured_qty),
                # suggested from material issued to site; check it, issued stock is not the same as work done
                "current_qty": max(flt(item.consumed_qty) - flt(item.measured_qty), 0),
            })
        self.calculate()

    @frappe.whitelist()
    def get_consumed_qty(self):
        """Suggest Current Qty = material issued to site so far - quantity already measured. Check it before saving."""
        if not self.measurement_sheet_items:
            frappe.throw(_("Fetch the BOQ items first"))
        for row in self.measurement_sheet_items:
            if not row.boq_item:
                continue
            consumed = flt(frappe.db.get_value("BOQ Item", row.boq_item, "consumed_qty"))
            row.current_qty = max(consumed - flt(row.previous_qty), 0)
        self.calculate()
