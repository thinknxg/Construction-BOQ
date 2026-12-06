"""Fill the new Works columns (Amount, Unit Rate, Status) for Estimates saved before they existed (idempotent),
and reload the doctypes added with the pricing, fabrication and cutting-rule masters."""
import frappe


def execute():
	for dt in ("estimate_work", "profile_system", "profile_system_glass_formula", "window_pricing_rule", "fabrication_rule",
			"cutting_rule_template", "product_costing"):
		frappe.reload_doc("Construction BOQ", "doctype", dt)
	frappe.db.sql("""update `tabEstimate Work` set amount = ifnull(net_amount, 0),
		unit_rate = if(ifnull(qty, 0) != 0, round(ifnull(net_amount, 0) / qty, 3), 0)
		where ifnull(amount, 0) = 0 and ifnull(net_amount, 0) != 0""")
	frappe.db.sql("update `tabEstimate Work` set work_status = 'Draft' where ifnull(work_status, '') = ''")
