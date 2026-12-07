frappe.ui.form.on("Export Readiness", {
	refresh(frm) {
		if (frm.doc.export_shipment) {
			frm.add_custom_button(__("Export Shipment"), () =>
				frappe.set_route("Form", "Export Shipment", frm.doc.export_shipment));
		}
	},
});
