frappe.ui.form.on("Sales Invoice", {
	custom_is_export(frm) {
		if (!frm.doc.custom_is_export) return;

		// the invoice carries its parties as text; they come from the order or
		// the shipment, so only the name is defaulted here
		if (!frm.doc.custom_consignee_name) {
			frm.set_value("custom_consignee_name", frm.doc.customer_name);
		}

		// pull the exporter defaults so the invoice prints complete
		frappe.db.get_doc("Export Tracker Settings").then((settings) => {
			const map = {
				custom_pre_carriage_by: settings.default_pre_carriage_by,
				custom_place_of_receipt: settings.default_place_of_receipt,
				custom_port_of_loading: settings.default_port_of_loading,
				custom_country_of_origin: settings.default_country_of_origin,
				custom_goods_description: settings.goods_description,
			};
			Object.keys(map).forEach((field) => {
				if (map[field] && !frm.doc[field]) frm.set_value(field, map[field]);
			});
		});
	},

	custom_export_shipment(frm) {
		if (!frm.doc.custom_export_shipment) return;

		frappe.db.get_doc("Export Shipment", frm.doc.custom_export_shipment).then((shipment) => {
			const map = {};
			// Consignee, Buyer and Notify Party with their Customer, Address and
			// Contact; the buyer only when it is not the consignee
			for (const party of ["consignee", "buyer", "notify"]) {
				if (party === "buyer" && shipment.buyer_same_as_consignee) continue;
				for (const suffix of ["", "_name", "_address_name", "_address", "_contact",
					"_contact_person", "_phone", "_email"]) {
					map[`custom_${party}${suffix}`] = shipment[`${party}${suffix}`];
				}
			}
			Object.assign(map, {
				custom_pre_carriage_by: shipment.pre_carriage_by,
				custom_place_of_receipt: shipment.place_of_receipt,
				custom_port_of_loading: shipment.port_of_loading,
				custom_vessel_flight_no: shipment.vessel_flight_no,
				custom_port_of_discharge: shipment.port_of_discharge,
				custom_final_destination: shipment.final_destination,
				custom_country_of_origin: shipment.country_of_origin,
				custom_country_of_final_destination: shipment.country_of_final_destination,
				...container_totals(shipment.containers || []),
				custom_terms_of_payment: shipment.terms_of_payment,
			});
			for (const field of Object.keys(map)) {
				if (!map[field]) delete map[field];
			}
			// one quiet set: export_parties.js skips its own fetches while this flag
			// is up, so the copied address and contact are not replaced by the
			// customer's defaults
			frm.__filling_party = true;
			Promise.resolve(frm.set_value(map)).finally(() => {
				frm.__filling_party = false;
			});
			if (shipment.incoterm && !frm.doc.incoterm) frm.set_value("incoterm", shipment.incoterm);
		});
	},
});

// The shipment's Containers table is the only record of its containers; the
// invoice prints the numbers and totals, so they are added up from it here.
// Mirrors ExportShipment.container_summary().
function container_totals(rows) {
	const numbers = rows.map((r) => r.container_no).filter(Boolean);
	return {
		custom_container_no: numbers.join("\n"),
		custom_net_weight: rows.reduce((sum, r) => sum + flt(r.net_weight), 0),
		custom_gross_weight: rows.reduce((sum, r) => sum + flt(r.gross_weight), 0),
		custom_no_of_packages: rows.reduce((sum, r) => sum + cint(r.no_of_packages), 0),
	};
}
