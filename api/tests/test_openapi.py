"""The contract file, and the page that points to it.

docs/api/openapi.yaml is written by hand in Chapter 47, so
these tests keep it honest: it must be valid OpenAPI 3.1,
and its Event must have exactly the fields the API sends.
"""
from django.conf import settings
from django.test import TestCase
from openapi_spec_validator import validate
from openapi_spec_validator.readers import read_from_filename

from api.serializers import WRITABLE, MyEventSerializer
from api.tests.test_contract import FIELDS

SPEC = settings.BASE_DIR / 'docs/api/openapi.yaml'


class OpenAPITests(TestCase):
    """The machine-readable contract."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.spec, _ = read_from_filename(str(SPEC))

    def test_it_is_valid_openapi_3_1(self):
        self.assertEqual(self.spec['openapi'], '3.1.0')
        validate(self.spec)

    def test_event_fields_match_the_api(self):
        event = self.spec['components']['schemas']['Event']
        self.assertEqual(set(event['properties']), FIELDS)
        self.assertEqual(set(event['required']), FIELDS)

    def test_write_fields_match_the_api(self):
        schemas = self.spec['components']['schemas']
        writable = set(schemas['EventWrite']['properties'])
        self.assertEqual(writable, set(WRITABLE))
        mine = schemas['MyEvent']['allOf'][1]['properties']
        self.assertEqual(writable | set(mine),
                         set(MyEventSerializer.Meta.fields))

    def test_it_is_served_to_programs(self):
        page = self.client.get('/api/v1/openapi.yaml')
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page['Content-Type'],
                         'application/yaml')
        self.assertIn(b'openapi: 3.1.0',
                      b''.join(page.streaming_content))


class DevelopersPageTests(TestCase):
    """/developers/, linked from every page's footer."""

    def test_open_signed_out_and_linked(self):
        page = self.client.get('/developers/')
        self.assertContains(page, '<h1>For developers</h1>')
        self.assertContains(page, '/api/v1/openapi.yaml')
        # The type of an invalid-fields problem points here.
        self.assertContains(page, 'id="invalid"')
        home = self.client.get('/')
        self.assertContains(home, 'href="/developers/"')
