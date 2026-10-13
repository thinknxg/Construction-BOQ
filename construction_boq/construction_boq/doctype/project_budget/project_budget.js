frappe.ui.form.on("Project Budget", {
	setup(frm) {
		frm.set_query("boq", () => ({ filters: Object.assign({ docstatus: ["<", 2] }, boq_filters(frm)) }));
		frm.set_query("budget_head", "budget_lines", () => ({ filters: { disabled: 0 } }));
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0 && frm.doc.boq) {
			frm.add_custom_button(__("Allocate from BOQ"), () => {
				frm.call("allocate_from_boq").then(() => frm.refresh_fields());
			});
		}
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Refresh Figures"), () => {
				frm.call("refresh_figures").then(() => frm.reload_doc());
			});
			frm.add_custom_button(__("Budget Revision"), () => {
				frm.call("make_revision").then((r) => {
					if (!r.message) return;
					frappe.model.sync(r.message);
					frappe.set_route("Form", r.message.doctype, r.message.name);
				});
			}, __("Create"));
			if (flt(frm.doc.revision_no)) {
				const net = flt(frm.doc.total_revised_change);
				frm.dashboard.add_indicator(__("Rev {0}: {1} vs original", [frm.doc.revision_no,
					(net >= 0 ? "+" : "") + format_currency(net, frm.doc.currency)]), net > 0 ? "orange" : "blue");
			}
			frm.add_custom_button(__("Budget Variance"), () => {
				frappe.set_route("query-report", "Budget Variance", { project: frm.doc.project });
			}, __("View"));
			show_utilisation(frm);
		}
	},
});

frappe.ui.form.on("Project Budget Line", {
	target_amount(frm) {
		const total = (frm.doc.budget_lines || []).reduce((s, r) => s + flt(r.target_amount), 0);
		frm.set_value("total_target", total);
	},
});

function show_utilisation(frm) {
	const pct = flt(frm.doc.utilised_percent);
	const color = pct >= flt(frm.doc.stop_threshold_percent) ? "red"
		: pct >= flt(frm.doc.warn_threshold_percent) ? "orange" : "green";
	frm.dashboard.add_indicator(__("Utilised: {0}%", [pct.toFixed(1)]), color);
	if (flt(frm.doc.unattributed_actual)) {
		frm.dashboard.add_indicator(__("Unattributed: {0}", [format_currency(frm.doc.unattributed_actual, frm.doc.currency)]), "red");
		frm.add_custom_button(__("Unattributed Costs"), () =>
			frappe.set_route("query-report", "Unattributed Project Costs", { project: frm.doc.project }), __("View"));
	}
	const overrun = (frm.doc.budget_lines || []).filter((r) => r.budget_status === "Overrun");
	if (overrun.length) {
		frm.dashboard.set_headline_alert(
			__("Over budget: {0}", [overrun.map((r) => r.budget_head).join(", ")]), "red");
	}
}


frappe.ui.form.on("Project Budget", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.docstatus === 2) return;
		frm.add_custom_button(__("Material Request"), () => {
			if (!frm.doc.project) {
				frappe.msgprint(__("This budget has no project"));
				return;
			}
			frappe.db.get_list("BOQ", {
				filters: Object.assign({ docstatus: 1 }, boq_filters(frm)),
				fields: ["name"],
				order_by: "creation desc",
				limit: 1,
			}).then((rows) => {
				if (!rows.length) {
					frappe.msgprint(__("No submitted BOQ found for project {0}", [frm.doc.project]));
					return;
				}
				const boq = rows[0].name;
				frappe.model.with_doc("BOQ", boq, () => {
					frappe.call({
						method: "create_material_request",
						doc: locals["BOQ"][boq],
						freeze: true,
						callback: (r) => {
							if (r.message) {
								frappe.show_alert({ message: __("Material Request created from {0}", [boq]), indicator: "green" });
								frappe.set_route("Form", "Material Request", r.message);
							}
						},
					});
				});
			});
		}, __("Create"));
	},
});


function boq_filters(frm) {
	// A revision's budget uses that revision's BOQs. The main project's budget uses the BOQs of its own (base) scope.
	return {
		project: frm.doc.project,
		project_revision: frm.doc.project_revision ? frm.doc.project_revision : ["is", "not set"],
	};
}

function set_main_project(frm) {
	if (!frm.doc.project) {
		frm.set_value("main_project", null);
		return;
	}
	frappe.db.get_value("Project", frm.doc.project, "parent_project").then((r) => {
		const m = (r.message && r.message.parent_project) || null;
		if ((frm.doc.main_project || null) !== m) frm.set_value("main_project", m);
	});
}

frappe.ui.form.on("Project Budget", {
	refresh(frm) {
		if (frm.doc.docstatus === 0) set_main_project(frm);
	},
	project(frm) {
		set_main_project(frm);
	},
});
