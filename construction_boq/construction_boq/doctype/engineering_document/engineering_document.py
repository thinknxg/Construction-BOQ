import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.naming import make_autoname
from frappe.utils import getdate, now_datetime, nowdate

TYPE_PREFIX = {"Drawing": "DWG", "Specification": "SPC", "RFI": "RFI", "Submittal": "SUB", "NCR": "NCR"}
LOCKED_STATES = ("Approved", "Issued")
REVISE_ROLES = ("Document Controller", "System Manager")


def next_revision(rev):
	"""A -> B ... Z -> AA -> AB ...; numeric revisions 0 -> 1 -> 2 ..."""
	rev = (rev or "").strip().upper()
	if not rev:
		return "A"
	if rev.isdigit():
		return str(int(rev) + 1)
	if not rev.isalpha():
		frappe.throw(_("Revision {0} is not a letter or number sequence").format(rev))
	chars = list(rev)
	i = len(chars) - 1
	while i >= 0:
		if chars[i] != "Z":
			chars[i] = chr(ord(chars[i]) + 1)
			return "".join(chars)
		chars[i] = "A"
		i -= 1
	return "A" + "".join(chars)


class EngineeringDocument(Document):
	def autoname(self):
		if self.document_number:
			self.name = self.document_number.strip()
		else:
			self.name = make_autoname(TYPE_PREFIX.get(self.document_type, "DOC") + "-.YYYY.-.####")
			self.document_number = self.name

	def validate(self):
		before = self.get_doc_before_save()
		self.enforce_revision_lock(before)
		self.ensure_revision_row()
		self.sync_current_revision()
		self.apply_state_stamps(before)

	def enforce_revision_lock(self, before):
		if not before or self.flags.revising:
			return
		if before.status in LOCKED_STATES:
			for field in ("current_file", "current_revision", "document_type", "title"):
				if (before.get(field) or "") != (self.get(field) or ""):
					frappe.throw(_("{0} is {1}. Use 'New Revision' to change {2}.").format(
						self.name, before.status, self.meta.get_label(field)), title=_("Revision Locked"))

	def ensure_revision_row(self):
		if not self.current_revision:
			self.current_revision = "A"
		if not self.revisions:
			self.append("revisions", {
				"revision": self.current_revision, "revision_date": nowdate(), "is_current": 1,
				"description": self.revision_description or _("Initial issue"), "revised_by": frappe.session.user,
			})

	def sync_current_revision(self):
		current = next((r for r in self.revisions if r.is_current), None)
		if not current:
			return
		current.file = self.current_file
		current.revision_status = self.status
		if self.revision_description:
			current.description = self.revision_description

	def apply_state_stamps(self, before):
		old = before.status if before else None
		if old == self.status:
			return
		if self.status == "Under Review":
			if self.document_type in ("Drawing", "Specification", "Submittal") and not self.current_file:
				frappe.throw(_("Attach the file for revision {0} before sending it for review").format(self.current_revision))
		elif self.status == "Approved":
			self.validate_type_rules()
			self.approved_by = frappe.session.user
			self.approved_on = now_datetime()
		elif self.status == "Issued":
			self.issued_on = now_datetime()

	def validate_type_rules(self):
		if self.document_type == "RFI":
			if not (self.rfi_response or "").strip():
				frappe.throw(_("Record the RFI response before approving"))
			self.responded_by = self.responded_by or frappe.session.user
		elif self.document_type == "Submittal" and not self.review_code:
			frappe.throw(_("Set the submittal review code before approving"))
		elif self.document_type == "NCR":
			if not (self.corrective_action or "").strip():
				frappe.throw(_("Record the corrective action before approving the NCR"))
			if not self.ncr_closed_on:
				self.ncr_closed_on = getdate()

	@frappe.whitelist()
	def create_new_revision(self, description, file=None):
		"""Supersede the current revision, open the next one in Draft."""
		if self.status not in LOCKED_STATES:
			frappe.throw(_("Only Approved or Issued documents are revised. Edit the {0} revision directly.").format(self.status))
		if not set(REVISE_ROLES) & set(frappe.get_roles()):
			frappe.throw(_("Only a Document Controller can create revisions"), frappe.PermissionError)
		if not (description or "").strip():
			frappe.throw(_("Describe what changed in this revision"))

		for r in self.revisions:
			if r.is_current:
				r.is_current = 0
				r.revision_status = "Superseded"

		new_rev = next_revision(self.current_revision)
		self.append("revisions", {
			"revision": new_rev, "revision_date": nowdate(), "description": description,
			"file": file, "revision_status": "Draft", "revised_by": frappe.session.user, "is_current": 1,
		})
		self.current_revision = new_rev
		self.current_file = file
		self.revision_description = description

		# Save with the status unchanged (the workflow has no Issued -> Draft transition),
		# then reset the state directly: a new revision always restarts review.
		self.flags.revising = True
		self.flags.ignore_permissions = True
		self.save()
		self.db_set({"status": "Draft", "approved_by": None, "approved_on": None, "issued_on": None})
		for r in self.revisions:
			if r.is_current:
				r.db_set("revision_status", "Draft")
		return new_rev
