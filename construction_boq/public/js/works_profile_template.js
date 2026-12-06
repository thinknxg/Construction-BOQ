// Works Profile Template form: component rows are limited to the template's own Work Titles,
// Item Group comes from the item, colour amount defaults from the Colour master.
frappe.ui.form.on("Works Profile Template", {
	setup: function (frm) {
		// Drawing thumbnail + hover popup in the works grid: shared with the Estimate (public/js/estimate_enhance.js).
		const E = construction_boq.estimate;
		E.inject_css();
		E.bind_global();
		if (window.MutationObserver) {
			let t;
			frm._boq_obs = new MutationObserver(() => { clearTimeout(t); t = setTimeout(() => E.decorate_images(frm), 80); });
		}
		frm.set_query("work_title", "components", () => ({
			filters: { name: ["in", (frm.doc.works || []).map((w) => w.work_title).filter(Boolean)] },
		}));
		frm.set_query("item_code", "components", (doc, cdt, cdn) => {
			const g = locals[cdt][cdn].item_group;
			return { filters: Object.assign({ disabled: 0 }, g ? { item_group: g } : {}) };
		});
		frm.set_query("product_design", "works", () => ({ filters: { status: "Approved" } }));
		frm.set_query("colour", "components", () => ({ filters: { disabled: 0 } }));
	},
	refresh: function (frm) {
		frm._boq_draw = {};
		construction_boq.estimate.load_drawings(frm);
		construction_boq.estimate.decorate_images(frm);
		const grid = frm.fields_dict.components && frm.fields_dict.components.grid;
		if (grid && !grid.wrapper.find(".boq-bulk-add").length) {
			grid.add_custom_button(__("Bulk Selection"), () => open_bulk(frm)).addClass("boq-bulk-add");
		}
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
	colour: async function (frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.colour) return frappe.model.set_value(cdt, cdn, "colour_amount", 0);
		const r = await frappe.db.get_value("Colour", row.colour, "estimate_amount");
		frappe.model.set_value(cdt, cdn, "colour_amount", flt(r.message && r.message.estimate_amount));
	},
});

// Same as the Estimate works table: picking a Product Design fills size, category, material and system when empty.
frappe.ui.form.on("Works Profile Template Work", {
	product_design: async function (frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.product_design) return;
		const r = await frappe.db.get_value("Product Design", row.product_design, ["width", "height", "product_category", "material_type", "profile_system"]);
		const d = r.message || {};
		if (!flt(row.width)) row.width = d.width;
		if (!flt(row.height)) row.height = d.height;
		["product_category", "material_type", "profile_system"].forEach((f) => { if (!row[f] && d[f]) row[f] = d[f]; });
		frm.refresh_field("works");
		construction_boq.estimate.load_drawings(frm);
	},
	profile_image: (frm) => construction_boq.estimate.decorate_images(frm),
	works_remove: (frm) => construction_boq.estimate.decorate_images(frm),
});

// Bulk-add components: pick many items at once for one of this template's Work Titles.
function open_bulk(frm) {
	const titles = (frm.doc.works || []).map((w) => w.work_title).filter(Boolean);
	if (!titles.length) return frappe.msgprint(__("Add at least one Work Title row first."));
	construction_boq.item_picker.open({
		title: __("Select Items to add to this template"),
		extra_fields: [{ fieldname: "work_title", fieldtype: "Select", label: __("Work Title"), reqd: 1, options: titles.join("\n"), default: titles[0] }],
		validate: (v) => (v.work_title ? true : (frappe.msgprint(__("Select a Work Title")), false)),
		on_add: async (lines, v) => {
			const codes = lines.map((l) => l.item_code);
			const items = {};
			(await frappe.db.get_list("Item", { fields: ["name", "item_name", "item_group", "profile"], filters: { name: ["in", codes] }, limit: codes.length }) || [])
				.forEach((i) => { items[i.name] = i; });
			const own = {};
			(frm.doc.colour_rates || []).forEach((r) => { own[r.colour] = flt(r.amount); });
			const vs = {};
			if (v.colour && own[v.colour] === undefined) {
				const r = await frappe.db.get_value("Colour", v.colour, "estimate_amount");
				vs[v.colour] = flt(r.message && r.message.estimate_amount);
			}
			lines.forEach((l) => {
				const it = items[l.item_code];
				if (!it) return;
				frm.add_child("components", {
					work_title: v.work_title, item_code: l.item_code, item_name: it.item_name, item_group: it.item_group, profile: it.profile || null,
					qty: flt(l.qty) || 1, colour: l.colour || null,
					colour_amount: l.colour ? (own[l.colour] !== undefined ? own[l.colour] : vs[l.colour]) : 0,
				});
			});
			frm.refresh_field("components");
			frm.dirty();
			frappe.show_alert({ message: __("Added {0} component(s)", [lines.length]), indicator: "green" });
		},
	});
}
