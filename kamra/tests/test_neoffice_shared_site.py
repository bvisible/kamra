# //// Neoffice — added file (no upstream equivalent)
"""Kamra is installed on instances of an ERP: what upstream sets for a whole site is held to the hotel.

Upstream masks the phone and email of every /api answer, refuses every print view and Desk export to a role without Guest: View
Contact, drops every queued job of a switched-off account, and puts its own mark and sign-in rules on the site. These tests say that
the hotel keeps those rules, and that the rest of the ERP answers as if Kamra were not there. On Frappe 15 they also hold the
guard of the guests' files, which upstream hangs on a hook that version does not have (compat_v15.guard_guest_files)."""

import json
from unittest.mock import patch

import frappe
from frappe.utils.password import get_decrypted_password
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request, Response

from kamra import api, compat_v15, guest_contact, marketplace, roles, session_guard
from kamra.authz import act_as
from kamra.tests.audit_fixtures import PROP_A, TODAY, AuditTestCase, d, ensure_user, make_guest, make_property, make_reservation, make_room_type

PHONE = "+41 79 123 45 67"
CLERK = "ut.erp.clerk@example.com"      # a role of the ERP, none of the hotel
HOUSE = "ut.house.scan@example.com"
DESK = "ut.desk.scan@example.com"
IT = "ut.it.of.the.erp@example.com"      # an administrator who also stands at the desk


def _after(user: str, path: str, body=None, **form) -> Response:
	"""What `user` receives when `path` answered `body`."""
	response = Response(json.dumps(body or {"message": {"phone": PHONE}}), content_type="application/json")
	with act_as(user), patch.object(frappe.local, "form_dict", frappe._dict(form)):
		guest_contact.mask_response(Request(EnvironBuilder(path=path).get_environ()), response)
	return response


