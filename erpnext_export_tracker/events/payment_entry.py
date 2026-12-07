import frappe
from frappe import _
from frappe.utils import flt


def before_submit(doc, method=None):
	"""A foreign-currency remittance is booked only with its FYN screenshot and
	XAR No: the bank's proof of the inward remittance and the number the
	realisation is closed against later."""
	if not is_foreign_receipt(doc):
		return

	missing = [
		label
		for label, value in (
			(_("FYN Screenshot"), doc.get("custom_fyn_screenshot")),
			(_("XAR No"), doc.get("custom_xar_no")),
		)
		if not value
	]
	if missing:
		frappe.throw(
			_("A foreign-currency receipt is submitted only after these are updated: {0}").format(
				", ".join(missing)
			),
			title=_("Remittance details missing"),
		)


def is_foreign_receipt(doc):
	"""A receipt from a customer in a currency other than the company's.

	The receivable account can be in rupees even for a dollar remittance, so
	the bank side and the proforma or orders it settles are read as well.
	"""
	if doc.payment_type != "Receive" or doc.party_type != "Customer":
		return False
	if not frappe.get_meta("Payment Entry").has_field("custom_xar_no"):
		return False

	company_currency = frappe.get_cached_value("Company", doc.company, "default_currency")
	currencies = {doc.paid_from_account_currency, doc.paid_to_account_currency}
	if doc.get("custom_proforma"):
		currencies.add(frappe.db.get_value("Proforma", doc.custom_proforma, "currency"))
	for row in doc.references:
		if row.reference_doctype in ("Sales Order", "Sales Invoice"):
			currencies.add(frappe.db.get_value(row.reference_doctype, row.reference_name, "currency"))
	currencies.discard(None)
	return any(c != company_currency for c in currencies)


def on_submit(doc, method=None):
	refresh_proforma(doc)
	refresh_linked_shipments(doc)


def on_cancel(doc, method=None):
	refresh_proforma(doc)
	refresh_linked_shipments(doc)


def refresh_proforma(doc):
	"""The order gate on the proforma reads its advance received."""
	if not doc.get("custom_proforma"):
		return
	proforma = frappe.get_doc("Proforma", doc.custom_proforma)
	before = flt(proforma.advance_received)
	proforma.update_advance()
	if doc.docstatus == 1 and proforma.advance_pending() <= 0 and before < flt(proforma.advance_amount):
		frappe.msgprint(
			_("The advance on Proforma {0} is now received; the Sales Order can be raised.").format(
				frappe.utils.get_link_to_form("Proforma", proforma.name)
			),
			indicator="green",
			alert=True,
		)


def refresh_linked_shipments(doc):
	"""Recompute payment status on any shipment this receipt touches -- the
	bank closure gate depends on it."""
	if doc.payment_type != "Receive" or doc.party_type != "Customer":
		return

	invoices = set()
	orders = set()
	for row in doc.references:
		if row.reference_doctype == "Sales Invoice":
			invoices.add(row.reference_name)
		elif row.reference_doctype == "Sales Order":
			orders.add(row.reference_name)

	# an advance booked on the proforma belongs to the orders raised from it
	if doc.get("custom_proforma"):
		orders.update(
			frappe.get_all(
				"Sales Order",
				filters={"custom_proforma_invoice": doc.custom_proforma, "docstatus": 1},
				pluck="name",
			)
		)

	names = set()
	for invoice in invoices:
		names.update(
			frappe.get_all("Export Shipment", filters={"sales_invoice": invoice}, pluck="name")
		)
	for order in orders:
		names.update(
			frappe.get_all(
				"Export Shipment",
				filters={"sales_order": order, "docstatus": ["<", 2]},
				pluck="name",
			)
		)

	for name in names:
		shipment = frappe.get_doc("Export Shipment", name)
		shipment.update_payment_status()
		shipment.db_set(
			{
				"invoice_amount": shipment.invoice_amount,
				"total_received": shipment.total_received,
				"outstanding_amount": shipment.outstanding_amount,
				"payment_status": shipment.payment_status,
				"final_payment_date": shipment.final_payment_date,
			},
			update_modified=False,
		)
