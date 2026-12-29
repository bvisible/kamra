# //// Neoffice — added file (no upstream equivalent)
"""The English sentences the server can put in front of a person, read from the code itself.

Five kinds, by the way each one reaches the screen:

* asked      `_("…")`, or `_tr("…", lang)`: Frappe translates it from `kamra/locale/fr.po`;
* said       thrown, raised or carried by an answer without `_()`: `kamra.neoffice_phrases` puts its French in the answer, from the same file;
* tables     the labels and helps of the settings, of the reports and of the step lists: the screens translate them (`t(spec.hint)`), from
             `frontend/src/i18n/locales/fr.json`;
* journal    what the activity log says of an action (`rationale=`), and the name of the action (« post_charge », shown « post charge »): the
             first is said like the others, the screen translates the second;
* records    what the log says of a record saved or deleted (`kamra.activity`, since v2.8.16): « menu item changed », « Price 12 → 14 ». Its
             name and the labels of its fields are read in the doctypes themselves;
* left       a prompt, a header, a log line, an answer written in the guest's language: listed by hand in `kamra/neoffice_phrases.json`,
             so that nothing is left out unread.

`asked_by_name` in that file: a text kept in a table and asked through its name (`_(text, lang=lang)`), which no reader of the code sees.

`python -I kamra/tests/neoffice_sentences.py` prints what is missing, `--json` the same for a tool."""

import ast
import json
import pathlib
import re

APP = pathlib.Path(__file__).resolve().parents[1]
LISTS = APP / "neoffice_phrases.json"
SCREENS = APP.parent / "frontend/src/i18n/locales/fr.json"
CATALOGUE = APP / "locale/fr.po"

# What no person of a hotel reads: the tests, the patches, the demo and the scripts, and what is written for an AI model.
NOT_READ = ("/tests/", "/patches/", "/scripts/", "/demo", "/seed", "/neoffice_phrases.py")
# Their `_()` is read, the rest is not: written for an AI model, for the tax office of another country, or for the Marketplace, which
# NeoHôtel hides.
ASKED_ONLY = ("/mcp", "/assistant.py", "/agent", "/zatca/", "/marketplace.py")
COUNTRY_PACK = re.compile(r"/localization/(?!__init__)\w+")
# What a new hotel is given, shown by the screens in the reader's language: its transaction codes and its reasons.
GIVEN = ("CHARGE_TYPE_TO_CODE", "PAYMENT_CODES", "ROUNDING_CODE", "DEFAULT_REASONS")
# The tables whose words the screens translate themselves.
TABLES = ("settings.py", "sop.py", "custom_reports.py", "staff.py", "webhooks.py", "engines/builtin.py")
RECORDED = ("added", "changed", "deleted")  # what `kamra.activity` says was done with a record
QUIET_CALLS = {
	"log_error", "sql", "get_all", "get_list", "get_value", "get_single_value", "set_value", "exists", "count", "delete",
	"compile", "sub", "match", "search", "fullmatch", "info", "warning", "error", "debug", "exception", "print", "add_comment",
	"get_doc", "new_doc", "get_cached_doc", "get_cached_value", "getenv", "strptime", "strftime", "db_set", "enqueue",
}
QUIET_WORDS = {"rationale", "order_by", "filters", "or_filters", "action_type", "doctype", "remarks", "fields"}
CODE = re.compile(
	r"SELECT |FROM `|INSERT |UPDATE `|ORDER BY|\bWHERE\b|</|<html|%\(|IFNULL|COALESCE|^[A-Z0-9_:;=/.-]+$|^[A-Z]+[:;][A-Z{-]"
	r"|^\(?'|application/|https?://\S+$|[\"']>|\b[a-z]+\.[a-z_]+ (?:IN|IS|!=) |\bIN \("
)


_GAP = re.compile(r"\{\w*\}")


def action(code):
	"""The name of an action as the activity log shows it (`prettyAction`, screens/Agents.tsx)."""
	return re.sub(r"^copilot_", "", code).replace("_", " ")


def _name(func):
	return func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")


def template(node):
	"""The sentence a node writes, `{0}` where a value goes, or None when it writes none of its own."""
	parts = []

	def add(n):
		if isinstance(n, ast.Constant):
			parts.append(n.value if isinstance(n.value, str) else None)
		elif isinstance(n, ast.JoinedStr):
			for value in n.values:
				add(value) if isinstance(value, ast.Constant) else parts.append(None)
		elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
			add(n.left)
			add(n.right)
		else:
			parts.append(None)

	add(node)
	if not any(parts):
		return None
	out, at = "", 0
	for part in parts:
		if part is None:
			out, at = out + "{%d}" % at, at + 1
		else:
			out += part
	return out


