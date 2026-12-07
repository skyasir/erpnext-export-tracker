"""A proforma can now be ordered in parts, the way a quotation can.

Orders raised before this carry the proforma on their header but not on their
rows, so each order row is matched to the proforma row it came from (same item,
in row order), and every proforma's Ordered Qty and status are worked out from
its submitted orders. The old single Sales Order field on the proforma is gone;
its column, and what was in it, stay.
"""

import frappe
from frappe.utils import flt

from erpnext_export_tracker.install import make_custom_fields


def execute():
	# patches run before after_migrate, so the order row's proforma link does
	# not exist yet unless this asks for it
	make_custom_fields()

	for proforma in frappe.get_all("Proforma", filters={"docstatus": 1}, pluck="name"):
		link_order_rows(proforma)
		update_proforma(proforma)


def link_order_rows(proforma):
	proforma_rows = frappe.get_all(
		"Proforma Item",
		filters={"parent": proforma, "parenttype": "Proforma"},
		fields=["name", "item_code"],
		order_by="idx",
	)
	orders = frappe.get_all(
		"Sales Order",
		filters={"custom_proforma_invoice": proforma, "docstatus": ["<", 2]},
		pluck="name",
		order_by="creation",
	)
	for order in orders:
		free = list(proforma_rows)
		for row in frappe.get_all(
			"Sales Order Item",
			filters={"parent": order, "parenttype": "Sales Order"},
			fields=["name", "item_code", "custom_proforma_item"],
			order_by="idx",
		):
			if row.custom_proforma_item:
				continue
			match = next((p for p in free if p.item_code == row.item_code), None)
			if not match:
				continue
			free.remove(match)
			frappe.db.set_value("Sales Order Item", row.name, "custom_proforma_item", match.name,
			                    update_modified=False)


def update_proforma(proforma):
	ordered = dict(
		frappe.db.sql(
			"""
			select soi.custom_proforma_item, sum(soi.stock_qty)
			from `tabSales Order Item` soi
			inner join `tabProforma Item` pi on pi.name = soi.custom_proforma_item
			where pi.parent = %s and soi.docstatus = 1
			group by soi.custom_proforma_item
			""",
			proforma,
		)
	)
	for row in frappe.get_all("Proforma Item", filters={"parent": proforma}, pluck="name"):
		frappe.db.set_value("Proforma Item", row, "ordered_qty", flt(ordered.get(row)),
		                    update_modified=False)

	doc = frappe.get_doc("Proforma", proforma)
	doc.set_status(update=True)
