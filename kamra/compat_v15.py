# //// Neoffice — added file (no upstream equivalent)
# Why: Kamra's actions (require_perm) are custom rights ("Permission Types") stored as check columns of DocPerm and
# Custom DocPerm. Frappe 16 creates those columns and answers has_permission() for them; Frappe 15 has neither, so
# every require_perm endpoint refused everyone but Administrator, and `bench migrate` died on the missing
# "Permission Type" doctype. This file creates the columns and answers the custom rights from the roles' grants.
# Remove when the fleet runs Frappe 16 (the native path below then takes over by itself).
import functools
import json
import pathlib

import frappe
from frappe.utils import cint, cstr

# Frappe 15 ignores custom fields on DocPerm (a core doctype) but takes them on Custom DocPerm: the grants live there
TARGETS = ("Custom DocPerm",)
STANDARD = frozenset((
	"select", "read", "write", "create", "delete", "submit", "cancel", "amend", "print", "email", "report",
	"import", "export", "share", "if_owner", "permlevel"))
RIGHTS = STANDARD - {"if_owner", "permlevel"}


@functools.lru_cache(maxsize=1)
def native() -> bool:
	"""True on Frappe 16, which has the Permission Type doctype. Read from Frappe's code, once: asked of the database at every check of
	a right, it cost a query each time, and read the installed apps while a test held another answer in their place."""
	return (pathlib.Path(frappe.__file__).parent / "core/doctype/permission_type").is_dir()


@functools.lru_cache(maxsize=1)
def _shipped_types() -> tuple:
	folder = pathlib.Path(frappe.get_app_path("kamra", "kamra", "permission_type"))
	return tuple(json.loads(f.read_text()) for f in sorted(folder.glob("*/*.json")))
@functools.lru_cache(maxsize=1)
def _shipped_doctypes() -> dict:
	"""{doctype name: its JSON definition} for Kamra's shipped doctypes."""
	out = {}
	for f in sorted(pathlib.Path(frappe.get_app_path("kamra", "kamra", "doctype")).glob("*/*.json")):
		d = json.loads(f.read_text())
		if d.get("doctype") == "DocType":
			out[d["name"]] = d
	return out
def ptype_names() -> list[str]:
	return sorted({d.get("perm_type") for d in _shipped_types() if d.get("perm_type")})
def permission_types() -> list:
	"""The Permission Type records: the doctype's rows on Frappe 16, the shipped JSON files on Frappe 15."""
	if native():
		return frappe.get_all("Permission Type", fields=["name", "doc_type", "perm_type"])
	return [frappe._dict(name=d["name"], doc_type=d["doc_type"], perm_type=d["perm_type"]) for d in _shipped_types()]
def granted_roles(pt) -> list:
	"""Roles the shipped doctype grants `pt` at level 0 (the standard DocPerm rows on Frappe 16)."""
	if native():
		return frappe.get_all("DocPerm", pluck="role", filters={"parent": pt.doc_type, "permlevel": 0, pt.perm_type: 1})
	rows = _shipped_doctypes().get(pt.doc_type, {}).get("permissions", [])
	return [r["role"] for r in rows if cint(r.get(pt.perm_type)) and not cint(r.get("permlevel"))]
def shipped_grants(doctype: str) -> list | None:
	"""Frappe 15: the level 0 permission rows `doctype` ships with, custom rights included. None on Frappe 16 (DocPerm has them)."""
	if native():
		return None
	return [r for r in _shipped_doctypes().get(doctype, {}).get("permissions", []) if not cint(r.get("permlevel"))]
def custom_rights(meta) -> set:
	"""Frappe 15: the custom rights the signed-in user holds on `meta` (get_role_permissions reports standard rights only)."""
	if native():
		return set()
	roles = set(frappe.get_roles())
	return {pt for pt in ptype_names()
	        if any(p.role in roles and cint(p.get(pt)) and not cint(p.permlevel) for p in meta.permissions)}
