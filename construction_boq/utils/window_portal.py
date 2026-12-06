"""Customer portal data: a customer's own window/door orders with approved drawings and progress."""
import frappe
from frappe import _

from construction_boq.utils.portal import get_customer_for_user


def customer_scope():
	"""(customer, is_manager) for the logged-in user; Guests are rejected."""
	if frappe.session.user == "Guest":
		frappe.throw(_("You need to be logged in to view this page"), frappe.PermissionError)   # API calls: a hard error
	manager = "System Manager" in frappe.get_roles(frappe.session.user)
	return get_customer_for_user(frappe.session.user), manager


def order_status(so, work_orders, installation):
	"""Plain-language progress for one Sales Order (pure inputs)."""
	if installation == "Installed":
		return "Installed"
	if so.get("per_delivered", 0) >= 100:
		return "Delivered"
	if work_orders:
		if all(w == "Completed" for w in work_orders):
			return "Ready for dispatch"
		return "In production"
	return "Order confirmed"


def orders(customer, manager):
	filters = {"docstatus": 1}
	if not manager:
		if not customer:
			return []
		filters["customer"] = customer
	out = []
	for so in frappe.get_all("Sales Order", filters=filters, fields=["name", "transaction_date", "delivery_date", "grand_total", "currency", "per_delivered", "customer"], order_by="transaction_date desc", limit=100):
		wos = frappe.get_all("Work Order", filters={"sales_order": so.name, "docstatus": ["<", 2]}, pluck="status")
		inst = "Installed" if frappe.db.exists("DocType", "Installation Note") and frappe.db.exists("Installation Note Item", {"prevdoc_docname": so.name, "docstatus": 1}) else ""
		so["status_text"] = order_status(so, wos, inst)
		out.append(so)
	return out


def order_detail(name, customer, manager):
	so = frappe.get_doc("Sales Order", name)
	if so.docstatus != 1 or not (manager or (customer and so.customer == customer)):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	lines = []
	for i in so.items:
		d = i.get("product_design")
		approved = d and frappe.db.get_value("Product Design", d, "status") in ("Approved",)
		stamp = frappe.db.get_value("Product Design", d, "modified") if approved else None
		from construction_boq.utils import drawing_approval as da
		hist = approval_history(name, d) if approved else []
		lines.append({"item_name": i.item_name, "qty": i.qty, "uom": i.uom, "design": d if approved else None,
			"approval": da.state(hist, stamp) if approved else "", "approval_history": hist,
			"svg": frappe.get_attr("construction_boq.utils.product_design.product_design_svg")(d) if approved else ""})
	return so, lines


def _lines_for_design(so, design):
	return [i for i in so.items if i.get("product_design") == design]


def approval_history(so_name, design):
	return frappe.get_all("Drawing Approval", filters={"sales_order": so_name, "product_design": design},
		fields=["decision", "design_modified", "signed_name", "signed_on", "comments"], order_by="creation desc")


@frappe.whitelist()
def sign_off(order, design, decision, signed_name, comments=""):
	"""Record the logged-in customer's decision on one approved drawing of their own Sales Order."""
	from construction_boq.utils import drawing_approval as da
	customer, manager = customer_scope()
	if manager and not customer:
		frappe.throw(_("Sign-off is for customers. Staff cannot sign on a customer's behalf."), frappe.PermissionError)
	so = frappe.get_doc("Sales Order", order)
	if so.docstatus != 1 or not (customer and so.customer == customer):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if not _lines_for_design(so, design):
		frappe.throw(_("This drawing is not on your order"), frappe.PermissionError)
	d = frappe.db.get_value("Product Design", design, ["status", "modified"], as_dict=True)
	if not d or d.status != "Approved":
		frappe.throw(_("This drawing is not available for sign-off"))
	problems = da.check_decision(decision, signed_name, comments)
	if problems:
		frappe.throw("<br>".join(_(p) for p in problems))
	doc = frappe.get_doc({"doctype": "Drawing Approval", "sales_order": order, "customer": customer, "product_design": design,
		"decision": decision, "signed_name": signed_name.strip(), "signed_user": frappe.session.user,
		"signed_on": frappe.utils.now_datetime(), "design_modified": str(d.modified), "comments": (comments or "").strip()})
	doc.flags.ignore_permissions = True   # portal customers have no desk role; ownership was verified above
	doc.insert()
	return doc.name