class TestTheErpAnswersAsBefore(AuditTestCase):
	properties = ()

	def setUp(self):
		super().setUp()
		if not frappe.db.exists("Role", "UT Erp Clerk"):  # someone who works at the desk, not a visitor of the portal
			frappe.get_doc({"doctype": "Role", "role_name": "UT Erp Clerk", "desk_access": 1}).insert(ignore_permissions=True)
		ensure_user(CLERK, ["UT Erp Clerk"])
		self.assertEqual(frappe.db.get_value("User", CLERK, "user_type"), "System User")
		self.assertFalse(guest_contact.can_view_contact(CLERK))

	def test_the_phone_of_a_contact_of_the_erp_is_not_masked(self):
		for path, form in (("/api/resource/Contact/C-1", {}), ("/api/method/frappe.client.get", {"doctype": "Contact"}),
		                   ("/api/method/frappe.desk.form.load.getdoc", {"doctype": "User", "name": CLERK}),
		                   ("/api/method/some_app.api.customers", {})):
			self.assertIn(PHONE, _after(CLERK, path, **form).get_data(as_text=True), path)

	def test_a_document_of_the_erp_is_printed_and_exported(self):
		for path, form in (("/printview", {"doctype": "ToDo", "name": "1"}),
		                   ("/api/method/frappe.utils.print_format.download_pdf", {"doctype": "ToDo", "name": "1"}),
		                   ("/api/method/frappe.utils.print_format.report_to_pdf", {"html": "<p>1</p>"}),
		                   ("/api/method/frappe.desk.reportview.export_query", {"doctype": "Contact"})):
			self.assertEqual(_after(CLERK, path, **form).status_code, 200, path)

	def test_a_filter_on_an_email_is_answered_in_the_erp(self):
		form = {"doctype": "User", "filters": json.dumps({"email": CLERK}), "fields": '["name"]'}
		self.assertEqual(_after(CLERK, "/api/method/frappe.client.get_list", **form).status_code, 200)

	def test_the_hotel_keeps_the_rule_on_every_way_to_a_guest(self):
		doc = json.dumps({"doctype": "Guest", "name": "G-1"})
		for path, form in (("/api/resource/Guest/G-1", {}), ("/api/v2/document/Reservation", {}),
		                   ("/api/method/kamra.api.guest_journey", {}), ("/api/method/ping", {"cmd": "kamra.api.guest_journey"}),
		                   ("/api/method/neohotel.api.anything", {}), ("/mcp", {}),
		                   ("/api/method/frappe.client.get_list", {"doctype": "Guest"}),
		                   ("/api/method/frappe.client.save", {"doc": doc}), ("/api/method/run_doc_method", {"docs": doc}),
		                   ("/api/method/frappe.client.get_list", {"doctype": "Reservation Guest", "parent": "Reservation"})):
			self.assertNotIn(PHONE, _after(CLERK, path, **form).get_data(as_text=True), (path, form))
		for path, form in (("/printview", {"doctype": "Reservation", "name": "1"}),
		                   ("/api/method/frappe.utils.print_format.download_multi_pdf", {"doctype": '{"Guest": ["G-1"]}'}),
		                   ("/api/method/frappe.desk.reportview.export_query", {"doctype": "Guest"})):
			self.assertEqual(_after(CLERK, path, **form).status_code, 403, (path, form))

	def test_a_customer_of_the_portal_books_like_any_visitor(self):
		"""Also one who holds the roles of the portal's other pages: a course, a request, a gym."""
		self.assertTrue(guest_contact.can_view_contact(ensure_user("ut.portal@example.com", ["Customer"])))
		for role in ("UT Course Student", "UT Request Customer"):
			if not frappe.db.exists("Role", role):
				frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 0}).insert(ignore_permissions=True)
		pupil = ensure_user("ut.portal.pupil@example.com", ["Customer", "UT Course Student", "UT Request Customer"])
		self.assertEqual(frappe.db.get_value("User", pupil, "user_type"), "Website User")
		self.assertTrue(guest_contact.can_view_contact(pupil))
		self.assertIn(PHONE, _after(pupil, "/api/method/kamra.public_api.my_booking").get_data(as_text=True))

	def test_an_account_of_the_portal_with_a_role_of_the_hotel_is_judged_by_the_right(self):
		"""The owner of a unit may sign in on the portal: the hotel says who reads the contact of a guest."""
		role, email = "UT Unit Owner", "ut.portal.unit@example.com"
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 0}).insert(ignore_permissions=True)
		right = frappe.get_doc({"doctype": "Custom DocPerm", "parent": "Guest", "parenttype": "DocType", "parentfield": "permissions",
		                        "role": role, "permlevel": 0, "read": 1, "view_contact": 0}).insert(ignore_permissions=True)
		ensure_user(email, [role])
		self.assertEqual(frappe.db.get_value("User", email, "user_type"), "Website User")
		for given in (0, 1):
			frappe.db.set_value("Custom DocPerm", right.name, "view_contact", given)
			frappe.clear_cache(doctype="Guest")
			frappe.local.role_permissions = {}
			frappe.local.request_cache.clear()
			self.assertEqual(guest_contact.can_view_contact(email), bool(given))
			self.assertEqual(PHONE in _after(email, "/api/method/kamra.owners.my_units").get_data(as_text=True), bool(given))

	def test_a_bullet_in_a_record_of_the_erp_is_kept(self):
		doc = frappe.new_doc("Contact")
		doc.email_id = f"a{guest_contact.MASK}@example.com"
		guest_contact.keep_hidden_contact(doc)
		self.assertTrue(doc.email_id)
		guest = frappe.new_doc("Guest")
		guest.phone = f"+41 79{guest_contact.MASK * 5}67"
		guest_contact.keep_hidden_contact(guest)
		self.assertFalse(guest.phone)

	def test_a_job_of_the_erp_runs_and_a_job_of_the_hotel_does_not_once_the_account_is_off(self):
		frappe.db.set_value("User", CLERK, "enabled", 0)
		had = getattr(frappe.local, "job", None)
		try:
			frappe.local.job = frappe._dict(user=CLERK)
			session_guard.skip_job_of_disabled_user(method="frappe.email.queue.flush")
			with self.assertRaises(session_guard.JobUserDisabled):
				session_guard.skip_job_of_disabled_user(method="kamra.reports.build")
		finally:
			frappe.local.job = had

	def test_nothing_of_the_site_wears_kamra_nor_its_sign_in_rules(self):
		ours = frappe.get_hooks(app_name="kamra")
		self.assertNotIn("website_context", ours)
		self.assertNotIn("Social Login Key", ours.get("doc_events", {}))
		overridden = " ".join(ours["override_whitelisted_methods"])
		for word in ("password", "login"):
			self.assertNotIn(word, overridden)
		self.assertEqual(ours.get("website_redirects") or [], [])
		for event in ("before_request", "before_job"):
			self.assertEqual(ours[event][0], "kamra.compat_v15.prepare_process")

	def test_the_groups_of_a_sign_in_provider_decide_nothing_in_the_erp(self):
		"""Upstream rewrites the roles of whoever signs in, and empties the role profiles an ERP gives its accounts."""
		self.assertFalse(frappe.get_hooks("on_social_login", app_name="kamra"))
		self.assertFalse(frappe.db.exists("Custom Field", {"dt": "Social Login Key", "fieldname": ["like", "kamra_%"]}))

	def test_a_password_changed_in_the_erp_ends_no_key_of_the_erp(self):
		"""The key of an integration and the sign-in of the mobile application end with the password of the hotel's staff only."""
		ensure_user(DESK, ["Front Desk"])
		ensure_user(IT, ["Front Desk", "System Manager"])
		for user, ends in ((CLERK, False), (IT, False), (DESK, True)):
			doc = frappe.get_doc("User", user)
			doc.api_key, doc.api_secret = frappe.generate_hash(length=15), "ut-secret-of-an-integration"
			doc.save(ignore_permissions=True)
			token = frappe.get_doc({"doctype": "OAuth Bearer Token", "user": user, "status": "Active",
			                        "access_token": frappe.generate_hash(length=30)})
			token.db_insert()
			doc = frappe.get_doc("User", user)
			doc.new_password = "Changed-pass-" + frappe.generate_hash(length=8)
			doc.save(ignore_permissions=True)
			held = get_decrypted_password("User", user, "api_secret", raise_exception=False)
			self.assertEqual(held, None if ends else "ut-secret-of-an-integration", user)
			self.assertEqual(frappe.db.get_value("OAuth Bearer Token", token.name, "status"), "Revoked" if ends else "Active", user)


