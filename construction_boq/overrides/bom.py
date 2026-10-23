from erpnext.manufacturing.doctype.bom.bom import BOM
from frappe.utils import flt


class ConstructionBOM(BOM):
    """Row Amount = Total Weight x Rate when Length and Weight(kg/m) are set, otherwise Qty x Rate."""

    def calculate_rm_cost(self, *args, **kwargs):
        super().calculate_rm_cost(*args, **kwargs)
        save = kwargs.get("save", args[0] if args else False)

        adjusted = False
        total = base_total = 0
        for d in self.get("items"):
            if flt(d.get("length")) and flt(d.get("weightkgm")):
                d.total_weight = flt(d.length) * flt(d.weightkgm) * flt(d.qty)
                d.amount = flt(flt(d.total_weight) * flt(d.rate), d.precision("amount"))
                d.base_amount = d.amount * flt(self.conversion_rate)
                adjusted = True
                if save:
                    d.db_update()
            total += flt(d.amount)
            base_total += flt(d.base_amount)

        if adjusted:
            self.raw_material_cost = total
            self.base_raw_material_cost = base_total
