frappe.ui.form.on("BOM", {
	setup(frm) {
		frm.set_query("project_revision", () => ({ filters: frm.doc.bom_project ? { project: frm.doc.bom_project } : {} }));
	},
	bom_project(frm) {
		frm.set_value("project", frm.doc.bom_project || null);
	},
	project_revision(frm) {
		if (!frm.doc.project_revision) return;
		frappe.db.get_value("Project Revision", frm.doc.project_revision, "project").then((r) => {
			const main = r.message && r.message.project;
			if (main) {
				frm.set_value("bom_project", main);
				frm.set_value("project", main);
			}
		});
	},
	refresh(frm) {
		if (frm.is_new() || frm.doc.docstatus === 2) return;
		frm.add_custom_button(__("Project Budget"), () => {
			const project = frm.doc.bom_project || frm.doc.project;
			if (!project) {
				frappe.msgprint(__("Set the Project on this BOM first, then save."));
				return;
			}
			const scope = frm.doc.project_revision ? frm.doc.project_revision : ["is", "not set"];
			frappe.db.get_value("Project Budget", { project: project, project_revision: scope, docstatus: ["<", 2] }, "name").then((r) => {
				const existing = r.message && r.message.name;
				if (existing) {
					frappe.set_route("Form", "Project Budget", existing);
				} else {
					frappe.new_doc("Project Budget", {
						project: project, project_revision: frm.doc.project_revision,
						bom: frm.doc.name, company: frm.doc.company,
					});
				}
			});
		}, __("Create"));
	},
});

frappe.ui.form.on("BOM Item", {
	item_code(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.item_code || row.budget_head) return;
		frappe.call({
			method: "construction_boq.utils.item_budget_head.get_item_budget_head",
			args: { item_code: row.item_code, company: frm.doc.company },
		}).then((r) => { if (r.message) frappe.model.set_value(cdt, cdn, "budget_head", r.message); });
	},
});

frappe.ui.form.on("Project Budget", {
	setup(frm) {
		frm.set_query("bom", () => {
			const f = { docstatus: ["<", 2], project_revision: frm.doc.project_revision ? frm.doc.project_revision : ["is", "not set"] };
			if (frm.doc.project) f.project = frm.doc.project;
			return { filters: f };
		});
	},
	refresh(frm) {
		if (frm.doc.docstatus !== 0 || !frm.doc.bom) return;
		frm.add_custom_button(__("Allocate from BOM"), () => {
			frappe.call({
				method: "construction_boq.utils.bom_budget.allocate_from_bom",
				args: { bom: frm.doc.bom, project: frm.doc.project, project_revision: frm.doc.project_revision },
			}).then((r) => {
				const res = r.message || {};
				frm.clear_table("budget_lines");
				(res.lines || []).forEach((l) => {
					const row = frm.add_child("budget_lines");
					row.budget_head = l.budget_head;
					row.target_amount = l.target_amount;
				});
				frm.set_value("unallocated_amount", res.unallocated || 0);
				frm.refresh_fields();
				if (res.unallocated) {
					frappe.msgprint({ message: __("{0} of BOM cost has no Budget Head. Set a Budget Head on those components and allocate again.", [format_currency(res.unallocated)]), indicator: "orange" });
				}
				frappe.show_alert({ message: __("Lines allocated from the BOM. Save to update the totals."), indicator: "green" });
			});
		});
	},
});
