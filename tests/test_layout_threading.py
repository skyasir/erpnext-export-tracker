"""Threading our custom fields into a form whose layout Customize Form froze.

Pure list logic, so it runs without a site:

    python3 tests/test_layout_threading.py
"""

import importlib.util
import os
import sys
import types

# the module imports frappe at the top; the function under test never uses it
sys.modules.setdefault("frappe", types.ModuleType("frappe"))
spec = importlib.util.spec_from_file_location(
	"resync_form_layouts",
	os.path.join(os.path.dirname(__file__), "..", "erpnext_export_tracker", "patches",
	             "resync_form_layouts.py"),
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
thread = mod.thread

PASS, FAIL = [], []


def check(label, cond, detail=""):
	(PASS if cond else FAIL).append(label)
	print("%s  %s%s" % ("PASS" if cond else "FAIL", label, (" -- " + str(detail)) if detail else ""))


# the Quotation as Customize Form froze it, ending in the Connections tab
frozen = ["customer", "items", "terms", "connections_tab"]

# a field another app added later, at the very end -- the field our tab anchors to
others = [("other_app_note", "connections_tab")]

# our chain, listed newest-first the way the database returned it on the site
chain = [
	("custom_export_tab", "other_app_note"),
	("custom_export_details_section", "custom_export_tab"),
	("custom_consignee", "custom_export_details_section"),
	("custom_column_break_buyer", "custom_consignee"),
	("custom_buyer", "custom_column_break_buyer"),
	("custom_export_terms_section", "custom_buyer"),
	("custom_port_of_discharge", "custom_export_terms_section"),
]
ours = list(reversed(chain))
expected_ours = [f for f, _ in chain]

print("=== the site's case: the tab's anchor is missing from the frozen layout ===")
old_style = thread(frozen, ours)  # what happened when the other field was not threaded first
check("even without the anchor, the chain stays in order at the end",
      old_style[-len(chain):] == expected_ours, old_style)

layout = thread(thread(frozen, others), ours)
check("the other app's field is placed before our tab",
      layout.index("other_app_note") < layout.index("custom_export_tab"), layout)
check("our tab follows the Connections tab, so it is its own tab",
      layout.index("connections_tab") < layout.index("custom_export_tab"))
check("our fields keep their chain order", layout[-len(chain):] == expected_ours, layout[-len(chain):])

print("\n=== the normal case: anchor present ===")
normal = thread(frozen + ["other_app_note"], ours)
check("chain threads in after its anchor", normal[-len(chain):] == expected_ours, normal)
check("running it again changes nothing",
      thread([f for f in normal if f not in dict(ours)], ours) == normal)

print("\n=== anchors that only point at each other ===")
loop = thread(["a"], [("x", "y"), ("y", "x")])
check("a loop is parked at the end instead of hanging", sorted(loop[1:]) == ["x", "y"], loop)

print("\nPASSED: %d    FAILED: %d" % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
