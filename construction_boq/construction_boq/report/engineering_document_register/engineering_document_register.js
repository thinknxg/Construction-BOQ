frappe.query_reports["Engineering Document Register"] = {
	filters: [
		{ fieldname: "project", label: __("Project"), fieldtype: "Link", options: "Project" },
		{ fieldname: "document_type", label: __("Document Type"), fieldtype: "Select",
			options: "\nDrawing\nSpecification\nRFI\nSubmittal\nNCR" },
		{ fieldname: "discipline", label: __("Discipline"), fieldtype: "Select",
			options: "\nGeneral\nArchitectural\nStructural\nCivil\nMechanical\nElectrical\nPlumbing\nHVAC\nFire Fighting\nLandscape" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nDraft\nUnder Review\nApproved\nIssued" },
		{ fieldname: "only_open", label: __("Hide Issued"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && column.fieldname === "days_overdue" && data.days_overdue > 0) {
			value = `<span style="color: var(--red-600, red); font-weight: 500;">${value}</span>`;
		}
		return value;
	},
};
