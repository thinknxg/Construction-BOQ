(function () {
  var DOCTYPES = ["BOQ Item", "Estimate Component", "Estimate Item"];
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