def _is_sentence(text, words=3):
	text = (text or "").strip()
	return (
		bool(re.match(r"[A-Z({\"'0-9]", text))
		and len(re.findall(r"[A-Za-z']{2,}", re.sub(r"\{\w*\}", " ", text))) >= words
		and bool(re.search(r"[a-z]", text))
		and not CODE.search(text)
	)


def _is_short(text):
	"""What `_is_sentence` leaves out and a person reads all the same: a word or two around a value (« Checked in - {0} », « - Room {0} »), a
	word with its full stop, or a sentence that starts small (« no room number », in the list of what an import refuses). A bare word or two
	are left out: a value of a field, that the code compares."""
	text = (text or "").strip()
	words = re.findall(r"[A-Za-z']{2,}", re.sub(r"\{\w*\}", " ", text))
	if not words or CODE.search(text) or not re.search(r"[a-z]", text):
		return False
	if re.match(r"[a-z]", text):
		return len(re.findall(r"(?:^|\s)[\"'(]?[A-Za-z'-]{2,}(?=[\s,.;:)\"']|$)", re.sub(r"\{\w*\}", " ", text))) >= 4
	return bool(re.match(r"[-·|(,\s]*[A-Z{\"'0-9]", text) and (_GAP.search(text) or text[-1] in ".!?…"))


