"""Carry existing data into the layout the export team's queries asked for.

- A freight quote gives a count per container size instead of one size and a
  number: the old pair becomes the count for that size, LCL the LCL tick.
- A quote no longer carries the actual sailing dates; the shipment keeps
  them under Container Booking, so a date only the quote had moves across.
- The E-Seal number is kept per container: a number typed once for the
  shipment moves onto the container it was typed for, or the only one.
- The proforma no longer has "Is Export With Payment of GST".
- A shipment's blank carriage fields are filled from its proforma.
- The workflow lets the export desk run the closure, and skips Confirm
  Payment Received on 100% advance.

The old columns are read only if they are still there, so the patch is safe
on a site that never had them.
"""

import frappe
from frappe.utils import cint

from erpnext_export_tracker.export_tracker.doctype.export_shipment.export_shipment import (
	quote_containers,
)
from erpnext_export_tracker.install import WORKFLOW_NAME, add_workflow_rows

QUOTE = "Export CHA Quote"
SHIPMENT = "Export Shipment"
SIZE_FIELD = {
	"20 FEET": "containers_20ft",
	"32 FEET": "containers_32ft",
	"40 FEET": "containers_40ft",
	"40 HC": "containers_40hc",
}
CARRIAGE = ("shipment_type", "port_of_loading", "incoterm", "terms_of_payment")


def execute():
	quote_container_counts()
	quote_sailing_dates()
	eseal_onto_containers()
	drop_proforma_gst_flag()
	carriage_from_proforma()
	workflow_closure()


def quote_container_counts():
	if frappe.db.has_column(QUOTE, "container_size"):
		rows = frappe.db.sql(
			f"""select name, container_size, no_of_containers from `tab{QUOTE}`
			where ifnull(container_size, '') != '' and ifnull(is_lcl, 0) = 0
			  and ifnull(containers_20ft, 0) + ifnull(containers_32ft, 0)
			    + ifnull(containers_40ft, 0) + ifnull(containers_40hc, 0) = 0""",
			as_dict=True,
		)
		for row in rows:
			if row.container_size == "LCL":
				frappe.db.set_value(QUOTE, row.name, "is_lcl", 1, update_modified=False)
			elif row.container_size in SIZE_FIELD:
				frappe.db.set_value(
					QUOTE, row.name, SIZE_FIELD[row.container_size],
					max(cint(row.no_of_containers), 1), update_modified=False,
				)

	for row in frappe.get_all(QUOTE, fields=["name", "is_lcl", "lcl_cbm", "lcl_weight",
	                                         *SIZE_FIELD.values()]):
		frappe.db.set_value(QUOTE, row.name, "containers", quote_containers(row),
		                    update_modified=False)


def quote_sailing_dates():
	if not frappe.db.has_column(QUOTE, "atd"):
		return
	for field in ("atd", "ata"):
		frappe.db.sql(
			f"""update `tab{SHIPMENT}` s
			join `tab{QUOTE}` q on q.parent = s.name and q.parenttype = %(parent)s
			  and q.is_selected = 1
			set s.{field} = q.{field}
			where s.{field} is null and q.{field} is not null""",
			{"parent": SHIPMENT},
		)


def eseal_onto_containers():
	if not frappe.db.has_column(SHIPMENT, "e_seal_no"):
		return
	has_container_no = frappe.db.has_column(SHIPMENT, "e_seal_container_no")
	shipments = frappe.db.sql(
		f"""select name, e_seal_no{", e_seal_container_no" if has_container_no else ""}
		from `tab{SHIPMENT}` where ifnull(e_seal_no, '') != ''""",
		as_dict=True,
	)
	for ship in shipments:
		boxes = frappe.get_all(
			"Export Container",
			filters={"parent": ship.name, "parenttype": SHIPMENT,
			         "container_size": ["not in", ["LCL", "Other"]]},
			fields=["name", "container_no", "rfid_seal_no"],
		)
		target = [b for b in boxes if ship.get("e_seal_container_no")
		          and b.container_no == ship.e_seal_container_no]
		if not target and len(boxes) == 1:
			target = boxes
		for box in target:
			if not box.rfid_seal_no:
				frappe.db.set_value("Export Container", box.name, "rfid_seal_no", ship.e_seal_no,
				                    update_modified=False)


def drop_proforma_gst_flag():
	for name in frappe.get_all("Custom Field", filters={"dt": "Proforma",
	                                                    "fieldname": "is_export_with_gst"},
	                           pluck="name"):
		frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)
	frappe.clear_cache(doctype="Proforma")


def carriage_from_proforma():
	for field in CARRIAGE:
		frappe.db.sql(
			f"""update `tab{SHIPMENT}` s
			join `tabSales Order` so on so.name = s.sales_order
			join `tabProforma` pi on pi.name = so.custom_proforma_invoice
			set s.{field} = pi.{field}
			where s.docstatus < 2 and ifnull(s.{field}, '') = '' and ifnull(pi.{field}, '') != ''"""
		)


def workflow_closure():
	if not frappe.db.exists("Workflow", WORKFLOW_NAME):
		return
	wf = frappe.get_doc("Workflow", WORKFLOW_NAME)
	add_workflow_rows(wf)
	for state in {t.next_state for t in wf.transitions}:
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state}).insert(
				ignore_permissions=True
			)
	wf.save(ignore_permissions=True)
