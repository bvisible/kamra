# //// Neoffice — added file (no upstream equivalent)
"""What the server says without asking for its translation, in the reader's language.

Upstream writes some six hundred sentences straight into its refusals (`frappe.throw("Choose at least one role.")`), its answers (`"summary":
"Baseline from your own history…"`) and its records (a notification, the note of a no-show): they reach the screen in English whatever the
language. Rewriting each line with `_()` would put our mark on seven hundred lines of upstream, taken again at every merge. The sentences are
listed in `neoffice_phrases.json` instead, their French is in `locale/fr.po` with the others, and it is put in the answer on its way out.

* only an answer of the hotel, in JSON, to a reader whose language is not English;
* only a whole value: a sentence of the list, or a template of it (« Room {0} is empty - needs cleaning ») filled in;
* a document read or saved through Frappe's own endpoints keeps its texts: only the refusals of the answer are translated;
* a value a setting or the code compares is not a sentence: it is in the list `left`, and goes out as it is;
* a sentence made of pieces (« Checked in - {0}{1} », where {1} is « - Room 12 » or nothing) is in `spelled`, with each sentence it becomes;
* a value or a name somebody could have given (« Wedding », « Room {0} ») is said inside another sentence and never alone: the list `inside`,
  whose French has the context « NeoHotel » in the catalogue, so that it speaks for no other application of the desk;
* what the activity log says of an action (`rationale`: « Voided {0} {1} by {2} ») is in `journal`, and the ends it may have (« ; moved {0} »)
  in `pieces`: only looked for under the names an answer gives it (JOURNAL), and what fills them is said in the words of the screens;
* what it says of a record saved or deleted (`kamra.activity`: « Rösti: Price CHF 12.00 → CHF 14.00, Description changed ») is read part by part:
  the French of a field's label is the one of the screens, else the one of the catalogue under the context « NeoHotel »;
* the line of a bill the hotel posts itself (« Room 101 · STD · 2 extra beds », « VOID: … ») is said piece by piece: the pieces are in `lines`,
  under the context « NeoHotel », and looked for in such a line only (`line`). What a person typed on a bill stays as it was typed. A paper
  that is not an answer (the invoice of the accounts, a bill sent by e-mail) asks for it by `line_in`;
* whatever goes wrong, the answer goes out as it was.

`kamra/tests/test_neoffice_french.py` refuses a new sentence that has no French or is in no list. To be removed when upstream asks for the
translation of what it says."""

import json
import re
from operator import itemgetter
from pathlib import Path

import frappe
from frappe.utils import cint
from frappe.utils.caching import site_cache

LISTS = Path(__file__).with_suffix(".json")
SCREENS = Path(__file__).parents[1] / "frontend/src/i18n/locales"  # one dictionary a language, the one the screens are built with
JOURNAL = {"rationale", "change", "detail"}  # the log itself, the history of a room, the report of what was voided
CONTEXT = "NeoHotel"
_GAP = re.compile(r"\{\w*(?:[:!][^{}]*(?:\{\w*\}[^{}]*)*)?\}")  # {0}, {name}, {0:,.2f}, {1:,.{digits}f}
_EXCEPTION = re.compile(r"^([\w.]+(?:Error|Exception|Expired|Missing)): (.+)$", re.S)
LONGEST = 2000  # a value longer than any sentence is a page, a letter or a file
DEEPEST = 2  # a sentence in a sentence: « Night audit for {0} was held - {1}. »
RECORDS = re.compile(r"guest_list_changed|(?!document_)\w+_(?:added|deleted)")  # a record made or deleted, the people of a room: facts, no sentence
TYPED = re.compile(r"\. (?:Note|Reason): ")  # kamra.activity.noted: behind it, what somebody typed
COUNT = re.compile(r"(?:\A|(?<=[:,] ))(\d+) of (\d+)(?= )")  # « Bag 3: 2 of 4 Shirt, 1 of 1 Tie »: 2/4, in any language
NIGHTLY = {"Room", "Meal Plan"}  # the lines of a night, where an answer does not say who posted them
UNDONE = ("VOID: ", "Reversal: ")  # written before the text of the line that is taken back
OWN_LETTERS = 8  # a template with fewer (« {0} missing ») is a sentence of the log, never what somebody typed inside one


