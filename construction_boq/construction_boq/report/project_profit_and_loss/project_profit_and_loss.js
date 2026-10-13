frappe.require("assets/erpnext/js/financial_statements.js", function () {
	const report = $.extend({}, erpnext.financial_statements);
	// the project is chosen through "Main Project" below, so drop the standard Project filter
	report.filters = (report.filters || []).filter((f) => f.fieldname !== "project");
	frappe.query_reports["Project Profit and Loss"] = report;

	erpnext.utils.add_dimensions("Project Profit and Loss", 10);

	report.filters.splice(1, 0, {
		fieldname: "main_project",
		label: __("Main Project"),
		fieldtype: "Link",
		options: "Project",
		reqd: 1,
		get_query: () => ({ filters: { parent_project: ["is", "not set"] } }),
	});

	report.filters.push(
		{
			fieldname: "selected_view",
			label: __("Select View"),
			fieldtype: "Select",
			options: [
				{ value: "Report", label: __("Report View") },
				{ value: "Growth", label: __("Growth View") },
				{ value: "Margin", label: __("Margin View") },
			],
			default: "Report",
			reqd: 1,
		},
		{
			fieldname: "accumulated_values",
			label: __("Accumulated Values"),
			fieldtype: "Check",
			default: 1,
		},
		{
			fieldname: "include_default_book_entries",
			label: __("Include Default FB Entries"),
			fieldtype: "Check",
			default: 1,
		}
	);
});
