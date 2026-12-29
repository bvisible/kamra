"""Hide guest phone and email from staff whose roles lack Guest: View Contact.

The permission is a Permission Type like every other Kamra action, so a hotel
sets it per role in Role Permission Manager (or when it copies a role on
Settings > Staff & access). Everything a staff member reads leaves the server
through one of three doors, and each one masks:

- every /api response (Kamra endpoints, Frappe's REST and Desk calls), in
  `mask_response` (after_request);
- MCP tool results, inside a JSON string, in `kamra.mcp_tools.call_tool`;
- Kamra Agent tool results, before the model sees them, in
  `kamra.assistant._run_tool`.

Masking is by key name (phone, mobile, whatsapp, email, ...), so a new
endpoint is covered without knowing about this. The server keeps the real
numbers: sending a message or a payment link still reaches the guest.

A masked value sent back (a form saved as it was loaded) must never replace
the real one: `drop_masked_input` removes it from the request and
`keep_hidden_contact` puts the stored value back on any document save.
Desk exports are files, not JSON, so a masked user is refused them.
"""

from __future__ import annotations

import json
import re
from urllib.parse import unquote  # //// Neoffice — is_hotel_request

import frappe
from frappe.utils.caching import request_cache  # //// Neoffice — _hotel_roles

from kamra.compat_v15 import has_permission as compat_has_permission  # //// Neoffice: Frappe 15 custom rights

MASK = "•"  # the bullet the desk already shows for a masked ID or phone
PERM = ("Guest", "view_contact")

_KEY_RE = re.compile(r"(?:^|_)(?:phone|mobile|whatsapp|email|contact_no)s?(?:_|$)")
# WhatsApp Message rows and mail logs name the guest's address differently
_KEYS = frozenset({"to_number", "from_number", "recipient", "recipients", "sender"})

# Desk downloads are files, not JSON, so they cannot be masked on the way out
_DESK_EXPORTS = frozenset({
	"frappe.desk.reportview.export_query",
	"frappe.desk.query_report.export_query",
	"frappe.core.doctype.data_export.exporter.export_data",
})


# Frappe's print views render a whole document as HTML or PDF, not JSON;
# Kamra's own screens print from its masked endpoints and never use them
_PRINT_CMDS = frozenset({
	"frappe.www.printview.get_html_and_style",
	"frappe.www.printview.get_rendered_raw_commands",
	"frappe.utils.print_format.download_pdf",
	"frappe.utils.print_format.download_multi_pdf",
	"frappe.utils.print_format.report_to_pdf",
})
_PRINT_PATHS = ("/printview", "/api/method/frappe.utils.print_format.")
# query arguments that can name a column: an alias (`phone as p`) hides the
# key the mask reads, and a filter or sort answers questions about the value
_FIELD_ARGS = ("fields", "fieldname")
_QUERY_ARGS = ("filters", "or_filters", "order_by", "group_by", "pluck")
_WORD = re.compile(r"[A-Za-z_][\w.`]*")


def _names(value) -> list[str]:
	if value is None:
		return []
	text = value if isinstance(value, str) else json.dumps(value, default=str)
	return _WORD.findall(text)


def _field_exprs(value) -> list[str]:
	if isinstance(value, str):
		try:
			value = json.loads(value)
		except ValueError:
			value = value.split(",")
	if isinstance(value, dict):
		value = list(value.values())
	return [str(v) for v in value] if isinstance(value, (list, tuple)) else [str(value)]


def reaches_hidden_contact(path: str, form) -> bool:
	"""True for a request the mask can't cover: a print view, a contact
	column under another name, or a filter, sort or pluck on one."""
	cmd = (form or {}).get("cmd") or ""
	if cmd in _PRINT_CMDS or any(path.startswith(p) for p in _PRINT_PATHS) \
			or path.rsplit("/", 1)[-1] in _PRINT_CMDS:
		return True
	for key in _FIELD_ARGS:
		for expr in _field_exprs(form.get(key)) if form.get(key) else ():
			parts = re.split(r"\s+as\s+", expr.strip(), maxsplit=1, flags=re.I)
			names = _names(parts[0])
			if not any(is_contact_key(n) for n in names):
				continue
			# renamed, or wrapped in a function (concat, substring...): the
			# key coming back no longer says it is contact
			if (len(parts) == 2 and not is_contact_key(parts[1])) or "(" in parts[0]:
				return True
	return any(is_contact_key(n) for key in _QUERY_ARGS for n in _names(form.get(key)))


def is_contact_key(key) -> bool:
	if not isinstance(key, str):
		return False
	# Desk list columns come as `tabGuest`.`phone`
	k = key.rsplit(".", 1)[-1].strip("`").strip().lower().replace("-", "_").replace(" ", "_")
	return k in _KEYS or bool(_KEY_RE.search(k))


