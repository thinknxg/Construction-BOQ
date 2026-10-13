frappe.ui.form.on("Project Budget Revision", {
	setup(frm) {
		frm.set_query("project_budget", () => ({ filters: { docstatus: 1 } }));
		frm.set_query("boq_revision", () => ({ filters: { docstatus: 1 } }));
		frm.set_query("budget_head", "revision_lines", () => ({ filters: { disabled: 0 } }));
	},

	project_budget(frm) {
		if (frm.doc.project_budget && frm.doc.docstatus === 0) {
			frm.call("load_current_targets").then(() => frm.refresh_fields());
		}
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0 && frm.doc.project_budget) {
			frm.add_custom_button(__("Propose from BOQ"), () => {
				frm.call("propose_from_boq").then(() => { frm.dirty(); frm.refresh_fields(); });
			}).addClass("btn-primary");
			frm.add_custom_button(__("Reload Current Targets"), () => {
				frappe.confirm(__("Replace all lines with the budget's current targets?"),
					() => frm.call("load_current_targets").then(() => frm.dirty()));
			});
		}
		if (frm.doc.project_budget) {
			frm.add_custom_button(__("Project Budget"), () => frappe.set_route("Form", "Project Budget", frm.doc.project_budget), __("View"));
		}
		show_summary(frm);
	},
});

frappe.ui.form.on("Project Budget Revision Line", {
	revised_target(frm, cdt, cdn) { recalc(frm, cdt, cdn); },
	budget_head(frm, cdt, cdn) { recalc(frm, cdt, cdn); },
	revision_lines_remove(frm) { totals(frm); },
});

function recalc(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const change = flt(row.revised_target) - flt(row.current_target);
	frappe.model.set_value(cdt, cdn, "change_amount", change);
	frappe.model.set_value(cdt, cdn, "change_percent",
		flt(row.current_target) ? (change / flt(row.current_target)) * 100 : (change ? 100 : 0));
	if (flt(row.revised_target) < flt(row.spent_to_date)) {
		frappe.show_alert({ message: __("{0}: below committed + actual spend", [row.budget_head]), indicator: "red" });
	}
	totals(frm);
}

function totals(frm) {
	const rows = frm.doc.revision_lines || [];
	const cur = rows.reduce((s, r) => s + flt(r.current_target), 0);
	const rev = rows.reduce((s, r) => s + flt(r.revised_target), 0);
	frm.set_value("current_total", cur);
	frm.set_value("revised_total", rev);
	frm.set_value("net_change", rev - cur);
	frm.set_value("net_change_percent", cur ? ((rev - cur) / cur) * 100 : 0);
}

function show_summary(frm) {
	const net = flt(frm.doc.net_change);
	if (frm.doc.revision_type) {
		const color = net > 0 ? "orange" : net < 0 ? "blue" : "green";
		frm.dashboard.add_indicator(__("{0}: {1}", [frm.doc.revision_type,
			(net >= 0 ? "+" : "") + format_currency(net, frm.doc.currency)]), color);
	}
	if (frm.doc.status === "Rejected" && frm.doc.rejection_reason) {
		frm.dashboard.set_headline_alert(__("Rejected: {0}", [frm.doc.rejection_reason]), "red");
	}
	if (frm.doc.revision_no) frm.dashboard.add_indicator(__("Revision {0}", [frm.doc.revision_no]), "blue");
}
