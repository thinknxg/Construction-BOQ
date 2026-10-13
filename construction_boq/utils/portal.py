"""Shared helpers for the customer-facing BOQ portal (construction_boq/www/boq_portal)."""
import frappe


def get_customer_for_user(user):
	"""Return the Customer linked to this portal user via their Contact, or None."""
	contact_name = frappe.db.get_value("Contact", {"user": user}, "name")
	if not contact_name:
		return None
	return frappe.db.get_value(
		"Dynamic Link",
		{"parent": contact_name, "parenttype": "Contact", "link_doctype": "Customer"},
		"link_name",
	)


def user_can_view_boq(boq_customer):
	"""System Managers can see everything; portal customers only their own BOQs."""
	user = frappe.session.user
	if user == "Guest":
		return False
	if "System Manager" in frappe.get_roles(user):
		return True
	customer = get_customer_for_user(user)
	return bool(customer) and customer == boq_customer
