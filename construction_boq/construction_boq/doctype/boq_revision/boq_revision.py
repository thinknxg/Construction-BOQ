import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


def _amounts(qty, rate, length, weight):
    # Same rule as boq.py: weight based when Length and Weight are filled, else Qty x Rate
    qty, rate, length, weight = flt(qty), flt(rate), flt(length), flt(weight)
    total_weight = length * weight * qty if (length and weight) else 0
    amount = total_weight * rate if total_weight else qty * rate
    return total_weight, amount


def _sig(qty, rate, length):
    return (flt(qty, 6), flt(rate, 6), flt(length, 6))


def _save_boq(boq, new_children=()):
    # Recalculate every row first, so totals and the BOQ form show the revised values
    for it in boq.boq_items:
        tw, amount = _amounts(it.quantity, it.rate, it.length, it.weightkgm)
        if it.meta.has_field("total_weight"):
            it.total_weight = tw
        it.amount = amount
    boq.calculate_totals()
    boq.set_user_and_timestamp()
    new_names = {c.name for c in new_children}
    for it in boq.boq_items:
        if it.name in new_names:
            it.db_insert()
        else:
            it.db_update()
    boq.db_update()
    _sync_trackers(boq)


def _sync_trackers(boq):
    # Keep required/balance qty on the BOQ rows and Procurement Tracker in step with the revised quantities
    boq.create_procurement_tracker_rows()
    for it in boq.boq_items:
        required = flt(it.required_qty or it.quantity)
        balance = required - flt(it.consumed_qty)
        frappe.db.set_value("BOQ Item", it.name, {"required_qty": required, "balance_qty": balance}, update_modified=False)
        tracker = frappe.db.get_value("BOQ Procurement Tracker", {"boq": boq.name, "boq_item": it.name}, "name")
        if tracker:
            frappe.db.set_value("BOQ Procurement Tracker", tracker, {
                "item_code": it.item_code, "required_qty": required, "balance_qty": balance}, update_modified=False)