def _pattern(template: str):
	"""The words of a template, and anything where a value goes; the names of the gaps in their order."""
	names, out, at = [], "", 0
	for gap in _GAP.finditer(template):
		out += re.escape(template[at : gap.start()]) + "(.*?)"
		names.append(re.match(r"\{(\w*)", gap[0])[1])
		at = gap.end()
	return re.compile(out + re.escape(template[at:]), re.S), names


def _edge(text: str) -> tuple[str, str]:
	"""The first and the last word of a sentence, "" where a value goes: a template is only tried on the values that have its own."""
	words = text.split()
	return tuple("" if _GAP.search(word) else word for word in (words[0], words[-1])) if words else ("", "")


def _length(pair) -> int:
	return len(pair[0])


class Phrasebook:
	"""Sentences and what stands for each: {English: French}, or the other way round. `inside`: what is only said inside another one."""

	journal = lines = None

	def __init__(self, pairs, inside=()):
		self.exact, self.templates = {}, {}
		self.inside = Phrasebook(inside) if inside else None
		for source, target in pairs:
			if not _GAP.search(source):
				self.exact[source] = target
				continue
			rx, names = _pattern(source)
			self.templates.setdefault(_edge(source), []).append((len(_GAP.sub("", source)), rx, names, target))
		for rows in self.templates.values():  # the most words first: « {0} {1}: not in Kamra » before « {0}: … »
			rows.sort(key=itemgetter(0), reverse=True)

	def __bool__(self):
		return bool(self.exact or self.templates or self.lines)

	def find(self, text: str):
		"""(what stands for `text`, the values of its gaps), or None."""
		if text in self.exact:
			return self.exact[text], {}
		words = text.split()
		first, last = words[0], words[-1]
		for edge in ((first, last), (first, ""), ("", last), ("", "")):
			for _words, rx, names, target in self.templates.get(edge, ()):
				if hit := rx.fullmatch(text):
					return target, dict(zip(names, hit.groups(), strict=True))
		return None

	def say(self, text, deep: int = DEEPEST):
		if not isinstance(text, str) or len(text) > LONGEST or not text.strip():
			return text
		found = self.inside.find(text) if self.inside and deep < DEEPEST else None
		if not found and (len(text) <= 3 or " " not in text.strip()):
			return text
		found = found or self.find(text)
		if not found:  # several refusals in one line: « no guest name; unreadable date(s) »
			return "; ".join(self.say(part, deep) for part in text.split("; ")) if "; " in text else text
		target, values = found
		values = {k: self.say(v, deep - 1) if deep else v for k, v in values.items()}
		return _GAP.sub(lambda gap: values.get(re.match(r"\{(\w*)", gap[0])[1], gap[0]), target)


	def line(self, row) -> str:
		"""The text of a line of a bill: `row` is the line itself, or what an answer says of it."""
		text = row.get("description")
		if not self.lines or not isinstance(text, str) or len(text) > LONGEST:
			return self.say(text)
		undone = next((words for words in UNDONE if text.startswith(words)), "")
		text, dash, reason = text[len(undone) :].partition(" - ") if undone else (text, "", "")  # the reason stays as it was typed
		posted = row.get("auto_posted")
		if row.get("charge_type") in NIGHTLY if posted is None else cint(posted):
			text = self.pieces_of(text)
		said = self.say(text) + dash + reason
		return self.lines.filled(undone + "{0}", said) if undone else said

	def pieces_of(self, text: str) -> str:
		"""« Room 101 · STD · extra bed », « Breakfast × 2 adult(s) ». « Room Revenue », alone, is the name of something."""
		pieces = text.split(" · ")
		if not self.lines or (len(pieces) == 1 and not text.endswith(" adult(s)")):
			return text
		return " · ".join(self.lines.filled(piece) for piece in pieces)

	def filled(self, text: str, *values: str) -> str:
		"""What stands for `text` with the values it holds, or with these; the text itself when it is not known."""
		if not (found := self.find(text) if text.strip() else None):
			return text
		at = iter(values or found[1].values())
		return _GAP.sub(lambda gap: next(at), found[0])


