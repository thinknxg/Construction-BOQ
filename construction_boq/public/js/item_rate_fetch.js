// Estimate Component rates come from the project's Item Group rates (estimate_enhance.js),
// which falls back to this same Item Price lookup when no group rate is configured.
(function () {
  var DOCTYPES = ["BOQ Item", "Estimate Item"];
  DOCTYPES.forEach(function (dt) {
    frappe.ui.form.on(dt, {
      item_code: function (frm, cdt, cdn) {
        var row = locals[cdt][cdn];
        if (!row.item_code || !frappe.meta.has_field(cdt, "rate")) return;
        frappe.call({
          method: "construction_boq.utils.item_rate.get_item_rate",
          args: { item_code: row.item_code },
          callback: function (r) {
            if (r.message && r.message.rate) {
              frappe.model.set_value(cdt, cdn, "rate", r.message.rate);
            }
          },
        });
      },
    });
  });
})();
