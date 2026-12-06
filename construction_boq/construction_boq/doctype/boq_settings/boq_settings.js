frappe.ui.form.on("BOQ Settings", {
	refresh(frm) {
		if (!frappe.user.has_role("System Manager")) return;
		const grp = __("Demo Data");
		frm.add_custom_button(__("Load Demo Data"), () => {
			frappe.confirm(
				__("This creates a demo Company, projects, estimates and a full Estimate-to-Installation chain, and switches on Operations and Job Cards and the QC dispatch gate site-wide. Use a test or demo site only. Continue?"),
				() => run(frm, "load"));
		}, grp);
		frm.add_custom_button(__("Validate Demo Data"), () => run(frm, "validate"), grp);
		frm.add_custom_button(__("Remove Demo Data"), () => {
			frappe.confirm(__("Cancel and delete the demo documents? Only DEMO records and the demo Company's documents are affected."),
				() => run(frm, "reset"));
		}, grp);
		if (!frm.__demo_events) {
			frm.__demo_events = true;
			frappe.realtime.on("boq_demo_progress", (d) => {
				frappe.show_progress(__("Demo data"), 50, 100, d.line, true);
			});
			frappe.realtime.on("boq_demo_done", (d) => {
				frappe.hide_progress();
				frappe.msgprint({ title: d.ok ? __("Demo data finished") : __("Demo data failed"), message: frappe.utils.escape_html(d.result || ""), indicator: d.ok ? "green" : "red" });
			});
		}
	},
});

function run(frm, action) {
	frappe.call({
		method: "construction_boq.demo.runner.start",
		args: { action },
		freeze: true,
		freeze_message: __("Starting..."),
	}).then(() => frappe.show_alert({ message: __("Started in the background. You will be told when it finishes."), indicator: "blue" }));
}
