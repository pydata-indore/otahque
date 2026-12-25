"""One JSON object per log line, and redaction (Chapter 66).

JSON lines from the standard library. Only the fields listed
in FIELDS are copied, so a value passed under any other name
never reaches the output.
"""
import json
import logging
import re
from datetime import UTC, datetime

FIELDS = ('request_id', 'user_id', 'method', 'path',
          'status', 'duration_ms')

PATTERNS = [
    (re.compile(r'/key/[^/\s]+'), '/key/[redacted]'),
    # The link that confirms an email, and a check-in code;
    # /registrations/5/check-in/undo/ holds no code.
    (re.compile(r'(?<!\d)/(confirm-email|check-in)/[^/\s]+'),
     r'/\1/[redacted]'),
    (re.compile(r'[\w.+-]+@[\w-]+(\.[\w-]+)+'), '[email]'),
    (re.compile(r'(?i)(password|token|secret)=\S+'),
     r'\1=[redacted]'),
]


def redact(text):
    """Replace each secret-shaped value with a marker."""
    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)
    return text


class JSONFormatter(logging.Formatter):
    """Write the record as one JSON object."""

    def format(self, record):
        """Copy the named fields; leave the rest out."""
        when = datetime.fromtimestamp(record.created, UTC)
        data = {
            'time': when.isoformat(timespec='seconds'),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
        }
        for name in FIELDS:
            if hasattr(record, name):
                data[name] = getattr(record, name)
        if record.exc_info:
            data['exception'] = redact(
                self.formatException(record.exc_info))
        return json.dumps(data, ensure_ascii=False)


class RedactionFilter(logging.Filter):
    """Remove secrets from the message and the path."""

    def filter(self, record):
        """Redact in place; always keep the record."""
        record.msg = redact(record.getMessage())
        record.args = ()
        if hasattr(record, 'path'):
            record.path = redact(record.path)
        return True


class NotReadiness(logging.Filter):
    """Keep readiness failures out of the admin email.

    A monitor polls /ready/, so a stopped database would send
    one email per poll, and the mail step itself could turn
    the 503 into a 500. The monitor is the alert for that.
    """

    def filter(self, record):
        """Drop the readiness address; keep the rest."""
        request = getattr(record, 'request', None)
        return request is None or request.path != '/ready/'
