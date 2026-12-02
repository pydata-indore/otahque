"""The acceptance trace names only tests that exist."""
import re
from importlib import import_module

from django.conf import settings
from django.test import SimpleTestCase

TRACE = settings.BASE_DIR / 'docs/acceptance/M2.md'
# Chapter 46: the trace for the third milestone.
M3 = settings.BASE_DIR / 'docs/acceptance/M3.md'
# Chapter 54: the fourth, across the API's apps.
M4 = settings.BASE_DIR / 'docs/acceptance/M4.md'
APPS = ['accounts', 'api', 'audit', 'config', 'events',
        'integrations', 'live', 'registrations']
NAME = re.compile(r'`(\w+Tests)\.(test_\w+)`')


def test_classes():
    """Yield every test class in the apps' tests packages."""
    for app in APPS:
        folder = settings.BASE_DIR / app / 'tests'
        for path in sorted(folder.glob('test*.py')):
            module = import_module(f'{app}.tests.{path.stem}')
            yield from vars(module).values()


def missing(trace):
    """Return the tests a trace names that do not exist."""
    names = NAME.findall(trace.read_text(encoding='utf-8'))
    found = {(c.__name__, m) for c in test_classes()
             if isinstance(c, type) for m in dir(c)}
    return len(names), [f'{c}.{m}' for c, m in names
                        if (c, m) not in found]


class TraceTests(SimpleTestCase):
    """The acceptance traces, checked against the tests."""

    def test_every_named_test_exists(self):
        count, absent = missing(TRACE)
        self.assertGreater(count, 40)
        self.assertEqual(absent, [])

    def test_every_m3_test_exists(self):
        count, absent = missing(M3)
        self.assertGreater(count, 20)
        self.assertEqual(absent, [])

    def test_every_m4_test_exists(self):
        count, absent = missing(M4)
        self.assertGreater(count, 30)
        self.assertEqual(absent, [])
