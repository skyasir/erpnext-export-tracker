import frappe
from frappe import _
from frappe.utils import flt

from erpnext_export_tracker import order_approval
from erpnext_export_tracker.notifications import notify, role_users
from erpnext_export_tracker.parties import field_pairs

from erpnext_export_tracker.export_tracker.doctype.export_readiness.export_readiness import (
	start_readiness,
)
from erpnext_export_tracker.export_tracker.doctype.export_shipment.export_shipment import (
	create_export_shipment,
)
from erpnext_export_tracker.export_tracker.doctype.proforma.proforma import (
	check_advance_received,
	update_ordered_qty,
	validate_order_qty,
)


def before_insert(doc, method=None):
	"""An order from a proforma waits for the advance its payment terms ask
	for, however the order is raised. An amendment is the same order again."""
	if doc.get("custom_proforma_invoice") and not doc.amended_from:
		check_advance_received(doc.custom_proforma_invoice)


def validate(doc, method=None):
	"""A proforma ordered in parts: no row beyond what is left on it."""
	if doc.get("custom_proforma_invoice"):
		validate_order_qty(doc)


def on_update_after_submit(doc, method=None):
	"""Update Items on a submitted order changes what it took from the proforma."""
	if doc.get("custom_proforma_invoice"):
		update_ordered_qty(doc)


def on_submit(doc, method=None):
	"""Tick Is Export on a Sales Order and submitting it opens the shipment."""
	if doc.get("custom_proforma_invoice"):
		update_ordered_qty(doc)
		link_proforma_advances(doc)

	order_approval.notify_approved(doc)

	if not doc.get("custom_is_export"):
		return

	existing = frappe.db.get_value(
		"Export Shipment", {"sales_order": doc.name, "docstatus": ["<", 2]}, "name"
	)
	if existing:
		after_approval(doc, existing)
		return

	shipment = create_export_shipment(doc.name)
	if not shipment:
		return

	# copy the order-level export attributes across
	for source, target in (
		*field_pairs("custom_", ""),
		("custom_port_of_discharge", "port_of_discharge"),
		("custom_final_destination", "final_destination"),
		("custom_country_of_final_destination", "country_of_final_destination"),
		("custom_terms_of_payment", "terms_of_payment"),
	):
		value = doc.get(source)
		# the shipment keeps a party as text only, without the order's links
		if value and shipment.meta.has_field(target):
			shipment.db_set(target, value, update_modified=False)

	if doc.get("custom_buyer") or doc.get("custom_buyer_name"):
		shipment.db_set("buyer_same_as_consignee", 0, update_modified=False)

	doc.db_set("custom_export_shipment", shipment.name, update_modified=False)
	after_approval(doc, shipment.name)

	frappe.msgprint(
		_("Export Shipment {0} created.").format(
			frappe.utils.get_link_to_form("Export Shipment", shipment.name)
		),
		indicator="green",
		alert=True,
	)


