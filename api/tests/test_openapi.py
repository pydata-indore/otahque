"""The contract file, and the page that points to it.

docs/api/openapi.yaml was written by hand in Chapters 47
and 48. Since Chapter 49, drf-spectacular makes it from the
views and serializers, and these tests keep it honest: it
must be valid OpenAPI 3.1, the same as the code would make
now, describe every address of the API, and give an Event
exactly the fields the API sends.
"""
import re

from django.conf import settings
from django.test import TestCase
from drf_spectacular.generators import SchemaGenerator
from drf_spectacular.renderers import OpenApiYamlRenderer
from openapi_spec_validator import validate
from openapi_spec_validator.readers import read_from_filename

from api import urls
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
        mine = schemas['MyEvent']['properties']
        self.assertEqual(set(mine),
                         set(MyEventSerializer.Meta.fields))

    def test_errors_are_problem_details(self):
        for path, item in self.spec['paths'].items():
            for method, operation in item.items():
                answers = operation['responses']
                for code, answer in answers.items():
                    if int(code) < 400:
                        continue
                    with self.subTest(f'{method} {path} {code}'):
                        self.assertEqual(
                            list(answer['content']),
                            ['application/problem+json'])

    def test_throttling_and_revalidation_are_described(self):
        operations = [op for item in self.spec['paths'].values()
                      for op in item.values()]
        for operation in operations:
            self.assertIn('429', operation['responses'])
        events = self.spec['paths']['/events/']['get']
        self.assertIn('304', events['responses'])

    def test_the_file_is_what_the_code_makes(self):
        schema = SchemaGenerator().get_schema(public=True)
        made = OpenApiYamlRenderer().render(schema)
        self.assertEqual(SPEC.read_bytes(), made,
                         'Run: uv run python manage.py '
                         'spectacular --file '
                         'docs/api/openapi.yaml')

    def test_every_address_is_described(self):
        def same(path):
            return re.sub(r'\{\w+\}', '{}', path)

        routes = set()
        for pattern in urls.urlpatterns:
            if getattr(pattern.callback, 'cls', None):
                route = str(pattern.pattern).strip('^$')
                route = re.sub(r'<[^>]+>|\(\?P<\w+>[^)]+\)',
                               '{}', route)
                routes.add('/' + route)
        self.assertEqual({same(p) for p in self.spec['paths']},
                         routes)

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
