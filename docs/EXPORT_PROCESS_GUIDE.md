# Export Process — Step-by-Step Operating Guide

How to run one export consignment end to end, from first contact to EBRC, in
ERPNext with the Export Tracker app.

Every step lists **who** does it, **where** it happens, **what to fill in**, and
**what the system will refuse to let you skip**.

> Values specific to the company (IEC code, GSTIN, PAN, bank account, SWIFT) are
> **not written into this guide** — they live in **Export Tracker Settings** in
> the database. This file is version-controlled and may be public.

---

## Contents

- [Part 0 — One-time setup](#part-0--one-time-setup)
  - [0.7 How the form is laid out](#07-how-the-form-is-laid-out)
  - [0.8 The next-step panel](#08-the-next-step-panel--read-this-before-anything-else)
  - [0.9 Country profiles](#09-country-profiles--where-a-destinations-rules-live)
- [Part 1 — Enquiry and requirement gathering](#part-1--enquiry-and-requirement-gathering-sop-a-b)
- [Part 2 — Quotation](#part-2--quotation-sop-c)
- [Part 3 — Follow-up and revision](#part-3--follow-up-and-revision-sop-d-e)
- [Part 4 — Finalisation](#part-4--finalisation-sop-f)
- [Part 5 — Indent](#part-5--indent-sop-ga)
- [Part 5b — Production readiness](#part-5b--production-readiness-sop-section-12)
- [Part 6 — Freight and CHA comparison](#part-6--freight-and-cha-comparison-sop-gci1-2)
- [Part 7 — Dispatch planning and container booking](#part-7--dispatch-planning-and-container-booking-sop-gci3-4)
- [Part 8 — Pre-shipment documents](#part-8--pre-shipment-documents-sop-gci5)
- [Part 9 — Loading, sealing and e-sealing](#part-9--loading-sealing-and-e-sealing-sop-gci6-7)
- [Part 10 — Export invoice and packing list](#part-10--export-invoice-and-packing-list)
- [Part 11 — CHA checklist, shipping bill, e-seal, e-way bill](#part-11--cha-checklist-shipping-bill-e-seal-e-way-bill)
- [Part 12 — Post-shipment documents](#part-12--post-shipment-documents-sop-gcii)
- [Part 13 — Letter of Credit](#part-13--letter-of-credit-sop-gciii3g)
- [Part 14 — Document submission](#part-14--document-submission)
- [Part 15 — Payment follow-up](#part-15--payment-follow-up-sop-gh)
- [Part 16 — Bank closure: XAR → bank → EBRC](#part-16--bank-closure-xar--bank--ebrc-sop-i)
- [Part 17 — Export incentive](#part-17--export-incentive-sop-j)
- [Part 18 — Reports and daily reminders](#part-18--reports-and-daily-reminders)
- [Appendix A — Workflow actions and who can take them](#appendix-a--workflow-actions-and-who-can-take-them)
- [Appendix B — Every gate and its exact message](#appendix-b--every-gate-and-its-exact-message)
- [Appendix C — Field-to-document map](#appendix-c--field-to-document-map)
- [Appendix D — Troubleshooting](#appendix-d--troubleshooting)

---

## Part 0 — One-time setup

Do this once. Everything afterwards depends on it.

### 0.1 Export Tracker Settings

**Who:** System Manager or Accounts Manager
**Where:** *Export Tracker → Setup → Export Tracker Settings*

| Section | Field | What goes in it |
|---|---|---|
| Exporter Details | IEC Code | Your Importer-Exporter Code — prints on every export document |
| | End Use Code | The end-use code printed on the invoice |
| | PAN No | Company PAN |
| | Exporter Address | The address block exactly as it should print (use line breaks) |
| | Telephone / Email | Printed under the exporter block |
| | Authorised Signatory | Name printed above "Authorised Signature" |
| | Default Description of Goods | The heading printed above the item rows, e.g. *Poultry Keeping Equipments & parts in ckd condition* |
| | Invoice Declaration | The declaration sentence at the foot of the invoice |
| Banker Details | Bank Name / Address / A/C No / IFSC / SWIFT | Prints as the **OUR BANKERS** block on the export invoice and drives the bank letters |
| Shipment Defaults | Default Pre-Carriage By | e.g. *BY ROAD* |
| | Default Place of Receipt | e.g. your city |
| | Default Port of Loading | e.g. *NHAVA SHEVA SEA PORT, INDIA* |
| | Default Country of Origin | *INDIA* |
| | Default Insurance Company | Your marine insurer |
| | Export Incentive Consultant | The agency that files your incentives |
| Reminders | Enable Reminders | On by default |
| | Notify Users With Role | Who gets the sales-side nudges (default *Sales User*) |
| | Notify Accounts Role | Who gets the closure nudges (default *Accounts User*) |
| | Quotation Follow-up Reminder Days | Default 7 |
| | Document Alert Days Before ETD | Default 7 |
| | XAR Pending Days After Full Payment | Default 7 |
| | EBRC Pending Days After XAR | Default 15 |
| | Realisation Period (Months) | Default 9 — drives the realisation clock in the ageing report |
| Sales Order Approval | Departments to Notify | One row per department: its name, the role whose users are notified, and optionally an item group (blank = every export order; otherwise only orders holding an item in that group or under it) |
| | Readiness Reminder Days Before Tentative Date | Default 3 |

**Anything left blank here simply prints blank on the documents.** Fill the
exporter and banker blocks before issuing a real export invoice.

### 0.2 Invoice numbering

The install adds **`EXP/.###`** to the Sales Invoice naming series without
touching the existing `SINV-.YY.-` series.

**Where:** *Settings → Naming Series* → select **Sales Invoice** → set the
current value for the `EXP/` series so your next export invoice continues from
your existing number (e.g. set 420 to make the next one EXP/421).

### 0.3 Charge accounts — read this one carefully

The Ex-Works → freight → certification → insurance → CIF build-up on the invoice
comes from **Sales Taxes and Charges** rows of type **Actual**.

> **India Compliance will reject a GST account head on an export invoice** with
> *"Cannot charge GST in Row #1 since export is without payment of GST"*.
> Use ordinary expense heads instead — e.g. a *Clearing & Forwarding Charges –
> Export* account for freight and certification, and an *Insurance Charges*
> account for insurance. Never point these rows at Output Tax IGST/CGST/SGST.

Create one Sales Taxes and Charges Template per common shipment pattern, or add
the rows manually per invoice.

### 0.4 CHA suppliers

**Where:** *Buying → Supplier*
The `CHA` supplier group already exists. Create each clearing agent as a
**Supplier** in that group. You cannot compare freight quotes from agents who do
not exist as suppliers.

### 0.5 Document templates

**Where:** *Export Tracker → Setup → Export Document Template*

Installed out of the box:

| Template | Applies when |
|---|---|
| Standard – Direct through Client | fallback for any destination |
| Standard – Through Bank | route is Through Bank |
| Standard – Through Letter of Credit | route is LC |
| Nigeria – Standard | destination Nigeria (adds SONCAP + CCVO) |
| Uganda – Standard | destination Uganda (adds SGS) |
| Nepal – Standard / Bhutan – Standard | adds the Letter of Undertaking |
| Sri Lanka – Standard | adds the ISFTA certificate of origin |

Matching is **most-specific-first**: country + route → country → route →
fallback. Add your own template for any new destination that needs special
certification; set *Destination Country* and leave *Payment Route* as **Any** to
cover all routes for that country.

Each row carries: **Document**, **Stage** (Pre-Shipment / Post-Shipment),
**Required**, **Responsibility** (Export Dept / CHA / Accounts / Consultant /
Bank / Customer / Insurer) and **Remarks**. Only rows marked *Required* block the
workflow.

### 0.6 Roles

No new roles are created. The workflow uses the standard ones:

| Role | Does |
|---|---|
| Sales User | day-to-day export desk work |
| Sales Manager | indent approval, document submission |
| Accounts User | payment confirmation, XAR, bank submission |
| Accounts Manager | EBRC generation |

The closure steps (payment confirmation, XAR, bank submission, EBRC) are open to
the export desk (Sales User) as well as Accounts, and both can edit the shipment
at those stages.

---

### 0.6b Where the export fields are on an order or invoice

Tick **Is Export** on a Quotation, Sales Order or Sales Invoice and an **Export
Details** tab appears at the end of the form. Leave it unticked and the tab is
not there at all, so a domestic order is untouched.

| Tab section | Holds |
|---|---|
| Consignee & Buyer | consignee, buyer and notify party with their addresses, port of discharge, final destination, country of final destination, terms of payment, and the linked Export Shipment |
| Export Shipping Details *(invoice only)* | pre-carriage, place of receipt, port of loading, vessel / flight, country of origin, marks & nos, container no, net and gross weight, packages, and the goods description printed above the item rows |

These used to be a collapsible section wedged mid-form. Fifteen fields deep that
reads as clutter on a domestic order and as a scavenger hunt on an export one.

---

### 0.7 How the form is laid out

The Export Shipment form is split into **seven tabs**, so a 290-field record
reads as seven short ones.

| Tab | Holds |
|---|---|
| **Overview** | References, consignee & buyer, carriage & terms, shipment type, remarks |
| **Compliance** | The destination's requirements, Form M / BA, pre-shipment inspection, insurance |
| **Production** | Readiness summary and the weekly updates |
| **Freight & Booking** | CHA comparison, selected freight, container booking and cut-offs, containers, packing |
The tabs run Overview, Compliance, Production, **Payment**, Freight & Booking,
Documents, Post-Shipment, **Closure** — payment before the freight is committed,
closure after the documents are out.
| **Documents** | Pre-shipment checklist, CHA checklist, shipping bill, e-seal, e-way bill, signatory |
| **Post-Shipment** | Post-shipment checklist, COO, bill of lading, submission, sent-to-client, original documents |
| **Payment** | Payment summary, the receipts table with an XAR against each, letter of credit |
| **Closure** | Closure checklist, bank closure, export incentive |

Sections used to *disappear* until the shipment reached their stage. They no
longer do — a gate could otherwise demand a field you could not see. Instead each
section starts **collapsed and opens itself** when the stage that needs it
arrives, so nothing is ever out of reach and nothing is in your way early.

**Every child table sits alone in a full-width section.** A Frappe section that
also contains a column break renders in two columns, which squeezes the grid to
half width and truncates its own headers. So the CHA comparison, the two document
checklists, the weekly production updates and the indent items each own their
section, and the scalar fields that go with them live in the section immediately
below — *Selected Freight* under the CHA grid, *Totals* under the indent items. A
test enforces this (`tests/test_form_guidance.py`), so it cannot be undone by
accident.

The Letter of Credit and the Form M, inspection, e-seal and original-document
blocks do not key off the stage at all — they show when the shipment actually
needs them (LC route selected, the destination requires an inspection, FCL rather
than LCL, the client asked for originals).

---

### 0.8 The next-step panel — read this before anything else

Every saved shipment carries a panel between the tab bar and the tab content, so
it stays on screen whichever tab you are on -- it belongs to the shipment, not to
one tab. It answers
the only three questions the desk actually has.

```
  Freight Finalised                              Stage 3 of 13 · 17%
  ▮▮▮▯▯▯▯▯▯▯▯▯▯

  Next: Plan Dispatch → Dispatch Planned

  BLOCKING (1)
   ● Dispatch Planned On                                          go

  RECOMMENDED (1)
   ● E-Way Bill No                                                 go
```

- **Blocking** is what `validate()` will refuse to save. You cannot take the
  workflow action until every one is cleared.
- **Recommended** is what the SOP asks for but which is not worth losing your
  work over — a missing e-way bill number, a draft BL the
  client has not signed off, a CHA checklist not yet approved. You may advance
  past them, and if you do they **follow the shipment forward** rather than
  quietly disappearing, so a skipped step stays visible until it is done.
- **go** jumps straight to the field, opening the right tab on the way.
- A destination with a country profile shows its note here too — *"The buyer
  opens Form M (it carries the BA number) before shipment. SONCAP inspection applies."*

The panel is generated from the same list of requirements that `validate()`
enforces, so it can never promise something the save will then refuse.

---

### 0.9 Country profiles — where a destination's rules live

**Where:** *Export Tracker → Setup → Export Country Profile*

The SOP is explicit that country rules must not be hard-coded. They are not: one
record per destination holds

- **Pre-Shipment Inspection Required** and the agency (SONCAP, SGS, …)
- **Form M / BA Required** — Nigeria's pre-shipment finance formality
- **Inland Haulage Required** — a landlocked destination such as Malawi
- default port of discharge, default incoterm, default certificate-of-origin type
- a **Special Requirement** note that shows on every shipment to that country
- **extra documents** appended to whatever the document template already loads

The install seeds Nigeria, Uganda, Malawi, Nepal, Bhutan and Sri Lanka. Add a
profile for a new destination and shipments to it pick the rules up on their own.

> **Shipments already in flight keep the flags they started with.** The profile
> is read when a shipment is created and whenever its destination changes — never
> retroactively. Switching a rule on today therefore cannot make a shipment that
> is already past that stage unsaveable. Tick the flag by hand on an individual
> shipment if you do want it applied.

---

## Part 1 — Enquiry and requirement gathering

### Step 1.1 — Record the lead
**Who:** Sales User · **Where:** *CRM → Lead* (or *Customer* if they already exist)

Set **Source** to reflect how they reached you — existing customer reference,
exhibition, old customer, Google, website, social media, management data.
This is what makes lead-source analysis possible later.

### Step 1.2 — Open an Opportunity
**Who:** Sales User · **Where:** *CRM → Opportunity*

Capture the requirement as it comes in by phone, email or WhatsApp. Log each
conversation as a **Comment** or **Communication** on the Opportunity so the
history stays on the record rather than in someone's inbox.

Set **Country** on the customer's address now — the shipment later uses it to
pick the right document template automatically.

---

## Part 2 — Quotation

### Step 2.1 — Create the Quotation
**Who:** Sales User · **Where:** *Selling → Quotation* (or *Create → Quotation* from the Opportunity)

**Tick `Is Export`.** This reveals the Export Details section and includes the
quotation in the export follow-up report.

### Step 2.2 — Fill the export details

| Field | Notes |
|---|---|
| Consignee Name / Address | Who receives the goods |
| Buyer Name / Address | Leave blank if the buyer is the consignee |
| Port of Discharge | e.g. *MOMBASA PORT* |
| Final Destination | e.g. *UGANDA* |
| Country of Final Destination | e.g. *UGANDA* |
| Terms of Payment | Free text as it should print, e.g. *100% ADVANCE* |
| Next Follow-up Date | Drives the follow-up reminder and report |
| Incoterm (standard field) | CIF, FOB, EXW … |
| Named Place (standard field) | The place that qualifies the Incoterm |

### Step 2.3 — Items, price and discount

Add items with quantity, UOM and rate. Rates come from the price list or from
management; **verify against a second team member working the same area** before
sending. Use the standard discount fields for the discount structure.
Attach the shed layout from the design team to the Quotation.

Make sure each item has an **HSN code** — it prints as the goods heading on the
invoice and feeds the incentive report.

### Step 2.4 — Freight in the quotation

Add freight, certification and insurance as **Sales Taxes and Charges** rows of
type *Actual*, using the non-GST heads from step 0.3. Quote CIF and the build-up
carries all the way to the invoice unchanged.

### Step 2.5 — Internal discussion and management approval

Discuss material and technical details with the team, then get management's
approval before sending. **This step is currently outside the
system by design** — approval happens by email or WhatsApp and is not recorded on
the Quotation. If you later want it enforced in ERPNext, it can be added as
role-restricted approval fields.

### Step 2.6 — Send it

Print or email the Quotation using your existing quotation print format, then set
**Next Follow-up Date**.

---

## Part 3 — Follow-up and revision

### Step 3.1 — Follow up
By email, WhatsApp or phone. After each contact, update **Next Follow-up Date**
and add a comment.

**Report:** *Export Quotation Follow-up* lists every open export quotation with
days since last activity and whether the follow-up is overdue. Tick
**Follow-up Overdue Only** for today's call list.

### Step 3.2 — Revise
Revisions cover pricing, quantity and freight.

**Cancel → Amend** the Quotation. ERPNext creates a new version (`…-1`, `…-2`)
and the *Revision Of* column in the follow-up report shows the chain. Do not
edit a submitted quotation in place — you lose the record of what the customer
was originally quoted.

---

## Part 4 — Finalisation

### Step 4.1 — Proforma invoice
**Who:** Sales User · **Where:** the Quotation → *Create → Proforma*

Create the Proforma from the accepted Quotation, fill the export details and
choose **Export Under**: *LUT (without IGST)* or *Payment of IGST*. Accounts is
told which one when the Sales Order is submitted. Submit the Proforma and send
it to the client.

**Terms of Payment** (printed on the export papers) fills itself from the
**Payment Terms Template** on the *Terms* tab, or the quotation's. Change the
wording if the papers should read differently; a typed wording is kept. Whether
the export goes with payment of GST is decided on the export invoice, not here.

Mode, **Shipment Type**, **Port of Loading**, Incoterm and Terms of Payment are
carried from the Proforma onto the Export Shipment when the order is submitted.

**The advance before the order.** Tick **Is Advance** on each Payment Term
that is paid before the order (e.g. *30% Advance*). Its rows on a Proforma's
payment schedule come in ticked, and you can tick or untick any row. On the
*Terms* tab, **Advance Required Before Order (%)** is the total of the ticked
rows. For example, a ticked 30% row gives 30%. Once the Proforma is submitted
the percentage can still be changed by hand. 0 means the order can be raised
straight away, e.g. for LC or against-documents terms.

While an advance is pending, the Proforma shows the amount and offers
*Payment* buttons instead of *Create → Sales Order*:

1. **Payment → Payment Reminder** (Export). Opens an email to the client with
   the amount pending and the Proforma attached. The advance status becomes
   *Requested*.
2. **Payment → Notify Accounts (SWIFT)** (Export). When the client sends the
   SWIFT copy, attach it here with the amount. Everyone with the *Notify
   Accounts Role* gets a notification with the SWIFT copy.
3. **Create → Payment Entry** (Accounts). Raises the receipt from the client,
   already linked to the Proforma and carrying the SWIFT copy. Its amount is
   the one Export advised in step 2, or, when nothing new was advised, what is
   still pending. Book the inward remittance and fill **FYN Screenshot**, **XAR
   No** and **XAR Date** on the receipt's *Export Remittance* tab.

**Advance in instalments.** A client may pay the advance in several parts.
Repeat steps 2 and 3 for each part: every receipt carries its own SWIFT copy,
FYN screenshot and XAR, and the Proforma adds them up. It stays *Partially
Paid*, with the balance shown on the form, until the total reaches the advance.
Change the receipt's amount only by editing **Received Amount** as well: in a
foreign-currency receipt ERPNext does not recalculate the bank side once it is
filled, and the gap is booked as exchange gain or loss.

> **Gate:** a receipt in a foreign currency cannot be submitted until the FYN
> screenshot and XAR No are filled in. Receipts in the company's own currency
> are not affected.

Once the receipt is submitted, the Proforma's **Advance Paid** updates (in the
debtors account's currency, as on a Sales Order) and
its status becomes *Fully Paid*. Only then does *Create → Sales Order* appear.

**Ordering in parts.** A Proforma can become several Sales Orders, the same
way a Quotation can, for example when the client confirms the goods in lots.
Each *Create → Sales Order* starts with what is not yet ordered on every row;
lower the quantities to the lot being confirmed. When an order is submitted
the Proforma shows *Partially Ordered*, and *Ordered* once every row is fully
ordered, after which no further order can be raised. An order asking for more
than is left on a row is refused. All the orders are listed on the Proforma's
*Connections* tab, and each order shows its Proforma in its own.

> **Gate:** raising the order any other way while the advance is pending is
> refused with the amount still owed. This applies to every Proforma, export or
> domestic. Only a Proforma with no advance term (0%) goes straight to the
> order.

Until there is an order, the receipt sits on the client's account as an
unallocated advance; it cannot name the Proforma in its *Payment References*,
because ERPNext only accepts orders and invoices there. When the Sales Order
raised from the Proforma is **submitted**, the receipt is linked to it
automatically -- when the Proforma is ordered in parts, each order takes the
advance percentage of its own value and the order that completes the Proforma
takes whatever is left: the order appears in the receipt's *Payment References*, the
order's **Advance Paid** shows the amount, and *Get Advances Received* on the
export invoice picks it up. This works for every Sales Order raised from a
Proforma, export or domestic. If the link cannot be made, the order still
submits, with an orange message, and Accounts adjust the advance on the
invoice as usual.

If Accounts has not booked a SWIFT copy the day after it was sent, it appears
in their daily mail. Proformas still waiting on their advance appear in the
export desk's mail.

### Step 4.2 — Order confirmation details
On the Sales Order, confirm and complete:

| Field | Where it comes from |
|---|---|
| `Is Export` | **must be ticked** |
| Terms of Payment | the confirmed payment terms |
| Port of Discharge | confirmed with the customer |
| Consignee Name / Address, Buyer Name / Address | confirmed spellings — these print on the invoice and BL |
| Incoterm + Named Place | the shipment terms |
| Customer's Purchase Order No / Date (standard `po_no`, `po_date`) | from their PO |
| HSN code on each item | required for customs |

Attach the customer's purchase order to the Sales Order.

### Step 4.3 — Approval
**Who:** Sales User sends, an approver submits · **Where:** the draft Sales Order

Every export order needs approval. A domestic order needs it only when a
**Project** is set on the order or on one of its rows (*Accounting Dimensions →
Project*), so create the Project first and pick it before submitting.

Name the approvers under *Export Tracker Settings → Sales Order Approval → Sales
Order Approvers*. They also need a role that can submit a
Sales Order; the settings warn when one of them cannot.

1. Save the order and click **Send for Approval**. Every approver is
   notified and **Approval Status** becomes *Pending Approval*.
2. **Any one** of them opens it and clicks **Submit**. That is the approval: the
   order records **Approved By** and **Approved On** (*More Info* tab), and the requester and the
   other approvers are told.
3. Or they click **Send Back** with a reason, which goes to the requester and the
   order's comments. Correct the order and send it again.

> **Gate:** anyone else submitting such an order gets *"Approval Required"*.
> Domestic orders without a project are not affected, and with no approvers named
> every order submits as before. A project created from an order that is already
> submitted (*Create → Project*) does not bring it back for approval. An amended order needs approval again.

### Step 4.4 — Submit
**Submit** the Sales Order. On submit the system:

1. creates an **Export Shipment** (`EXP-SHP-YYYY-#####`) at status **Order Confirmed**
2. copies consignee, buyer, port of discharge, final destination and payment terms onto it
3. copies mode, shipment type, port of loading, Incoterm and terms of payment from the Proforma; anything still blank (pre-carriage, place of receipt, port of loading, country of origin) comes from Settings
4. ticks **Insurance Applicable** automatically if the Incoterm is CIF or CIP
5. writes the shipment name back into **Export Shipment** on the Sales Order
6. treats the submission as the order's **approval**: every department listed
   under *Settings → Sales Order Approval* that matches the order gets an
   **Export Readiness** record and a notification (see Part 5b)
7. tells Accounts whether the order ships under **LUT** or with **payment of
   IGST**, so they can plan the e-invoice and GST return
8. copies the Proforma's advance percentage onto the shipment (see Step 6.4)

The Sales Order form now shows an indicator with the shipment's live status, and
a *Create → Export Indent* button. There is no *Create → Export Shipment*: the
shipment is created when the order is submitted, so a button only made
duplicates.

> A Sales Order **without** `Is Export` creates nothing. Domestic orders are
> untouched.

> If you part-ship an order, open a new Export Shipment from the Export Shipment
> list and pick the Sales Order — the order's customer, currency and Incoterm
> fill themselves in. Each shipment carries its own shipping bill, BL, XAR and
> EBRC.

---

## Part 5 — Indent

Replaces the Excel indent.

The indent is **optional**. It is the production sheet for the factory (technical
specification per item, production and management sign-off). The shipment does
not wait for it: *Approve Indent* passes when no indent is linked, because the
Sales Order approval already covers the commercial side. Use it only when
production needs a separate confirmation.

### Step 5.1 — Generate it
**Who:** Sales User · **Where:** submitted Sales Order → *Create → Export Indent*

Items, quantities, UOMs, rates and HSN codes copy across; totals compute
automatically.

### Step 5.2 — Production confirms the technical details
**Who:** Manufacturing / Stock Manager · **Where:** the Export Indent

Fill **Technical Specification** per item and **Technical Remarks** for the
consignment, then tick **Production Confirmed**. The system stamps who confirmed
it and when, and status becomes *Production Confirmed*.

### Step 5.3 — Management approves
**Who:** Sales Manager · **Where:** the Export Indent

Tick **Management Approved**. Stamped with user and date; status becomes
*Management Approved*.

> **Gate:** ticking Management Approved before Production Confirmed is refused —
> *"Production must confirm the technical details before management approval."*

### Step 5.4 — Advance the shipment
**Who:** Sales Manager · **Where:** the Export Shipment → *Actions → Approve Indent*

Status → **Indent Approved**.

> **Gate:** if an Export Indent is linked and not yet approved, the action is
> refused and the message links you to the indent.

---

## Part 5b — Production readiness

**Who:** Production · **Where:** Export Shipment → *Production* tab

Once the indent is approved the plant owns the shipment until it is ready. The
SOP asks for a **weekly** update, so recording one is a single dialog rather than
a grid row.

**Production → Add Weekly Update** asks for week ending, production status, qty
completed, qty pending, packing status, expected completion and remarks, then
saves the shipment. The newest update becomes the shipment's headline production
status — which is what the *Production Pending* counter on the dashboard and the
weekly reminder both read — and the full history stays in **Weekly Updates**.

`Not Started → In Production → Partially Ready → Ready → Dispatch Planning`

If a shipment that is still moving has no update in the last seven days, it turns
up in the daily *"Weekly production update overdue"* mail.

### Department readiness
**Who:** each department named in Settings (Production, Procurement, ...) ·
**Where:** *Export Tracker → Export Readiness*, or the shipment's *Connections →
Readiness*

When the order is approved, each department gets its own **Export Readiness**
record:

1. Enter the **Tentative Ready Date** and move the readiness to *In Progress*.
   Moving past *Pending* without a date is refused.
2. Change the date whenever the timeline moves.
3. Set *Nearing Ready* as the order comes together, then *Ready*. *Ready* stamps
   **Ready On**. The export desk is notified at both steps.

A department whose record has no date a day after approval, or whose tentative
date is within the reminder days, gets a daily reminder for its own orders. The
shipment's *Dispatch Planned* step lists each department still not ready, as a
to-do rather than a gate.

---

## Part 6 — Freight and CHA comparison

### Step 6.1 — Collect quotes
Send the shipment details to your clearing agents and collect freight quotes.

### Step 6.2 — Enter them side by side
**Who:** Sales User · **Where:** Export Shipment → *Freight & Booking* → **Freight Comparison**

One row per forwarder. The **grid carries the five things you decide on**;
everything the SOP's comparison table asks for is in the row editor (click the
pencil) and in the Compare dialog below.

| In the grid | |
|---|---|
| **Forwarder / CHA** | the supplier |
| **Landed Total** | every charge line added up, computed for you |
| **Transit Days** | transit time quoted |
| **Free Days** | free days for unloading at destination |
| **Selected** | tick the winner |

| In the row editor | |
|---|---|
| Quote Date, Currency | what they quoted |
| Containers | How many boxes of each size: **20 FT**, **32 FT** (Nepal and Bhutan by road), **40 FT**, **40 FT HC** — e.g. 2 × 40 FT and 1 × 20 FT on the same quote. Tick **LCL (Part Load)** instead for a part load and give the **Volume (CBM)** and **Weight (KGS)**. The grid shows the mix, e.g. *1 x 20 FT, 2 x 40 FT* |
| Charges | Ocean / Air Freight, Local Charges, THC, Documentation, Haulage, Other Charges — the SOP's charge lines, totalled into Landed Total as you type |
| Schedule & Terms | Vessel, Vessel Line, Transit Days, **Quoted ETD**, **Quoted ETA**, Free Days — the forwarder's offer. The booked and actual dates live on the shipment under *Container Booking* |
| Route & Additional Charges | Route, Transshipment Port, **Destination Charges** and **Special Country Charges** — both added into the Landed Total |
| Decision | Selected, Remarks |

The whole quote history stays on the shipment for the next negotiation.

### Step 6.3 — Select the winner

**Freight → Compare Freight Quotes** puts the quotes side by side the way the SOP
draws them — freight, local + THC, documentation + haulage + other, destination +
special charges, containers, landed total, transit, free days, ETD — and tags the **cheapest** and the **fastest**. One click
on *Select* picks that forwarder and closes the dialog.

Or tick **Selected** on a row directly. Either way the parent fields **Selected
CHA**, **Selected Freight**, **Transit Days** and **Free Days** mirror it
automatically, the vessel and ETA copy across if the shipment does not have them
yet, and ticking a second row clears the first. The quoted ETD and ETA fill the
shipment's ETD and ETA, and the containers it quoted for become rows in the shipment's **Containers** table (one
per container, size filled in, number blank).

Change your mind and select another quote, and its containers and dates replace
the previous quote's, as long as nobody has filled the container rows in yet
and the dates are still the ones the previous quote gave. Once a container
number, seal or weight is entered, the rows stay as they are; a date someone
changed stays too.

> **Gates:**
> - Two rows selected → *"Only one CHA quote can be marked as Selected. Rows 1, 2 are all selected."*
> - No row selected → *"Mark one CHA quote as Selected before finalising freight. Compare the quotes on price, transit time and free days first."*

### Step 6.4 — Advance
*Actions → Finalise Freight*. Status → **Freight Finalised**.

> **Gate:** when the Proforma asked for an advance, **Advance Before Freight
> (%)** on the *Payment* tab holds that percentage. Freight cannot be finalised
> until that share of the order has been received, so a *100% advance* order is
> fully paid before Freight & Booking. An advance booked on the Proforma counts
> towards it, and *Payment → Fetch Payments* lists it with the XAR from the
> receipt. The fetched rows show as *Not Saved* until you save the shipment.

---

## Part 7 — Dispatch planning and container booking

### Step 7.1 — Plan the dispatch with the plant
**Who:** Sales User · **Where:** Export Shipment → *Container & Dispatch*

Agree the dispatch date with the people responsible for dispatch, then set
**Dispatch Planned On**.

### Step 7.2 — Verify the route before you book
**Where:** Export Shipment → *Freight & Booking* → the selected **CHA Quotes** row

Before the booking goes out, check the route end to end on the forwarder's quote:
**Route**, **Transshipment Port**, **Destination Charges**, **Special Country
Charges**, and — for a landlocked destination such as Malawi — **Haulage**. They
are part of the quote's landed total and are not entered anywhere else.

### Step 7.3 — Book the container with the CHA
**Where:** Export Shipment → *Freight & Booking* → **Container Booking**

Record **Booking No**, **Booking Date** and **Voyage No** — the vessel name is
already on the Overview tab — then the three deadlines that decide whether the
cargo makes this sailing:

| Cut-off | What it gates |
|---|---|
| **Gate / Cargo Cut-off** | the container has to be inside the terminal |
| **SI Cut-off** | shipping instructions to the line |
| **Documentation Cut-off** | the line's paperwork |

Within three days of any of them the shipment shows a **red or amber indicator**
at the top of the form, and the daily reminder mails the desk.

The sailing dates sit in the same section: **ETD** and **ETA** (filled from the
selected quote; change them if the booking moved) and **ATD** / **ATA**, the actual
departure and arrival, entered on the day they happen. Confirm size, type
and availability, then check the **Containers** table under *Containers &
Packing* on the *Documents* tab — one row per container with its size (20 FEET,
32 FEET, 40 FEET, 40 HC), or one LCL row with the volume and weight. The rows the
selected quote booked are already there; add or remove rows if the booking
changed.

### Step 7.4 — Advance
*Actions → Plan Dispatch*. Status → **Dispatch Planned**.

> **Gates:**
> - *"Set Dispatch Planned On before moving past dispatch planning."*
> - For a destination whose profile requires it, the **Form M copy** — see Part 8.0.

---

## Part 8 — Pre-shipment documents

### Step 8.0 — Destination compliance
**Who:** Export Executive · **Where:** Export Shipment → *Compliance* tab

The **Destination Requirements** section shows which of the three switches the
country profile turned on for this shipment. Each one reveals its own block only
when it applies.

**Form M** — Nigeria. The buyer opens Form M with their bank; nothing ships before
it is in hand. Attach the **Form M copy**: it is **blocking** at Dispatch Planned.
Form M No, date, status and approval date are optional, and the BA number is
printed on the Form M, so it is not entered separately.

**Pre-Shipment Inspection** — SONCAP for Nigeria, SGS for Uganda, whatever a new
profile names. Start it alongside production. First set **Inspection Scope**:

- **Our Scope** — we arrange and pay for it. Record the client's
  **Product Certificate Draft Confirmed** date, then the agent, location, request
  and inspection dates, and after the inspection the client's **COC Draft
  Confirmed** date. The agency's invoice goes in the same block — **Inspection
  Invoice No**, amount and **Accounts Payment Status** — so Accounts can be handed
  it without a separate mail.
- **Client Scope** — the client arranges it, so those fields hide.

Either way, work the status through
`Not Started → Agent Assigned → Requested → Scheduled → Completed → Draft Report
→ Final Report` and record the agency, inspection date, report number and the
report itself. Under *Our Scope* the two client draft confirmations show as
recommendations on the panel.

> **Gate (Customs Docs Prepared):** the inspection has to be closed out — status
> *Final Report*, or a report number recorded. If this destination no longer
> needs one, untick **Pre-Shipment Inspection Required** on the shipment.

**Inland Haulage** — a landlocked destination. Enter the charge as **Haulage** on
the forwarder's quote.

### Step 8.1 — Set the route and destination
**Who:** Sales User · **Where:** Export Shipment → *References*

- **Destination Country** — usually filled from the customer's address
- **Post-Shipment Document Route** — *Direct through Client*, *Through Bank* or
  *Through Letter of Credit*. This decides which post-shipment set you get, so
  set it before loading the checklist.

### Step 8.2 — Load the checklist
Choose the **Document Template** — the lists fill with that template's documents
straight away while they are still empty; on a list already started you are asked
before it is replaced. Or click **Documents → Load Document Checklist** to let
the system pick the template.

The system picks the most specific matching template and fills both the
pre-shipment and post-shipment tables. A message tells you which template was
used and how many rows were added. Loading again only adds what is missing, so it
is safe to re-run after changing the route; **Reload from Template (overwrite)**
clears both tables and starts fresh.

> If nothing matches: *"No Export Document Template matches destination X and
> route Y."* Either create a template or set **Document Template** by hand.

### Step 8.3 — Work the list
For each row: prepare the document, then fill **Document No**, **Date**, attach
the file, and tick **Prepared**.

The grid deliberately shows only **Document, Prepared and Document No** — those
are what you scan. **Required**, **Responsibility**, **Stage**, **Date**,
**Attachment** and **Remarks** are one click away in the row editor (the pencil),
and *Pending Export Documents* reports on responsibility across every shipment.

The standard pre-shipment list covers commercial invoice, packing list, SCOMET
letter, annexure, examination report, export value declaration, VGM, Form 13,
bill of lading and insurance — plus whatever the destination adds (SONCAP for
Nigeria, SGS for Uganda, and so on).

**Documents the app prints for you** (Export Shipment → *Print*):

| Print format | Covers |
|---|---|
| SCOMET Letter | the SCOMET declaration |
| Verified Gross Mass | one VGM form per container, from the Containers table |
| FEMA Declaration | the Rule-7 declaration naming exporter and customs broker |
| Customs Broker Authorization | authorises your CHA or courier (e.g. DHL) to clear on your behalf |
| Export Value Declaration | value build-up + the standard declarations |
| Letter of Undertaking | the customs undertaking |
| Insurance Declaration | the request to your marine insurer |

**Documents issued by someone else are never generated here** — the Certificate
of Origin (FIEO/MACCIA portal), the Bill of Lading (your forwarder), the marine
insurance policy (the insurer), SONCAP, SGS, the examination report and Form 13.
The app tracks who owes each one, whether it has arrived, and holds the file on
the checklist row via **Responsibility** and **Attachment**.

Before Container Loaded, complete the **Containers** table — the rows planned by
size get their container number, seals, packages, net and gross weight, plus the
weighbridge details. Container Loaded waits until every planned container has a
number. That one table drives the VGM form, the container rows on the invoice,
and the packing list's grouping and per-container totals. Directly under it, fill
**Packing Items**: one row per part per container. Package numbers (1 TO 4, 5 TO 129, …) are assigned
automatically, running consecutively across the whole list.

> Export documents print with **international digit grouping** (185,079.90), not
> the site's Indian lakh format (1,85,079.90), because they are read abroad.

### Sea and air produce different documents

Set **Mode** on the shipment. The same print formats then produce the right
variant:

| | Sea | Air |
|---|---|---|
| SCOMET addressed to | Customs Office (Sea) in Settings | Customs Office (Air) — Sahar Air Cargo Complex |
| SCOMET body | description and port, no HS code | HS code and the Category 3B/3D Appendix-3 wording |
| Packing List | grouped by container, NOTIFY block | straight list, BUYER block, no container rows |

Air courier shipments have no containers, so leave the Containers table empty —
the packing list prints the lines straight through and the VGM does not apply.

**Document Signatory** comes from the shipment's *Document Signatory* section, and
falls back to Export Tracker Settings when blank — your sea documents are signed
by one person and your air ones by another. The signatory's designation and
mobile always come from Settings. **Customs Broker / Customs** is a table: add a
row for each agency clearing the shipment, because the CHA and the forwarder are
sometimes different. The first row drives the FEMA declaration and the
authorisation letter.

### Step 8.4 — Insurance, if applicable
**Where:** Export Shipment → *Insurance*

1. Tick **Insurance Applicable** (auto-ticked for CIF/CIP).
2. Print the **Insurance Declaration** and send it to the insurer.
3. Set **Premium Request Raised to Accounts** when you ask Accounts to pay.
4. Set **Premium Paid On** when they pay.
5. Enter **Policy No** and **Policy Date** when the policy arrives.

### Step 8.5 — Advance
*Actions → Prepare Customs Docs*. Status → **Customs Docs Prepared**.

> **Gate:** every row marked *Required* must be ticked *Prepared*, or the system
> lists exactly what is outstanding:
> *"These required Pre-Shipment documents are not prepared yet: – Commercial Invoice – Packing List – SCOMET Letter …"*

---

## Part 9 — Loading, sealing and e-sealing

### Step 9.1 — Load and seal at the plant
**Who:** Sales User · **Where:** Export Shipment → *Container & Dispatch*

| Field | From |
|---|---|
| Container Loaded On | the loading date — it also fills **Documents Sent to CHA On** if that is blank |

Container numbers, the shipping line seal, weights and packages go only in the
**Containers** table on the *Documents* tab, one row per container, just above
the pre-shipment checklist; the shipment's totals are worked out from it. An air
or courier consignment gets one row with size **Other** for its packages and
weights, and is not asked for container numbers or seals at loading.

The e-seal number goes on each container row (**E-Seal (RFID) No**, step 9.3). VGM and Form 13 are
rows in the pre-shipment document list.

### Step 9.2 — Advance
*Actions → Confirm Loading*. Status → **Container Loaded**.

> **Gate:** *"Container loading is incomplete. Missing: Container Loaded On,
> Container No(s), Shipping Line Seal No"* — it names only what is actually
> missing.

### Step 9.3 — E-seal the container
Follow the online e-sealing procedure, then record the **E-Seal (RFID) No** on
each container row and **E-Sealed On** under *E-Sealing*.

### Step 9.4 — Optional: Delivery Note
If you move stock with a Delivery Note, tick `Is Export` on it and set
**Export Shipment**. On submit it stamps the loading date, and copies the
shipping bill details and net weight onto the shipment if they are not already
there.

---

## Part 10 — Export invoice and packing list

### Step 10.1 — Create the Sales Invoice
**Who:** Sales User / Accounts · **Where:** Sales Order → *Create → Sales Invoice*

1. Set the naming series to **`EXP/.###`**.
2. Tick **`Is Export`**.
3. Set **Export Shipment** — this pulls the consignee, buyer, entire carriage
   grid, container number, weights, packages and terms of payment from the
   shipment in one go.
4. Check GST: **GST Category** should be *Overseas*, and
   **Is Export With Payment of GST** set according to how you are exporting.
5. Add the charge rows (freight / certification / insurance) as **Actual** rows
   using the non-GST heads from step 0.3.

### Step 10.2 — Complete the print-only fields

| Field | Prints as |
|---|---|
| Marks & Nos | the left-hand column beside the item rows |
| Container No | the `CONTAINER NO.: …` heading row |
| Description of Goods (heading) | the underlined heading above the items, with the HSN appended |
| Total Net Weight / Gross Weight / No of Packages | the three footer lines |
| Shipping Bill Number / Date, Port Code (India Compliance fields) | filed customs reference |

### Step 10.3 — Check the totals before submitting

The invoice reads, top to bottom:

```
TOTAL EX-WORKS AMOUNT          net total of the item rows
(+) FREIGHT …                  each Actual charge row, in order
(+) CERTIFICATION CHARGES …
(+) INSURANCE
TOTAL <INCOTERM> AMOUNT        ERPNext grand total
```

Because the charges are real Sales Taxes and Charges rows, the printed CIF total
is always the accounting grand total — the invoice cannot silently disagree with
the ledger.

### Step 10.4 — Submit and print

Submit, then print **Export Invoice** and **Export Packing List**.

On submit the invoice links itself to the shipment and pushes the invoice amount,
currency and outstanding onto it. If you forgot to set **Export Shipment**, the
system finds the shipment via the Sales Order behind the invoice lines.

### Step 10.5 — Advance the shipment
Enter the shipping bill details (Part 11), then *Actions → Mark Shipped*.

---

## Part 11 — CHA checklist, shipping bill, e-seal, e-way bill

### Step 11.1 — The CHA checklist
**Who:** CHA Coordinator · **Where:** Export Shipment → *Documents* → **CHA & Checklist**

The CHA gets the final documents and sends back a checklist to verify before they
file. **Documents Sent to CHA On** defaults to the loading date. Attach the
**Checklist Attachment**, review invoice, HSN, value, quantity, container and seal
numbers, buyer, consignee, port, country and weight against it, and enter
**Checklist Approved On** when it is right. That date marks the checklist approved
and records who approved it.

Nothing reaches the CHA before the agencies are named: typing a sent-on date, or
attaching or approving the checklist, needs the **Selected CHA** and at least one
**Customs Broker / Customs** row.

An unapproved checklist shows as a **recommendation** on the way to Shipped — it
will not block the save, but it stays on the panel until it is done.

### Step 11.2 — Shipping bill

**Who:** Sales User · **Where:** Export Shipment → *Documents* → **Shipping Bill**

| Field | Notes |
|---|---|
| Shipping Bill No | from the filed shipping bill |
| Shipping Bill Date | **starts the realisation clock** |
| FOB Value | as declared |
| Port Code | needed again at bank submission |
| Let Export Order Date | when LEO is granted |
| Shipping Bill Copy | the filed document |
| ETD / ETA / ATD / ATA | under *Freight & Booking → Container Booking*. Enter the ATD and ATA on the day they happen. Once the ETD or ETA has passed without them, the shipment appears in the daily mail until they are entered |

The customs **Examination Report** is attached on its row in the pre-shipment
document list.

### Step 11.3 — E-sealing after the shipping bill
**Where:** Export Shipment → *Documents* → **E-Sealing** and the **Containers** table

Only for FCL — the block hides itself for LCL, where the line's own seal applies.
Record the **E-Seal (RFID) No** on each container row, and the date,
provider/site and portal confirmation under *E-Sealing*. Missing on an FCL shipment it shows as a recommendation, not
a wall.

### Step 11.4 — E-way bill
**Who:** Dispatch · **Where:** Export Shipment → *Documents* → **E-Way Bill**

**E-Way Bill No**, date, **Valid Upto**, **Vehicle No**, **Transporter**, **LR
No** and **LR Date**, plus a copy. The LR is one of the three documents an INR
shipment cannot close without.

*Actions → Mark Shipped*. Status → **Shipped**.

> **Gates:**
> - *"Cannot mark as Shipped. Missing: Shipping Bill No, Shipping Bill Date, ETD"*
> - Under an LC: *"Under a Letter of Credit the LC must be received before shipment. Set LC Received On."*
> - Under an LC: *"ETD 05.08.2026 is after the LC's Last Date of Shipment 01.08.2026."*

---

## Part 12 — Post-shipment documents

Which set applies depends on **Post-Shipment Document Route**.

### 12.1 Common to all three routes

**Certificate of Origin** — set **Certificate of Origin Type**, then fill
**COO No** and **COO Date**:

| Type | How it is obtained |
|---|---|
| MACCIA / Federation | online application to the chamber of commerce |
| ISFTA (India Sri-Lanka FTA) | through your consultant |
| Not Applicable | no COO needed |

Nigeria's **CCVO** is not a COO type. It is a row in the post-shipment document
list: attach it there with its number and date.

**Bill of Lading** — set **Bill of Lading Type**:

| Type | Then |
|---|---|
| Original BL | courier the hard copy (record the courier under *Original Documents*). The importer cannot clear the goods without it |
| Seaway BL | email it |
| Telex BL | the line releases the cargo on a telex release — email the copy |

Fill **BL No**, **BL Date** and **Client Approved Draft BL On**.

**Insurance** — as recorded in step 8.4.

### 12.2 Route: Direct through Client
Invoice, packing list, certificate of origin, bill of lading, insurance policy —
sent straight to the customer.

### 12.3 Route: Through Bank
Everything above **plus** the bank set, which the checklist lists for you:

| Document | Print format |
|---|---|
| Bill of Exchange | **Bill of Exchange** |
| Dispatch Declaration | **Dispatch Declaration** |
| Letter of Undertaking | **Letter of Undertaking** |
| Request Letter to bank for export bill on collection | **Request Letter to Bank** |
| Document Set for Our Bank | prepare two sets |
| Document Set for Consignee Bank | one for your bank, one for the consignee's |

The **Request Letter to Bank** automatically lists the enclosures from the
post-shipment checklist and flags any that are still **(PENDING)** — so you
cannot post an incomplete set without seeing it on the covering letter.

Record **Submitted To (Bank / Client)** with the consignee bank's name.

### 12.4 Route: Through Letter of Credit
The bank set above plus the LC copy — see Part 13.

### 12.5 Advance
*Actions → Prepare Post-Shipment Docs*. Status → **Post-Shipment Docs Prepared**.

> **Gates:**
> - all required post-shipment rows must be *Prepared*
> - *"BL / AWB No is required for post-shipment documents."*
> - *"Certificate of Origin type is MACCIA / Federation but the COO No is not filled in."*
> - *"Insurance is applicable but the Policy No has not been received yet."*

---

## Part 13 — Letter of Credit

The **Letter of Credit** section appears only when the route is
*Through Letter of Credit*. Work it in order:

| Step | Field | Meaning |
|---|---|---|
| 1 | LC Draft Received On | the customer sends the draft LC |
| 2 | Terms & Conditions Reviewed | you have read the terms |
| 3 | Management Confirmation Taken | management has seen and accepted the terms |
| 4 | Acceptance Sent to Customer On | you confirm acceptance to the customer |
| 5 | LC No, LC Issuing Bank, **LC Received On** | the customer's bank issues the LC in your name |
| 6 | LC Expiry Date, Last Date of Shipment | the two deadlines that matter |
| 7 | Payment Released On | the bank releases payment after confirming with the issuing bank |

Two protections:

- you cannot mark the shipment **Shipped** before **LC Received On** is set
- an **ETD** later than **Last Date of Shipment** is refused outright

The daily reminder warns 15 days before either LC deadline.

---

## Part 14 — Document submission

### Step 14.1 — Get management's signature
**Who:** management · **Where:** Export Shipment → *Document Submission*

Tick **Signed by Management**. The system stamps **Signed By** and **Signed On**.
The SOP is explicit that bank documents cannot go without it.

### Step 14.2 — Build the document pack

**Documents → Download Document Pack** zips every file attached to the shipment
into one archive, foldered:

```
1 Pre-Shipment/   every checklist row with an attachment
2 Post-Shipment/  every checklist row with an attachment
3 Shipment/       shipping bill, examination report, BL, COO, e-way bill,
                  e-seal confirmation, inspection report, Form M, BA,
                  CHA checklist, EBRC
```

The zip is saved as an attachment on the shipment, so what was sent is on the
record. Rows whose file has since been deleted are listed rather than skipped
silently, and a shipment with nothing attached is refused with *"Nothing to pack
yet."*

### Step 14.3 — Send the documents
Fill **Courier / Reference No** and **Submitted To (Bank / Client)**.
**Documents Submitted On** stamps itself with today's date when you take the
action, and stays editable if the real date differs.

**Sent to Client** records the email — date and recipient — and the **Client
Confirmation on Document Set** (Yes / No), with the date it came back.

**Submission to Bank** only appears when the documents go through a bank (the
*Through Bank* or *Through Letter of Credit* route — a bill for collection or an
LC document set). On the direct route the documents go to the client, and their
submission for realisation is recorded in **Bank Closure**.

**Original Documents** — if the client wants originals, tick
**Original Documents Required** and the block opens: confirm the courier address
first (that tick is a recommendation on the way to Docs Submitted), then record
courier company, tracking number, dispatch date, delivery status and the list of
what went.

### Step 14.4 — Advance
**Who:** Sales Manager · *Actions → Submit Documents*. Status → **Docs Submitted**.

> **Gate:** *"Documents cannot be submitted without the management signature. Tick Signed by Management."*

---

## Part 15 — Payment follow-up

### Step 15.1 — Chase the balance
By email, phone and WhatsApp, as before. What is different is that you no longer
maintain the outstanding statement by hand.

### Step 15.2 — Record receipts
**Who:** Accounts User · **Where:** *Accounts → Payment Entry*

Allocate the receipt against the export invoice (or the Sales Order for an
advance). On submit, the shipment recalculates:

- **Amount Received**, **Outstanding**
- **Payment Status** — Unpaid / Partly Paid / **Fully Paid**
- **Final Payment Received On** — stamped when it goes fully paid

Cancelling a Payment Entry recalculates the same way, so the status never lies.

### Step 15.3 — Report to management
**Report:** *Export Outstanding Payment Statement* — invoice, date, terms,
invoice amount, received, outstanding, age in days, status and route, with
outstanding totalled per currency at the top and anything over 90 days in red.
The statement is generated rather than typed.

---

## Part 16 — Bank closure: XAR → bank → EBRC

**This whole part is blocked until the final payment is in.** That is the SOP's
own precondition, enforced by the system.

### Step 16.0 — The closure checklist
**Where:** Export Shipment → *Payment & Closure* → **Closure Checklist**

A shipment is not closed because it sailed. The checklist above the bank-closure
fields shows what this shipment specifically needs, and it differs by currency:

| Invoice currency | Mandatory to close |
|---|---|
| Anything but INR | Invoice · Shipping Bill · Bill of Lading |
| **INR** | Shipping Bill · Invoice · **LR** |

Green means the system can see it; red means it is missing, with a **go** link to
the field. The same list appears on the next-step panel as the shipment reaches
EBRC, as a recommendation rather than a hard refusal — an EBRC that genuinely
arrived should never be blocked by a filing gap.

### Step 16.1 — Confirm payment received
**Who:** Accounts User or the export desk · *Actions → Confirm Payment Received*. Status → **Payment Received**.

Only when a balance was due after shipment. A shipment paid **100% in advance**
skips this step: from *Docs Submitted* the next action is **Generate XAR**, and
the stage bar leaves Payment Received out.

> **Gate:** *"Bank closure cannot start before the final payment is received.
> Outstanding on this shipment is $ 2,422.00."*

### Step 16.2 — Generate the XAR on the bank's website
**Who:** Accounts department · **Where:** the payment-receiving bank's portal

Confirm that the particular payment relates to this particular shipment. The
portal returns an **XAR number**.

Back in ERPNext, on the Export Shipment → *Bank Closure*:

| Field | Value |
|---|---|
| XAR No | as generated |
| XAR Date | as generated |
| Bank Charges Deducted | what the receiving bank deducted from your payment |

*Actions → Generate XAR*. Status → **XAR Generated**.

> **Gate:** *"XAR No and XAR Date are required once the XAR is generated."*

### Step 16.3 — Submit the details on the bank website
**Who:** Accounts / Export Dept (with bank login access from Accounts)

On the bank's site, fill in shipping bill number, port code, dates, the XAR
number, description, and the bank charges deducted. **Select the specific XAR
number** for which the payment was received.

Everything you need is on one screen in ERPNext: shipping bill number and date,
port code, XAR number and date, bank charges.

*Actions → Complete Bank Submission*. Status → **Bank Submission Done**;
**Bank Submission Completed On** stamps itself.

> **Gate:** *"Bank submission is incomplete. Missing: Shipping Bill No, Port Code"*

### Step 16.4 — Generate the EBRC on DGFT
**Who:** Accounts Manager · **Where:** the DGFT website

Submit the XAR details and shipping details, authorise with management's digital
signature, then download the generated **EBRC**.

In ERPNext: fill **EBRC No**, **EBRC Date**, attach the copy to **EBRC Copy**,
add **Closure Remarks** if needed.

*Actions → Generate EBRC*. Status → **EBRC Generated** — the shipment is closed.

> **Gate:** *"EBRC No and EBRC Date are required to close the shipment."*

### Step 16.5 — Watch the clock
**Report:** *Export Bank Closure Ageing* shows every shipment's closure stage:

| Stage | Meaning |
|---|---|
| Awaiting Final Payment | closure cannot start |
| Pending XAR | paid, XAR not generated |
| Pending Bank Submission | XAR done, bank site not completed |
| Pending EBRC (DGFT) | bank done, EBRC not generated |
| Closed – EBRC Generated | done |

plus **Realisation Due By** (shipping bill date + the configured months) and
**Days Left**, coloured red when overdue and amber inside 30 days.

---

## Part 17 — Export incentive

**Who:** Export Dept · **Where:** Export Shipment → *Export Incentive*

### Step 17.1 — Send the Master Details
**Report:** *Export Incentive Master Details* — the consultant handoff sheet, with
invoice number/date/value, consignee, destination, HSN codes, shipping bill
number/date, port code, port of loading, BL number/date, XAR number/date, bank
charges, payment date, EBRC number/date and the bank block. By default it lists
only shipments that already have an EBRC, since that is when the consultant can
file.

Menu → **Export** to Excel and send it. Then set **Master Details Sent On** and
**Incentive Status = Details Sent**.

### Step 17.2 — Record the outcome
When the scrip arrives, fill **RoDTEP Scrip No**, **RoDTEP Amount**,
**Duty Drawback Amount** and set **Incentive Status = Scrip Received**.

> **Consultant** defaults from Settings.

Other filings the SOP mentions — EPCG documentation, bank verification for the
shipping line — remain outside the system; attach their paperwork to the
shipment as a record.

---

## Part 18 — Reports and daily reminders

### The Export Control Tower
**Where:** the *Export Tracker* workspace

The workspace opens on eleven live counters, grouped the way the SOP groups them,
over a bar chart of every shipment by stage.

| Group | Counters |
|---|---|
| Commercial | Quotations Pending |
| Production | Indent Approval Pending · Production Pending |
| Payment | Payment Outstanding *(total value, not a count)* |
| Logistics | Freight Selection Pending · Booking Pending |
| Compliance | Form M Pending · Inspection Pending |
| Documentation | Shipping Bill Pending · BL Approval Pending |
| Closure | Closure Pending |

Each one clicks through to the filtered list. Below them, shortcuts to Export
Shipment, Export Indent, the status board and the pending-documents report.

### Reports
**Where:** *Export Tracker → Reports*

| Report | Use it for |
|---|---|
| Export Shipment Status | the board — every shipment, stage, ETD, shipping bill, BL, outstanding, XAR, EBRC. Hides closed shipments by default |
| Pending Export Documents | one row per missing document, with responsibility and days to ETD (red when past) |
| Export Outstanding Payment Statement | management payment reporting |
| Export Bank Closure Ageing | XAR/bank/EBRC stage and the realisation clock |
| Export Incentive Master Details | the consultant handoff |
| Export Quotation Follow-up | today's follow-up calls |

### Daily reminders

One job runs each day and emails two audiences:

**Sales role** — export quotations awaiting follow-up; pre-shipment documents not
ready with ETD inside the alert window; **vessel, SI and documentation
cut-offs within three days**; **Form M still missing** and **inspections not
closed out**; **draft BLs the client has not approved two days after sailing**; **weekly
production updates more than a week old**; LCs approaching expiry or last shipment
date.

**Accounts role** — fully paid shipments with no XAR after N days; XAR done with
no EBRC after N days; shipments whose realisation window is closing.

Thresholds are all in Settings. **If no outgoing Email Account is configured on
the site the job runs and sends nothing** — every alert is also one of the reports
above, so the information is never lost, only the email.

---

## Appendix A — Workflow actions and who can take them

| From | Action | To | Role |
|---|---|---|---|
| Order Confirmed | Approve Indent | Indent Approved | Sales Manager |
| Indent Approved | Finalise Freight | Freight Finalised | Sales User |
| Freight Finalised | Plan Dispatch | Dispatch Planned | Sales User |
| Dispatch Planned | Prepare Customs Docs | Customs Docs Prepared | Sales User |
| Customs Docs Prepared | Confirm Loading | Container Loaded | Sales User |
| Container Loaded | Mark Shipped | Shipped | Sales User |
| Shipped | Prepare Post-Shipment Docs | Post-Shipment Docs Prepared | Sales User |
| Post-Shipment Docs Prepared | Submit Documents | Docs Submitted | Sales Manager |
| Docs Submitted | Confirm Payment Received | Payment Received | Accounts User, Sales User — only when advance is below 100% |
| Docs Submitted | Generate XAR | XAR Generated | Accounts User, Sales User — only when paid 100% in advance |
| Payment Received | Generate XAR | XAR Generated | Accounts User, Sales User |
| XAR Generated | Complete Bank Submission | Bank Submission Done | Accounts User, Sales User |
| Bank Submission Done | Generate EBRC | EBRC Generated | Accounts Manager, Sales User |

---

## Appendix B — Every gate and its exact message

Gates come in two strengths. **Blocking** ones refuse the save; **recommended**
ones only show on the next-step panel and in the reports, and follow the shipment
forward until they are done.

### Blocking

Most of them share one message. The panel lists them individually before you ever
press the button, and the save repeats them if you do:

> **Freight Finalised is incomplete**
> Freight Finalised is not complete. Still needed:
> • One CHA / forwarder quote marked as Selected

| Stage | What it demands |
|---|---|
| Indent Approved | the linked indent is approved by management |
| Freight Finalised | exactly one selected CHA / forwarder quote |
| Dispatch Planned | Dispatch Planned On; **Form M copy** where the destination profile requires it |
| Customs Docs Prepared | **Shipment Type (FCL / LCL)**; every required pre-shipment document prepared, listed by name; the **inspection closed out** where the destination requires one |
| Container Loaded | Container Loaded On; for sea and road also every container numbered and the Shipping Line Seal No, both from the Containers table |
| Shipped | Shipping Bill No, Shipping Bill Date, ETD; under an LC, LC received from the customer |
| Post-Shipment Docs Prepared | every required post-shipment document; BL / AWB No; COO No when a type is set; Insurance Policy No when insured |
| Docs Submitted | Signed by Management — only on the *Through Bank* and *Through Letter of Credit* routes |
| Payment Received | invoice fully paid — *"Full payment received"*, with the outstanding shown as a hint |
| XAR Generated | XAR No, XAR Date |
| Bank Submission Done | Shipping Bill No, Port Code |
| EBRC Generated | EBRC No, EBRC Date |

Five gates are comparisons rather than "is this filled in", and keep their own
wording:

| Where | Message |
|---|---|
| any save | *"Only one CHA quote can be marked as Selected. Rows 1, 2 are all selected."* |
| any save | *"Packing row 3 names container ABCD1234567, which is not in the Containers table."* |
| Shipped, under an LC | *"ETD 12-03-2026 is after the LC's Last Date of Shipment 28-02-2026."* |
| Export Indent | *"Production must confirm the technical details before management approval."* |
| Sales Order submit | *"This order is submitted by one of its approvers: …. Use Send for Approval."* |
| Sales Order cancel | *"Export Shipment … is already at status …. Roll it back or delete it before cancelling this Sales Order."* |

### Recommended

These never refuse a save. They appear under **RECOMMENDED** on the panel, carry
forward if you advance past them, and feed the dashboard counters and the daily
mail.

| Stage | What it asks for |
|---|---|
| Customs Docs Prepared | product certificate and COC drafts confirmed by the client, for an inspection in *Our Scope* |
| Shipped | CHA checklist approved · E-Seal (RFID) No on every container (FCL only) · E-Way Bill No |
| Post-Shipment Docs Prepared | ATD entered · Client approved the draft BL |
| Docs Submitted | Courier address confirmed, when originals are required |
| EBRC Generated | the currency-specific closure checklist — Invoice + Shipping Bill + BL, or Shipping Bill + Invoice + LR for INR |

Every one of these is evaluated on **save**, not just on the workflow button — so
they hold for API writes and bulk edits too, and the panel is generated from the
same list, so it can never promise something the save will refuse.

---

## Appendix C — Field-to-document map

Where each printed value comes from.

### Export Invoice

| Printed as | Source |
|---|---|
| Invoice No. & Date | Sales Invoice name and posting date |
| EXPORTER block | Company name + Settings: Exporter Address, Telephone, Email |
| IEC Code / End Use Code / PAN No. | Settings |
| GSTIN/UIN | Sales Invoice **Company GSTIN** (India Compliance) |
| CONSIGNEE / BUYER | Sales Invoice Consignee / Buyer name and address |
| PRE CARRIAGE BY / PLACE OF RECEIPT | Sales Invoice, defaulted from Settings |
| VESSEL /FLIGHT NO. / PORT OF LOADING | Sales Invoice |
| PORT OF DISCHARGE / FINAL DESTINATION | Sales Invoice |
| COUNTRY OF ORIGIN / FINAL DESTINATION | Sales Invoice |
| TERMS OF DELIVERY & PAYMENT | Incoterm + Terms of Payment |
| OUR BANKERS block | Settings banker fields |
| MARKS & NOS. / CONTAINER NO. | Marks & Nos, Container No |
| goods heading | Description of Goods + distinct HSN codes of the items |
| item rows | Sales Invoice items — name, description, qty, UOM, rate, amount |
| TOTAL EX-WORKS AMOUNT | net total |
| charge lines | Sales Taxes and Charges rows |
| TOTAL … AMOUNT | grand total |
| weights and packages | Sales Invoice Net / Gross Weight, No of Packages |
| AMOUNT IN WORDS | ERPNext *in words* |
| Declaration | Settings Invoice Declaration |
| signature block | Company name + Settings Authorised Signatory |

### Shipment letters
All seven pull from the Export Shipment plus the linked invoice plus Settings —
no retyping. The **Request Letter to Bank** additionally lists the post-shipment
checklist as its enclosures and switches its own heading between *export bill on
collection* and *negotiation under Letter of Credit* based on the route.

---

## Appendix D — Troubleshooting

**"Cannot charge GST in Row #1 since export is without payment of GST"**
A charge row points at a GST account head. Change it to an ordinary expense head
(see step 0.3).

**The invoice prints with blank IEC / bank details**
Export Tracker Settings is not filled in. See step 0.1.

**"No Export Document Template matches destination X and route Y"**
Either set **Destination Country** and **Post-Shipment Document Route** on the
shipment, or create a template for that destination, or set
**Document Template** manually.

**No Export Shipment was created when I submitted the order**
`Is Export` was not ticked. Open a new Export Shipment from the Export Shipment
list and pick the order.

**Reminders are not arriving**
Check that an outgoing Email Account exists on the site, that
**Enable Reminders** is on, and that users actually hold the notification roles.
The reports show the same information regardless.

**I need to cancel an export Sales Order**
Delete or roll back the Export Shipment first. Cancellation is blocked while a
shipment has moved past *Order Confirmed*, so tracking is never orphaned.

**A shipment shows the wrong payment status**
Re-save the shipment, or cancel and re-submit the Payment Entry. Status is
recomputed from the linked invoice's outstanding amount every time either is
saved.