def restore_field(rows: list, doctype: str, field: str) -> list:
	"""Frappe 15's get_all drops, without a word, any requested field whose name contains "_seen" (a substring test meant
	for its optional `_seen` column) unless the table has that column: `last_seen` and `void_seen` never came back, so a
	printer showed offline and a cancelled kitchen line never cleared. Read the field with get_values instead."""
	if not rows or field in rows[0]:
		return rows
	values = dict(frappe.db.get_values(doctype, {"name": ["in", [r.name for r in rows]]}, ["name", field]))
	for r in rows:
		r[field] = values.get(r.name)
	return rows
def keep_empty_times() -> None:
	"""Frappe 15 fills every Time field of a new document with the current time (frappe.new_doc); Frappe 16 does it only
	for a default of "now". A booking without a planned time then showed one. Undone for Kamra's own doctypes only."""
	import frappe.model.create_new as create_new
	if int(frappe.__version__.split(".")[0]) >= 16 or getattr(create_new, "_kamra_empty_times", False):
		return
	original = create_new.set_dynamic_default_values
	def set_dynamic_default_values(doc, parent_doc, parentfield):
		original(doc, parent_doc, parentfield)
		meta = frappe.get_meta(doc["doctype"])
		if meta.module != "Kamra":
			return
		for df in meta.get("fields"):
			default = cstr(df.get("default"))
			if df.fieldtype == "Time" and default.lower() != "now" and not default.startswith(":"):
				doc[df.fieldname] = default or None
	create_new.set_dynamic_default_values = set_dynamic_default_values
	create_new._kamra_empty_times = True


def guard_guest_files() -> None:
	"""Frappe 15 has no `extend_doctype_class`: the hook that keeps a guest's ID scan to those who may open it on screen
	(kamra.authz.GuestFile) is read by nobody there. The same two rules are put on Frappe's own File, once per process."""
	# nosemgrep: frappe-monkey-patching-not-allowed -- Frappe 15 has no hook for it (Frappe 16: extend_doctype_class); gone with Frappe 15
	from frappe.core.doctype.file.file import File
	if int(frappe.__version__.split(".")[0]) >= 16 or getattr(File, "_kamra_guest_files", False):
		return
	from kamra.authz import _GUEST_FILES
	may_download, may_attach = File.is_downloadable, File.validate_private_file_access
	def is_downloadable(self):
		needs = self.is_private and _GUEST_FILES.get(self.attached_to_doctype)
		return bool(may_download(self) and (not needs or has_permission(self.attached_to_doctype, needs)))
	def validate_private_file_access(self):
		may_attach(self)
		rows = self.file_url and frappe.get_all("File", pluck="name", filters={
			"file_url": self.file_url, "is_private": 1, "name": ["!=", self.name or ""],
			"attached_to_doctype": ["in", list(_GUEST_FILES)]})
		if rows and not any(frappe.get_doc("File", row).is_downloadable() for row in rows):
			raise frappe.PermissionError
	File.is_downloadable, File.validate_private_file_access = is_downloadable, validate_private_file_access
	File._kamra_guest_files = True


def prepare_process(**kwargs) -> None:
	"""before_request and before_job: what this file changes in Frappe 15 itself, in this process. hooks.py alone does not do
	it: Frappe keeps the hooks of every app in its cache, and a worker that reads them there never runs hooks.py."""
	keep_empty_times()
	guard_guest_files()


def response_headers(local=None):
	"""The headers a page adds to its answer. Frappe 15 has no place for them: kept here, and put on by send_response_headers."""
	local = frappe.local if local is None else local
	if hasattr(local, "response_headers"):
		return local.response_headers
	if not hasattr(local, "kamra_response_headers"):
		from werkzeug.datastructures import Headers
		local.kamra_response_headers = Headers()
	return local.kamra_response_headers


def send_response_headers(request=None, response=None) -> None:
	"""after_request, last of Kamra's: Frappe 16 does it by itself, and response_headers() keeps nothing here."""
	kept = getattr(frappe.local, "kamra_response_headers", None)
	if kept and response is not None:
		response.headers.update(kept)


def session_data(text: str | None) -> dict:
	"""What a session's row holds: JSON on Frappe 16, the text of a Python dict on Frappe 15."""
	import frappe.sessions
	return frappe.parse_json(text or "{}") if native() else frappe.safe_eval(text or "{}")


