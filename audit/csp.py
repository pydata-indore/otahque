"""Reading browsers' CSP reports (Chapter 59).

Browsers send two formats: report-uri's, one report under
"csp-report" with hyphenated names, and report-to's, a
list of reports with camelCase names in "body". Both are
read into the same fields; anything else is ignored.
"""
from urllib.parse import urlsplit

# Each format's names for the fields Otahque keeps.
NAMES = {
    'csp-report': ('document-uri', 'blocked-uri',
                   'effective-directive', 'source-file',
                   'line-number'),
    'body': ('documentURL', 'blockedURL', 'effectiveDirective',
             'sourceFile', 'lineNumber'),
}
FIELDS = ('page', 'blocked', 'directive', 'source_file',
          'line')
# A browser sends one report per violation; more than this
# in one request is not a browser.
MOST_REPORTS = 20


def plain(value, size):
    """Return value as text: no query string, cut to size."""
    if not isinstance(value, str):
        return ''
    parts = urlsplit(value)
    if parts.scheme in ('http', 'https'):
        value = f'{parts.scheme}://{parts.netloc}{parts.path}'
    return value[:size]


def reports_in(data):
    """Return the reports in data, as dicts of FIELDS."""
    if isinstance(data, dict):
        items = [data]
    elif isinstance(data, list):
        items = [item for item in data
                 if isinstance(item, dict)
                 and item.get('type') == 'csp-violation']
    else:
        return []
    found = []
    for item in items[:MOST_REPORTS]:
        for key, names in NAMES.items():
            report = item.get(key)
            if isinstance(report, dict):
                values = [report.get(name) for name in names]
                found.append(dict(zip(FIELDS, values)))
    return [{
        'page': plain(r['page'], 300),
        'blocked': plain(r['blocked'], 300),
        'directive': plain(r['directive'], 60),
        'source_file': plain(r['source_file'], 300),
        'line': r['line'] if isinstance(r['line'], int)
        and 0 <= r['line'] < 10**9 else 0,
    } for r in found if r['page'] and r['directive']]


def browser_of(user_agent):
    """Return the browser's family, never the full string."""
    for name in ('Edg/', 'Firefox/', 'Chrome/', 'Safari/'):
        if name in user_agent:
            return name.rstrip('/').replace('Edg', 'Edge')
    return 'Other'
