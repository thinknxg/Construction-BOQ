import frappe
from frappe import _
from frappe.model.document import Document


class BudgetHead(Document):
	def validate(self):
		seen = set()
		for row in self.accounts:
			if row.account in seen:
				frappe.throw(_("Row {0}: Account {1} is listed twice").format(row.idx, row.account))
			seen.add(row.account)
			if row.company:
				acc_company = frappe.db.get_value("Account", row.account, "company")
				if acc_company and acc_company != row.company:
					frappe.throw(_("Row {0}: Account {1} belongs to {2}").format(row.idx, row.account, acc_company))
