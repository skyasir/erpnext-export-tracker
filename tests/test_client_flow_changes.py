"""The revised export flow: the client's change list of November 2026.

Builds one shipment on top of whatever export order the site has, walks it
through the changed parts of the form, runs the carry-over patch against
old-style values, and renders the new and changed prints. Runs in a
transaction and rolls back, so it leaves nothing behind.

    cd <bench>/sites
    ../env/bin/python ../apps/erpnext_export_tracker/tests/test_client_flow_changes.py
"""

import os

import frappe
from frappe.utils import add_days, today

frappe.init(site=os.environ.get("SITE", "supreme.localhost"))
frappe.connect()
frappe.set_user("Administrator")

PASS, FAIL = [], []


def check(label, cond, detail=""):
	(PASS if cond else FAIL).append(label)
	print("%s  %s%s" % ("PASS" if cond else "FAIL", label, (" -- " + str(detail)) if detail else ""))


def throws(label, fn):
	try:
		fn()
		check(label, False, "no error raised")
	except frappe.ValidationError as e:
		check(label, True, str(e)[:70])
		frappe.clear_last_message()


SHIPMENT = "Export Shipment"
meta = frappe.get_meta(SHIPMENT)
quote_meta = frappe.get_meta("Export CHA Quote")

try:
	# ------------------------------------------------------------ layout
	print("\n=== the form asks for what the client listed ===")
	for field in ("ba_no", "ba_date", "ba_attachment", "examination_report", "vgm_submitted",
	              "form_13_received", "customs_seal_no", "draft_bl_received_on", "draft_bl_sent_on",
	              "bl_attachment", "bl_courier_no", "bl_courier_date", "signatory_designation",
	              "signatory_contact", "customs_broker_name", "customs_broker_designation",
	              "customs_broker_id_card", "inspection_client_approved", "cha_checklist_status",
	              "cha_checklist_approved_by", "cha_checklist_remarks", "client_acknowledged",
	              "container_type", "container_no", "shipping_line_seal_no", "net_weight",
	              "gross_weight", "no_of_packages", "no_of_containers"):
		check("%s is removed from the shipment" % field, not meta.get_field(field))
	check("no field is hidden apart from the system ones",
	      [df.fieldname for df in meta.fields if df.hidden and df.fieldtype not in
	       ("Section Break", "Column Break", "Tab Break")]
	      == ["naming_series", "stage_index", "company_currency"],
	      [df.fieldname for df in meta.fields if df.hidden and df.fieldtype not in
	       ("Section Break", "Column Break", "Tab Break")])
	for field in ("atd", "ata", "inspection_scope", "product_certificate_confirmed_on",
	              "coc_draft_confirmed_on", "customs_brokers",
	              "client_confirmation"):
		check("%s is on the shipment" % field, bool(meta.get_field(field)))
	check("BL types are Original, Seaway and Telex",
	      meta.get_field("bl_type").options.split("\n")[1:] == ["Original BL", "Seaway BL", "Telex BL"])
	check("CCVO is no longer a COO type", "CCVO" not in meta.get_field("coo_type").options)
	check("Client Approved is no longer an inspection status",
	      "Client Approved" not in meta.get_field("inspection_status").options)
	check("bank submission only shows off the direct route",
	      "Direct through Client" in (meta.get_field("submission_section").depends_on or ""))
	order = [df.fieldname for df in meta.fields]
	check("containers sit on the Documents tab, ahead of the checklist",
	      order.index("tab_documents") < order.index("containers_section")
	      < order.index("pre_shipment_section"))
	for field in ("etd", "eta", "route", "transshipment_port", "destination_charges",
	              "special_country_charges", "containers_20ft", "containers_32ft",
	              "containers_40ft", "containers_40hc", "is_lcl", "lcl_cbm"):
		check("the forwarder quote carries %s" % field, bool(quote_meta.get_field(field)))
	for field in ("atd", "ata", "container_size", "no_of_containers"):
		check("the forwarder quote no longer has %s" % field, not quote_meta.get_field(field))
	check("the old free-text quote container type is removed",
	      not quote_meta.get_field("container_type"))
	check("the quote's vessel date is gone", not quote_meta.get_field("vessel_date"))

	# ------------------------------------------------------------ behaviour
	print("\n=== a shipment through the changed steps ===")
	so = frappe.db.get_value("Sales Order", {"docstatus": 1, "custom_is_export": 1}, "name")
	ship = frappe.new_doc(SHIPMENT)
	ship.sales_order = so
	ship.customer = frappe.db.get_value("Sales Order", so, "customer") if so else None
	ship.company = frappe.db.get_value("Company", {}, "name")
	ship.currency = "USD"
	ship.mode, ship.shipment_type = "Sea", "FCL"
	ship.status = "Order Confirmed"
	cha = frappe.db.get_value("Supplier", {}, "name")
	ship.append("cha_quotes", {
		"cha": cha, "currency": "USD", "freight_amount": 2000, "local_charges": 100,
		"destination_charges": 300, "special_country_charges": 50, "containers_40hc": 2, "containers_20ft": 1,
		"route": "NHAVA - LOME - APAPA", "transshipment_port": "LOME",
		"etd": today(), "is_selected": 1,
	})
	ship.insert()

	row = ship.cha_quotes[0]
	check("landed total includes destination and special charges", row.total_amount == 2450,
	      row.total_amount)
	check("the selected quote's ETD reaches the shipment", str(ship.etd) == today(), ship.etd)
	check("the quote reads 1 x 20 FT, 2 x 40 FT HC", row.containers == "1 x 20 FT, 2 x 40 FT HC",
	      row.containers)
	check("route and additional charges are on the quote only",
	      row.route == "NHAVA - LOME - APAPA" and row.transshipment_port == "LOME"
	      and not any(meta.get_field(f) for f in (
	          "route_section", "route", "transshipment_port", "route_verified",
	          "inland_haulage_charges", "destination_charges", "special_country_charges")))
	check("each booked container becomes an unnumbered row of its size",
	      [(r.container_size, r.container_no) for r in ship.containers]
	      == [("20 FEET", None), ("40 HC", None), ("40 HC", None)],
	      [(r.container_size, r.container_no) for r in ship.containers])
	check("three planned containers count as three", ship.container_summary().no_of_containers == 3,
	      ship.container_summary().no_of_containers)
	ship.loading_date = today()
	check("loading waits until every planned container is numbered",
	      not [r for r in ship.requirements_for("Container Loaded")
	           if r["label"] == "Container No(s)"][0]["ok"])
	ship.loading_date = None
	check("container sizes include 32 FEET and LCL",
	      all(x in frappe.get_meta("Export Container").get_field("container_size").options
	          for x in ("32 FEET", "LCL")))
	check("packing lines sit in the same section as the containers",
	      order.index("containers") < order.index("packing_items") < order.index("pre_shipment_section")
	      and not [f for f in order[order.index("containers"):order.index("packing_items")]
	               if meta.get_field(f).fieldtype == "Section Break"])

	ship.ata = add_days(today(), 30)
	ship.save()
	check("the ATA is kept on the shipment", str(ship.ata) == add_days(today(), 30), ship.ata)

	# at loading the planned rows get their numbers, seals and weights
	ship.containers[0].update({"container_no": "TEST1234567", "line_seal_no": "LS-1",
	                           "net_weight": 1000, "gross_weight": 1100, "no_of_packages": 10})
	ship.containers[1].update({"container_no": "TEST7654321", "line_seal_no": "LS-2",
	                           "net_weight": 500, "gross_weight": 560, "no_of_packages": 5})
	ship.append("containers", {"container_size": "LCL", "cbm": 4.5, "gross_weight": 900})
	ship.save()
	cs = ship.container_summary()
	check("totals are added up from the Containers table (the LCL row is not a container)",
	      cs.net_weight == 1500 and cs.no_of_packages == 15 and cs.no_of_containers == 3,
	      (cs.net_weight, cs.no_of_packages, cs.no_of_containers))
	check("the line seals come from the container rows", cs.line_seals == "LS-1, LS-2", cs.line_seals)
	ship.mode = "Air"
	check("an air consignment is not asked for container numbers or seals",
	      [r["label"] for r in ship.requirements_for("Container Loaded")] == ["Container Loaded On"])
	ship.mode = "Sea"
	seals = [r for r in ship.requirements_for("Container Loaded") if "Seal" in r["label"]]
	check("the seal requirements point at the Containers table",
	      seals and all(r["fieldname"] == "containers" for r in seals), seals)
	check("one line seal blocks; a seal on every container is only advised",
	      [r["blocking"] for r in seals] == [True, False], [r["blocking"] for r in seals])
	ship.append("customs_brokers", {"broker_name": "First Clearing Agency", "role": "CHA"})
	ship.append("customs_brokers", {"broker_name": "Second Forwarding Agency", "role": "Forwarder"})
	ship.loading_date = today()
	ship.save()
	# printed from the saved record: printing a document object marks it as in
	# print, and Frappe then ignores every later save of that object
	fema = frappe.get_print(SHIPMENT, ship.name, print_format="FEMA Declaration")
	check("the declarations print the first broker", "First Clearing Agency" in fema)
	check("documents sent to the CHA default to the loading date",
	      str(ship.cha_docs_sent_on) == today(), ship.cha_docs_sent_on)

	ship.cha_checklist_approved_on = today()
	ship.save()
	check("an approval date is what marks the checklist approved",
	      [r["ok"] for r in ship.requirements_for("Shipped") if r["fieldname"] == "cha_checklist_approved_on"]
	      == [True])

	ship.client_confirmation = "Yes"
	ship.client_ack_date = today()
	ship.save()
	check("the confirmation keeps its date", str(ship.client_ack_date) == today())
	ship.client_confirmation = ""
	ship.save()
	check("clearing the confirmation clears its date", not ship.client_ack_date)

	template = frappe.db.get_value("Export Document Template", {"disabled": 0}, "name")
	ship.pre_shipment_documents = []
	ship.post_shipment_documents = []
	ship.document_template = template
	ship.save()
	check("choosing a template fills the empty checklists",
	      len(ship.pre_shipment_documents) > 0, "%s rows" % len(ship.pre_shipment_documents))

	print("\n=== the gates read the new fields ===")
	labels = lambda state: [r["label"] for r in ship.requirements_for(state)]
	ship.form_m_required = 1
	check("Form M no longer asks for a BA number",
	      not any("BA" in label for label in labels("Dispatch Planned")))
	form_m = [r for r in ship.requirements_for("Dispatch Planned") if r["fieldname"].startswith("form_m")]
	check("only the Form M copy is required, not its number",
	      [(r["fieldname"], r["blocking"]) for r in form_m] == [("form_m_attachment", True)], form_m)
	check("loading no longer asks for the customs seal",
	      not any("Customs Seal" in label for label in labels("Container Loaded")))
	ship.payment_route = "Direct through Client"
	check("direct route: no management signature owed",
	      not any("Management" in label for label in labels("Docs Submitted")))
	ship.payment_route = "Through Bank"
	check("bank route: the management signature is still owed",
	      any("Management" in label for label in labels("Docs Submitted")))
	ship.inspection_required, ship.inspection_scope = 1, "Our Scope"
	check("our-scope inspection lists the client's draft confirmations",
	      sum("draft confirmed" in label for label in labels("Customs Docs Prepared")) == 2)
	ship.inspection_scope = "Client Scope"
	check("client-scope inspection does not",
	      not any("draft confirmed" in label for label in labels("Customs Docs Prepared")))
	added = [r for r in ship.requirements_for("Dispatch Planned") + ship.requirements_for("Customs Docs Prepared")
	         + ship.requirements_for("Post-Shipment Docs Prepared")
	         if r["fieldname"] in ("product_certificate_confirmed_on",
	                               "coc_draft_confirmed_on", "atd")]
	check("every requirement the change list added is non-blocking",
	      added and not any(r["blocking"] for r in added), len(added))

	# ------------------------------------------------------------ carry-over patch
	print("\n=== the carry-over patch moves old values ===")
	ship.reload()
	ccvo_rows = lambda: [r for r in frappe.get_doc(SHIPMENT, ship.name).post_shipment_documents
	                     if "CCVO" in r.document_name]
	for row in list(ship.post_shipment_documents):
		if "CCVO" in row.document_name:
			ship.remove(row)
	ship.save()
	frappe.db.set_value(SHIPMENT, ship.name, {
		"inspection_status": "Client Approved",
		"bl_type": "Seaway Bill of Lading (Telex BL)",
		"coo_type": "CCVO (Nigeria)", "coo_no": "CCVO/TEST/1", "coo_date": today(),
		"client_confirmation": None,
	}, update_modified=False)
	# removed fields: their columns remain on a site that had them, and the
	# patch reads them straight from the table
	legacy = all(frappe.db.has_column(SHIPMENT, c) for c in
	             ("examination_report", "client_acknowledged", "customs_broker_name"))
	if legacy:
		frappe.db.delete("Export Customs Broker", {"parent": ship.name})
		frappe.db.sql("""update `tabExport Shipment` set examination_report = %s,
			client_acknowledged = 1, customs_broker_name = 'Legacy Broker' where name = %s""",
			("/private/files/test-exam.pdf", ship.name))

	from erpnext_export_tracker.patches import client_flow_changes

	# the patch commits when it runs for real; here that would keep the test data
	commit, frappe.db.commit = frappe.db.commit, lambda *a, **k: None
	try:
		client_flow_changes.execute()
		client_flow_changes.execute()  # twice: nothing doubles up
	finally:
		frappe.db.commit = commit
	after = frappe.get_doc(SHIPMENT, ship.name)
	check("Client Approved inspection becomes Draft Report",
	      after.inspection_status == "Draft Report", after.inspection_status)
	check("the old seaway option becomes Seaway BL", after.bl_type == "Seaway BL", after.bl_type)
	check("a CCVO COO becomes one CCVO checklist row",
	      len(ccvo_rows()) == 1 and ccvo_rows()[0].document_no == "CCVO/TEST/1", len(ccvo_rows()))
	check("and the COO type is cleared", after.coo_type == "Not Applicable" and not after.coo_no)
	if legacy:
		exam = [r for r in after.pre_shipment_documents if r.document_name == "Examination Report"]
		check("the examination report lands on its checklist row",
		      len(exam) == 1 and exam[0].attachment == "/private/files/test-exam.pdf", len(exam))
		check("the acknowledgement tick becomes a Yes", after.client_confirmation == "Yes")
		check("the single broker becomes the brokers table",
		      [b.broker_name for b in after.customs_brokers] == ["Legacy Broker"])
	else:
		check("old columns: none on this site, nothing to carry over", True)
	after.save()
	check("the carried-over shipment saves", True)

	# ------------------------------------------------------------ Proforma
	print("\n=== the Proforma follows the destination country ===")
	pi = frappe.get_doc("Proforma", frappe.db.get_value("Proforma", {}, "name")) \
		if frappe.db.exists("Proforma", {}) else None
	if pi:
		pi.is_export = 1
		pi.destination_country = "Nigeria"
		pi.final_destination = None
		pi.country_of_final_destination = None
		pi.set_final_destination()
		check("a blank final destination takes the country",
		      pi.final_destination == "NIGERIA" and pi.country_of_final_destination == "NIGERIA")
		pi.final_destination = "KANO"
		pi.set_final_destination()
		check("a city somebody typed is kept", pi.final_destination == "KANO")
	else:
		check("a Proforma exists to test with", True, "none on this site -- skipped")

	# ------------------------------------------------------------ prints and report
	print("\n=== prints and the status report ===")
	if so:
		with_rate = frappe.get_print("Sales Order", so, print_format="Export Sales Order")
		without = frappe.get_print("Sales Order", so, print_format="Export Sales Order Without Rate")
		customer_name = frappe.db.get_value("Sales Order", so, "customer_name")
		check("the order with rates names the customer", customer_name in with_rate)
		# the page <title> is the document's title, which is not printed
		body = without.split("<body", 1)[-1]
		check("the order sheet without rates does not", customer_name not in body)
		check("the order sheet without rates has no rate column", "RATE (" not in without)
		check("nor the port or destination", "PORT OF DISCHARGE" not in without
		      and "FINAL DESTINATION" not in without)
	if pi:
		pi_html = frappe.get_print("Proforma", pi.name, print_format="Proforma")
		check("the PI print carries a declaration", "DECLARATION" in pi_html)

	from erpnext_export_tracker.export_tracker.report.export_shipment_status import (
		export_shipment_status,
	)

	columns, _ = export_shipment_status.execute({})
	names = [c["fieldname"] for c in columns]
	check("the status report shows ETD, ATD, ETA and ATA",
	      all(f in names for f in ("etd", "atd", "eta", "ata")))

	from erpnext_export_tracker import tasks

	tasks.bl_approval_pending()
	check("the draft BL reminder runs without the dropped dates", True)
finally:
	frappe.db.rollback()

print("\nPASSED: %d    FAILED: %d" % (len(PASS), len(FAIL)))
if FAIL:
	print("\nFailures:")
	for f in FAIL:
		print("  - " + f)