class _Reader(ast.NodeVisitor):
	def __init__(self, path, doctypes, found):
		self.path, self.doctypes, self.found = path, doctypes, found
		self.table = path.endswith(TABLES)
		self.journal = False
		self.given = found["given"]
		self.asked_only = any(part in "/" + path for part in ASKED_ONLY) or bool(COUNTRY_PACK.match("/" + path))

	def _keep(self, kind, text, node):
		if kind != "asked" and self.asked_only and not self.journal:
			return
		if self.table or self.journal:  # « Unit owner » is a role before it is a document
			self.found[kind].setdefault(text, f"{self.path}:{node.lineno}")
		elif text.strip().lower().replace(" ", "_").replace("-", "_") not in self.doctypes:
			self.found[kind].setdefault(text, f"{self.path}:{node.lineno}")

	def _body(self, node):
		for child in node.body:
			if not (isinstance(child, ast.Expr) and isinstance(child.value, ast.Constant)):  # a docstring
				self.visit(child)

	def visit_Assign(self, node):
		if getattr(node.targets[0], "id", "") not in GIVEN:
			return self.generic_visit(node)
		for row in ast.walk(node.value):
			for word in row.elts[1:3] if isinstance(row, ast.Tuple) else ():  # its name, and its group or what it is a reason for
				if isinstance(word, ast.Constant):
					self.given[word.value] = f"{self.path}:{word.lineno}"

	visit_Module = visit_ClassDef = visit_FunctionDef = visit_AsyncFunctionDef = _body

	def visit_Call(self, node):
		name = _name(node.func)
		first = node.args[0] if node.args else None
		if name in ("_", "_lt", "_tr") and first is not None:
			text = template(first)
			if text and re.search(r"[A-Za-z]{2}", text):
				self._keep("asked", text, node)
			return
		if name in ("throw", "msgprint") and first is not None:
			self._thrown(first, node)
			return
		if name in QUIET_CALLS:
			return
		args = [arg for held in node.args for arg in ([held, held] if isinstance(held, ast.Starred) else [held])]  # `*(doctype, name)` stands for two
		if name == "noted" or name == "log_row" and args[5:]:  # what somebody typed, behind what was done: « . Note: ask Paul first »
			label = next((a.value for a in node.args[1:2] if name == "noted" and isinstance(a, ast.Constant)), "Note" if name == "noted" else "Reason")
			self.found["written"].setdefault(f". {label}: {{0}}", f"{self.path}:{node.lineno}")
			if name == "noted":
				return
		if name == "log_row" or name in ("log_action", "_log") and not self.path.endswith("whatsapp.py"):  # whose `_log` keeps a message
			self._logged(node, first, name)
			return
		if self.table and name in ("S", "Section", "Module"):
			shown = [*node.args[1:3], *(k.value for k in node.keywords if k.arg in ("hint", "options", "unit", "related"))]
			units = [k.value for k in node.keywords if k.arg == "unit"]
			for value in shown:
				for word in ast.walk(value):
					if isinstance(word, ast.Constant) and re.match(r"[A-Z].*[a-z]{2}" if value not in units else r"[a-z]", str(word.value)):
						self._keep("tables", word.value, node)
		self.generic_visit(node)

	def _logged(self, node, first, name):
		"""An action in the activity log: its name, and what it says of itself."""
		named = [k.value for k in node.keywords if k.arg == "action_type"]  # by its name, or by its place: the second one after a document
		if not named:
			named = [first] if name != "_log" or isinstance(first, ast.Constant) else [first, *node.args[1:2]]
		for word in (w for value in named if value is not None and not isinstance(value, ast.JoinedStr) for w in ast.walk(value)):
			if isinstance(word, ast.Constant) and isinstance(word.value, str) and re.fullmatch(r"[a-z][a-z_.]*[a-z]", word.value):
				self.found["actions"].setdefault(action(word.value), f"{self.path}:{node.lineno}")
		at = {"log_action": slice(5, 6), "log_row": slice(4, 5)}.get(name, slice(1, None))
		args = [arg for held in node.args for arg in ([held, held] if isinstance(held, ast.Starred) else [held])]  # `*(doctype, name)` stands for two
		said = [k.value for k in node.keywords if k.arg in ("rationale", "text")] or args[at]
		self.journal = True
		for value in said:
			self.visit(value)
		self.journal = False

	def _thrown(self, first, node):
		text = template(first)
		if text and re.search(r"[A-Za-z]{2}", re.sub(r"\{\w*\}", "", text)):
			self._keep("said", text, node)
		if not isinstance(first, ast.Constant):
			self.visit(first)

	def visit_Raise(self, node):
		if isinstance(node.exc, ast.Call) and node.exc.args and "frappe" in ast.unparse(node.exc.func):
			self._thrown(node.exc.args[0], node)

	def visit_keyword(self, node):
		if node.arg not in QUIET_WORDS:
			self.visit(node.value)

	def visit_Dict(self, node):
		for key, value in zip(node.keys, node.values, strict=True):
			if not (isinstance(key, ast.Constant) and key.value in QUIET_WORDS):
				self.visit(value)

	def _value(self, node):
		text = template(node)
		if text:
			self.found["written"].setdefault(text, f"{self.path}:{node.lineno}")
		if text and (
			_is_sentence(text, 2 if self.table else 3)
			or (not self.table and _is_short(text))
			or (self.journal and re.search(r"[A-Za-z]{3}", _GAP.sub("", text)) and not re.fullmatch(r"[a-z_]+", text))
		):
			self._keep("tables" if self.table and not self.journal else "said", text, node)
			self._inside(node)
		elif not isinstance(node, ast.Constant):
			self.generic_visit(node)

	def _inside(self, node):
		"""What fills the gaps of a sentence already kept: another sentence, sometimes."""
		if isinstance(node, ast.JoinedStr):
			for part in node.values:
				if isinstance(part, ast.FormattedValue):
					self.visit(part.value)
		elif isinstance(node, ast.BinOp):
			for side in (node.left, node.right):
				if isinstance(side, (ast.JoinedStr, ast.BinOp)):
					self._inside(side)
				elif not isinstance(side, ast.Constant):
					self.visit(side)

	visit_Constant = visit_JoinedStr = visit_BinOp = _value


def read(app=APP):
	"""{kind: {sentence: "file.py:line"}} of the code under `app`; `written`: every text, a sentence or not."""
	found = {"asked": {}, "said": {}, "tables": {}, "written": {}, "actions": {}, "given": {}}
	doctypes = {p.name for p in (app / "kamra/doctype").iterdir()}
	for path in sorted(app.rglob("*.py")):
		rel = "/" + path.relative_to(app).as_posix()
		if not any(part in rel for part in NOT_READ):
			_Reader(rel[1:], doctypes, found).visit(ast.parse(path.read_text()))
	return found


