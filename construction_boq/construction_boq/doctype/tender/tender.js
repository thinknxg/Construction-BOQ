frappe.ui.form.on("Tender", {
	setup(frm) {
		frm.set_query("boq", () => ({ filters: { docstatus: ["<", 2], ...(frm.doc.project ? { project: frm.doc.project } : {}) } }));
		frm.set_query("awarded_supplier", () => ({
			filters: { name: ["in", (frm.doc.bidders || []).filter((b) => b.bid_status === "Submitted").map((b) => b.supplier)] },
		}));
		frm.set_query("supplier_quotation", "bidders", (doc, cdt, cdn) => ({
			filters: { supplier: locals[cdt][cdn].supplier, docstatus: 1 },
		}));
	},

	refresh(frm) {
		const s = frm.doc.status;
		if (!frm.is_new() && ["Draft", "Open"].includes(s) && frm.doc.boq) {
			frm.add_custom_button(__("Get Items from BOQ"), () => {
				frappe.prompt([{ fieldname: "work_package", fieldtype: "Link", options: "BOQ Section",
					label: __("Work Package (optional)"), default: frm.doc.work_package }],
				(v) => frm.call("get_items_from_boq", { work_package: v.work_package }).then(() => frm.dirty()),
				__("Pull BOQ lines"));
			}, __("Actions"));
		}
		if (!frm.is_new() && ["Draft", "Open"].includes(s)) {
			frm.add_custom_button(__("Send Invitations"), () => {
				frm.call("send_invitations").then((r) => {
					const m = r.message || {};
					let msg = __("Invitations queued for: {0}", [(m.sent || []).join(", ") || __("none")]);
					if ((m.missing_email || []).length) msg += "<br>" + __("No email on file: {0}", [m.missing_email.join(", ")]);
					frappe.msgprint(msg);
					frm.reload_doc();
				});
			}, __("Actions"));
		}
		if (s === "Under Evaluation") {
			frm.add_custom_button(__("Select Top-Ranked Bidder"), () => {
				frm.call("select_recommended").then(() => frm.reload_doc());
			}, __("Actions"));
		}
		if (s === "Awarded" && !frm.doc.purchase_order) {
			frm.add_custom_button(__("Purchase Order"), () => {
				frm.call("make_purchase_order").then((r) => r.message && frappe.set_route("Form", "Purchase Order", r.message));
			}, __("Create"));
		}
		frm.add_custom_button(__("Tender Summary"), () => frappe.set_route("query-report", "Tender Summary"), __("View"));
		show_indicators(frm);
	},

	technical_weight(frm) { frm.set_value("commercial_weight", 100 - flt(frm.doc.technical_weight)); },
});

frappe.ui.form.on("Tender Item", {
	qty: set_amount,
	estimated_rate: set_amount,
});

frappe.ui.form.on("Tender Bidder", {
	supplier_quotation(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.supplier_quotation) return;
		frappe.db.get_value("Supplier Quotation", row.supplier_quotation, ["grand_total", "transaction_date"]).then((r) => {
			if (r.message) {
				frappe.model.set_value(cdt, cdn, "bid_amount", r.message.grand_total);
				if (row.bid_status === "Not Submitted") frappe.model.set_value(cdt, cdn, "bid_status", "Submitted");
			}
		});
	},
	bid_status(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.bid_status === "Submitted" && !row.submitted_on) {
			frappe.model.set_value(cdt, cdn, "submitted_on", frappe.datetime.now_datetime());
		}
	},
});

function set_amount(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "estimated_amount", flt(row.qty) * flt(row.estimated_rate));
}

function show_indicators(frm) {
	const bidders = frm.doc.bidders || [];
	const submitted = bidders.filter((b) => b.bid_status === "Submitted").length;
	frm.dashboard.add_indicator(__("Bids: {0} / {1}", [submitted, bidders.length]), submitted ? "blue" : "grey");
	if (frm.doc.status === "Open" && frm.doc.submission_deadline) {
		const closed = frappe.datetime.str_to_obj(frm.doc.submission_deadline) < new Date();
		frm.dashboard.add_indicator(closed ? __("Deadline passed") : __("Bidding open"), closed ? "orange" : "green");
	}
	if (frm.doc.status === "Awarded") {
		const pct = flt(frm.doc.savings_percent);
		frm.dashboard.add_indicator(__("Savings vs estimate: {0}%", [pct.toFixed(1)]), pct >= 0 ? "green" : "red");
	}
}