class Journal(Phrasebook):
	"""What the activity log says. Its sentences carry a name of the hotel (« Checked In », « Food & Beverage »), the label of a setting, and what
	somebody typed, which stays as it was typed."""

	def __init__(self, pairs, pieces=(), screens=None, charges=(), ordinary=None, labels=None):
		super().__init__(pairs)
		self.labels = labels or {}
		one = "|".join(map(re.escape, sorted(self.labels, key=len, reverse=True)))
		self.label = re.compile(rf"(?:\A|(?<=: ))({one})(?=[ :])") if one else None
		self.next_label = re.compile(rf", (?=(?:{one})[ :])") if one else None
		self.screens, self.ordinary = screens or {}, ordinary
		self.pieces = [(piece, *_pattern(piece), said) for piece, said in sorted(pieces, key=_length, reverse=True)]
		self.names = {name for name in charges if self.screens.get(name)}
		long = sorted((name for name in self.names if " " in name), key=len, reverse=True)
		self.charges = re.compile("|".join(map(re.escape, long))) if long else None

	def say(self, text, deep: int = DEEPEST):
		if not isinstance(text, str) or len(text) > LONGEST or not text.strip():
			return text
		typed = TYPED.search(text)
		head = text[: typed.start()] if typed else text
		if (said := self._record(head)) != head:
			return said + self._ends(text[len(head) :])
		found = self.find(text)
		if not found:
			said = self.ordinary.say(text, deep) if self.ordinary else text
			if said != text:
				return said
			if typed:
				return self.say(head, deep) + self._ends(text[len(head) :])
			name, colon, rest = text.partition(": ")
			if colon and name in self.names:  # a charge, its name and what it is for: « Minibar: two waters CHF 9 »
				return f"{self.screens[name]}\u00a0: {self._ends(rest)}"
			if colon and (said := self.say(rest)) != rest:  # an order, and what was done with it: « Table 4: order confirmed »
				return f"{self._value(name)}\u00a0: {said}"
			return self._ends(text)
		if self.charges:  # first: « Food & Beverage 12.00 » fills two gaps, and neither has the name whole
			found = self.find(self.charges.sub(lambda name: self.screens[name[0]], text)) or found
		target, values = found
		values = {k: self._value(v) for k, v in values.items()}
		return _GAP.sub(lambda gap: values.get(re.match(r"\{(\w*)", gap[0])[1], gap[0]), target)

	def record(self, text: str) -> str:
		"""The row of a record made or deleted, or of the people put on a room."""
		said = self._record(text, new=True) if len(text) <= LONGEST else text
		return said if said != text else self.say(text)

	def _record(self, text: str, new: bool = False) -> str:
		"""What `kamra.activity` writes of a record: its title, then the fields that changed, or those of a `new` one (« Price CHF 12.00, Outlet Bar »),
		which are only looked for under the name of its action: what somebody typed may start with the name of a field (« Guest changed their mind »)."""
		start = self.label.search(text) if self.label else None
		if not start or not (new or re.search(r" changed(?:, |\Z)| → |: [+-] ", text[start.start() :])):
			return text
		said = []
		for part in self.next_label.split(text[start.start() :]):
			name = self.label.match(part)
			if not name:
				return text
			label, rest = self.labels[name[1]], part[name.end() :]
			if rest == " changed":
				said.append(self._piece("{0} changed", label))
			elif rest.startswith(":"):
				said.append(f"{label}\u00a0{rest}")
			else:
				said.append(f"{label} " + " → ".join(self._answer(value) for value in rest[1:].split(" → ")))
		title = text[: start.start()].removesuffix(": ")
		return (f"{title}\u00a0: " if title else "") + ", ".join(said)

	def _answer(self, value: str) -> str:
		"""The value of a field: « yes », « no », « none », a choice of its list, or what somebody typed."""
		return self.screens.get(value.capitalize(), value).lower() if value in ("yes", "no", "none") else self.screens.get(value, value)

	def _piece(self, piece: str, value: str) -> str:
		return next((said.replace("{0}", value) for text, _rx, _names, said in self.pieces if text == piece), piece.replace("{0}", value))

	def _value(self, text: str) -> str:
		if not text.strip():
			return text
		if known := self.screens.get(text):
			return known
		found = self.find(text)
		if found and len(re.findall(r"[A-Za-z]", _GAP.sub("", found[0]))) >= OWN_LETTERS:
			return self.say(text)
		if self.ordinary and (said := self.ordinary.pieces_of(text)) != text:  # the line of a night that was voided, moved or corrected
			return said
		if self.ordinary and (said := self.ordinary.say(text, DEEPEST - 1)) != text:
			return said
		if ", " in text and all(part in self.screens for part in text.split(", ")):  # the settings somebody changed
			return ", ".join(self.screens[part] for part in text.split(", "))
		for _piece, rx, names, said in self.pieces:
			if hit := rx.fullmatch(text):
				values = {k: self._value(v) for k, v in zip(names, hit.groups(), strict=True)}
				return _GAP.sub(lambda gap, values=values: values[gap[0][1:-1]], said)
		return self._ends(text)

	def _ends(self, text: str) -> str:
		"""« 12 → 14 · re-priced CHF 90 → CHF 120 (confirmed) »: the pieces nobody types. « from {0} » is anybody's: only said when it is alone."""
		text = COUNT.sub(r"\1/\2", text)
		for piece, rx, names, said in self.pieces:
			if not re.match(r" ?[A-Za-z+{]", piece):  # « ; moved {0} », « (asked by {0}) »: nobody types these; « from {0} » is anybody's
				text = rx.sub(lambda hit, names=names, said=said: _GAP.sub(lambda gap: hit[names.index(gap[0][1:-1]) + 1], said), text)
		return text