def records(app=APP):
	"""{« menu item »: its doctype} and {« Price »: a doctype that has it}: what `kamra.activity` writes of a record somebody saved."""
	source = ast.parse((app / "activity.py").read_text())
	silent = next(  # SKIPPED = frozenset({...}): logs and queues, a row about them says nothing
		{word.value for word in ast.walk(node.value) if isinstance(word, ast.Constant)}
		for node in source.body if isinstance(node, ast.Assign) and node.targets[0].id == "SKIPPED"
	)
	names, labels = {}, {}
	for path in sorted(app.glob("kamra/doctype/*/*.json")):
		held = json.loads(path.read_text())
		if held.get("doctype") != "DocType" or held.get("istable") or held["name"] in silent:
			continue
		names[held["name"].lower().replace("-", " ")] = held["name"]
		for field in held["fields"]:
			hidden = field.get("read_only") and field["fieldname"] != "status"
			if field.get("label") and not hidden and field["fieldtype"] not in ("Section Break", "Column Break", "Tab Break", "HTML", "Button"):
				labels.setdefault(field["label"], held["name"])
	return names, labels


def catalogue(path=CATALOGUE, context=None):
	"""{msgid: msgstr} of a PO file, the empty and the uncertain ones left out; `context`: the entries that have this one."""
	out = {}
	if not path.exists():
		return out
	for block in path.read_text().split("\n\n"):
		held = re.search(r'^msgctxt "(.*)"', block, re.M)
		if re.search(r"^#,.*fuzzy", block, re.M) or (held[1] if held else None) != context:
			continue
		both = re.search(r'^msgid ((?:"(?:[^"\\]|\\.)*"\s*)+)msgstr ((?:"(?:[^"\\]|\\.)*"\s*)+)', block, re.M)
		if both:
			key, value = ("".join(ast.literal_eval(line) for line in part.strip().splitlines()) for part in both.groups())
			if key and value:
				out[key] = value
	return out


def lists():
	empty = {"said": [], "asked_by_name": [], "left": [], "said_by_another_app": [], "spelled": {}, "inside": [], "lines": {}, "journal": {}, "journal_by_hand": [], "pieces": []}
	return {**empty, **(json.loads(LISTS.read_text()) if LISTS.exists() else {})}


def missing(app=APP):
	"""What has no French, or is in no list: {what is wrong: {sentence: where}}."""
	found, held, french = read(app), lists(), catalogue()
	screens = json.loads(SCREENS.read_text()) if SCREENS.exists() else None
	placed = {s for name in ("said", "asked_by_name", "left", "spelled", "lines", "journal", "pieces") for s in held[name]}
	spelled = [s for sentences in held["spelled"].values() for s in sentences]
	journal = [s for template, sentences in held["journal"].items() for s in sentences or [template]]
	# a word another application of the desk says already stays empty in the catalogue: the last one loaded would speak for all of them
	out = {
		"asked, no French in locale/fr.po": {
			s: at for s, at in found["asked"].items() if s not in french and s not in held["said_by_another_app"]
		},
		"said without _(), in no list of neoffice_phrases.json": {
			s: at for s, at in found["said"].items() if s not in placed and s not in (screens or {})
		},
		"in a list, no French in locale/fr.po": {
			s: LISTS.name for s in [*held["said"], *held["asked_by_name"], *spelled, *journal, *held["journal_by_hand"], *held["pieces"]]
			if s not in french and s not in held["said_by_another_app"]
		},
		"inside a sentence, no French of the context NeoHotel in locale/fr.po": {
			s: LISTS.name for s in [*held["inside"], *(s for pieces in held["lines"].values() for s in pieces)] if s not in catalogue(context="NeoHotel")
		},
		"in a list, no longer in the code": {
			s: LISTS.name for s in placed if not any(s in kind for kind in found.values())
		},
	}
	if screens is not None:
		out["shown by a screen, no French in fr.json"] = {
			s: at for s, at in {**found["actions"], **found["tables"]}.items() if s not in screens and s not in placed
		} | {s: at for s, at in found["given"].items() if s not in screens}
		names, labels = records(app)
		out["name of a record in the activity log, no French in fr.json"] = {
			f"{name} {done}": at for name, at in names.items() for done in RECORDED if f"{name} {done}" not in screens
		}
		out["label of a field in the activity log, no French in fr.json, nor of the context NeoHotel in locale/fr.po"] = {
			label: at for label, at in labels.items() if label not in screens and label not in catalogue(context="NeoHotel")
		}
	return {what: rows for what, rows in out.items() if rows}


if __name__ == "__main__":
	import sys

	rows = missing()
	if "--json" in sys.argv:
		print(json.dumps(rows, indent=1, ensure_ascii=False))
	else:
		for what, sentences in rows.items():
			print(f"{len(sentences)} {what}")
			for sentence, at in sentences.items():
				print(f"   {at}  {sentence[:160]!r}")
	sys.exit(1 if rows else 0)
