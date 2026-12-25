"""The session's CSRF token, when several requests ask for it at once."""

import frappe
import frappe.sessions

from kamra.compat_v15 import session_data, stored_sid  # //// Neoffice — see _saved_token


def session_csrf_token() -> str:
	"""`frappe.sessions.get_csrf_token`, for a session whose first requests
	arrive together.

	A new session has no token until something asks for one, and Frappe then
	saves it to the session's row. Signing in asks twice at once: the /kamra
	page load and the open tabs. MariaDB 11.6 and later refuses the second save
	("Record has changed since last read in table 'tabSessions'"), so that
	request takes the token the first one saved."""
	for attempt in (1, 2, 3):
		try:
			return frappe.sessions.get_csrf_token()
		except frappe.QueryDeadlockError:
			if attempt == 3:
				raise
			frappe.db.rollback()  # to see what the other request saved
			# ours was not saved; with none saved either, the next pass makes one
			frappe.session.data.csrf_token = _saved_token(frappe.session.sid)


def _saved_token(sid: str) -> str | None:
	sessions = frappe.qb.DocType("Sessions")
	# //// Neoffice — the latest Frappe 16 keeps the row under a hash of the id: upstream asks for the id itself and finds no row.
	# //// Remove when upstream does it.
	row = frappe.qb.from_(sessions).select(sessions.sessiondata).where(sessions.sid == stored_sid(sid)).run()
	return session_data(row[0][0]).get("csrf_token") if row else None  # //// Neoffice — Frappe 15 does not write JSON there
