"""The editing views and ManageEventMixin (Chapter 37)."""
from django.test import SimpleTestCase, TestCase

from audit.models import AuditEvent
from config.helpers import in_group, save_event
from events import views
from events.models import Event


def first_get_object(view):
    """Return the class whose get_object() the view's calls.

    The view's own method is skipped, because it calls
    super(); the next one in the MRO is the one that
    fetches the event.
    """
    return next(cls for cls in view.__mro__[1:]
                if 'get_object' in vars(cls))


class MixinOrderTests(SimpleTestCase):
    """ManageEventMixin must come before the generic view."""

    def test_the_mixin_fetches_every_event(self):
        for view in (views.EventUpdateView,
                     views.EventDeleteView,
                     views.EventCopyView):
            with self.subTest(view.__name__):
                self.assertIs(first_get_object(view),
                              views.ManageEventMixin)


class DeleteVerbTests(TestCase):
    """A DELETE request deletes nothing."""

    def test_the_draft_stays_and_nothing_is_recorded(self):
        sam = in_group('sam@example.org', 'Organizers')
        draft = save_event(status=Event.Status.DRAFT)
        draft.add_organizer(sam)
        self.client.force_login(sam)
        response = self.client.delete(
            f'/events/{draft.pk}/delete/'
        )
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Event.objects.filter(
            pk=draft.pk
        ).exists())
        self.assertFalse(AuditEvent.objects.filter(
            action=AuditEvent.Action.DELETE_EVENT
        ).exists())
