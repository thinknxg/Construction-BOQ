import frappe
from frappe import _

from construction_boq.utils import portal, window_portal

no_cache = 1


def get_context(context):
	portal.require_login("/window_orders")
	context.show_sidebar = True
	customer, manager = window_portal.customer_scope()
	context.title = _("My Window & Door Orders")
	name = frappe.form_dict.get("order")
	if name:
		context.order, context.lines = window_portal.order_detail(name, customer, manager)
		context.title = name
	else:
		context.orders = window_portal.orders(customer, manager)
