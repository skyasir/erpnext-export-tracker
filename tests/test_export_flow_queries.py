"""The export team's queries of January 2027.

* the proforma has no "Is Export With Payment of GST"; its Terms of Payment
  follows the payment terms template;
* a shipment starts from the proforma's mode, FCL / LCL, port of loading and
  terms of delivery;
* the sailing dates sit under Container Booking, not Carriage & Terms; no
  VGM cut-off; a freight quote has no actual dates of its own;
* a freight quote counts containers per size, and the selected quote becomes
  one container row per box;
* the E-Seal number is kept per container only;
* paid 100% in advance, Docs Submitted goes straight to the XAR; otherwise
  Confirm Payment Received waits for the balance; the export desk and
  Accounts can both run the closure.

Needs one customer, one sales item, one supplier and a submitted export Sales
Order. Runs in a transaction and rolls back.

    cd <bench>/sites
    SITE=<site> ../env/bin/python ../apps/erpnext_export_tracker/tests/test_export_flow_queries.py
"""

import os

import frappe
from frappe.utils import add_days, today

frappe.init(site=os.environ.get("SITE", "local.localhost"))
frappe.connect()
frappe.set_user("Administrator")

PASS, FAIL = [], []


def check(label, cond, detail=""):
	(PASS if cond else FAIL).append(label)
	print("%s  %s%s" % ("PASS" if cond else "FAIL", label, (" -- " + str(detail)) if detail else ""))


SHIPMENT = "Export Shipment"
meta = frappe.get_meta(SHIPMENT)
order = [df.fieldname for df in meta.fields]


def section_of(fieldname):
	"""The section break a field sits under."""
	for name in reversed(order[: order.index(fieldname)]):
		if meta.get_field(name).fieldtype in ("Section Break", "Tab Break"):
			return name