def mask_value(value):
	"""+91 98765 43221 -> +91 98••• •••21, asha@gmail.com -> a••••@gmail.com.
	Anything that is neither an email nor a number of 6+ digits (a template
	name, a yes/no) is left as it is."""
	if not isinstance(value, str) or MASK in value:
		return value
	s = value.strip()
	if "@" in s:
		local, _, domain = s.rpartition("@")
		return f"{local[:1]}{MASK * 4}@{domain}" if local and domain else value
	n = sum(c.isdigit() for c in s)
	if n < 6:
		return value
	head = 4 if n >= 10 else 0
	out, i = [], 0
	for c in s:
		if c.isdigit():
			out.append(c if i < head or i >= n - 2 else MASK)
			i += 1
		else:
			out.append(c)
	return "".join(out)


def _column_name(col) -> str:
	if isinstance(col, dict):
		return str(col.get("fieldname") or col.get("id") or col.get("key") or col.get("label") or "")
	return str(col).split(":")[0]


def _mask_rows(rows, cols: list) -> list:
	hide = {i for i, c in enumerate(cols) if is_contact_key(_column_name(c))}
	if not hide:
		return [mask_data(r) for r in rows]
	return [[mask_value(v) if i in hide else mask_data(v) for i, v in enumerate(r)]
	        if isinstance(r, list) else mask_data(r) for r in rows]


def mask_data(data, under: bool = False):
	"""A copy of `data` with every value under a contact key masked."""
	if isinstance(data, dict):
		out = {k: mask_data(v, is_contact_key(k)) for k, v in data.items()}
		# list rows by position: Desk lists ({keys, values}) and reports
		# ({columns, result})
		for cols_key, rows_key in (("keys", "values"), ("columns", "result"),
		                           ("columns", "values"), ("columns", "rows"), ("columns", "data")):
			cols, rows = data.get(cols_key), data.get(rows_key)
			if isinstance(cols, list) and isinstance(rows, list) and \
					any(isinstance(r, list) for r in rows):
				out[rows_key] = _mask_rows(rows, cols)
		return out
	if isinstance(data, list):
		return [mask_data(v, under) for v in data]
	return mask_value(data) if under else data


# //// Neoffice — added: which requests and records are the hotel's. Upstream masks every /api answer of the site, refuses every
# //// print view and every Desk export to an account without Guest: View Contact. Kamra is installed on instances of an ERP where
# //// most people hold no role of a hotel: they would have lost the phone and email of their customers, the PDF of their invoices
# //// and their exports. The rule holds for what the hotel serves (its methods, its MCP, a record or report of the Kamra module).
# //// To remove when Kamra is installed only where a hotel is.
_HOTEL_METHODS = ("kamra.", "neohotel.")
_RESOURCE_PATH = re.compile(r"^/api/(?:v\d+/)?(?:resource|document|doctype)/([^/]+)")
_METHOD_PATH = re.compile(r"^/api/(?:v\d+/)?method/([^/]+)")
# the arguments of Frappe's own endpoints that name a doctype
_DOCTYPE_ARGS = ("doctype", "dt", "parent", "parent_doctype", "reference_doctype", "ref_doctype",
                 "attached_to_doctype", "doc", "docs")


def _is_hotel_doctype(name) -> bool:
	return isinstance(name, str) and bool(name) and \
		frappe.db.get_value("DocType", name, "module", cache=True) == "Kamra"


def _names_hotel_doctype(value) -> bool:
	"""A doctype by its name, a document, a list of either, or {doctype: names} (a PDF of several)."""
	if isinstance(value, str) and value.lstrip()[:1] in ("[", "{"):
		try:
			value = json.loads(value)
		except ValueError:
			return False
	if isinstance(value, dict):
		if "doctype" in value:
			return _names_hotel_doctype(value["doctype"])
		return any(_is_hotel_doctype(k) for k in value)
	if isinstance(value, (list, tuple)):
		return any(_names_hotel_doctype(v) for v in value)
	return _is_hotel_doctype(value)


def is_hotel_request(path: str, form) -> bool:
	form = form or {}
	method = _METHOD_PATH.match(path)
	if path == "/mcp" or path.startswith("/kamra") or \
			any(str(m or "").startswith(_HOTEL_METHODS) for m in (form.get("cmd"), method and method[1])):
		return True
	resource = _RESOURCE_PATH.match(path)
	if resource and _is_hotel_doctype(unquote(resource[1])):
		return True
	if form.get("report_name"):
		doctype, module = frappe.db.get_value(
			"Report", form["report_name"], ["ref_doctype", "module"]) or (None, None)
		if module == "Kamra" or _is_hotel_doctype(doctype):
			return True
	return any(_names_hotel_doctype(form.get(key)) for key in _DOCTYPE_ARGS if form.get(key))


