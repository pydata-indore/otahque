"""How the OpenAPI file describes tokens and answers."""
from drf_spectacular.extensions import (
    OpenApiAuthenticationExtension,
)


class BearerScheme(OpenApiAuthenticationExtension):
    """Describe BearerAuthentication as HTTP bearer auth."""

    target_class = 'api.authentication.BearerAuthentication'
    name = 'token'

    def get_security_definition(self, auto_schema):
        """Return the security scheme the file lists."""
        return {
            'type': 'http', 'scheme': 'bearer',
            'description': 'A personal access token, otq_..., '
                           'from Account, API tokens.',
        }


PROBLEM_TYPE = 'application/problem+json'
PROBLEM_REF = {'$ref': '#/components/schemas/Problem'}
ETAG = {'ETag': {'description': 'The version, such as "v3".',
                 'schema': {'type': 'string'}}}


def describe_answers(result, generator, request, public):
    """Describe what the server sends that views cannot say.

    Errors are problem details, not application/json; every
    caller may get 429 (Chapter 51); public reads answer
    If-None-Match with 304; a dry run answers 200; and an
    organizer's event carries its version as an ETag.
    """
    for path, item in result['paths'].items():
        for method, operation in item.items():
            answers = operation['responses']
            for code, answer in answers.items():
                if int(code) >= 400 and 'content' in answer:
                    schema = next(iter(
                        answer['content'].values()))
                    answer['content'] = {PROBLEM_TYPE: schema}
            answers.setdefault('429', {
                'description': 'Too many requests: wait as '
                               'Retry-After says.',
                'content': {PROBLEM_TYPE: {
                    'schema': PROBLEM_REF}},
            })
            if method == 'get' and not path.startswith('/my/'):
                answers.setdefault('304', {
                    'description': 'Not Modified: the copy '
                                   'sent in If-None-Match is '
                                   'current.'})
            names = [p['name'] for p
                     in operation.get('parameters', [])]
            if 'dry_run' in names:
                answers.setdefault('200', {
                    'description': 'With dry_run=true: what it '
                                   'would do; nothing saved.'})
            if path.startswith('/my/events/{'):
                for code in ('200', '201'):
                    if code in answers and method != 'delete':
                        answers[code].setdefault('headers', ETAG)
    return result