def link_proforma_advances(so):
	"""Move the proforma's advance receipts onto the order raised from it.

	Until there is an order the advance sits on the customer's account,
	unallocated. Once an order is submitted, its share becomes a standard
	advance against that order -- it shows in the receipt's Payment References, counts
	in the order's Advance Paid, and Get Advances on the invoice picks it up.
	This is the same reconciliation ERPNext runs when an invoice adjusts an
	advance. A failure here is reported, never allowed to block the order.
	"""
	proforma = so.get("custom_proforma_invoice")
	if not proforma or not frappe.db.has_column("Payment Entry", "custom_proforma"):
		return

	receipts = frappe.get_all(
		"Payment Entry",
		filters={
			"custom_proforma": proforma,
			"docstatus": 1,
			"payment_type": "Receive",
			"party_type": "Customer",
			"party": so.customer,
			"unallocated_amount": [">", 0],
		},
		fields=["name", "paid_from", "unallocated_amount"],
		order_by="posting_date, name",
	)
	if not receipts:
		return

	# the receipt is in the debtors account's currency, so the order's total is
	# taken in that currency too
	in_company_currency = so.party_account_currency == frappe.get_cached_value(
		"Company", so.company, "default_currency"
	)
	order_total = flt(so.base_rounded_total or so.base_grand_total) if in_company_currency else flt(
		so.rounded_total or so.grand_total
	)
	precision = frappe.get_precision("Payment Entry", "unallocated_amount")
	room = order_total - flt(so.advance_paid)
	# ordered in parts, each order takes the advance share of its own value;
	# the order that completes the proforma takes whatever is left
	percent, status = frappe.db.get_value("Proforma", proforma, ["advance_percent", "status"])
	if flt(percent) and status != "Ordered":
		room = min(room, flt(order_total * flt(percent) / 100, precision))

	entries = []
	for pe in receipts:
		allocated = flt(min(flt(pe.unallocated_amount), room), precision)
		if allocated <= 0:
			break
		room -= allocated
		entries.append(
			frappe._dict(
				{
					"voucher_type": "Payment Entry",
					"voucher_no": pe.name,
					"voucher_detail_no": None,
					"against_voucher_type": "Sales Order",
					"against_voucher": so.name,
					"account": pe.paid_from,
					"party_type": "Customer",
					"party": so.customer,
					"is_advance": "Yes",
					"dr_or_cr": "credit_in_account_currency",
					"unadjusted_amount": flt(pe.unallocated_amount),
					"allocated_amount": allocated,
					"precision": precision,
					"grand_total": order_total,
					"outstanding_amount": order_total,
				}
			)
		)
	if not entries:
		return

	from erpnext.accounts.utils import reconcile_against_document

	frappe.db.savepoint("link_proforma_advances")
	try:
		reconcile_against_document(entries)
	except Exception:
		frappe.db.rollback(save_point="link_proforma_advances")
		frappe.clear_last_message()
		frappe.log_error(f"Linking proforma {proforma} advances to {so.name}")
		frappe.msgprint(
			_("The advance on Proforma {0} could not be linked to this order automatically. "
			  "Accounts can still adjust it on the invoice with Get Advances Received.").format(proforma),
			indicator="orange",
		)
		return

	# the reconciliation wrote Advance Paid straight to the row
	so.advance_paid = frappe.db.get_value("Sales Order", so.name, "advance_paid")
	frappe.msgprint(
		_("Advance {0} from Proforma {1} linked to this order.").format(
			", ".join(e.voucher_no for e in entries), proforma
		),
		indicator="green",
		alert=True,
	)


def after_approval(doc, shipment):
	"""Submitting the order is its approval (2.5): the departments start on it
	and Accounts learns whether it ships under LUT or with IGST (1.3.3)."""
	start_readiness(doc, shipment)

	export_under = frappe.db.get_value("Export Shipment", shipment, "export_under")
	accounts_role = (
		frappe.db.get_single_value("Export Tracker Settings", "accounts_notification_role")
		or "Accounts User"
	)
	notify(
		role_users(accounts_role),
		"Sales Order",
		doc.name,
		_("Export order {0} ({1}) approved: shipping under {2}").format(
			doc.name, doc.customer_name, export_under or _("LUT / IGST not stated")
		),
		_("Export Shipment {0}. Plan the e-invoice and GST return for {1}.").format(
			shipment, export_under or _("the export type once it is confirmed")
		),
	)


def on_cancel(doc, method=None):
	"""Don't let a cancelled order strand an in-flight shipment."""
	if doc.get("custom_proforma_invoice"):
		update_ordered_qty(doc)

	if not doc.get("custom_is_export"):
		return

	shipments = frappe.get_all(
		"Export Shipment",
		filters={"sales_order": doc.name, "docstatus": ["<", 2]},
		fields=["name", "status"],
	)
	if not shipments:
		return

	live = [s for s in shipments if s.status != "Order Confirmed"]
	if live:
		frappe.throw(
			_("Export Shipment {0} is already at status {1}. Roll it back or delete it before "
			  "cancelling this Sales Order.").format(
				frappe.utils.get_link_to_form("Export Shipment", live[0].name), live[0].status
			)
		)

	for s in shipments:
		frappe.msgprint(
			_("Export Shipment {0} is still at Order Confirmed - delete it if this order is dead.").format(
				frappe.utils.get_link_to_form("Export Shipment", s.name)
			),
			indicator="orange",
		)
