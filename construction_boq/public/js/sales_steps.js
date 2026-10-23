const CB_COLS = {
	"Sales Order": ["Sales Order Item", "items", [
		["item_code", 2], ["work_type", 1], ["opening_location", 1], ["size_width", 1], ["size_height", 1],
		["panel_type", 1], ["qty", 1], ["delivery_date", 1], ["rate", 1],
	]],
	"Quotation": ["Quotation Item", "items", [
		["item_code", 2], ["work_type", 1], ["opening_location", 1], ["size_width", 1], ["size_height", 1],
		["panel_type", 1], ["qty", 1], ["rate", 1], ["amount", 1],
	]],
};

function cb_default_columns(frm) {
	const cfg = CB_COLS[frm.doctype];
	const flag = "cb_cols_v1_" + frm.doctype;
	if (!cfg || localStorage.getItem(flag)) return;
	try {
		const [child, table, cols] = cfg;
		const us = JSON.parse(JSON.stringify(frappe.get_user_settings(frm.doctype) || {}));
		us.GridView = us.GridView || {};
		us.GridView[child] = cols.map((c) => ({ fieldname: c[0], columns: c[1] }));
		frappe.model.user_settings[frm.doctype] = us;
		frappe.call({ method: "frappe.model.utils.user_settings.save", args: { doctype: frm.doctype, user_settings: JSON.stringify(us) } });
		localStorage.setItem(flag, "1");
		if (frm.fields_dict[table] && frm.fields_dict[table].grid) frm.fields_dict[table].grid.reset_grid();
	} catch (e) {
		console.warn("default columns not applied", e);
	}
}

function cb_make_bom(frm) {
	const items = [...new Set((frm.doc.items || []).map((r) => r.item_code))];
	frappe.call({ method: "construction_boq.utils.sales_steps.get_bom_status", args: { items: JSON.stringify(items) } }).then((r) => {
		const missing = (r.message || []).filter((x) => !x.bom);
		if (!missing.length) {
			frappe.msgprint(__("Every item on this order already has an active default BOM."));
			return;
		}
		const open_bom = (item) => frappe.new_doc("BOM", {
			item: item, quantity: 1, company: frm.doc.company,
			bom_project: frm.doc.project, project: frm.doc.project, project_revision: frm.doc.project_revision,
		});
		if (missing.length === 1) return open_bom(missing[0].item_code);
		frappe.prompt([{ fieldname: "item", fieldtype: "Select", label: __("Item without a BOM"), options: missing.map((m) => m.item_code), reqd: 1 }],
			(v) => open_bom(v.item), __("Create BOM"));
	});
}

["Sales Order", "Quotation"].forEach((dt) => {
	frappe.ui.form.on(dt, { refresh(frm) { cb_default_columns(frm); } });
});

// Sales Order -> Create -> BOM
frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		if (frm.doc.docstatus !== 1) return;
		frm.add_custom_button(__("BOM"), () => cb_make_bom(frm), __("Create"));
	},
});

// Work Order -> Create -> Delivery Note (from the order the Work Order belongs to)
frappe.ui.form.on("Work Order", {
	refresh(frm) {
		if (frm.doc.docstatus !== 1 || !frm.doc.sales_order) return;
		frm.add_custom_button(__("Delivery Note"), () => frappe.model.open_mapped_doc({
			method: "erpnext.selling.doctype.sales_order.sales_order.make_delivery_note",
			source_name: frm.doc.sales_order,
		}), __("Create"));
	},
});
