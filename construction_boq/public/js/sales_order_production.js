frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		if (frm.is_new() || !(frm.doc.items || []).some((i) => i.product_design)) return;
		frm.add_custom_button(__("Material Shortage"), () => {
			frappe.call({ method: "construction_boq.utils.procurement.shortage_report", args: { source: "Sales Order", name: frm.doc.name }, freeze: true })
				.then((r) => {
					const rows = (r.message || {}).rows || [];
					if (!rows.length) return frappe.msgprint(__("Stock and open Purchase Orders cover the requirement."));
					const e = frappe.utils.escape_html;
					frappe.msgprint(`<table class="table table-bordered"><tr><th>${__("Item")}</th><th>${__("Required")}</th><th>${__("Available")}</th><th>${__("To Order")}</th></tr>` +
						rows.map((x) => `<tr><td>${e(x.item_code)}</td><td>${x.required}</td><td>${x.available}</td><td>${x.to_order} ${e(x.uom || "")}</td></tr>`).join("") + "</table>", __("Material Shortage"));
				});
		}, __("Production"));
		frm.add_custom_button(__("Material Request for Shortage"), () => {
			frappe.call({ method: "construction_boq.utils.procurement.make_material_request", args: { source: "Sales Order", name: frm.doc.name }, freeze: true })
				.then((r) => r.message && frappe.set_route("Form", "Material Request", r.message));
		}, __("Production"));
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Create Work Orders"), () => {
				frappe.call({ method: "construction_boq.utils.sales_flow.make_work_orders", args: { sales_order: frm.doc.name }, freeze: true })
					.then((r) => {
						const m = r.message || {};
						const e = frappe.utils.escape_html;
						frappe.msgprint((m.work_orders || []).map((n) => `<a href="/app/work-order/${encodeURIComponent(n)}">${e(n)}</a>`).join("<br>") +
							((m.skipped || []).length ? "<hr>" + m.skipped.map(e).join("<br>") : ""), __("Work Orders"));
					});
			}, __("Production"));
		}
	},
});
