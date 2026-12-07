import frappe

from erpnext_export_tracker.parties import field_pairs


# the shipment's carriage details, printed on the export invoice
CARRIAGE = (
	("custom_pre_carriage_by", "pre_carriage_by"),
	("custom_place_of_receipt", "place_of_receipt"),
	("custom_port_of_loading", "port_of_loading"),
	("custom_vessel_flight_no", "vessel_flight_no"),
	("custom_port_of_discharge", "port_of_discharge"),
	("custom_final_destination", "final_destination"),
	("custom_country_of_origin", "country_of_origin"),
	("custom_country_of_final_destination", "country_of_final_destination"),
	("custom_terms_of_payment", "terms_of_payment"),
)


def validate(doc, method=None):
	"""Fill the invoice's blank export details from its shipment.

	The form does this when the shipment is picked on the invoice. An invoice
	made from the Sales Order arrives with the shipment already set, so the
	form never fires and the print came out without containers, weights or
	ports. Whatever is already on the invoice is kept.
	"""
	name = doc.get("custom_export_shipment")
	if not (doc.get("custom_is_export") and name):
		return
	shipment = frappe.get_doc("Export Shipment", name)

	parties = ("consignee", "notify") if shipment.buyer_same_as_consignee else (
		"consignee", "buyer", "notify")
	pairs = [(target, source) for source, target in field_pairs("", "custom_", parties=parties)]
	values = {target: shipment.get(source) for target, source in (*CARRIAGE, *pairs)}

	totals = shipment.container_summary()
	values.update({
		"custom_container_no": totals.container_no,
		"custom_net_weight": totals.net_weight,
		"custom_gross_weight": totals.gross_weight,
		"custom_no_of_packages": totals.no_of_packages,
	})

	for field, value in values.items():
		if value and not doc.get(field) and doc.meta.has_field(field):
			doc.set(field, value)
	if shipment.incoterm and not doc.get("incoterm"):
		doc.incoterm = shipment.incoterm


def on_submit(doc, method=None):
	"""Link the export invoice back to its shipment and carry the shipping
	bill / carriage details onto it."""
	if not doc.get("custom_is_export"):
		return

	shipment_name = doc.get("custom_export_shipment") or find_shipment_from_orders(doc)
	if not shipment_name:
		return

	if not doc.get("custom_export_shipment"):
		doc.db_set("custom_export_shipment", shipment_name, update_modified=False)

	shipment = frappe.get_doc("Export Shipment", shipment_name)

	updates = {
		"sales_invoice": doc.name,
		"currency": doc.currency,
		"invoice_amount": doc.grand_total,
		"outstanding_amount": doc.outstanding_amount,
		"total_received": (doc.grand_total or 0) - (doc.outstanding_amount or 0),
	}

	# india_compliance / standard fields on the invoice win, they are the filed values
	for source, target in (
		("shipping_bill_number", "shipping_bill_no"),
		("shipping_bill_date", "shipping_bill_date"),
		("port_code", "port_code"),
		("custom_pre_carriage_by", "pre_carriage_by"),
		("custom_place_of_receipt", "place_of_receipt"),
		("custom_port_of_loading", "port_of_loading"),
		("custom_vessel_flight_no", "vessel_flight_no"),
		("custom_port_of_discharge", "port_of_discharge"),
		("custom_final_destination", "final_destination"),
		("custom_country_of_origin", "country_of_origin"),
		("custom_country_of_final_destination", "country_of_final_destination"),
		("custom_terms_of_payment", "terms_of_payment"),
		*field_pairs("custom_", "", parties=("notify",)),
	):
		value = doc.get(source)
		if value and not shipment.get(target) and shipment.meta.has_field(target):
			updates[target] = value

	shipment.db_set(updates, update_modified=False)
	shipment.reload()
	shipment.update_payment_status()
	shipment.db_set(
		{
			"payment_status": shipment.payment_status,
			"final_payment_date": shipment.final_payment_date,
		},
		update_modified=False,
	)


def on_cancel(doc, method=None):
	if not doc.get("custom_is_export"):
		return

	for name in frappe.get_all(
		"Export Shipment", filters={"sales_invoice": doc.name}, pluck="name"
	):
		frappe.db.set_value("Export Shipment", name, "sales_invoice", None, update_modified=False)


def find_shipment_from_orders(doc):
	"""Fall back to the shipment of the order(s) this invoice bills."""
	orders = {row.sales_order for row in doc.items if row.get("sales_order")}
	for order in orders:
		name = frappe.db.get_value(
			"Export Shipment",
			{"sales_order": order, "docstatus": ["<", 2], "sales_invoice": ["is", "not set"]},
			"name",
		)
		if name:
			return name
	return None
