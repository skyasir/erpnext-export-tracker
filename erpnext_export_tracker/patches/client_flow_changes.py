"""Carry existing shipments over to the revised export flow.

Options the client asked to drop would otherwise fail the select check on the
next save of an in-flight shipment, and values that moved to another field or
table would silently disappear from the form. Each step only touches rows that
still hold the old value, so running it twice changes nothing.
"""

import json

import frappe

from erpnext_export_tracker.install import BL_APPROVAL_STATES

SHIPMENT = "Export Shipment"
CCVO_TYPE = "CCVO (Nigeria)"
CCVO_DOCUMENT = "Combined Certificate of Value and Origin (CCVO)"
EXAMINATION_REPORT = "Examination Report"
BL_CARD = "Export BL Approval Pending"


def execute():
	if not frappe.db.table_exists(SHIPMENT):
		return

	# runs post-model-sync, so the new fields and the brokers table already exist
	if not frappe.db.has_column(SHIPMENT, "client_confirmation"):
		return

	# "Client Approved" is no longer an inspection status; the draft
	# report it approved is the step it stood on
	set_where("inspection_status", "Client Approved", "Draft Report")

	# three BL types; the old combined option was the seaway bill
	set_where("bl_type", "Seaway Bill of Lading (Telex BL)", "Seaway BL")

	# the acknowledgement tick becomes a Yes on the confirmation
	frappe.db.sql(
		"""update `tabExport Shipment` set client_confirmation = 'Yes'
		where client_acknowledged = 1 and ifnull(client_confirmation, '') = ''"""
	)

	for name in frappe.get_all(SHIPMENT, filters={"coo_type": CCVO_TYPE}, pluck="name"):
		move_ccvo(name)

	for name in frappe.get_all(
		SHIPMENT, filters={"examination_report": ["is", "set"]}, pluck="name"
	):
		move_examination_report(name)

	for row in frappe.get_all(
		SHIPMENT, filters={"customs_broker_name": ["is", "set"]}, fields=["name", "customs_broker_name"]
	):
		move_broker(row.name, row.customs_broker_name)

	if frappe.db.table_exists("Export Country Profile"):
		frappe.db.sql(
			"""update `tabExport Country Profile` set coo_type = 'Not Applicable'
			where coo_type = %s""",
			CCVO_TYPE,
		)

	if frappe.db.exists("Number Card", BL_CARD):
		frappe.db.set_value(
			"Number Card",
			BL_CARD,
			"filters_json",
			json.dumps(
				[
					[SHIPMENT, "status", "in", BL_APPROVAL_STATES],
					[SHIPMENT, "bl_client_approved_on", "is", "not set"],
				]
			),
		)

	frappe.db.commit()


def set_where(fieldname, old, new):
	frappe.db.sql(
		f"update `tabExport Shipment` set `{fieldname}` = %s where `{fieldname}` = %s", (new, old)
	)


def next_idx(parent, parentfield):
	return (
		frappe.db.sql(
			"""select ifnull(max(idx), 0) from `tabExport Document Item`
			where parenttype = %s and parent = %s and parentfield = %s""",
			(SHIPMENT, parent, parentfield),
		)[0][0]
		+ 1
	)


def add_document_row(parent, parentfield, stage, values):
	row = frappe.new_doc("Export Document Item")
	row.update(values)
	row.update(
		{
			"parent": parent,
			"parenttype": SHIPMENT,
			"parentfield": parentfield,
			"stage": stage,
			"idx": next_idx(parent, parentfield),
		}
	)
	row.db_insert()


def find_row(parent, parentfield, document_name):
	return frappe.db.get_value(
		"Export Document Item",
		{
			"parenttype": SHIPMENT,
			"parent": parent,
			"parentfield": parentfield,
			"document_name": ["like", f"%{document_name}%"],
		},
		["name", "document_no", "attachment"],
		as_dict=True,
	)


def move_ccvo(name):
	"""6.2.1 -- the CCVO number, date and copy become the CCVO checklist row."""
	coo = frappe.db.get_value(
		SHIPMENT, name, ["coo_no", "coo_date", "coo_attachment"], as_dict=True
	)
	row = find_row(name, "post_shipment_documents", "CCVO")
	if row:
		updates = {}
		if coo.coo_no and not row.document_no:
			updates.update(document_no=coo.coo_no, document_date=coo.coo_date, prepared=1)
		if coo.coo_attachment and not row.attachment:
			updates["attachment"] = coo.coo_attachment
		if updates:
			frappe.db.set_value("Export Document Item", row.name, updates, update_modified=False)
	else:
		add_document_row(
			name,
			"post_shipment_documents",
			"Post-Shipment",
			{
				"document_name": CCVO_DOCUMENT,
				"is_required": 1,
				"responsibility": "Consultant",
				"document_no": coo.coo_no,
				"document_date": coo.coo_date,
				"attachment": coo.coo_attachment,
				"prepared": 1 if coo.coo_no else 0,
			},
		)

	# the COO fields described the CCVO; they no longer describe anything
	frappe.db.set_value(
		SHIPMENT,
		name,
		{"coo_type": "Not Applicable", "coo_no": None, "coo_date": None, "coo_attachment": None},
		update_modified=False,
	)


def move_examination_report(name):
	"""5.3.1 -- the examination report is a pre-shipment checklist row."""
	url = frappe.db.get_value(SHIPMENT, name, "examination_report")
	row = find_row(name, "pre_shipment_documents", EXAMINATION_REPORT)
	if row:
		if not row.attachment:
			frappe.db.set_value(
				"Export Document Item", row.name, {"attachment": url, "prepared": 1},
				update_modified=False,
			)
	else:
		add_document_row(
			name,
			"pre_shipment_documents",
			"Pre-Shipment",
			{
				"document_name": EXAMINATION_REPORT,
				"is_required": 1,
				"responsibility": "CHA",
				"attachment": url,
				"prepared": 1,
			},
		)


def move_broker(name, broker):
	"""5.4.2 -- the single broker becomes the first row of the brokers table."""
	if frappe.db.exists(
		"Export Customs Broker", {"parenttype": SHIPMENT, "parent": name}
	):
		return
	row = frappe.new_doc("Export Customs Broker")
	row.update(
		{
			"broker_name": broker,
			"parent": name,
			"parenttype": SHIPMENT,
			"parentfield": "customs_brokers",
			"idx": 1,
		}
	)
	row.db_insert()
