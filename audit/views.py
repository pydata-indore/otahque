"""Where browsers send CSP reports (Chapter 59)."""
import hashlib
import json

from django.contrib.auth.decorators import login_not_required
from django.core.cache import caches
from django.db.models import F
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from config.client import client_address

from .csp import browser_of, reports_in
from .models import CspReport

# A report is small; a larger body is not a report.
MOST_BYTES = 8 * 1024
# The two formats' types, and plain JSON, which some
# browsers send for report-uri.
TYPES = {'application/csp-report', 'application/reports+json',
         'application/json'}
# Reports a single address may send in one minute.
PER_MINUTE = 30


def within_limit(request):
    """Count this address's reports; return whether allowed.

    Counted in the strict throttles cache, under a hash of
    the address, for one minute. No address is stored in
    the database.
    """
    address = client_address(request)
    digest = hashlib.sha256(address.encode()).hexdigest()
    key = f'csp-report:{digest[:32]}'
    throttles = caches['throttles']
    throttles.add(key, 0, timeout=60)
    return throttles.incr(key) <= PER_MINUTE


def store(report, browser):
    """Add a row, or count one more of the same kind."""
    row, made = CspReport.objects.get_or_create(
        browser=browser, **report)
    if not made:
        CspReport.objects.filter(pk=row.pk).update(
            seen=F('seen') + 1, last_seen=timezone.now())


@csrf_exempt
@login_not_required
@require_POST
def csp_report(request):
    """Store the reports in a browser's POST; answer 204.

    Anyone can post here, signed in or not, with no CSRF
    token: browsers send reports without either. So the
    body is limited in type, size, and rate, and read as
    data only.
    """
    if request.content_type not in TYPES:
        return HttpResponse(status=415)
    length = request.META.get('CONTENT_LENGTH') or '0'
    if not length.isdigit() or int(length) > MOST_BYTES:
        return HttpResponse(status=413)
    if not within_limit(request):
        return HttpResponse(status=429,
                            headers={'Retry-After': '60'})
    try:
        data = json.loads(request.body)
    except ValueError:
        return HttpResponse(status=400)
    browser = browser_of(
        request.headers.get('User-Agent', ''))
    for report in reports_in(data):
        store(report, browser)
    return HttpResponse(status=204)
