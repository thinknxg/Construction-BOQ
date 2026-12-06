/* Reusable bulk item picker: a searchable, sortable, paged Item list with a checkbox and Qty per row.
 * Selections persist across pages and filters. Usage:
 *   construction_boq.item_picker.open({ title, on_add: async (lines) => {...} })
 * where lines = [{ item_code, qty, colour }]. Items come from construction_boq.utils.item_picker.search_items.
 */
frappe.provide("construction_boq.item_picker");

construction_boq.item_picker.open = function (opts) {
	const PAGE = 20;
	const picked = {};            // item_code -> qty
	const st = { page: 1, total: 0, sort: "name", dir: "asc", rows: [] };
	let timer;
	const d = new frappe.ui.Dialog({
		title: opts.title || __("Select Items"),
		size: "extra-large",
		fields: [
			{ fieldname: "search", fieldtype: "Data", label: __("Search"), description: __("Use % for wildcard"), change: () => { clearTimeout(timer); timer = setTimeout(() => { st.page = 1; load(); }, 300); } },
			{ fieldname: "item_group", fieldtype: "Link", options: "Item Group", label: __("Item Group"), change: () => { st.page = 1; load(); } },
			{ fieldname: "profile", fieldtype: "Link", options: "Profile", label: __("Profile"), change: () => { st.page = 1; load(); } },
			{ fieldname: "col", fieldtype: "Column Break" },
			{ fieldname: "colour", fieldtype: "Link", options: "Colour", label: __("Colour (applied to all added)") },
		].concat(opts.restrict ? [
			{ fieldname: "restrict", fieldtype: "Check", default: 1, label: __("Only items suitable for this work"),
				description: opts.restrict.label || "", change: () => { st.page = 1; load(); } },
		] : []).concat(opts.extra_fields || []).concat([
			{ fieldname: "sec", fieldtype: "Section Break" },
			{ fieldname: "list", fieldtype: "HTML" },
		]),
		primary_action_label: __("Add Selected"),
		primary_action: async (v) => {
			const codes = Object.keys(picked);
			if (opts.validate && opts.validate(v) === false) return;
			if (!codes.length) return frappe.msgprint(__("Tick at least one item."));
			d.hide();
			await opts.on_add(codes.map((c) => ({ item_code: c, qty: picked[c], colour: v.colour })), v);
		},
	});
	const $w = () => d.fields_dict.list.$wrapper;
	const esc = (x) => frappe.utils.escape_html(x == null ? "" : String(x));
	const pages = () => Math.max(1, Math.ceil(st.total / PAGE));

	const footer = () => {
		const codes = Object.keys(picked);
		const tq = codes.reduce((a, c) => a + flt(picked[c]), 0);
		$w().find(".boq-ad-sel").text(codes.length);
		$w().find(".boq-ad-tq").text(tq.toFixed(2));
		d.get_primary_btn().prop("disabled", !codes.length);
		const all = st.rows.length && st.rows.every((i) => picked[i.name] !== undefined);
		$w().find(".boq-ad-all").prop("checked", !!all);
	};
	const paint = () => {
		const arrow = (f) => (st.sort === f ? (st.dir === "asc" ? " ▲" : " ▼") : " ⇅");
		const from = st.total ? (st.page - 1) * PAGE + 1 : 0, to = Math.min(st.page * PAGE, st.total);
		const body = st.rows.map((i) => {
			const on = picked[i.name] !== undefined;
			return `<tr data-code="${esc(i.name)}">
				<td style="width:30px"><input type="checkbox" class="boq-ad-chk" ${on ? "checked" : ""}></td>
				<td style="width:90px"><input type="number" step="any" min="0" class="form-control input-xs boq-ad-qty" value="${on ? picked[i.name] : 0}"></td>
				<td style="width:48px">${i.image ? `<img src="${esc(i.image)}" style="height:28px;width:28px;object-fit:cover;border-radius:3px">` : ""}</td>
				<td>${esc(i.name)}</td><td>${esc(i.item_name)}</td><td class="text-muted">${esc(i.item_group)}</td><td class="text-muted">${esc(i.profile)}</td><td class="text-muted">${esc(i.stock_uom)}</td></tr>`;
		}).join("");
		$w().html(`
			<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
				<div class="text-muted">${__("{0} total", [st.total])}</div>
				<div style="display:flex;gap:6px;align-items:center">
					<span class="text-muted">${__("Page {0} of {1}", [st.page, pages()])} &nbsp;|&nbsp; ${from}-${to} ${__("of")} ${st.total}</span>
					<button class="btn btn-xs btn-default boq-ad-pg" data-p="first">&laquo;</button>
					<button class="btn btn-xs btn-default boq-ad-pg" data-p="prev">&lsaquo;</button>
					<input type="number" class="form-control input-xs boq-ad-pgno" style="width:60px" min="1" max="${pages()}" value="${st.page}">
					<button class="btn btn-xs btn-default boq-ad-pg" data-p="next">&rsaquo;</button>
					<button class="btn btn-xs btn-default boq-ad-pg" data-p="last">&raquo;</button>
				</div>
			</div>
			<div style="max-height:52vh;overflow:auto;border:1px solid var(--border-color)">
			<table class="table table-sm" style="margin:0"><thead style="position:sticky;top:0;background:var(--control-bg,#f3f3f3)"><tr>
				<th><input type="checkbox" class="boq-ad-all"></th><th>${__("Qty")}</th><th>${__("Img")}</th>
				<th class="boq-ad-sort" data-f="name" style="cursor:pointer">${__("Item Code")}${arrow("name")}</th>
				<th class="boq-ad-sort" data-f="item_name" style="cursor:pointer">${__("Description")}${arrow("item_name")}</th>
				<th>${__("Item Group")}</th><th>${__("Profile")}</th><th>${__("UOM")}</th></tr></thead>
			<tbody>${body || `<tr><td colspan="7" class="text-muted">${__("No items found")}</td></tr>`}</tbody></table></div>
			<div style="margin-top:8px;padding:10px 14px;background:#1b1f3b;color:#fff;border-radius:6px">
				${__("Selected:")} <b class="boq-ad-sel">0</b> &nbsp;&nbsp; ${__("Total Qty:")} <b class="boq-ad-tq">0.00</b>
			</div>`);
		footer();
	};
	const load = async () => {
		const r = await frappe.call({
			method: "construction_boq.utils.item_picker.search_items",
			args: { search: d.get_value("search") || "", item_group: d.get_value("item_group") || "", profile: d.get_value("profile") || "",
				sort: st.sort, direction: st.dir, start: (st.page - 1) * PAGE, page_length: PAGE },
		});
		const m = r.message || {};
		st.total = m.total || 0;
		st.rows = m.rows || [];
		paint();
	};
	const go = (p) => { st.page = Math.min(pages(), Math.max(1, cint(p) || 1)); load(); };

	d.$wrapper.off(".boqad")
		.on("change.boqad", ".boq-ad-chk", function () {
			const $tr = $(this).closest("tr"), code = $tr.attr("data-code"), $q = $tr.find(".boq-ad-qty");
			if (this.checked) { if (!flt($q.val())) $q.val(1); picked[code] = flt($q.val()); } else delete picked[code];
			footer();
		})
		.on("change.boqad", ".boq-ad-qty", function () {
			const $tr = $(this).closest("tr"), code = $tr.attr("data-code"), v = flt(this.value);
			if (v > 0) { picked[code] = v; $tr.find(".boq-ad-chk").prop("checked", true); }
			else { delete picked[code]; $tr.find(".boq-ad-chk").prop("checked", false); }
			footer();
		})
		.on("change.boqad", ".boq-ad-all", function () {
			const on = this.checked;
			st.rows.forEach((i) => {
				const $q = $w().find(`tr[data-code="${CSS.escape(i.name)}"] .boq-ad-qty`);
				if (on) { if (!flt($q.val())) $q.val(1); picked[i.name] = flt($q.val()); } else { delete picked[i.name]; $q.val(0); }
			});
			$w().find(".boq-ad-chk").prop("checked", on);
			footer();
		})
		.on("click.boqad", ".boq-ad-sort", function () {
			const f = $(this).attr("data-f");
			st.dir = st.sort === f && st.dir === "asc" ? "desc" : "asc"; st.sort = f; st.page = 1; load();
		})
		.on("click.boqad", ".boq-ad-pg", function () {
			const p = $(this).attr("data-p");
			go(p === "first" ? 1 : p === "last" ? pages() : p === "prev" ? st.page - 1 : st.page + 1);
		})
		.on("change.boqad", ".boq-ad-pgno", function () { go(this.value); });
	d.show();
	load();
};
