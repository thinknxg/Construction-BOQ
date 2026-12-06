/* Drawing editor for the Product Design form.
 *  - drag a mullion or transom: the two panels next to it trade size (dragged distance is converted to cm and snapped to 0.5)
 *  - click a panel: change its opening, direction, glass, hardware set, handle and lock, or split it / remove its split
 * Every change is done on the server (ProductDesign.move_divider / set_panel / split_panel / unsplit_panel) and the drawing
 * that comes back replaces the old one. Only a Draft design can be edited. */
frappe.provide("construction_boq.designer");

(function () {
	const D = construction_boq.designer;

	// pixels moved on screen -> cm of the product. rendered / view = how much the browser scaled the svg; k = svg units per cm
	D.to_cm = (px, rendered_width, view_width, k) => {
		const scale = rendered_width / view_width;
		return Math.round((px / scale / k) * 2) / 2;
	};

	D.editable = (frm) => frm.doc.status === "Draft" && frm.doc.design_kind !== "Combination" && frm.perm && frm.perm[0] && frm.perm[0].write;

	D.apply = function (frm, $w, promise) {
		return promise.then((r) => {
			if (!r || !r.message) return;
			frm.dirty();
			D.show(frm, $w, r.message);
			frm.refresh_field("columns"); frm.refresh_field("cells"); frm.refresh_field("subpanels");
		});
	};

	D.show = function (frm, $w, svg) {
		$w.html(`<div class="boq-drawing" style="max-width:720px">${svg}</div>`);
		D.bind(frm, $w);
	};

	D.bind = function (frm, $w) {
		const root = $w.find(".boq-drawing")[0];
		const svg = root && root.querySelector("svg");
		if (!svg || !D.editable(frm)) return;
		svg.style.touchAction = "none";
		const k = parseFloat(svg.dataset.k), view = svg.viewBox.baseVal.width;
		svg.querySelectorAll(".divider:not([data-fixed])").forEach((el) => {
			el.style.cursor = el.dataset.axis === "v" ? "col-resize" : "row-resize";
			el.addEventListener("pointerdown", (e) => {
				e.preventDefault();
				el.setPointerCapture(e.pointerId);
				const horizontal = el.dataset.axis === "v";
				const x0 = e.clientX, y0 = e.clientY, rect0 = el.getBoundingClientRect();
				const ghost = el.cloneNode(); ghost.style.opacity = 0.45; ghost.removeAttribute("data-kind"); el.parentNode.appendChild(ghost);
				const origin = { x: parseFloat(el.getAttribute("x")), y: parseFloat(el.getAttribute("y")) };
				const scale = svg.getBoundingClientRect().width / view;
				const move = (ev) => {
					const px = horizontal ? ev.clientX - x0 : ev.clientY - y0;
					ghost.setAttribute(horizontal ? "x" : "y", (horizontal ? origin.x : origin.y) + px / scale);
				};
				const up = (ev) => {
					el.removeEventListener("pointermove", move); el.removeEventListener("pointerup", up); ghost.remove();
					const px = horizontal ? ev.clientX - x0 : ev.clientY - y0;
					const delta = D.to_cm(px, svg.getBoundingClientRect().width, view, k);
					if (!delta) return;
					const divider = { kind: el.dataset.kind, index: parseInt(el.dataset.index, 10), column_no: parseInt(el.dataset.col, 10), node: el.dataset.node };
					D.apply(frm, $w, frm.call({ doc: frm.doc, method: "move_divider", args: { divider: JSON.stringify(divider), delta }, freeze: true }));
				};
				el.addEventListener("pointermove", move); el.addEventListener("pointerup", up);
			});
		});
		svg.querySelectorAll("rect.panel, path.panel").forEach((el) => {
			el.style.cursor = "pointer";
			el.addEventListener("click", () => D.panel_dialog(frm, $w, el.dataset.ref));
		});
	};

	// the row (cell or sub panel) behind a panel reference, for the dialog defaults
	D.row = function (frm, ref) {
		const m = /^C(\d+)R(\d+)((?:\.\d+)*)$/.exec(ref || "");
		if (!m) return null;
		const path = m[3].replace(/^\./, "");
		return path
			? (frm.doc.subpanels || []).find((r) => r.cell_column == m[1] && r.cell_row == m[2] && r.path === path)
			: (frm.doc.cells || []).find((r) => r.column_no == m[1] && r.row_no == m[2]);
	};

	D.panel_dialog = function (frm, $w, ref) {
		if (["ARCH", "GABLE", "RAKED", "ROUND"].includes(ref)) {
			frappe.msgprint(__("This shaped panel is set in the Frame Shape section (Shape Panel Opening Type and Glass Type)."));
			return;
		}
		const row = D.row(frm, ref) || {};
		const nested = ref.indexOf(".") > 0;
		const sys = frm.doc.profile_system;
		const d = new frappe.ui.Dialog({
			title: __("Panel {0}", [ref]),
			fields: [
				{ fieldname: "opening_type", fieldtype: "Link", options: "Opening Type", label: __("Opening Type"), default: row.opening_type },
				{ fieldname: "direction", fieldtype: "Select", options: "\nLeft\nRight\nUp\nDown", label: __("Direction"), default: row.direction },
				{ fieldname: "glass_type", fieldtype: "Link", options: "Glass Type", label: __("Glass Type"), default: row.glass_type, description: __("Empty = the design's default glass") },
				{ fieldname: "hardware_set", fieldtype: "Link", options: "Hardware Set", label: __("Hardware Set (override)"), default: row.hardware_set,
					get_query: () => ({ filters: Object.assign({ disabled: 0 }, sys ? { profile_system: sys } : {}) }) },
				{ fieldname: "handle_item", fieldtype: "Link", options: "Item", label: __("Handle"), default: row.handle_item, get_query: () => ({ filters: { window_component_type: "Hardware" } }) },
				{ fieldname: "handle_position", fieldtype: "Select", options: "\nLeft\nRight\nCentre", label: __("Handle Position"), default: row.handle_position },
				{ fieldname: "lock_item", fieldtype: "Link", options: "Item", label: __("Lock"), default: row.lock_item, get_query: () => ({ filters: { window_component_type: "Hardware" } }) },
			],
			primary_action_label: __("Apply"),
			primary_action: (v) => {
				d.hide();
				D.apply(frm, $w, frm.call({ doc: frm.doc, method: "set_panel", args: { ref, values: JSON.stringify(v) }, freeze: true }));
			},
			secondary_action_label: __("Split…"),
			secondary_action: () => { d.hide(); D.split_dialog(frm, $w, ref); },
		});
		if (nested) {
			d.add_custom_action(__("Remove the split of the parent"), () => {
				d.hide();
				const parent = ref.replace(/\.\d+$/, "");
				D.apply(frm, $w, frm.call({ doc: frm.doc, method: "unsplit_panel", args: { ref: parent }, freeze: true }));
			});
		}
		d.show();
	};

	D.split_dialog = function (frm, $w, ref) {
		const d = new frappe.ui.Dialog({
			title: __("Split {0}", [ref]),
			fields: [
				{ fieldname: "direction", fieldtype: "Select", options: "Vertical\nHorizontal", default: "Vertical", reqd: 1, label: __("Split"),
					description: __("Vertical: side by side (adds mullions). Horizontal: one above the other (adds transoms).") },
				{ fieldname: "parts", fieldtype: "Int", default: 2, reqd: 1, label: __("Number of parts") },
			],
			primary_action_label: __("Split"),
			primary_action: (v) => {
				d.hide();
				D.apply(frm, $w, frm.call({ doc: frm.doc, method: "split_panel", args: { ref, direction: v.direction, parts: v.parts }, freeze: true }));
			},
		});
		d.show();
	};
})();