class TestNothingIsLockedNorSent(AuditTestCase):
	properties = (PROP_A,)

	def test_no_plan_locks_a_module_of_the_hotel(self):
		make_property(PROP_A, business_date=TODAY)
		frappe.db.set_value("Property", PROP_A, "enabled_modules", "")
		with patch.dict(frappe.local.conf, {"kamra_allowed_modules": "front-desk,admin"}):
			self.assertEqual(api.running_modules(PROP_A), list(api.ALL_MODULES))
			self.assertEqual(api.plan_lock()["locked"], [])
			api.set_enabled_modules(PROP_A, ["front-desk", "admin", "events"])
			self.assertEqual(set(api.running_modules(PROP_A)), {"front-desk", "admin", "events"})
		self.assertNotIn("kamra.api.sync_plan_modules", json.dumps(frappe.get_hooks("scheduler_events", app_name="kamra")))

	def test_nothing_goes_to_the_vendor_until_somebody_asks_for_it(self):
		had = frappe.db.get_default(marketplace.SEND_OFF_KEY)
		self.addCleanup(frappe.db.set_default, marketplace.SEND_OFF_KEY, had)
		frappe.db.set_default(marketplace.SEND_OFF_KEY, None)
		self.assertFalse(marketplace.sending_on())
		marketplace.use_transport(lambda *a, **k: self.fail("sent to the vendor"))
		self.addCleanup(marketplace.use_transport, None)
		marketplace.sync_requests()


