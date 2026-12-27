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
* whatever goes wrong, the answer goes out as it was.

`kamra/tests/test_neoffice_french.py` refuses a new sentence that has no French or is in no list. To be removed when upstream asks for the
translation of what it says."""

import json
import re
from operator import itemgetter
from pathlib import Path

import frappe
from frappe.utils.caching import site_cache

LISTS = Path(__file__).with_suffix(".json")
SCREENS = Path(__file__).parents[1] / "frontend/src/i18n/locales"  # one dictionary a language, the one the screens are built with
JOURNAL = {"rationale", "change", "detail"}  # the log itself, the history of a room, the report of what was voided
CONTEXT = "NeoHotel"
_GAP = re.compile(r"\{\w*(?:[:!][^{}]*(?:\{\w*\}[^{}]*)*)?\}")  # {0}, {name}, {0:,.2f}, {1:,.{digits}f}
_EXCEPTION = re.compile(r"^([\w.]+(?:Error|Exception|Expired|Missing)): (.+)$", re.S)
LONGEST = 2000  # a value longer than any sentence is a page, a letter or a file
DEEPEST = 2  # a sentence in a sentence: « Night audit for {0} was held - {1}. »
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

	journal = None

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
		return bool(self.exact or self.templates)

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


class Journal(Phrasebook):
	"""What the activity log says. Its sentences carry a name of the hotel (« Checked In », « Food & Beverage »), the label of a setting, and what
	somebody typed, which stays as it was typed."""

	def __init__(self, pairs, pieces=(), screens=None, charges=(), ordinary=None):
		super().__init__(pairs)
		self.screens, self.ordinary = screens or {}, ordinary
		self.pieces = [(piece, *_pattern(piece), said) for piece, said in sorted(pieces, key=_length, reverse=True)]
		self.names = {name for name in charges if self.screens.get(name)}
		long = sorted((name for name in self.names if " " in name), key=len, reverse=True)
		self.charges = re.compile("|".join(map(re.escape, long))) if long else None

	def say(self, text, deep: int = DEEPEST):
		if not isinstance(text, str) or len(text) > LONGEST or not text.strip():
			return text
		found = self.find(text)
		if not found:
			said = self.ordinary.say(text, deep) if self.ordinary else text
			name, colon, rest = text.partition(": ")  # a charge, its name and what it is for: « Minibar: two waters CHF 9 »
			if said == text and colon and name in self.names:
				return f"{self.screens[name]}\u00a0: {rest}"
			return said if said != text else self._ends(text)
		if self.charges:  # first: « Food & Beverage 12.00 » fills two gaps, and neither has the name whole
			found = self.find(self.charges.sub(lambda name: self.screens[name[0]], text)) or found
		target, values = found
		values = {k: self._value(v) for k, v in values.items()}
		return _GAP.sub(lambda gap: values.get(re.match(r"\{(\w*)", gap[0])[1], gap[0]), target)

	def _value(self, text: str) -> str:
		if not text.strip():
			return text
		if known := self.screens.get(text):
			return known
		found = self.find(text)
		if found and len(re.findall(r"[A-Za-z]", _GAP.sub("", found[0]))) >= OWN_LETTERS:
			return self.say(text)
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
		for piece, rx, names, said in self.pieces:
			if not re.match(r" ?[A-Za-z+{]", piece):  # « ; moved {0} », « (asked by {0}) »: nobody types these; « from {0} » is anybody's
				text = rx.sub(lambda hit, names=names, said=said: _GAP.sub(lambda gap: hit[names.index(gap[0][1:-1]) + 1], said), text)
		return text


def _screens(lang: str) -> dict:
	"""The short texts of the screens in this language: the names of a charge, of a status, of a setting."""
	path = SCREENS / f"{lang.split('-')[0]}.json"
	return {k: v for k, v in json.loads(path.read_text()).items() if len(k) <= 80 and "{" not in k} if path.exists() else {}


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
	if book:
		from kamra.ledger import CHARGE_TYPE_TO_CODE

		logged = [sentence for template, sentences in held["journal"].items() for sentence in sentences or [template]]
		logged += held["journal_by_hand"]  # made of values alone in the code, or written there by the till of the hotel
		of = lambda sentences: [(s, words[s]) for s in sentences if words.get(s)]  # noqa: E731
		book.journal = Journal(of(logged), of(held["pieces"]), _screens(lang), CHARGE_TYPE_TO_CODE, book)
	return book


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
		return {k: _said(v, book.journal if book.journal and k in JOURNAL and isinstance(v, str) else book) for k, v in value.items()}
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
