frappe.ui.form.on("BOQ", {
	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.is_new() && frm.perm[0].submit) {
			frm.add_custom_button(__("Submit"), () => {
				frm.savesubmit();
			});
		}

		setTimeout(() => {
			if (frm.page.menu) {
				frm.page.menu.find("a").filter(function () {
					return $(this).text().trim() === __("Submit");
				}).closest("li").remove();
			}
		}, 0);

		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Material Request"), () => {
				frappe.call({
					method: "create_material_request",
					doc: frm.doc,
					callback: (r) => {
						if (r.message) {
							frappe.set_route("Form", "Material Request", r.message);
						}
					},
				});
			}, __("Create"));

			frm.add_custom_button(__("Measurement Sheet"), () => {
				frappe.new_doc("Measurement Sheet", { boq: frm.doc.name, project: frm.doc.sub_project_link || frm.doc.project });
			}, __("Create"));

			frm.add_custom_button(__("RA Bill"), () => {
				frappe.new_doc("RA Bill", { boq: frm.doc.name, project: frm.doc.sub_project_link || frm.doc.project, customer: frm.doc.customer });
			}, __("Create"));

			frm.add_custom_button(__("Revise BOQ"), () => {
				frappe.db.get_value("BOQ Revision", { boq: frm.doc.name, docstatus: 0 }, "name").then((r) => {
                        const open_rev = r.message && r.message.name;
                        if (open_rev) { frappe.set_route("Form", "BOQ Revision", open_rev); }
                        else { frappe.new_doc("BOQ Revision", { boq: frm.doc.name }); }
                    });
			}, __("Create"));

			frm.add_custom_button(__("BOQ vs Actual"), () => {
				frappe.set_route("query-report", "BOQ vs Actual", { boq: frm.doc.name });
			}, __("View"));

			frm.add_custom_button(__("Procurement Status"), () => {
				frappe.set_route("query-report", "Procurement Status", { boq: frm.doc.name });
			}, __("View"));
		}
	},
});

frappe.ui.form.on("BOQ Item", {
	quantity(frm, cdt, cdn) { calc_row(frm, cdt, cdn); },
	rate(frm, cdt, cdn) { calc_row(frm, cdt, cdn); },
	selling_rate(frm, cdt, cdn) { calc_row(frm, cdt, cdn); },
	rate_analysis(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.rate_analysis) return;
		frappe.db.get_doc("Rate Analysis", row.rate_analysis).then((ra) => {
			const qty = flt(row.quantity) || 1;
			frappe.model.set_value(cdt, cdn, "material_cost", ra.material_cost);
			frappe.model.set_value(cdt, cdn, "labour_cost", ra.labour_cost);
			frappe.model.set_value(cdt, cdn, "equipment_cost", ra.equipment_cost);
			frappe.model.set_value(cdt, cdn, "overhead", ra.overhead_amount);
			frappe.model.set_value(cdt, cdn, "rate", ra.cost_rate);
			frappe.model.set_value(cdt, cdn, "selling_rate", ra.selling_rate);
			calc_row(frm, cdt, cdn);
		});
	},
});

function calc_row(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "amount", flt(row.quantity) * flt(row.rate));
	frappe.model.set_value(cdt, cdn, "selling_amount", flt(row.quantity) * flt(row.selling_rate || row.rate));
}

frappe.ui.form.on("BOQ", {
	onload_post_render(frm) {
		window.addEventListener("keydown", function (e) {
			const is_ctrl_s = (e.ctrlKey || e.metaKey) && (e.key === "s" || e.key === "S");
			if (!is_ctrl_s) return;
			if (cur_frm !== frm) return;
			if (frm.doc.docstatus === 0 && !frm.is_new() && !frm.is_dirty() && frm.perm[0].submit) {
				e.preventDefault();
				e.stopImmediatePropagation();
				frm.savesubmit();
			}
		}, true);
	},
});


frappe.ui.form.on("BOQ", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.docstatus !== 1) return;
		frm.add_custom_button(__("Project Budget"), () => {
			frappe.db.get_value("Project Budget", { project: frm.doc.sub_project_link || frm.doc.project, project_revision: frm.doc.project_revision ? frm.doc.project_revision : ["is", "not set"], docstatus: ["<", 2] }, "name").then((r) => {
				const existing = r.message && r.message.name;
				if (existing) {
					frappe.show_alert({ message: __("{0} already exists for this project", [existing]), indicator: "orange" });
					frappe.set_route("Form", "Project Budget", existing);
				} else {
					frappe.new_doc("Project Budget", { project: frm.doc.sub_project_link || frm.doc.project, project_revision: frm.doc.project_revision, boq: frm.doc.name, company: frm.doc.company });
				}
			});
		}, __("Create"));
	},
});


frappe.ui.form.on("BOQ Item", {
	item_code(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.item_code) return;
		frappe.call({
			method: "construction_boq.utils.item_budget_head.get_item_budget_head",
			args: { item_code: row.item_code, company: frm.doc.company },
			callback: (r) => {
				if (r.message) frappe.model.set_value(cdt, cdn, "budget_head", r.message);
			},
		});
	},
});