# //// Neoffice — the ERP's portal has its own accounts, and a role for each thing they do there (a course, a request): 511 of the 532 of
# //// one site hold more than « Customer ». Upstream knows two kinds of accounts, a guest without a role and the staff: those customers were
# //// taken for staff without the right, and read a masked phone and email on the hotel's own pages. A role of a hotel is one that has a right
# //// on one of its documents, or one the application names.
@request_cache
def _hotel_roles() -> frozenset:
	from kamra.staff import ROLE_NAMES

	documents = frappe.get_all("DocType", filters={"module": "Kamra"}, pluck="name")
	given = [role for table in ("DocPerm", "Custom DocPerm")
	         for role in frappe.get_all(table, filters={"parent": ("in", documents)}, pluck="role", distinct=True)]
	return frozenset({*ROLE_NAMES, *given}) - _NO_ROLE


# "Customer", "Supplier": a customer of the ERP's portal books like any visitor, and holds no role of a hotel
_NO_ROLE = frozenset({"Guest", "All", "Desk User", "Customer", "Supplier"})


def can_view_contact(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	# a public page or a guest's own login shows the hotel's or their own
	# contact; the rule is for staff, who always hold a role
	# //// Neoffice — see _hotel_roles: an account of the portal without a role of the hotel is a visitor
	held = set(frappe.get_roles(user)) - _NO_ROLE
	if not held or (not held & _hotel_roles() and frappe.get_cached_value("User", user, "user_type") == "Website User"):
		return True
	# //// Neoffice — Frappe 15 has no custom permission types; compat_v15 reads the granted rows and defers to Frappe on 16
	return bool(compat_has_permission(*PERM, user=user, ignore_share_permissions=True))


def for_viewer(data):
	"""`data` as the signed-in user may see it."""
	return data if can_view_contact() else mask_data(data)


def mask_response(request, response):
	"""after_request: mask the JSON going back to a user without the right,
	and refuse them a Desk export (a file, which can't be masked)."""
	user = getattr(getattr(frappe.local, "session", None), "user", None)
	if response is None or not user:
		return
	path = getattr(request, "path", "") or ""
	cmd = (getattr(frappe.local, "form_dict", None) or {}).get("cmd")
	export = path.rsplit("/", 1)[-1] in _DESK_EXPORTS or cmd in _DESK_EXPORTS
	form = getattr(frappe.local, "form_dict", None) or {}
	try:
		if user == "Administrator" or not is_hotel_request(path, form):  # //// Neoffice — see is_hotel_request
			return
	except Exception:
		pass  # can't tell: masked, as upstream does
	try:
		around = reaches_hidden_contact(path, form)
	except Exception:
		around = True  # can't tell: treat as reaching contact
	if not export and not around and not (response.content_type or "").startswith("application/json"):
		return
	try:
		if can_view_contact(user):
			return
		if around:
			_refuse(response, 403, "Your role hides guest phone and email, so this request is not allowed.")
			return
		if export:
			_refuse(response, 403, "Your role hides guest phone and email, so it can't export from Desk.")
			return
		body = response.get_data()
		if body:
			response.set_data(json.dumps(mask_data(json.loads(body)), ensure_ascii=False))
	except Exception:
		# Frappe swallows a failing after_request hook and sends the
		# response as it was: never let that be the unmasked one
		frappe.log_error(title="Guest contact masking failed")
		_refuse(response, 500, "Could not hide guest contact details.")


def _refuse(response, status: int, message: str):
	response.set_data(json.dumps({"exc_type": "PermissionError", "message": message}))
	response.content_type = "application/json"
	response.headers.pop("Content-Disposition", None)
	response.status_code = status


def is_masked(key, value) -> bool:
	return is_contact_key(key) and isinstance(value, str) and MASK in value


def drop_masked(args: dict) -> dict:
	"""`args` without masked contact values: one sent back means "unchanged",
	and Kamra endpoints and tools read a missing field the same way."""
	return {k: v for k, v in args.items() if not is_masked(k, v)}


def drop_masked_input():
	"""before_request: drop_masked on the request's own fields."""
	form = frappe.local.form_dict
	masked = [k for k, v in form.items() if is_masked(k, v)]
	request = getattr(frappe.local, "request", None)
	# //// Neoffice — the hotel's requests only, see is_hotel_request
	if not masked or (request and not is_hotel_request(request.path or "", form)):
		return
	for key in masked:
		form.pop(key)


def keep_hidden_contact(doc, method=None):
	"""before_validate on every doctype: a contact field holding a masked
	value keeps what is stored (nothing, on a new record)."""
	if doc.meta.module != "Kamra":  # //// Neoffice — the hotel's records only, see is_hotel_request
		return
	for d in (doc, *doc.get_all_children()):
		for df in d.meta.get("fields", {"fieldtype": ("in", ("Data", "Small Text"))}):
			value = d.get(df.fieldname)
			if is_masked(df.fieldname, value):
				stored = None if d.is_new() else frappe.db.get_value(d.doctype, d.name, df.fieldname)
				d.set(df.fieldname, stored)
