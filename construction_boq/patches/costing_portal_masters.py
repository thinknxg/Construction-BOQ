"""Phase 9: reload doctypes, create the Item classification field, seed e-mail templates (idempotent; existing templates are never overwritten)."""
import frappe

from construction_boq.utils import product_costing

TEMPLATES = [
	("thinkNXG Window Quotation Cover", "Quotation {{ doc.name }}",
	 "<p>Dear {{ doc.party_name }},</p><p>Please find attached our quotation <b>{{ doc.name }}</b> for your windows and doors, with drawings and prices.</p>"
	 "<p>Please contact us if you would like any change to sizes, finishes or glass.</p><p>Regards</p>"),
	("thinkNXG Inspection Failed", "Failed inspection {{ doc.name }}",
	 "<p>Inspection <b>{{ doc.name }}</b> for Work Order {{ doc.work_order or '-' }} has <b>failed</b>.</p>"
	 "<p>Rejected quantity: {{ doc.rejected_qty }} of {{ doc.inspected_qty }}. Please review the corrective actions recorded on the inspection.</p>"),
	("thinkNXG Installation Scheduled", "Installation scheduled: {{ doc.name }}",
	 "<p>Dear {{ doc.customer_name or doc.customer }},</p><p>Your installation {{ doc.name }} is scheduled for {{ doc.get('inst_date') or 'a date to be confirmed' }}.</p>"
	 "<p>Please make sure the site is accessible to our team.</p><p>Regards</p>"),
]


def execute():
	for dt in ("colour", "product_costing_row", "product_costing"):
		frappe.reload_doc("Construction BOQ", "doctype", dt)
	product_costing.setup()
	for name, subject, body in TEMPLATES:
		if not frappe.db.exists("Email Template", name):
			frappe.get_doc({"doctype": "Email Template", "name": name, "subject": subject, "use_html": 1, "response_html": body, "response": body}).insert(ignore_permissions=True)
