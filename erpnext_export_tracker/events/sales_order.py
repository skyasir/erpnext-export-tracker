import frappe
from frappe import _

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
)


def before_insert(doc, method=None):
	"""An order from a proforma waits for the advance its payment terms ask
	for, however the order is raised. An amendment is the same order again."""
	if doc.get("custom_proforma_invoice") and not doc.amended_from:
		check_advance_received(doc.custom_proforma_invoice)


def after_insert(doc, method=None):
	"""Write the order back onto the proforma it came from.

	The link is set here rather than in the mapper because the order has no name
	until it is saved, and both sides need to point at each other for the
	proforma's later edits to find their way across.
	"""
	pi = doc.get("custom_proforma_invoice")
	if not pi or frappe.db.get_value("Proforma", pi, "sales_order"):
		return

	# written straight to the row rather than through the document: the proforma
	# is submitted by now, and its status is derived from this link, so both move
	# together
	frappe.db.set_value(
		"Proforma", pi,
		{"sales_order": doc.name, "status": "Ordered"},
		update_modified=False,
	)


def on_submit(doc, method=None):
	"""Tick Is Export on a Sales Order and submitting it opens the shipment."""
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
