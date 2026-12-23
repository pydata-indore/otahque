"""Chapter 60's practice copy is gone, and stays gone."""
import importlib

from django.conf import settings
from django.test import SimpleTestCase


class NoPracticeTests(SimpleTestCase):
    """The holes of Chapter 60 cannot come back by accident."""

    def test_the_package_cannot_be_imported(self):
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module('practice')

    def test_no_setting_names_it(self):
        self.assertNotIn('practice', settings.ROOT_URLCONF)
        self.assertNotIn('practice', settings.INSTALLED_APPS)
