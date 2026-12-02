"""List my Otahque events from a script, with a token.

Chapter 50. Run it with two environment variables set:
OTAHQUE_URL, such as http://127.0.0.1:8000, and
OTAHQUE_TOKEN, a token from Account, API tokens. The token
is read from the environment, never written in this file,
and sent only in the Authorization header.
"""
import json
import os
import sys
import urllib.error
import urllib.request


def get(path):
    """Return the JSON at a path or address, with the token."""
    if path.startswith('/'):
        path = os.environ['OTAHQUE_URL'] + path
    request = urllib.request.Request(
        path,
        headers={
            'Authorization':
                'Bearer ' + os.environ['OTAHQUE_TOKEN'],
            'Accept': 'application/json',
        })
    with urllib.request.urlopen(request, timeout=10) as answer:
        return json.load(answer)


def main():
    """Print each of my events: id, status, and title.

    The list comes twenty at a time (Chapter 51): follow
    next until there is none.
    """
    address = '/api/v1/my/events/'
    while address:
        try:
            page = get(address)
        except urllib.error.HTTPError as error:
            problem = json.load(error)
            print(error.code, problem['detail'],
                  file=sys.stderr)
            return 1
        for event in page['results']:
            print(f"{event['id']:>4}  {event['status']:<10}"
                  f"{event['title']}")
        address = page['next']
    return 0


if __name__ == '__main__':
    sys.exit(main())
