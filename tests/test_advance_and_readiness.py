"""Advance before the order, the remittance papers, and department readiness.

The rest of the client's change list (sections 1.3.3, 2.1, 2.2, 2.5, 3.3.4 and 7):

* a proforma (export or domestic) whose payment terms ask for an advance cannot become a
  Sales Order until Accounts has booked that advance against it;
* Export sends Accounts the SWIFT copy; Accounts raises the receipt from the
  proforma, and a foreign-currency receipt cannot be submitted without its
  FYN screenshot and XAR No;
* submitting the order is its approval: each department the settings name
  gets a readiness record and a notification, and Accounts is told whether
  the order ships under LUT or with IGST;
* only a named approver submits an export order; all of them are notified;
* freight cannot be finalised before the advance is in.

Needs a company with a customer whose receivable account is in a foreign
currency, and one sales item. Runs in a transaction and rolls back.

    cd <bench>/sites
    SITE=<site> ../env/bin/python ../apps/erpnext_export_tracker/tests/test_advance_and_readiness.py
"""

import os

import frappe
from frappe.utils import add_days, flt, today

frappe.init(site=os.environ.get("SITE", "supreme.localhost"))
frappe.connect()
frappe.set_user("Administrator")
# notifications are written straight away instead of through the queue
frappe.in_test = True
frappe.local.flags.in_test = True

PASS, FAIL = [], []


def check(label, cond, detail=""):
	(PASS if cond else FAIL).append(label)
	print("%s  %s%s" % ("PASS" if cond else "FAIL", label, (" -- " + str(detail)) if detail else ""))


def throws(label, fn):
	try:
		fn()
		check(label, False, "no error raised")
	except (frappe.ValidationError, frappe.PermissionError) as e:
		check(label, True, str(e)[:90])
		frappe.clear_last_message()


def foreign_customer():
	"""A customer billed in a currency other than its company's."""
	for row in frappe.get_all(
		"Party Account",
		filters={"parenttype": "Customer"},
		fields=["parent", "company", "account"],
	):
		account_currency = frappe.db.get_value("Account", row.account, "account_currency")
		company_currency = frappe.db.get_value("Company", row.company, "default_currency")
		if account_currency and account_currency != company_currency:
			return row.parent, row.company, account_currency
	raise SystemExit("No customer with a foreign-currency receivable account on this site.")


def notifications_for(user, doctype, name):
	return frappe.get_all(
		"Notification Log",
		filters={"for_user": user, "document_type": doctype, "document_name": name},
		pluck="subject",
	)


CUSTOMER, COMPANY, CURRENCY = foreign_customer()
COMPANY_CURRENCY = frappe.db.get_value("Company", COMPANY, "default_currency")
ITEM = frappe.get_all("Item", filters={"is_sales_item": 1, "disabled": 0, "has_variants": 0},
                      fields=["name", "item_group"], limit=1)[0]
BANK = frappe.db.get_value("Account", {"company": COMPANY, "account_type": "Bank", "is_group": 0}, "name")
USER = "et-advance-test@example.com"

# Proforma Item copies two charge fields off the Item. They are the client's
# own Item customisation, so a site without them gets them here, once; adding
# a column commits, which is why this sits outside the rolled-back part.
if not frappe.get_meta("Item").has_field("custom__is_tax_and_charge_item"):
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({"Item": [
		{"fieldname": "custom__is_tax_and_charge_item", "label": "Is Tax and Charge Item",
		 "fieldtype": "Check", "insert_after": "taxes"},
		{"fieldname": "custom_charge_type", "label": "Charge Type", "fieldtype": "Select",
		 "options": "\nTransportation\nFreight\nInsurance\nFOB",
		 "insert_after": "custom__is_tax_and_charge_item"},
	]})
	frappe.db.commit()

