import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, flt, get_datetime, getdate, now_datetime, nowdate

from construction_boq.utils.budget import cost_type_for_item, resolve_budget_head

# (min, max) bidders required when the tender is opened, per classification
BIDDER_RULES = {
	"Open Tender": (1, None),
	"Selective Bidding": (3, None),
	"Negotiated Tender": (1, 3),
	"Single Source": (1, 1),
}
LOCKED_STATES = ("Awarded", "Cancelled")


class Tender(Document):
	def validate(self):
		before = self.get_doc_before_save()
		self.previous_status = (before.status if before else None) or "Draft"
		self.validate_locked(before)
		self.validate_bidders()
		self.set_item_amounts()
		self.flag_late_bids()
		self.calculate_scores()
		self.validate_transition()

	# ------------------------------------------------------------ basics --

	def validate_locked(self, before):
		if before and self.previous_status in LOCKED_STATES and before.awarded_supplier != self.awarded_supplier:
			frappe.throw(_("The award on a {0} tender cannot be changed").format(self.previous_status))

	def validate_bidders(self):
		seen = set()
		for b in self.bidders:
			if b.supplier in seen:
				frappe.throw(_("Row {0}: Supplier {1} is listed twice").format(b.idx, b.supplier))
			seen.add(b.supplier)
			if b.bid_status == "Submitted":
				if flt(b.bid_amount) <= 0:
					frappe.throw(_("Row {0}: Enter the bid amount for {1}").format(b.idx, b.supplier))
				if not b.submitted_on:
					b.submitted_on = now_datetime()
			if not 0 <= flt(b.technical_score) <= 100:
				frappe.throw(_("Row {0}: Technical score must be between 0 and 100").format(b.idx))

	def set_item_amounts(self):
		for it in self.tender_items:
			it.estimated_amount = flt(it.qty) * flt(it.estimated_rate)
		self.estimated_value = sum(flt(it.estimated_amount) for it in self.tender_items)

	def flag_late_bids(self):
		deadline = get_datetime(self.submission_deadline) if self.submission_deadline else None
		for b in self.bidders:
			b.late_submission = 1 if (deadline and b.submitted_on and get_datetime(b.submitted_on) > deadline) else 0

	# ---------------------------------------------------------- scoring --

	def valid_bids(self):
		return [b for b in self.bidders if b.bid_status == "Submitted" and flt(b.bid_amount) > 0]

	def calculate_scores(self):
		for b in self.bidders:
			b.commercial_score = b.weighted_score = b.rank = 0
		bids = self.valid_bids()
		if not bids:
			self.lowest_bid = 0
			self.recommended_supplier = None
			return

		single = self.tender_type == "Single Source"
		if not single and abs(flt(self.technical_weight) + flt(self.commercial_weight) - 100) > 0.001:
			frappe.throw(_("Technical and commercial weights must add up to 100%"))

		lowest = min(flt(b.bid_amount) for b in bids)
		self.lowest_bid = lowest
		for b in bids:
			b.commercial_score = lowest / flt(b.bid_amount) * 100.0
			b.weighted_score = b.commercial_score if single else (
				flt(b.technical_score) * flt(self.technical_weight)
				+ b.commercial_score * flt(self.commercial_weight)) / 100.0

		ranked = sorted(bids, key=lambda x: (-flt(x.weighted_score), flt(x.bid_amount)))
		for rank, b in enumerate(ranked, start=1):
			b.rank = rank
		self.recommended_supplier = ranked[0].supplier

	# ------------------------------------------------------- lifecycle --

	def validate_transition(self):
		if self.previous_status == self.status:
			return
		handler = {
			"Open": self.on_open,
			"Under Evaluation": self.on_evaluation,
			"Awarded": self.on_award,
			"Cancelled": self.on_cancel_tender,
		}.get(self.status)
		if handler:
			handler()

	def on_open(self):
		lo, hi = BIDDER_RULES.get(self.tender_type, (1, None))
		count = len([b for b in self.bidders if b.invitation_status != "Declined"])
		if count < lo:
			frappe.throw(_("A {0} needs at least {1} bidder(s) before it can be opened").format(self.tender_type, lo))
		if hi and count > hi:
			frappe.throw(_("A {0} allows at most {1} bidder(s)").format(self.tender_type, hi))
		if self.tender_type in ("Open Tender", "Selective Bidding"):
			if not self.submission_deadline:
				frappe.throw(_("Set a submission deadline before opening the tender"))
			if get_datetime(self.submission_deadline) <= now_datetime():
				frappe.throw(_("The submission deadline must be in the future"))
		if not self.tender_items:
			frappe.throw(_("Add the items being tendered"))
		if not self.publish_date:
			self.publish_date = nowdate()

	def on_evaluation(self):
		if not self.valid_bids():
			frappe.throw(_("At least one submitted bid is needed to start evaluation"))
		competitive = self.tender_type in ("Open Tender", "Selective Bidding")
		if competitive and self.submission_deadline and get_datetime(self.submission_deadline) > now_datetime():
			frappe.throw(_("Bidding is still open until {0}").format(
				frappe.format_value(self.submission_deadline, {"fieldtype": "Datetime"})))

	def on_award(self):
		if not self.awarded_supplier:
			frappe.throw(_("Select the Awarded Supplier first"))
		winner = next((b for b in self.valid_bids() if b.supplier == self.awarded_supplier), None)
		if not winner:
			frappe.throw(_("{0} has no valid submitted bid").format(self.awarded_supplier))
		if (winner.rank or 0) > 1 and not (self.get("justification") or "").strip():
			frappe.throw(_("{0} is not the top-ranked bidder. Record the justification before awarding.").format(
				self.awarded_supplier))
		for b in self.bidders:
			b.is_awarded = 1 if b.supplier == self.awarded_supplier else 0
		self.awarded_amount = flt(winner.bid_amount)
		self.awarded_date = getdate()
		self.savings_amount = flt(self.estimated_value) - self.awarded_amount
		self.savings_percent = (self.savings_amount / flt(self.estimated_value) * 100.0) if flt(self.estimated_value) else 0

	def on_cancel_tender(self):
		if not (self.cancellation_reason or "").strip():
			frappe.throw(_("Enter the cancellation reason before cancelling"))
		if self.purchase_order and frappe.db.get_value("Purchase Order", self.purchase_order, "docstatus") == 1:
			frappe.throw(_("Cancel Purchase Order {0} first").format(self.purchase_order))

	# ---------------------------------------------------------- actions --

	@frappe.whitelist()
	def get_items_from_boq(self, work_package=None):
		if not self.boq:
			frappe.throw(_("Select a BOQ first"))
		boq = frappe.get_doc("BOQ", self.boq)
		package = work_package or self.work_package
		allowed = None
		if package:
			lft, rgt = frappe.db.get_value("BOQ Section", package, ["lft", "rgt"])
			allowed = set(frappe.get_all("BOQ Section", filters={"lft": [">=", lft], "rgt": ["<=", rgt]}, pluck="name"))

		self.set("tender_items", [])
		for row in boq.boq_items:
			if allowed is not None and row.work_section not in allowed:
				continue
			self.append("tender_items", {
				"boq_item": row.name, "item_code": row.item_code, "description": row.description,
				"uom": row.uom, "qty": row.quantity, "estimated_rate": row.rate,
				"budget_head": resolve_budget_head(row.name, cost_type_for_item(row.item_code)),
			})
		if not self.project:
			self.project = boq.project
		self.set_item_amounts()

	@frappe.whitelist()
	def send_invitations(self):
		if self.status not in ("Draft", "Open"):
			frappe.throw(_("Invitations can only be sent while the tender is Draft or Open"))
		sent, missing = [], []
		deadline = (frappe.format_value(self.submission_deadline, {"fieldtype": "Datetime"})
					if self.submission_deadline else _("to be advised"))
		for b in self.bidders:
			if b.invitation_status != "Pending":
				continue
			if not b.contact_email:
				missing.append(b.supplier)
				continue
			frappe.sendmail(
				recipients=[b.contact_email],
				subject=_("Invitation to Tender: {0} ({1})").format(self.title, self.name),
				message=_("Dear {0},<br><br>You are invited to submit a bid for <b>{1}</b> ({2}).<br>"
						  "Submission deadline: {3}.<br><br>Regards,<br>{4}").format(
					b.supplier, self.title, self.tender_type, deadline, self.company),
				reference_doctype=self.doctype, reference_name=self.name,
			)
			b.invitation_status = "Invited"
			b.invited_on = now_datetime()
			sent.append(b.supplier)
		self.save()
		return {"sent": sent, "missing_email": missing}

	@frappe.whitelist()
	def select_recommended(self):
		if self.status != "Under Evaluation":
			frappe.throw(_("Bids are selected during evaluation"))
		self.calculate_scores()
		if not self.recommended_supplier:
			frappe.throw(_("No valid bids to recommend"))
		self.awarded_supplier = self.recommended_supplier
		self.save()

	@frappe.whitelist()
	def make_purchase_order(self):
		if self.status != "Awarded":
			frappe.throw(_("The tender must be Awarded first"))
		if self.purchase_order and frappe.db.get_value("Purchase Order", self.purchase_order, "docstatus") != 2:
			frappe.throw(_("Purchase Order {0} already exists").format(self.purchase_order))
		if not self.tender_items:
			frappe.throw(_("The tender has no items"))

		# Scale estimated rates so the PO total equals the awarded bid
		estimate = sum(flt(i.qty) * flt(i.estimated_rate) for i in self.tender_items)
		factor = (flt(self.awarded_amount) / estimate) if estimate else 0
		total_qty = sum(flt(i.qty) for i in self.tender_items)

		po = frappe.new_doc("Purchase Order")
		po.supplier = self.awarded_supplier
		po.company = self.company
		po.transaction_date = nowdate()
		po.schedule_date = add_days(nowdate(), 14)
		po.tender = self.name
		if self.currency:
			po.currency = self.currency
		for it in self.tender_items:
			if factor:
				rate = flt(it.estimated_rate) * factor
			else:
				rate = flt(self.awarded_amount) / total_qty if total_qty else 0
			row = po.append("items", {
				"item_code": it.item_code, "description": it.description, "qty": it.qty, "uom": it.uom,
				"rate": rate, "schedule_date": po.schedule_date, "project": self.project,
			})
			row.against_boq = self.boq
			row.against_boq_item = it.boq_item
			row.budget_head = it.budget_head
		po.insert()
		self.db_set("purchase_order", po.name)
		return po.name


def on_purchase_order_cancel(doc, method=None):
	"""Purchase Order on_cancel hook: release the tender's PO link so a new PO can be raised."""
	tender = doc.get("tender")
	if tender and frappe.db.get_value("Tender", tender, "purchase_order") == doc.name:
		frappe.db.set_value("Tender", tender, "purchase_order", None)
