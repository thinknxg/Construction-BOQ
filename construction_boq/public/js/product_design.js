// Product Designer form: quick layout, live elevation preview, approval and revisions.
frappe.ui.form.on("Product Design", {
	setup: function (frm) {
		frm.set_query("profile_system", () => ({
			filters: Object.assign({ disabled: 0 }, frm.doc.material_type ? { material_type: frm.doc.material_type } : {}),
		}));
		frm.set_query("opening_type", "cells", () => ({ filters: { disabled: 0 } }));
		frm.set_query("opening_type", "subpanels", () => ({ filters: { disabled: 0 } }));
		frm.set_query("part_design", "parts", () => ({ filters: { status: "Approved", design_kind: "Single" } }));
		frm.set_query("coupler_profile", () => ({ filters: Object.assign({ disabled: 0 }, frm.doc.material_type ? { material_type: frm.doc.material_type } : {}) }));
	},

	refresh: function (frm) {
		const editable = frm.doc.status !== "Approved" && frm.doc.status !== "Obsolete";
		const combo = frm.doc.design_kind === "Combination";
		frm.toggle_enable(["width", "height"], editable && !combo);
		frm.toggle_enable(["material_type", "profile_system", "columns", "cells", "subpanels", "parts", "design_kind", "combination_direction", "coupler_profile", "coupler_width_mm"], editable);
		frm.set_intro("");
		if (frm.doc.status === "Approved") {
			frm.set_intro(__("Approved: the layout is locked. Use Create New Revision to change it."), "blue");
		} else if (frm.doc.status === "Obsolete") {
			frm.set_intro(__("Obsolete: superseded by a newer revision."), "orange");
		}

		if (editable && !combo) {
			frm.add_custom_button(__("Quick Layout"), () => quick_layout(frm));
			if (!frm.is_new() && !combo) frm.set_intro(__("Drag a mullion or transom to resize the panels next to it. Click a panel to change its opening, glass, handle and lock, or to split it."), "blue");
		}
		frm.add_custom_button(__("Refresh Drawing"), () => draw(frm));
		if (!frm.is_new() && frm.doc.status === "Draft" && !frm.is_dirty()) {
			frm.add_custom_button(__("Approve"), () => {
				frm.call({ doc: frm.doc, method: "approve", freeze: true }).then(() => frm.reload_doc());
			}, __("Status"));
		}
		if (!frm.is_new() && frm.doc.status === "Approved") {
			frm.add_custom_button(__("Create New Revision"), () => {
				frm.call({ doc: frm.doc, method: "new_revision", freeze: true }).then((r) => {
					if (r.message) frappe.set_route("Form", "Product Design", r.message);
				});
			});
		}
		if (!frm.is_new() && !frm.is_dirty()) {
			[["Profile Cutting List"], ["Glass Cutting List"], ["Glazing Schedule"], ["Hardware Schedule"], ["Profile Consumption"]].forEach(([r]) => {
				frm.add_custom_button(__(r), () => frappe.set_route("query-report", r, { product_design: frm.doc.name }), __("Engineering"));
			});
			if (!frm.is_new() && frm.doc.status === "Approved" && frm.doc.finished_item) {
			frm.add_custom_button(__("Create BOM"), () => frappe.call({
				method: "construction_boq.utils.production.make_bom_for_design", args: { product_design: frm.doc.name }, freeze: true,
			}).then((r) => r.message && frappe.set_route("Form", "BOM", r.message)), __("Engineering"));
		}
		frm.add_custom_button(__("New Cost Sheet"), () => frappe.new_doc("Product Costing", { product_design: frm.doc.name }), __("Engineering"));
		}
		if (combo && (frm.doc.parts || []).length) draw(frm);
		else if (frm.doc.cells && frm.doc.cells.length && frm.doc.width && frm.doc.height) draw(frm);
		else render_hint(frm);
	},
});

// Any layout edit invalidates the old drawing; redraw (debounced) once the values are consistent.
let timer;
function redraw_soon(frm) {
	clearTimeout(timer);
	timer = setTimeout(() => draw(frm, true), 400);
}
["width", "height", "profile_system"].forEach((f) => {
	frappe.ui.form.on("Product Design", { [f]: (frm) => redraw_soon(frm) });
});
frappe.ui.form.on("Product Design Column", { width: (frm) => redraw_soon(frm), columns_remove: (frm) => redraw_soon(frm) });
frappe.ui.form.on("Product Design Cell", {
	height: (frm) => redraw_soon(frm),
	split: (frm) => redraw_soon(frm),
	opening_type: (frm) => redraw_soon(frm),
	direction: (frm) => redraw_soon(frm),
	cells_remove: (frm) => redraw_soon(frm),
});

function render_hint(frm) {
	const w = frm.fields_dict.drawing_html && frm.fields_dict.drawing_html.$wrapper;
	if (w) w.html(`<div class="text-muted">${__("Enter the overall size, then use Quick Layout to create the panels.")}</div>`);
}

function draw(frm, silent) {
	const w = frm.fields_dict.drawing_html && frm.fields_dict.drawing_html.$wrapper;
	if (!w) return;
	const combo = frm.doc.design_kind === "Combination";
	if (combo ? !(frm.doc.parts || []).length : (!frm.doc.width || !frm.doc.height || !(frm.doc.cells || []).length)) return render_hint(frm);
	frm.call({ doc: frm.doc, method: "preview", freeze: false, silent: !!silent })
		.then((r) => {
			if (!r || !r.message) return;
			construction_boq.designer.show(frm, w, r.message);
			// preview() resolves panel sizes on the server copy; show them in the grids too
			frm.refresh_field("cells");
			frm.refresh_field("columns");
		})
		.catch(() => {
			w.html(`<div class="text-danger">${__("The layout is not valid yet. Check the dimensions.")}</div>`);
		});
}

function quick_layout(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Quick Layout"),
		fields: [
			{ fieldname: "columns", fieldtype: "Int", label: __("Columns (vertical mullions between)"), default: 2, reqd: 1 },
			{ fieldname: "rows", fieldtype: "Int", label: __("Rows (transoms within each column)"), default: 1, reqd: 1 },
			{ fieldname: "opening_type", fieldtype: "Link", options: "Opening Type", label: __("Opening for all panels"), default: "Fixed", reqd: 1 },
		],
		primary_action_label: __("Create"),
		primary_action: (v) => {
			d.hide();
			if (!frm.doc.width || !frm.doc.height) return frappe.msgprint(__("Enter Width and Height first."));
			frm.call({ doc: frm.doc, method: "quick_layout", args: v, freeze: true }).then(() => {
				frm.dirty();
				frm.refresh_fields();
				draw(frm);
			});
		},
	});
	d.show();
}

frappe.ui.form.on("Product Design Subpanel", {
	size: (frm) => redraw_soon(frm),
	split: (frm) => redraw_soon(frm),
	opening_type: (frm) => redraw_soon(frm),
	direction: (frm) => redraw_soon(frm),
	subpanels_remove: (frm) => redraw_soon(frm),
});
["frame_shape", "arch_rise", "colour"].forEach((f) => {
	frappe.ui.form.on("Product Design", { [f]: (frm) => redraw_soon(frm) });
});

frappe.ui.form.on("Product Design Part", {
	part_design: (frm) => redraw_soon(frm),
	repeat: (frm) => redraw_soon(frm),
	parts_remove: (frm) => redraw_soon(frm),
});
["design_kind", "combination_direction", "coupler_width_mm"].forEach((f) => {
	frappe.ui.form.on("Product Design", { [f]: (frm) => { frm.refresh(); redraw_soon(frm); } });
});