try:
	# ------------------------------------------------------------ setup
	frappe.get_doc({
		"doctype": "User", "email": USER, "first_name": "Advance Test", "send_welcome_email": 0,
		"roles": [{"role": r} for r in ("Accounts User", "Manufacturing User", "Sales User",
		                                 "Purchase User")],
	}).insert(ignore_permissions=True)
	if BANK and not frappe.db.get_value("Company", COMPANY, "default_bank_account"):
		frappe.db.set_value("Company", COMPANY, "default_bank_account", BANK)

	settings = frappe.get_single("Export Tracker Settings")
	settings.accounts_notification_role = "Accounts User"
	settings.notification_role = "Sales User"
	settings.set("department_rules", [
		{"department": "Production", "role": "Manufacturing User", "item_group": ITEM.item_group},
		{"department": "Procurement", "role": "Purchase User", "item_group": "Services"
		 if frappe.db.exists("Item Group", "Services") and ITEM.item_group != "Services" else None},
	])
	# a rule for an item group the order does not hold must not fire
	procurement_applies = not settings.department_rules[1].item_group
	settings.set("order_approvers", [])
	settings.save()

	def proforma(is_export=1, advance_rows=True, qty=1, rate=1000):
		pi = frappe.get_doc({
			"doctype": "Proforma",
			"proforma_to": "Customer",
			"party_name": CUSTOMER,
			"company": COMPANY,
			"currency": CURRENCY,
			"conversion_rate": 3.67,
			"transaction_date": today(),
			"is_export": is_export,
			"consignee_name": "Test Consignee",
			"export_under": "Payment of IGST",
			# not the customer's own country, as for goods shipped onward
			"destination_country": "Kenya",
			"items": [{"item_code": ITEM.name, "qty": qty, "rate": rate,
			           "delivery_date": add_days(today(), 30)}],
		})
		if advance_rows:
			pi.set("payment_schedule", [
				{"description": "30% Advance", "invoice_portion": 30, "due_date": today(),
				 "payment_amount": 300, "custom_is_advance": 1},
				{"description": "Balance against BL copy", "invoice_portion": 70,
				 "due_date": add_days(today(), 30), "payment_amount": 700},
			])
		pi.insert()
		pi.submit()
		return pi

	# ------------------------------------------------------------ 2.1
	print("\n=== 2.1 the proforma waits for its advance ===")
	pi = proforma()
	check("advance % is the share of the rows ticked Is Advance", flt(pi.advance_percent) == 30,
	      pi.advance_percent)

	# a schedule built from a template ticks the rows whose term is an advance
	def term(name, portion, is_advance, days=0):
		if not frappe.db.exists("Payment Term", name):
			frappe.get_doc({"doctype": "Payment Term", "payment_term_name": name,
			                "invoice_portion": portion, "due_date_based_on": "Day(s) after invoice date",
			                "credit_days": days, "custom_is_advance": is_advance}).insert()
		return {"payment_term": name, "invoice_portion": portion, "credit_days": days,
		        "due_date_based_on": "Day(s) after invoice date"}
	template = "Test 40 Deposit 60 Later"
	if not frappe.db.exists("Payment Terms Template", template):
		frappe.get_doc({"doctype": "Payment Terms Template", "template_name": template, "terms": [
			term("Test Deposit 40", 40, 1), term("Test Later 60", 60, 0, 30)]}).insert()
	draft = frappe.copy_doc(pi)
	draft.docstatus = 0
	draft.payment_terms_template = template
	draft.set("payment_schedule", [])
	draft.advance_percent = 0
	draft.insert()
	check("a template's advance term is ticked on the proforma",
	      [r.custom_is_advance for r in draft.payment_schedule] == [1, 0],
	      [(r.payment_term, r.custom_is_advance) for r in draft.payment_schedule])
	check("and the advance % follows it", flt(draft.advance_percent) == 40, draft.advance_percent)
	draft.payment_schedule[1].custom_is_advance = 1
	draft.save()
	check("ticking another row adds its share", flt(draft.advance_percent) == 100, draft.advance_percent)
	draft.delete()
	check("advance required is 30% of the total", flt(pi.advance_amount) == 300, pi.advance_amount)
	check("nothing received yet", flt(pi.advance_paid) == 0 and pi.advance_pending() == 300)

	from erpnext_export_tracker.export_tracker.doctype.proforma.proforma import make_sales_order

	throws("the Sales Order is refused before the advance", lambda: make_sales_order(pi.name))

	pi.mark_payment_requested()
	check("the payment reminder marks it Requested",
	      frappe.db.get_value("Proforma", pi.name, "advance_payment_status") == "Requested")

	# ------------------------------------------------------------ 2.2.1
	print("\n=== 2.2.1 Export sends Accounts the SWIFT copy ===")
	pi.reload()
	throws("a SWIFT copy is required", lambda: pi.notify_accounts(None, 100))
	# the client pays the 300 advance in two instalments: 100 now, 200 later
	sent = pi.notify_accounts("/files/swift-test.pdf", 100, "First instalment received today")
	pi.reload()
	check("Accounts users are notified", sent >= 1 and notifications_for(USER, "Proforma", pi.name),
	      notifications_for(USER, "Proforma", pi.name))
	check("the advice is recorded on the proforma",
	      pi.swift_copy == "/files/swift-test.pdf" and pi.payment_advised_on and pi.payment_advised_by)

	# ------------------------------------------------------------ 2.2.2 / 2.2.3 / 2.1.4
	print("\n=== 2.2.2 Accounts books it; FYN and XAR first ===")
	pe = pi.make_payment_entry()
	check("the receipt names the proforma and the customer",
	      pe.custom_proforma == pi.name and pe.party == CUSTOMER and pe.payment_type == "Receive")
	check("the receipt carries the SWIFT copy", pe.custom_swift_copy == "/files/swift-test.pdf")
	in_party_currency = lambda amount: (  # noqa: E731
		amount if pe.paid_from_account_currency == CURRENCY else flt(amount * 3.67, 2))
	check("the receipt is for the advised instalment, not the whole advance",
	      flt(pe.paid_amount) == in_party_currency(100),
	      (pe.paid_amount, pe.paid_from_account_currency))
	pe.reference_no = "SWIFT-TEST-1"
	pe.reference_date = today()
	if not pe.paid_to:
		pe.paid_to = BANK
	if pe.paid_from_account_currency != COMPANY_CURRENCY:
		pe.source_exchange_rate = 3.67
	pe.insert()
	throws("a foreign receipt is not submitted without FYN and XAR", pe.submit)
	pe.reload()
	pe.custom_fyn_screenshot = "/files/fyn-test.png"
	pe.save()
	throws("XAR No is still required", pe.submit)
	pe.reload()
	pe.custom_xar_no = "XAR-TEST-001"
	pe.custom_xar_date = today()
	pe.save()
	pe.submit()
	check("submitted with FYN and XAR", pe.docstatus == 1)

	pi.reload()
	check("one instalment leaves it Partially Paid", pi.advance_payment_status == "Partially Paid"
	      and flt(pi.advance_paid) == in_party_currency(100), (pi.advance_payment_status, pi.advance_paid))
	throws("the order still waits for the rest", lambda: make_sales_order(pi.name))

	first = pe
	pe = pi.make_payment_entry()
	check("the next receipt is for what is still pending, not the advice already booked",
	      flt(pe.paid_amount) == in_party_currency(200), pe.paid_amount)
	pe.reference_no = "SWIFT-TEST-2"
	pe.reference_date = today()
	if not pe.paid_to:
		pe.paid_to = BANK
	if pe.paid_from_account_currency != COMPANY_CURRENCY:
		pe.source_exchange_rate = 3.67
	pe.custom_fyn_screenshot = "/files/fyn-test.png"
	pe.custom_xar_no = "XAR-TEST-002"
	pe.custom_xar_date = today()
	pe.insert()
	pe.submit()
	receipts = [first, pe]

	pi.reload()
	check("the proforma shows it as Advance Paid, in the debtors account currency, as an order does",
	      flt(pi.advance_paid) == in_party_currency(300)
	      and pi.party_account_currency == pe.paid_from_account_currency,
	      (pi.advance_paid, pi.party_account_currency))
	check("advance status is Fully Paid", pi.advance_payment_status == "Fully Paid")

	# ------------------------------------------------------------ 2.1.3 / 2.5 / 1.3.3
	print("\n=== the order, its approval and the departments ===")
	so = make_sales_order(pi.name)
	so.delivery_date = add_days(today(), 30)
	for row in so.items:
		row.delivery_date = so.delivery_date
	so.insert()
	check("the Sales Order is raised once the advance is in", bool(so.name))
	so.submit()
	for r in receipts:
		r.reload()
	check("both instalments now reference the order",
	      [[(x.reference_doctype, x.reference_name, flt(x.allocated_amount)) for x in r.references]
	       for r in receipts]
	      == [[("Sales Order", so.name, flt(r.paid_amount))] for r in receipts],
	      [[(x.reference_name, x.allocated_amount) for x in r.references] for r in receipts])
	check("nothing of them is left unallocated", all(flt(r.unallocated_amount) == 0 for r in receipts))
	total_paid = sum(flt(r.paid_amount) for r in receipts)
	check("the order counts both as Advance Paid",
	      flt(frappe.db.get_value("Sales Order", so.name, "advance_paid")) == total_paid)
	pi.reload()
	check("the proforma still sees the advance", pi.advance_payment_status == "Fully Paid")
	shipment = frappe.get_doc("Export Shipment", frappe.db.get_value("Sales Order", so.name,
	                                                                  "custom_export_shipment"))
	check("the shipment counts the advance once", flt(shipment.total_received) == total_paid,
	      shipment.total_received)
	check("the shipment knows the order ships with IGST", shipment.export_under == "Payment of IGST",
	      shipment.export_under)
	check("the shipment carries the advance %", flt(shipment.advance_percent) == 30)
	check("the shipment goes where the proforma says, not where the customer sits",
	      shipment.destination_country == "Kenya", shipment.destination_country)

	# the invoice raised from the order prints the shipment's containers and carriage
	from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
	shipment.append("containers", {"container_size": "20 FEET", "container_no": "TEST1234567",
	                               "gross_weight": 8000})
	shipment.vessel_flight_no = "TEST VESSEL V.1"
	shipment.save()
	si = make_sales_invoice(so.name)
	si.insert()
	check("an invoice made from the order carries the shipment's containers",
	      si.custom_container_no == "TEST1234567" and flt(si.custom_gross_weight) == 8000,
	      (si.custom_container_no, si.custom_gross_weight))
	check("and its vessel", si.custom_vessel_flight_no == "TEST VESSEL V.1", si.custom_vessel_flight_no)
	si.delete()

	readiness = frappe.get_all("Export Readiness", filters={"export_shipment": shipment.name},
	                           fields=["name", "department", "status"])
	departments = {r.department for r in readiness}
	check("Production got a readiness record", "Production" in departments, departments)
	check("Procurement only when its item group is on the order",
	      ("Procurement" in departments) == procurement_applies, departments)
	production = next(r for r in readiness if r.department == "Production")
	check("the department is notified",
	      bool(notifications_for(USER, "Export Readiness", production.name)))
	check("Accounts is told LUT or IGST",
	      any("Payment of IGST" in s for s in notifications_for(USER, "Sales Order", so.name)),
	      notifications_for(USER, "Sales Order", so.name))


	# ------------------------------------------------------------ 7
	print("\n=== 7 the advance before Freight & Booking ===")
	shipment.reload()
	shipment.update_payment_status()
	check("the proforma advance counts as received on the shipment",
	      flt(shipment.total_received) == 300, shipment.total_received)
	result = shipment.fetch_payments()
	rows = {r.payment_entry: r.xar_no for r in shipment.payments}
	check("Fetch Payments lists every instalment once", sorted(rows) == sorted(r.name for r in receipts)
	      and len(shipment.payments) == len(receipts), result)
	check("each XAR comes from its receipt",
	      [rows.get(r.name) for r in receipts] == ["XAR-TEST-001", "XAR-TEST-002"], rows)

	req = {r["label"]: r for r in shipment.requirements_for("Freight Finalised")}
	advance_req = next((r for label, r in req.items() if label.startswith("Advance received")), None)
	check("freight asks for the advance", advance_req is not None and advance_req["blocking"])
	check("and it is met at 30%", advance_req and advance_req["ok"])
	shipment.advance_percent = 100
	req = [r for r in shipment.requirements_for("Freight Finalised")
	       if r["label"].startswith("Advance received")]
	check("a 100% advance is not met by 30% received", req and not req[0]["ok"])

	# ------------------------------------------------------------ 2.5.3
	print("\n=== 2.5.3 departments update their readiness ===")
	shipment.reload()
	dispatch = [r for r in shipment.requirements_for("Dispatch Planned") if r["label"] == "Production ready"]
	check("the dispatch step lists the department, not yet ready", dispatch and not dispatch[0]["ok"])
	rd = frappe.get_doc("Export Readiness", production.name)
	rd.status = "In Progress"
	throws("a timeline is required once work starts", rd.save)
	rd.reload()
	rd.status = "Nearing Ready"
	rd.tentative_ready_date = add_days(today(), 2)
	rd.save()
	check("the export desk hears when it is nearing ready",
	      any("Nearing Ready" in s for s in notifications_for(USER, "Export Shipment", shipment.name)))
	rd.status = "Ready"
	rd.save()
	check("Ready stamps the ready date", str(rd.final_ready_date) == today())
	dispatch = [r for r in shipment.requirements_for("Dispatch Planned") if r["label"] == "Production ready"]
	check("and the dispatch step shows it ready", dispatch and dispatch[0]["ok"])

	# ------------------------------------------------------------ other proformas
	print("\n=== what stays as it was ===")
	domestic = proforma(is_export=0)
	check("a domestic proforma is held for its advance too", domestic.advance_pending() == 300)
	throws("its Sales Order waits for the advance", lambda: make_sales_order(domestic.name))
	no_terms = proforma(advance_rows=False)
	check("a proforma without an advance term is not held",
	      no_terms.advance_pending() == 0 and bool(make_sales_order(no_terms.name)))

	from erpnext_export_tracker.events.payment_entry import is_foreign_receipt

	local = frappe.new_doc("Payment Entry")
	local.update({"payment_type": "Receive", "party_type": "Customer", "company": COMPANY,
	              "paid_from_account_currency": COMPANY_CURRENCY,
	              "paid_to_account_currency": COMPANY_CURRENCY})
	check("a receipt in the company currency needs no FYN or XAR", not is_foreign_receipt(local))

	# ------------------------------------------------------------ ordered in parts
	print("\n=== one proforma, several orders ===")
	parts = proforma(qty=10, rate=100)
	parts.reload()
	receipt = parts.make_payment_entry()
	receipt.reference_no = "SWIFT-PARTS"
	receipt.reference_date = today()
	if not receipt.paid_to:
		receipt.paid_to = BANK
	if receipt.paid_from_account_currency != COMPANY_CURRENCY:
		receipt.source_exchange_rate = 3.67
	receipt.custom_fyn_screenshot = "/files/fyn-test.png"
	receipt.custom_xar_no = "XAR-PARTS"
	receipt.custom_xar_date = today()
	receipt.insert()
	receipt.submit()

	def order(qty):
		so = make_sales_order(parts.name)
		so.delivery_date = add_days(today(), 30)
		for row in so.items:
			row.delivery_date = so.delivery_date
			row.qty = qty
		so.insert()
		so.submit()
		return so

	opened = make_sales_order(parts.name)
	check("the first order opens with the whole quantity", opened.items[0].qty == 10)
	first_order = order(4)
	parts.reload()
	check("ordering 4 of 10 leaves the proforma Partially Ordered",
	      parts.status == "Partially Ordered" and parts.items[0].ordered_qty == 4,
	      (parts.status, parts.items[0].ordered_qty))
	share = flt(frappe.db.get_value("Sales Order", first_order.name, "advance_paid"))
	expected = flt(first_order.grand_total) * 0.3
	if receipt.paid_from_account_currency != CURRENCY:
		expected = flt(first_order.base_grand_total) * 0.3
	check("the first order takes the advance share of its own value", abs(share - expected) < 0.05,
	      (share, expected))

	opened = make_sales_order(parts.name)
	check("the next order opens with what is left", opened.items[0].qty == 6, opened.items[0].qty)
	throws("an order beyond what is left is refused", lambda: order(7))
	second_order = order(6)
	parts.reload()
	check("ordering the rest makes it Ordered", parts.status == "Ordered", parts.status)
	receipt.reload()
	check("the last order takes the rest of the advance", flt(receipt.unallocated_amount) == 0
	      and sorted(r.reference_name for r in receipt.references)
	      == sorted([first_order.name, second_order.name]),
	      [(r.reference_name, r.allocated_amount) for r in receipt.references])
	throws("no further order once everything is ordered", parts.make_sales_order)

	# ------------------------------------------------------------ 2.5.1 - 2.5.3
	print("\n=== 2.5 any one approver, all of them notified ===")
	from erpnext_export_tracker import order_approval

	SECOND, DESK = "et-approver-two@example.com", "et-desk@example.com"
	for email in (SECOND, DESK):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0],
		                "send_welcome_email": 0, "roles": [{"role": "Sales User"}]}).insert()

	def plain_order(is_export, project=None, row_project=None):
		so = frappe.get_doc({
			"doctype": "Sales Order", "customer": CUSTOMER, "company": COMPANY, "currency": CURRENCY,
			"conversion_rate": 3.67, "custom_is_export": is_export, "project": project, "transaction_date": today(),
			"delivery_date": add_days(today(), 30),
			"items": [{"item_code": ITEM.name, "qty": 1, "rate": 100, "project": row_project,
			           "delivery_date": add_days(today(), 30)}],
		})
		so.flags.ignore_permissions = True
		so.insert()
		return so

	settings = frappe.get_single("Export Tracker Settings")
	settings.set("order_approvers", [{"user": USER}, {"user": SECOND}])
	settings.save()
	export_so, domestic = plain_order(1), plain_order(0)
	project = frappe.get_doc({"doctype": "Project", "project_name": "ET Approval Test",
	                          "company": COMPANY}).insert().name
	on_project, on_row, taken_off = (plain_order(0, project), plain_order(0, row_project=project),
	                                 plain_order(0, project))
	as_desk = lambda so: setattr(so.flags, "ignore_permissions", True)  # noqa: E731
	frappe.set_user(DESK)
	as_desk(domestic)
	domestic.submit()
	check("a domestic order submits without approval",
	      domestic.docstatus == 1 and not domestic.custom_approval_status)
	throws("the desk cannot submit an export order", export_so.submit)
	order_approval.request_approval(export_so.name)
	export_so = frappe.get_doc("Sales Order", export_so.name)
	check("it waits for approval", export_so.custom_approval_status == "Pending Approval"
	      and export_so.custom_approval_requested_by == DESK)
	check("every approver is notified", all(notifications_for(u, "Sales Order", export_so.name)
	                                        for u in (USER, SECOND)))
	throws("the desk cannot send it back", lambda: order_approval.send_back(export_so.name, "x"))
	frappe.set_user(SECOND)
	order_approval.send_back(export_so.name, "Check the delivery date")
	check("the requester hears it was sent back",
	      any("sent back" in s for s in notifications_for(DESK, "Sales Order", export_so.name)))
	frappe.set_user(DESK)
	order_approval.request_approval(export_so.name)
	frappe.set_user(SECOND)
	export_so = frappe.get_doc("Sales Order", export_so.name)
	as_desk(export_so)
	export_so.submit()
	export_so.reload()
	check("either approver can approve, and is recorded", export_so.docstatus == 1
	      and (export_so.custom_approval_status, export_so.custom_approved_by) == ("Approved", SECOND))
	check("the requester and the other approver hear it is approved",
	      all(any("approved by" in s for s in notifications_for(u, "Sales Order", export_so.name))
	          for u in (DESK, USER)))
	frappe.set_user("Administrator")
	export_so.cancel()
	amended = frappe.copy_doc(export_so)
	amended.docstatus, amended.amended_from = 0, export_so.name
	amended.insert()
	check("an amended order is approved again", not amended.custom_approval_status)

	print("\n=== 2.5 a domestic order only when it is on a project ===")
	frappe.set_user(DESK)
	for label, so in (("order", on_project), ("row", on_row)):
		as_desk(so)
		throws("the desk cannot submit with a project on the %s" % label, so.submit)
	throws("a domestic order without a project is not sent for approval",
	       lambda: order_approval.request_approval(plain_order(0).name))
	order_approval.request_approval(on_project.name)
	order_approval.request_approval(taken_off.name)
	check("the approvers are notified of it", all(notifications_for(u, "Sales Order", on_project.name)
	                                              for u in (USER, SECOND)))
	taken_off = frappe.get_doc("Sales Order", taken_off.name)
	as_desk(taken_off)
	taken_off.project = None
	taken_off.save()
	taken_off.submit()
	check("off the project it submits, with no approval left pending",
	      taken_off.docstatus == 1 and not taken_off.custom_approval_status)
	frappe.set_user(SECOND)
	on_project = frappe.get_doc("Sales Order", on_project.name)
	as_desk(on_project)
	on_project.submit()
	check("an approver approves it", (on_project.custom_approval_status, on_project.custom_approved_by)
	      == ("Approved", SECOND))
	check("the requester hears it is approved",
	      any("approved by" in s for s in notifications_for(DESK, "Sales Order", on_project.name)))
	check("no export shipment is opened for it",
	      not frappe.db.exists("Export Shipment", {"sales_order": on_project.name}))
	frappe.set_user("Administrator")

	# ------------------------------------------------------------ reminders
	print("\n=== daily reminders ===")
	from erpnext_export_tracker import tasks

	unpaid = proforma()
	blocks = tasks.advance_pending_before_order()
	check("an unpaid advance is listed for the export desk",
	      any(unpaid.name in b for b in blocks) and not any(pi.name in b for b in blocks))
	tasks.vessel_dates_due()
	tasks.remittance_not_booked()
	tasks.send_readiness_reminders(frappe.get_single("Export Tracker Settings"))
	check("the other reminders run", True)

finally:
	frappe.db.rollback()
	print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
	for label in FAIL:
		print("  FAILED:", label)
	frappe.destroy()
