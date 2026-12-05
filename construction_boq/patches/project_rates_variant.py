"""Freeze the variant amounts of Estimates saved before project Variant Rates existed (idempotent).
Without this a Variant Rate added later could silently re-price lines that were already quoted."""
import frappe


def execute():
	for dt in ("estimate_variant_rate", "works_profile_template_variant_rate", "estimate_component", "estimate", "works_profile_template"):
		frappe.reload_doc("Construction BOQ", "doctype", dt)
	frappe.db.sql("update `tabEstimate Component` set variant_amount_manual = 1 where ifnull(variant, '') != '' and ifnull(variant_amount_manual, 0) = 0")