def _screens(lang: str) -> dict:
	"""The short texts of the screens in this language: the names of a charge, of a status, of a setting."""
	path = SCREENS / f"{lang.split('-')[0]}.json"
	return {k: v for k, v in json.loads(path.read_text()).items() if len(k) <= 80 and "{" not in k} if path.exists() else {}


def _labels(words: dict, screens: dict) -> dict:
	"""The labels of the fields the activity log may name, and what each is called: {English: French}."""
	from kamra.activity import SKIPPED

	heard = frappe.get_all("DocType", filters={"module": "Kamra", "istable": 0, "name": ["not in", list(SKIPPED)]}, pluck="name")
	# told apart here and not by the database: its DISTINCT takes « Room type » and « Room Type » for one word
	held = set(frappe.get_all("DocField", filters={"parent": ["in", heard], "label": ["is", "set"]}, pluck="label")) if heard else set()
	held |= {"added", "removed"}  # the names put on, or taken off, a room's list: « added Jean, removed Paul »
	named = {label: said for label in held if (said := screens.get(label) or words.get(f"{label}:{CONTEXT}"))}
	# the fields another application adds to these records (NeoHotel: where a guest lives) are said in that application's words
	added = frappe.get_all("Custom Field", filters={"dt": ["in", heard], "label": ["is", "set"]}, pluck="label") if heard else []
	return {label: words[label] for label in added if words.get(label)} | named


def _lists() -> dict:
	return json.loads(LISTS.read_text())


@site_cache(ttl=3600)
def phrasebook(lang: str) -> Phrasebook:
	"""The sentences the server says without `_()`, for this language: empty when the application has none of its own in it."""
	from frappe.translate import get_all_translations

	words = get_all_translations(lang)
	held = _lists()
	said = [*held["said"], *(sentence for sentences in held["spelled"].values() for sentence in sentences)]
	inside = {s: words[f"{s}:{CONTEXT}"] for s in held["inside"] if words.get(f"{s}:{CONTEXT}")}
	book = Phrasebook(((s, words[s]) for s in said if words.get(s) and words[s] != s), inside.items())
	# the only sentences a German or an Italian customer has here: an invoice is written in the language of whoever it is for
	pieces = {piece: words[f"{piece}:{CONTEXT}"] for of in held["lines"].values() for piece in of if words.get(f"{piece}:{CONTEXT}")}
	book.lines = Phrasebook(pieces.items()) if pieces else None
	if book:
		from kamra.ledger import CHARGE_TYPE_TO_CODE

		logged = [sentence for template, sentences in held["journal"].items() for sentence in sentences or [template]]
		logged += held["journal_by_hand"]  # of values alone in the code, written by the till of the hotel, or by an older version: its rows stay in the log
		of = lambda sentences: [(s, words[s]) for s in sentences if words.get(s)]  # noqa: E731
		screens = _screens(lang)
		book.journal = Journal(of(logged), of(held["pieces"]), screens, CHARGE_TYPE_TO_CODE, book, _labels(words, screens))
	return book


