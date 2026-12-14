app_name = "erpnext_export_tracker"
app_title = "Export Tracker"
app_publisher = "Smurik Solutions"
app_description = (
	"Exporter-side shipment tracking for ERPNext (India) - CHA freight comparison, "
	"export document checklists, LC handling, bank closure (XAR/EBRC) and incentive handoff"
)
app_email = "info@smurik.com"
app_license = "mit"

after_install = "erpnext_export_tracker.install.after_install"

# Both of these have to run on every migrate, not once in a patch. A patch that
# defines a custom field fixes the site it ran on and then ignores every later
# edit to that definition; and Customize Form's field_order property setter
# outranks the DocType's own order, so a site that has ever opened it silently
# keeps whatever layout it froze. Fields first, then put them in position.
after_migrate = [
	# our own fields first, then India Compliance's GST set which anchors to
	# them -- its set changes with its version and with GST Settings, so it is
	# re-asserted rather than created once. The layout is rebuilt around both.
	"erpnext_export_tracker.install.make_custom_fields",
	"erpnext_export_tracker.install.make_gst_custom_fields",
	"erpnext_export_tracker.patches.resync_form_layouts.resync_all",
]

# ERPNext and India Compliance match a selling doctype by name against plain
# module globals -- including the allow-list that decides who may price an item.
# Those lists have to carry the Proforma in every process that serves
# one, and fetching an item or a pricing rule never builds the document, so the
# controller import cannot be relied on to put it there. Register at the start of
# each request and each background job instead; it is a flag check after the
# first call.
PRICING_REGISTER = "erpnext_export_tracker.selling_doctype.register"

before_request = [PRICING_REGISTER]
before_job = [PRICING_REGISTER]

# export_parties.js wires Consignee / Buyer / Notify Party to Customer, Address
# and Contact on every document that carries them
PARTIES_JS = "public/js/export_parties.js"

doctype_js = {
	"Quotation": ["public/js/quotation.js", PARTIES_JS],
	"Sales Order": ["public/js/sales_order.js", PARTIES_JS],
	"Sales Invoice": ["public/js/sales_invoice.js", PARTIES_JS],
	"Proforma": PARTIES_JS,
	"Export Shipment": PARTIES_JS,
}

# Quotation -> Proforma -> Sales Order. Each document shows the next and
# the previous in its Connections, which neither erpnext doctype knows about on
# its own -- this is the supported way to add to another app's dashboard.
override_doctype_dashboards = {
	"Quotation": "erpnext_export_tracker.dashboards.quotation_dashboard",
	"Sales Order": "erpnext_export_tracker.dashboards.sales_order_dashboard",
}

# India Compliance hooks its GST handling onto doctypes by name, so a document
# it has never heard of gets none. A Proforma is a Sales Order that has
# not been agreed yet; proforma_gst runs whatever India Compliance registers for
# the Sales Order, looked up at run time so its renames between releases don't
# break the form.
PROFORMA_GST = "erpnext_export_tracker.proforma_gst"

# India Compliance 16.11.1+ resolves its virtual GST fields per doctype through
# this hook; older releases never read it.
ic_virtual_field_resolvers = {
	"Proforma": [f"{PROFORMA_GST}.resolve_virtual_fields"],
}

# fills a party's address and contact text from its links when a document was
# mapped, imported or made through the API rather than filled in on the form
FILL_PARTIES = "erpnext_export_tracker.parties.fill_custom_parties"

doc_events = {
	"Proforma": {
		"onload": f"{PROFORMA_GST}.onload",
		"before_print": f"{PROFORMA_GST}.before_print",
		"before_validate": f"{PROFORMA_GST}.before_validate",
		"validate": f"{PROFORMA_GST}.validate",
		"before_update_after_submit": f"{PROFORMA_GST}.before_update_after_submit",
		"after_mapping": f"{PROFORMA_GST}.after_mapping",
	},
	"Quotation": {
		"validate": FILL_PARTIES,
	},
	"Sales Order": {
		"validate": [FILL_PARTIES, "erpnext_export_tracker.events.sales_order.validate"],
		"onload": "erpnext_export_tracker.order_approval.onload",
		"before_insert": [
			"erpnext_export_tracker.order_approval.before_insert",
			"erpnext_export_tracker.events.sales_order.before_insert",
		],
		"before_submit": "erpnext_export_tracker.order_approval.before_submit",
		"on_submit": "erpnext_export_tracker.events.sales_order.on_submit",
		"on_cancel": "erpnext_export_tracker.events.sales_order.on_cancel",
		"on_update_after_submit": "erpnext_export_tracker.events.sales_order.on_update_after_submit",
	},
	"Sales Invoice": {
		"validate": ["erpnext_export_tracker.events.sales_invoice.validate", FILL_PARTIES],
		"on_submit": "erpnext_export_tracker.events.sales_invoice.on_submit",
		"on_cancel": "erpnext_export_tracker.events.sales_invoice.on_cancel",
	},
	"Delivery Note": {
		"on_submit": "erpnext_export_tracker.events.delivery_note.on_submit",
	},
	"Payment Entry": {
		"before_submit": "erpnext_export_tracker.events.payment_entry.before_submit",
		"on_submit": "erpnext_export_tracker.events.payment_entry.on_submit",
		"on_cancel": "erpnext_export_tracker.events.payment_entry.on_cancel",
	},
}

scheduler_events = {
	"daily": [
		"erpnext_export_tracker.tasks.send_export_reminders",
	],
}

fixtures = [
	{"dt": "Custom Field", "filters": [["module", "=", "Export Tracker"]]},
	{"dt": "Property Setter", "filters": [["module", "=", "Export Tracker"]]},
]