class BOQRevision(Document):
    @frappe.whitelist()
    def generate_from_boq(self):
        if not self.boq:
            frappe.throw(_("Please select a BOQ first"))
        boq = frappe.get_doc("BOQ", self.boq)
        self.set("boq_revision_items", [])
        for it in boq.boq_items:
            _tw, amount = _amounts(it.quantity, it.rate, it.length, it.weightkgm)
            self.append("boq_revision_items", {
                "boq_item_row": it.name,
                "item_code": it.item_code,
                "description": it.description,
                "uom": it.uom,
                "work_section": it.work_section,
                "budget_head": it.budget_head,
                "old_qty": flt(it.quantity), "new_qty": flt(it.quantity),
                "old_length": flt(it.length), "new_length": flt(it.length),
                "old_rate": flt(it.rate), "new_rate": flt(it.rate),
                "old_amount": flt(it.amount), "new_amount": flt(it.amount),
                "qty_variance": 0, "rate_variance": 0, "amount_variance": 0,
                "change_type": "Unchanged",
            })
        self.revision_no = flt(boq.revision_no) + 1

    def validate(self):
        if not self.boq:
            frappe.throw(_("BOQ is required"))
        if frappe.db.get_value("BOQ", self.boq, "docstatus") != 1:
            frappe.throw(_("A revision can only be made on a submitted BOQ"))

        other = frappe.db.exists("BOQ Revision", {
            "boq": self.boq, "docstatus": 0, "name": ["!=", self.name or ""]})
        if other:
            frappe.throw(_("Draft revision {0} is already open for this BOQ. Submit or delete it first.").format(other))

        for row in self.get("boq_revision_items", []):
            if not row.item_code:
                frappe.throw(_("Row {0}: Item Code is required").format(row.idx))

            if row.boq_item_row:
                weight = frappe.db.get_value("BOQ Item", row.boq_item_row, "weightkgm")
            else:
                weight = frappe.db.get_value("Item", row.item_code, "weight_per_unit")
                if not flt(row.new_qty):
                    frappe.throw(_("Row {0}: New Qty is required for a new item").format(row.idx))

            _tw, new_amount = _amounts(row.new_qty, row.new_rate, row.new_length, weight)
            row.new_amount = new_amount
            row.qty_variance = flt(row.new_qty) - flt(row.old_qty)
            row.rate_variance = flt(row.new_rate) - flt(row.old_rate)
            row.amount_variance = new_amount - flt(row.old_amount)

            if not row.boq_item_row:
                row.change_type = "Added"
            elif _sig(row.new_qty, row.new_rate, row.new_length) != _sig(row.old_qty, row.old_rate, row.old_length):
                row.change_type = "Modified"
            else:
                row.change_type = "Unchanged"

        self.revision_no = flt(frappe.db.get_value("BOQ", self.boq, "revision_no")) + 1

    def on_submit(self):
        boq = frappe.get_doc("BOQ", self.boq)
        items = {i.name: i for i in boq.boq_items}

        # BOQ must still hold the values this revision was generated from
        for row in self.boq_revision_items:
            if not row.boq_item_row:
                continue
            it = items.get(row.boq_item_row)
            if not it:
                frappe.throw(_("Row {0}: the BOQ line no longer exists. Reload from BOQ.").format(row.idx))
            if _sig(it.quantity, it.rate, it.length) != _sig(row.old_qty, row.old_rate, row.old_length):
                frappe.throw(_("Row {0}: the BOQ changed after this revision was created. Click Reload from BOQ and enter the changes again.").format(row.idx))

        new_pairs = []
        for row in self.boq_revision_items:
            if row.change_type == "Unchanged":
                continue
            if row.boq_item_row:
                it = items[row.boq_item_row]
                it.required_qty = max((flt(it.required_qty) or flt(row.old_qty)) + flt(row.new_qty) - flt(row.old_qty), 0)
                it.quantity = flt(row.new_qty)
                it.rate = flt(row.new_rate)
                it.length = flt(row.new_length)
            else:
                it = boq.append("boq_items", {
                    "item_code": row.item_code,
                    "description": row.description,
                    "uom": row.uom,
                    "work_section": row.work_section,
                    "budget_head": row.budget_head,
                    "quantity": flt(row.new_qty),
                    "rate": flt(row.new_rate),
                    "length": flt(row.new_length),
                    "weightkgm": flt(frappe.db.get_value("Item", row.item_code, "weight_per_unit")),
                })
                it.name = frappe.generate_hash(length=10)
                it.docstatus = boq.docstatus
                new_pairs.append((row, it))

        _save_boq(boq, [it for _r, it in new_pairs])

        for row, it in new_pairs:
            frappe.db.set_value("BOQ Revision Item", row.name, "boq_item_row", it.name, update_modified=False)
        frappe.db.set_value("BOQ", self.boq, "revision_no", self.revision_no, update_modified=False)
        boq.add_comment("Info", _("Revised through {0}").format(self.name))

    def on_cancel(self):
        later = frappe.db.exists("BOQ Revision", {
            "boq": self.boq, "docstatus": 1, "revision_no": [">", flt(self.revision_no)]})
        if later:
            frappe.throw(_("Cancel the newer revision {0} first").format(later))

        boq = frappe.get_doc("BOQ", self.boq)
        items = {i.name: i for i in boq.boq_items}
        removed = set()

        for row in self.boq_revision_items:
            if row.change_type == "Unchanged" or not row.boq_item_row:
                continue
            it = items.get(row.boq_item_row)
            if not it:
                continue
            if _sig(it.quantity, it.rate, it.length) != _sig(row.new_qty, row.new_rate, row.new_length):
                frappe.throw(_("Row {0}: the BOQ line was changed after this revision, so it cannot be undone").format(row.idx))
            if row.change_type == "Added":
                removed.add(it.name)
            else:
                it.required_qty = max((flt(it.required_qty) or flt(row.new_qty)) + flt(row.old_qty) - flt(row.new_qty), 0)
                it.quantity = flt(row.old_qty)
                it.rate = flt(row.old_rate)
                it.length = flt(row.old_length)

        for name in removed:
            frappe.db.delete("BOQ Item", {"name": name})
            frappe.db.delete("BOQ Procurement Tracker", {"boq": self.boq, "boq_item": name})
        boq.boq_items = [i for i in boq.boq_items if i.name not in removed]

        _save_boq(boq)
        frappe.db.set_value("BOQ", self.boq, "revision_no", max(flt(self.revision_no) - 1, 0), update_modified=False)
