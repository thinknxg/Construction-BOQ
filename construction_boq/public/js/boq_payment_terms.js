frappe.ui.form.on("BOQ", {
	payment_terms_template(frm) {
		const tpl = frm.doc.payment_terms_template;
		if (!tpl) return;

		const fill = () => {
			frappe.call({
				method: "frappe.client.get",
				args: { doctype: "Payment Terms Template", name: tpl },
				callback: (r) => {
					const terms = (r.message && r.message.terms) || [];
					const base = boq_base_date(frm);
					frm.clear_table("payment_milestones");
					terms.forEach((t) => {
						frm.add_child("payment_milestones", {
							milestone: t.payment_term || t.description || tpl,
							percent_amount: t.invoice_portion,
							target_date: boq_due_date(base, t),
						});
					});
					frm.refresh_field("payment_milestones");
				},
			});
		};

		if ((frm.doc.payment_milestones || []).length) {
			frappe.confirm(__("Replace the current milestones with the rows of this template?"), fill);
		} else {
			fill();
		}
	},
});

function boq_base_date(frm) {
	const fields = ["boq_date", "posting_date", "transaction_date", "date", "start_date"];
	for (const f of fields) {
		if (frappe.meta.has_field("BOQ", f) && frm.doc[f]) return frm.doc[f];
	}
	return frappe.datetime.get_today();
}

function boq_due_date(base, t) {
	const rule = t.due_date_based_on || "Day(s) after invoice date";
	const fmt = "YYYY-MM-DD";
	if (rule === "Day(s) after the end of the invoice month") {
		return moment(base).endOf("month").add(cint(t.credit_days), "days").format(fmt);
	}
	if (rule === "Month(s) after the end of the invoice month") {
		return moment(base).add(cint(t.credit_months), "months").endOf("month").format(fmt);
	}
	return moment(base).add(cint(t.credit_days), "days").format(fmt);
}