class TestTheFilesOfAGuest(AuditTestCase):
	properties = (PROP_A,)

	def setUp(self):
		super().setUp()
		compat_v15.prepare_process()
		make_property(PROP_A, business_date=TODAY)
		ensure_user(HOUSE, ["Housekeeping"])
		ensure_user(DESK, ["Front Desk"])
		guest = make_guest("Scan")
		stay = make_reservation(PROP_A, make_room_type(PROP_A, "SCN"), d(2), d(4), guest=guest).name
		self.files = [frappe.get_doc({"doctype": "File", "file_name": f"scan-{i}.txt", "content": f"scan {i} {frappe.generate_hash()}",
		                              "is_private": 1, "attached_to_doctype": dt, "attached_to_name": name}
		                             ).insert(ignore_permissions=True) for i, (dt, name) in enumerate((("Reservation", stay), ("Guest", guest)))]

	def test_only_who_handles_the_guest_downloads_the_scan(self):
		for f in self.files:
			doc = frappe.get_doc("File", f.name)
			with act_as(HOUSE):
				self.assertFalse(doc.is_downloadable(), f.attached_to_doctype)
			with act_as(DESK):
				self.assertTrue(doc.is_downloadable(), f.attached_to_doctype)

	def test_naming_the_scan_in_a_file_of_ones_own_is_refused(self):
		for f in self.files:
			with act_as(HOUSE), self.assertRaises(frappe.PermissionError):
				frappe.get_doc({"doctype": "File", "file_name": "mine.txt", "file_url": f.file_url, "is_private": 1}).insert()

	def test_a_private_file_of_the_erp_is_not_asked_about(self):
		"""Two people may hold the same private file of the ERP; Frappe's own rule answers, not the hotel's."""
		f = frappe.get_doc({"doctype": "File", "file_name": "invoice.txt", "content": frappe.generate_hash(), "is_private": 1}
		                   ).insert(ignore_permissions=True)
		copy = frappe.get_doc({"doctype": "File", "file_name": "invoice.txt", "file_url": f.file_url, "is_private": 1,
		                       "owner": HOUSE})
		with patch("frappe.get_all", wraps=frappe.get_all) as asked, act_as("Administrator"):
			copy.validate_private_file_access()
		# Frappe asks for the rows with their owner and what they hang from; ours asks for names
		ours = [c.kwargs["filters"] for c in asked.call_args_list if c.kwargs.get("pluck") == "name"]
		self.assertTrue(ours)
		for filters in ours:
			self.assertIn("attached_to_doctype", filters)


class TestThePageOfTheHotel(AuditTestCase):
	properties = ()

	def test_the_page_answers_with_its_security_header_on_both_versions_of_frappe(self):
		"""Upstream writes the header where Frappe 16 looks for it. Frappe 15 has no such place: every page of the hotel was an error."""
		from frappe.app import process_response, run_after_request_hooks
		from frappe.auth import CookieManager

		from kamra.www import kamra as shell
		compat_v15.response_headers().clear()
		self.addCleanup(compat_v15.response_headers().clear)
		request, response = Request(EnvironBuilder(path="/kamra/dashboard").get_environ()), Response("page")
		# a web request always starts with its cookies; test_sso leaves none behind it
		with patch.object(frappe.local, "request", request, create=True), \
		     patch.object(frappe.local, "cookie_manager", CookieManager(), create=True):
			html = shell.get_context(frappe._dict()).spa_html
			run_after_request_hooks(request, response)
			process_response(response)
		rule = response.headers.get("Content-Security-Policy") or ""
		nonce = html.split('nonce="', 1)[1].split('"', 1)[0]
		self.assertIn(f"'nonce-{nonce}'", rule)
		self.assertIn("frame-ancestors 'self'", rule)


class TestTheRolesPage(AuditTestCase):
	properties = ()

	def test_a_role_put_back_to_its_defaults_keeps_what_kamra_ships(self):
		shipped = {(p.doc_type, p.perm_type) for p in roles._catalogue()
		           if p.perm_type in roles._granted(p.doc_type, standard=True).get("Front Desk", ())}
		self.assertGreater(len(shipped), 20)
		roles._set("Reservation", "Front Desk", "check_in_out", False)
		frappe.clear_cache(doctype="Reservation")
		roles.reset_role("Front Desk")
		held = {(p.doc_type, p.perm_type) for p in roles._catalogue()
		        if p.perm_type in roles._granted(p.doc_type).get("Front Desk", ())}
		self.assertEqual(held, shipped)
