import frappe
from frappe.model.document import Document
from frappe.utils import flt


class RABill(Document):
    def validate(self):
        self.calculate()

    def calculate(self):
        total = retention = 0.0
        for row in self.get("ra_bill_items") or []:
            row.amount = flt(row.qty_this_bill) * flt(row.rate)
            row.retention_amount = row.amount * flt(self.retention_percent) / 100.0
            row.net_amount = row.amount - row.retention_amount
            total += row.amount
            retention += row.retention_amount

        self.total_amount = total
        self.total_retention = retention
        self.previous_bill_amount = self.get_previous_billed_total()
        self.net_payable = total - retention

    def get_previous_billed_total(self):
        total = frappe.db.sql(
            """select sum(total_amount) from `tabRA Bill`
            where boq=%s and docstatus=1 and name!=%s""",
            (self.boq, self.name or ""),
        )[0][0]
        return flt(total)

    @frappe.whitelist()
    def get_from_measurement_sheet(self):
        if not self.measurement_sheet:
            frappe.throw("Please select a Measurement Sheet first")
        ms = frappe.get_doc("Measurement Sheet", self.measurement_sheet)
        self.set("ra_bill_items", [])
        for row in ms.measurement_sheet_items:
            previously_billed = frappe.db.sql(
                """select sum(b.qty_this_bill) from `tabRA Bill Item` b
                inner join `tabRA Bill` r on r.name = b.parent
                where r.docstatus=1 and b.boq_item=%s""",
                (row.boq_item,),
            )[0][0]
            previously_billed = flt(previously_billed)
            qty_this_bill = flt(row.cumulative_qty) - previously_billed
            boq_row = frappe.db.get_value("BOQ Item", row.boq_item, ["rate", "length", "weightkgm", "budget_head"], as_dict=True) or {}
            rate = flt(boq_row.get("rate"))
            if flt(boq_row.get("length")) and flt(boq_row.get("weightkgm")):
                # weight-priced BOQ line: one unit is billed as length x weight x rate, as the BOQ values it
                rate = rate * flt(boq_row.get("length")) * flt(boq_row.get("weightkgm"))
            self.append("ra_bill_items", {
                "boq_item": row.boq_item,
                "item_code": row.item_code,
                "description": row.description,
                "uom": row.uom,
                "contract_qty": row.contract_qty,
                "cumulative_qty": row.cumulative_qty,
                "qty_this_bill": qty_this_bill,
                "rate": rate,
                "budget_head": boq_row.get("budget_head"),
            })

    @frappe.whitelist()
    def create_sales_invoice(self):
        if self.sales_invoice:
            frappe.throw("A Sales Invoice has already been created for this bill")

        si = frappe.new_doc("Sales Invoice")
        si.customer = self.customer
        si.project = self.project
        for row in self.get("ra_bill_items") or []:
            if flt(row.qty_this_bill) <= 0:
                continue
            si.append("items", {
                "item_code": row.item_code,
                "description": row.description,
                "qty": row.qty_this_bill,
                "rate": row.rate,
                "uom": row.uom,
                "budget_head": row.get("budget_head") or frappe.db.get_value("BOQ Item", row.boq_item, "budget_head") or self.budget_head,
            })
        si.insert()
        self.db_set("sales_invoice", si.name)
        return si.name
