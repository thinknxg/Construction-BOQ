frappe.ui.form.on("BOQ Revision", {
    boq(frm) {
        if (frm.doc.boq && frm.is_new()) {
            frm.call("generate_from_boq").then(() => frm.refresh_field("boq_revision_items"));
        }
    },
    refresh(frm) {
        if (frm.doc.boq && frm.doc.docstatus === 0) {
            frm.set_intro(
                __("Change New Qty, New Rate or New Length only on the rows that changed. Add a row to add a new item. Save and Submit applies it to the BOQ."),
                "blue"
            );
            frm.add_custom_button(__("Reload from BOQ"), () => {
                frappe.confirm(__("This discards your edits and reloads the current BOQ values. Continue?"), () => {
                    frm.call("generate_from_boq").then(() => {
                        frm.refresh_field("boq_revision_items");
                        frm.dirty();
                    });
                });
            });
        }
        if (frm.doc.boq && frm.doc.docstatus === 1) {
            frm.add_custom_button(__("Open BOQ"), () => frappe.set_route("Form", "BOQ", frm.doc.boq));
        }
    },
});

frappe.ui.form.on("BOQ Revision Item", {
    item_code(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (!row.item_code || row.boq_item_row) return;
        frappe.db.get_value("Item", row.item_code, ["item_name", "stock_uom"]).then((r) => {
            const v = r.message || {};
            frappe.model.set_value(cdt, cdn, "description", v.item_name || "");
            frappe.model.set_value(cdt, cdn, "uom", v.stock_uom || "");
        });
    },
});
