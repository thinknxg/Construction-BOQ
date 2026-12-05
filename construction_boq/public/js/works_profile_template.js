// Works Profile Template form: component rows are limited to the template's own Work Titles,
// Item Group comes from the item, variant amount defaults from the Estimate Variant master.
frappe.ui.form.on("Works Profile Template", {
	setup: function (frm) {
		frm.set_query("work_title", "components", () => ({
			filters: { name: ["in", (frm.doc.works || []).map((w) => w.work_title).filter(Boolean)] },
		}));
		frm.set_query("item_code", "components", (doc, cdt, cdn) => {
			const g = locals[cdt][cdn].item_group;
			return { filters: Object.assign({ disabled: 0 }, g ? { item_group: g } : {}) };
		});
		frm.set_query("variant", "components", () => ({ filters: { disabled: 0 } }));
	},
	refresh: function (frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Add Missing Item Group Rates"), () => {
			const have = new Set((frm.doc.item_group_rates || []).map((r) => r.item_group));
			const need = [...new Set((frm.doc.components || []).map((c) => c.item_group).filter(Boolean))].filter((g) => !have.has(g));
			need.forEach((g) => frm.add_child("item_group_rates", { item_group: g, rate: 0 }));
			frm.refresh_field("item_group_rates");
			if (need.length) frm.dirty();
			frappe.show_alert({ message: need.length ? __("Added {0} Item Group(s). Enter their rates.", [need.length]) : __("All Item Groups already have a rate"), indicator: need.length ? "orange" : "green" });
		});
	},
});

frappe.ui.form.on("Works Profile Template Component", {
	item_code: async function (frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.item_code) return;
		const r = await frappe.db.get_value("Item", row.item_code, ["item_group", "item_name"]);
		frappe.model.set_value(cdt, cdn, "item_group", r.message.item_group);
		frappe.model.set_value(cdt, cdn, "item_name", r.message.item_name);
	},
	variant: async function (frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.variant) return frappe.model.set_value(cdt, cdn, "variant_amount", 0);
		const r = await frappe.db.get_value("Estimate Variant", row.variant, "amount");
		frappe.model.set_value(cdt, cdn, "variant_amount", flt(r.message && r.message.amount));
	},
});