def line_in(lang: str | None, row) -> str:
	"""What a line of a bill says on a paper written in this language, which is no answer: an invoice, an e-mail."""
	book = phrasebook(lang) if (lang or "en").split("-")[0] != "en" else None
	return (book.line(row) if book else row.get("description")) or ""


@site_cache(ttl=3600)
def _sources(lang: str) -> Phrasebook:
	"""The other way round, for every sentence of this application."""
	from frappe.translate import get_translations_from_apps

	words = get_translations_from_apps(lang, apps=["kamra"])
	return Phrasebook((said, english) for english, said in words.items() if said and said != english and not english.endswith(f":{CONTEXT}"))


def english(text) -> str:
	"""The English of a refusal the server wrote in the reader's language: for the code of upstream that reads a refusal to know what it is
	about (`"booked" in str(exc)`)."""
	text = str(text or "")
	lang = getattr(frappe.local, "lang", None) or "en"
	return text if lang.split("-")[0] == "en" else _sources(lang).say(text)


def _said(value, book: Phrasebook):
	"""`value` with every sentence of the book in it said in its other language."""
	if isinstance(value, str):
		return book.say(value)
	if isinstance(value, list):
		return [_said(v, book) for v in value]
	if isinstance(value, dict):
		if "charge_type" in value and isinstance(value.get("description"), str):
			value = {**value, "description": book.line(value)}
		if not book.journal:
			return {k: _said(v, book) for k, v in value.items()}
		action = value.get("action_type") or value.get("what")  # the log, and the history of a bill
		logged = book.journal.record if isinstance(action, str) and RECORDS.fullmatch(action) else book.journal.say
		return {k: logged(v) if k in JOURNAL and isinstance(v, str) else _said(v, book) for k, v in value.items()}
	return value


def _messages(raw: str, book: Phrasebook) -> str:
	"""`_server_messages`: a JSON list of JSON objects, whose `message` and `title` a person reads."""
	return json.dumps([json.dumps(_said(json.loads(row), book)) if row.lstrip().startswith("{") else row for row in json.loads(raw)])


def _exception(text: str, book: Phrasebook) -> str:
	"""« frappe.exceptions.ValidationError: Choose at least one role. »: the sentence, not the name of the class."""
	hit = _EXCEPTION.match(text)
	return f"{hit[1]}: {book.say(hit[2])}" if hit else text


def translated(body: dict, book: Phrasebook, whole: bool = True) -> dict:
	"""An answer of the server, its sentences in the language of the book. Not `whole`: only the ones that refuse or warn, and nothing of the
	data. A document read from Frappe's own endpoints is saved back as it was read, and the code looks for some of its texts in English."""
	out = {}
	for key, value in body.items():
		if key == "_server_messages" and isinstance(value, str):
			out[key] = _messages(value, book)
		elif key == "exception" and isinstance(value, str):
			out[key] = _exception(value, book)
		elif key in ("exc", "_debug_messages"):
			out[key] = value
		else:
			out[key] = _said(value, book) if whole or key == "errors" else value
	return out


def after_request(request, response):
	from kamra.guest_contact import _HOTEL_METHODS, is_hotel_request

	lang = getattr(frappe.local, "lang", None) or "en"
	path = getattr(request, "path", "") or ""
	if (
		response is None
		or lang.split("-")[0] == "en"
		or path.startswith("/mcp")
		or not (response.content_type or "").startswith("application/json")
	):
		return
	try:
		form = getattr(frappe.local, "form_dict", None) or {}
		if not is_hotel_request(path, form):
			return
		book = phrasebook(lang)
		if not book:
			return
		method = path.rsplit("/", 1)[-1] if "/method/" in path else ""
		whole = any(str(name or "").startswith(_HOTEL_METHODS) for name in (method, form.get("cmd")))
		body = json.loads(response.get_data() or b"null")
		if isinstance(body, dict) and (said := translated(body, book, whole)) != body:
			response.set_data(json.dumps(said, ensure_ascii=False))
	except Exception:  # an answer in English is better than none
		frappe.logger("kamra").warning("neoffice_phrases: answer left as it was", exc_info=True)