def stored_sid(sid):
	"""The name a session is kept under, in `Sessions` and in the cache: its id on Frappe 15, a hash of it on the latest Frappe 16."""
	import frappe.sessions
	return frappe.sessions.hash_sid(sid) if hasattr(frappe.sessions, "hash_sid") else sid


def outside_tests():
	"""For the tests: the block runs as on a real site (Frappe 16 reads frappe.in_test, Frappe 15 frappe.flags.in_test)."""
	from unittest.mock import patch
	if hasattr(frappe, "in_test"):
		return patch.object(frappe, "in_test", False)
	return patch.dict(frappe.local.flags, in_test=False)


def ensure_columns() -> int:
	"""Frappe 15: one check column per Permission Type on DocPerm and Custom DocPerm, before the doctypes sync."""
	if native():
		return 0
	made = 0
	for dt in TARGETS:
		for name in ptype_names():
			if not frappe.db.exists("Custom Field", {"dt": dt, "fieldname": name}):
				frappe.get_doc({"doctype": "Custom Field", "dt": dt, "fieldname": name, "fieldtype": "Check",
				                "label": name.replace("_", " ").title()}).insert(ignore_permissions=True)
				made += 1
	if made:
		frappe.clear_cache()
	return made


def seed_grants() -> int:
	"""Frappe 15: a doctype's JSON permission rows cannot carry the custom rights (DocPerm has no such columns), so copy
	each Kamra doctype's rows, custom rights included, into Custom DocPerm, once per doctype. Custom DocPerm replaces
	the standard rows wholesale, which is why every right is copied. What a hotel changes afterwards is theirs."""
	if native():
		return 0
	made = 0
	for f in sorted(pathlib.Path(frappe.get_app_path("kamra", "kamra", "doctype")).glob("*/*.json")):
		d = json.loads(f.read_text())
		if d.get("doctype") != "DocType" or not d.get("permissions"):
			continue
		if frappe.db.exists("Custom DocPerm", {"parent": d["name"]}):
			continue
		for row in d["permissions"]:
			# a new Custom DocPerm is born with "read" and "export" on: what the JSON does not give is said, or it is given
			frappe.get_doc({**dict.fromkeys(RIGHTS, 0), **{k: v for k, v in row.items() if k not in ("doctype", "name")},
			                "doctype": "Custom DocPerm", "parent": d["name"], "parenttype": "DocType",
			                "parentfield": "permissions"}).insert(ignore_permissions=True)
			made += 1
		frappe.clear_cache(doctype=d["name"])
	return made


def take_back_unshipped() -> int:
	"""What seed_grants gave by mistake until v2.8.13: "read" and "export", on by default on a new Custom DocPerm, stayed on for the
	roles Kamra gives neither (housekeeping read the till's sessions, the revenue manager the bills). Run once, by a patch, on either
	version of Frappe: the rows a site made on Frappe 15 follow it to Frappe 16."""
	changed = 0
	for doctype, d in _shipped_doctypes().items():
		for shipped in d.get("permissions") or []:
			# a role may hold two rows, one of them for the records it owns (`if_owner`): each is judged on its own
			row = {"parent": doctype, "role": shipped["role"], "permlevel": cint(shipped.get("permlevel")),
			       "if_owner": cint(shipped.get("if_owner"))}
			for right in ("read", "export"):
				if cint(shipped.get(right)):
					continue
				for name in frappe.get_all("Custom DocPerm", pluck="name", filters={**row, right: 1}):
					frappe.db.set_value("Custom DocPerm", name, right, 0)
					changed += 1
	if changed:
		frappe.clear_cache()
	return changed


def has_permission(doctype, ptype="read", doc=None, user=None, **kwargs):
	"""frappe.has_permission, also for Kamra's custom rights on Frappe 15."""
	if ptype in STANDARD or native():
		return frappe.has_permission(doctype, ptype, doc=doc, user=user, **kwargs)
	from kamra.authz import perm_roles

	user = user or frappe.session.user
	allowed = user == "Administrator" or bool(set(frappe.get_roles(user)) & set(perm_roles(doctype, ptype)))
	if not allowed and kwargs.get("throw"):
		frappe.throw(frappe._("No permission for {0}").format(doctype), frappe.PermissionError)
	return allowed