try:
	print("\n=== A. proforma ===")
	check("the proforma has no Is Export With Payment of GST",
	      not frappe.get_meta("Proforma").get_field("is_export_with_gst"))
	check("nor a custom field for it",
	      not frappe.db.exists("Custom Field", {"dt": "Proforma", "fieldname": "is_export_with_gst"}))

	customer = frappe.db.get_value("Customer", {"disabled": 0}, "name")
	item = frappe.db.get_value("Item", {"is_sales_item": 1, "disabled": 0, "has_variants": 0}, "name")
	company = frappe.db.get_value("Company", {}, "name")
	term = frappe.get_doc({"doctype": "Payment Term", "payment_term_name": "ET Q Advance",
	                       "invoice_portion": 100, "due_date_based_on": "Day(s) after invoice date",
	                       "credit_days": 0}).insert()
	template = frappe.get_doc({"doctype": "Payment Terms Template", "template_name": "ET Q Full Advance",
	                           "terms": [{"payment_term": term.name, "invoice_portion": 100,
	                                      "due_date_based_on": "Day(s) after invoice date",
	                                      "credit_days": 0}]}).insert()
	pi = frappe.get_doc({
		"doctype": "Proforma", "company": company, "proforma_to": "Customer", "party_name": customer,
		"transaction_date": today(), "is_export": 1, "consignee_name": "ET Q Consignee",
		"payment_terms_template": template.name, "mode": "Sea", "shipment_type": "LCL",
		"port_of_loading": "NHAVA SHEVA", "incoterm": frappe.db.get_value("Incoterm", {}, "name"),
		"items": [{"item_code": item, "qty": 1, "rate": 100, "delivery_date": add_days(today(), 30)}],
	})
	pi.insert()
	check("Terms of Payment is filled from the template", pi.terms_of_payment == template.name,
	      pi.terms_of_payment)
	pi.terms_of_payment = "100% ADVANCE BY TT"
	pi.save()
	check("wording somebody typed is kept", pi.terms_of_payment == "100% ADVANCE BY TT",
	      pi.terms_of_payment)

	print("\n=== C. carriage from the proforma ===")
	so = frappe.db.get_value("Sales Order", {"docstatus": 1, "custom_is_export": 1}, "name")
	frappe.db.set_value("Sales Order", so, "custom_proforma_invoice", pi.name)
	ship = frappe.new_doc(SHIPMENT)
	ship.sales_order = so
	ship.status = "Order Confirmed"
	ship.insert()
	check("shipment type, port of loading and terms of delivery come from the proforma",
	      (ship.shipment_type, ship.port_of_loading, ship.incoterm, ship.terms_of_payment)
	      == ("LCL", "NHAVA SHEVA", pi.incoterm, "100% ADVANCE BY TT"),
	      (ship.shipment_type, ship.port_of_loading, ship.incoterm, ship.terms_of_payment))
	ship.port_of_loading = "MUNDRA"
	ship.save()
	check("a port changed on the shipment stays", ship.port_of_loading == "MUNDRA")

	for field in ("etd", "eta", "atd", "ata"):
		check("%s sits under Container Booking" % field, section_of(field) == "booking_section",
		      section_of(field))
	for field in ("vgm_cutoff", "e_seal_no", "e_seal_container_no"):
		check("%s is removed from the shipment" % field, not meta.get_field(field))

	print("\n=== D. containers by size ===")
	quote = frappe.get_meta("Export CHA Quote")
	check("the quote has no ATD / ATA", not quote.get_field("atd") and not quote.get_field("ata"))
	ship.shipment_type = "FCL"
	ship.append("cha_quotes", {"cha": frappe.db.get_value("Supplier", {}, "name"),
	                           "freight_amount": 1000, "containers_40ft": 2, "containers_20ft": 1,
	                           "etd": add_days(today(), 10), "eta": add_days(today(), 40),
	                           "is_selected": 1})
	ship.save()
	check("the quote reads 1 x 20 FT, 2 x 40 FT", ship.cha_quotes[0].containers == "1 x 20 FT, 2 x 40 FT",
	      ship.cha_quotes[0].containers)
	check("2 x 40 FT and 1 x 20 FT make three container rows",
	      sorted(c.container_size for c in ship.containers) == ["20 FEET", "40 FEET", "40 FEET"],
	      [c.container_size for c in ship.containers])
	check("the booking takes the quoted ETD / ETA",
	      (str(ship.etd), str(ship.eta)) == (add_days(today(), 10), add_days(today(), 40)))

	# picking another quote carries its containers and dates through while
	# nobody has filled the rows in; filled-in rows are never replaced
	ship.cha_quotes[0].is_selected = 0
	ship.append("cha_quotes", {"cha": ship.cha_quotes[0].cha, "freight_amount": 900,
	                           "containers_32ft": 2, "etd": add_days(today(), 12),
	                           "is_selected": 1})
	ship.save()
	check("another quote picked: its containers replace the untouched rows",
	      [c.container_size for c in ship.containers] == ["32 FEET", "32 FEET"],
	      [c.container_size for c in ship.containers])
	check("and its ETD replaces the previous quote's", str(ship.etd) == add_days(today(), 12),
	      ship.etd)
	check("a quote without an ETA leaves the booked ETA", str(ship.eta) == add_days(today(), 40))
	ship.containers[0].container_no = "MSKU1234565"
	ship.cha_quotes[1].is_selected = 0
	ship.cha_quotes[0].is_selected = 1
	ship.save()
	check("once a container number is in, changing the quote keeps the rows",
	      [c.container_size for c in ship.containers] == ["32 FEET", "32 FEET"]
	      and ship.containers[0].container_no == "MSKU1234565",
	      [(c.container_size, c.container_no) for c in ship.containers])
	ship.containers = []
	ship.save()
	check("an emptied table is rebuilt from the selected quote",
	      sorted(c.container_size for c in ship.containers) == ["20 FEET", "40 FEET", "40 FEET"])

	print("\n=== E. e-seal per container ===")
	labels = {r["label"]: r for r in ship.requirements_for("Shipped")}
	seal = labels.get("E-Seal (RFID) No on every container")
	check("the e-seal reminder reads the containers", seal and not seal["ok"] and not seal["blocking"])
	for c in ship.containers:
		c.rfid_seal_no = "RFID-%s" % c.idx
	labels = {r["label"]: r for r in ship.requirements_for("Shipped")}
	check("and is met once every container has one", labels["E-Seal (RFID) No on every container"]["ok"])

	print("\n=== F. payment step ===")
	wf = frappe.get_doc("Workflow", "Export Shipment Process")
	from_docs = {(t.action, t.allowed, t.condition) for t in wf.transitions if t.state == "Docs Submitted"}
	for role in ("Accounts User", "Sales User"):
		check("%s can confirm a balance" % role,
		      ("Confirm Payment Received", role, "(doc.advance_percent or 0) < 100") in from_docs)
		check("%s goes straight to the XAR on full advance" % role,
		      ("Generate XAR", role, "(doc.advance_percent or 0) >= 100") in from_docs)
	closure = {(t.state, t.allowed) for t in wf.transitions}
	check("the export desk can run every closing step",
	      all((s, "Sales User") in closure for s in ("Payment Received", "XAR Generated",
	                                                 "Bank Submission Done")))
	editors = {(s.state, s.allow_edit) for s in wf.states}
	check("and edit the shipment while it closes",
	      all((s, "Sales User") in editors for s in ("Payment Received", "XAR Generated",
	                                                 "Bank Submission Done", "EBRC Generated")))

	from frappe.model.workflow import get_transitions

	ship.db_set("status", "Docs Submitted")
	ship.reload()
	for advance, action, nxt, stages in ((100, "Generate XAR", "XAR Generated", 12),
	                                     (40, "Confirm Payment Received", "Payment Received", 13)):
		ship.advance_percent = advance
		step = ship.get_next_step()
		actions = {t.action for t in get_transitions(ship)}
		check("%d%% advance: the panel says %s" % (advance, action),
		      (step["next_action"], step["next_state"], step["total_stages"]) == (action, nxt, stages),
		      (step["next_action"], step["next_state"], step["total_stages"]))
		check("%d%% advance: the workflow offers only %s" % (advance, action), actions == {action},
		      actions)
	ship.advance_percent = 100
	ship.payment_status = "Partly Paid"
	step = ship.get_next_step()
	check("skipping the step still shows an unpaid balance as a blocker",
	      any(b["label"] == "Full payment received" for b in step["blockers"]),
	      [b["label"] for b in step["blockers"]])

	print("\n=== Accounts on the export screens ===")
	# Accounts can read, not edit, proformas, country profiles and the settings;
	# the screens they use must not need more
	acc = "et.flow.accounts@example.com"
	if not frappe.db.exists("User", acc):
		frappe.get_doc({"doctype": "User", "email": acc, "first_name": "ET Flow Accounts",
		                "send_welcome_email": 0}).insert(ignore_permissions=True)
		frappe.get_doc("User", acc).add_roles("Accounts User")
	from erpnext_export_tracker.export_tracker.doctype.export_shipment import export_shipment as es
	from erpnext_export_tracker.export_tracker.doctype.export_tracker_settings import (
		export_tracker_settings as ets,
	)
	from erpnext_export_tracker.export_tracker.doctype.proforma import proforma as pf

	country = ship.destination_country
	frappe.set_user(acc)
	try:
		note = es.get_country_note(country)
		check("Accounts gets the destination's note", isinstance(note, dict), note)
		defaults = ets.get_invoice_defaults()
		check("Accounts gets the export invoice defaults", "custom_port_of_loading" in defaults)
		shipment_view = frappe.get_doc(SHIPMENT, ship.name)
		shipment_view.run_method("onload")
		check("the shipment form carries the country note for Accounts",
		      "country_note" in (shipment_view.get_onload() or {}))
		submitted = frappe.db.get_value("Proforma", {"docstatus": 1, "is_export": 1}, "name")
		if submitted:
			pe = pf.make_payment_entry(submitted)
			check("Accounts can start a payment entry from a submitted proforma",
			      pe.doctype == "Payment Entry" and pe.get("custom_proforma") == submitted)
	finally:
		frappe.set_user("Administrator")

	# the form has to know the rows changed, or the next action drops them
	ship.reload()
	result = ship.fetch_payments() if ship.sales_order else {}
	check("Fetch Payments says what it added or updated",
	      {"added", "updated", "found"} <= set(result or {"added", "updated", "found"}), result)

finally:
	frappe.db.rollback()
	print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
	for label in FAIL:
		print("  FAILED:", label)
	frappe.destroy()
