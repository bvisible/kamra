# //// Neoffice — added file (no upstream equivalent)
"""Each right Kamra adds has a French name in the Role Permissions Manager.

Frappe names the column of a Permission Type after the right (`frappe.unscrub`), and shows it through the catalogue. A merge of upstream
that brings a right makes this test red: add its name to `kamra/i18n_anchors.py` and its French to `kamra/locale/fr.po`, or to
`SAID_BY_ANOTHER_APP` when another app already says the word."""

import ast
import json
import unittest

import frappe

from kamra.tests import neoffice_sentences as sentences

# The bare words another app of the site already says in French: a second translation would replace theirs everywhere.
SAID_BY_ANOTHER_APP = frozenset(
	{
		"Approve",
		"Bill",
		"Configure",
		"Decide",
		"Go Live",
		"Issue Credit Note",
		"Manage Stock",
		"Quote",
		"Upload Images",
		"View Contact",
		"View Ledgers",
		"View Settings",
	}
)


def rights():
	"""The name on screen of each right, and the file that adds it."""
	files = (sentences.APP / "kamra" / "permission_type").glob("*/*.json")
	return {frappe.unscrub(json.loads(path.read_text())["perm_type"]): path.stem for path in files}


def anchors():
	"""What `kamra/i18n_anchors.py` says in `_()`."""
	calls = ast.walk(ast.parse((sentences.APP / "i18n_anchors.py").read_text()))
	return {
		node.args[0].value
		for node in calls
		if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_"
	}


class TestARightHasItsName(unittest.TestCase):
	def test_every_right_has_its_anchor(self):
		names = rights()
		self.assertGreater(len(names), 100, "the rights of Kamra are no longer where this test reads them")
		self.assertEqual(sorted(set(names) - anchors() - SAID_BY_ANOTHER_APP), [])

	def test_no_anchor_is_left_behind(self):
		"""A right that upstream renames or drops takes its name with it."""
		self.assertEqual(sorted((anchors() | SAID_BY_ANOTHER_APP) - set(rights())), [])

	def test_every_anchor_has_its_french(self):
		self.assertEqual(sorted(anchors() - set(sentences.catalogue())), [])
