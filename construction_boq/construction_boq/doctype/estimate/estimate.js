frappe.ui.form.on('Estimate', {
	refresh: function(frm) {
		update_work_title_options(frm);

		if (!frm.is_new()) {
			frm.add_custom_button(__('Quotation'), function() {
				frappe.model.open_mapped_doc({ method: 'construction_boq.utils.estimate_quotation.make_quotation', frm: frm });
			}, __('Create'));
		}
	}
});

frappe.ui.form.on('Estimate Work', {
	work_title: function(frm) {
		update_work_title_options(frm);
	},
	profit_percent: function(frm, cdt, cdn) {
		let row = locals[cdt][cdn];
		let new_value = row.profit_percent;

		(frm.doc.works || []).forEach(function(w) {
			w.profit_percent = new_value;
		});

		frm.refresh_field('works');
		frm.dirty();
	},
	works_add: function(frm) {
		update_work_title_options(frm);
	},
	works_remove: function(frm) {
		update_work_title_options(frm);
	}
});

function update_work_title_options(frm) {
	// components work title is now a link to Item
}

frappe.ui.form.on('Estimate Component', {
	colour: function(frm, cdt, cdn) {
		var row = locals[cdt][cdn];
		if (!row.colour) {
			frappe.model.set_value(cdt, cdn, 'colour_amount', 0);
			return;
		}
		frappe.db.get_value('Colour', row.colour, 'estimate_amount').then(function(r) {
			frappe.model.set_value(cdt, cdn, 'colour_amount', (r.message && r.message.estimate_amount) || 0);
		});
	}
});


frappe.ui.form.on('Estimate', {
	setup: function(frm) {
		frm.set_query('work_title', 'works', function() {
			return { query: 'construction_boq.utils.estimate_quotation.work_item_query' };
		});
	}
});


frappe.ui.form.on('Estimate', {
	setup: function(frm) {
		frm.set_query('work_title', 'components', function() {
			var codes = (frm.doc.works || []).map(function(w) { return w.work_title; }).filter(Boolean);
			return { query: 'construction_boq.utils.estimate_quotation.work_item_query', filters: { codes: codes } };
		});
	}
});


frappe.ui.form.on('Estimate Work', {
        width: function(frm, cdt, cdn) { set_work_area(cdt, cdn); },
        height: function(frm, cdt, cdn) { set_work_area(cdt, cdn); }
});

function set_work_area(cdt, cdn) {
        var r = locals[cdt][cdn];
        frappe.model.set_value(cdt, cdn, 'area', flt(r.width) * flt(r.height) / 10000);
}


function is_glass(row) {
        return (row.item_name || '').toLowerCase().indexOf('glass') !== -1;
}

function sync_glass_qty(frm) {
        var area = {};
        (frm.doc.works || []).forEach(function(w) {
                if (w.work_title) area[w.work_title] = flt(w.area);
        });
        (frm.doc.components || []).forEach(function(c) {
                if (is_glass(c) && c.work_title && area[c.work_title] !== undefined && flt(c.qty) !== area[c.work_title]) {
                        frappe.model.set_value(c.doctype, c.name, 'qty', area[c.work_title]);
                }
        });
}

frappe.ui.form.on('Estimate Work', {
        area: function(frm) { sync_glass_qty(frm); }
});

frappe.ui.form.on('Estimate Component', {
        item_name: function(frm) { sync_glass_qty(frm); },
        work_title: function(frm) { sync_glass_qty(frm); }
});


function default_component_work(frm, cdt, cdn) {
        var row = locals[cdt][cdn];
        if (row.work_title) return;
        var works = (frm.doc.works || []).filter(function(w) { return w.work_title; });
        if (works.length === 1) frappe.model.set_value(cdt, cdn, 'work_title', works[0].work_title);
}

frappe.ui.form.on('Estimate Component', {
        item_code: function(frm, cdt, cdn) { default_component_work(frm, cdt, cdn); },
        item_name: function(frm, cdt, cdn) { default_component_work(frm, cdt, cdn); }
});

frappe.ui.form.on('Estimate', {
	setup: function(frm) {
		// Colour is the only selector for colour-wise amounts: offer enabled colours, in the rates table and on the components
		['components', 'colour_rates'].forEach(function(table) {
			frm.set_query('colour', table, function() { return { filters: { disabled: 0 } }; });
		});
	}
});
