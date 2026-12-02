# ADR-006: Function views and class views

## Status

Proposed, November 2026 (Chapter 35). The choices follow
the user's decisions of 24 November 2026 (Chapter 35
D35.1-D35.4); this record is not yet reviewed or accepted.

## Context

For 34 chapters every Otahque view was a function. Many
of them repeat one shape: load an event the viewer may
see, refuse with 404 or 403, render. Django's generic
views (Chapters 36 and 37) remove that repetition, but
they are classes, and a class answers some requests on
its own: HEAD, OPTIONS, and 405 with an Allow header.
Converting a view can change what it answers, and the
existing tests did not notice (Chapter 35, Step 3).

## Options

- A: convert every view to a class.
- B: keep every view a function.
- C: classes where a generic view fits or a page has
  several handlers; small functions for one-off actions.

## Decision

C, with four rules.

1. Before a view is converted, a method table pins its
   answer to every method, signed in and signed out.
2. A conversion keeps every answer the function chose.
   The function's decorators move, in the same order, to
   one method_decorator list on dispatch().
3. Where the function chose nothing, Django's defaults
   are accepted and the table says so (D35.4: the event
   page answers 405 to methods other than GET and HEAD,
   and OPTIONS itself).
4. Nothing that needs sign-in or visibility goes in
   setup(): it runs before the decorators. Load objects
   in dispatch() or in the handlers.

## Inventory (19 views)

Kind now, then where each view goes and why.

events
- home: function, stays (one template, nothing shared).
- event_list: function, ListView in 36.
- EventDetailView: View class since 35; DetailView in 36.
- event_create: function, CreateView in 37.
- event_edit: function, UpdateView in 37.
- event_manage (My events): function, ListView in 36.
- event_publish: function, stays (one-off POST action).
- event_cancel: function, stays (one-off POST action).
- event_delete: function, DeleteView in 37.
- event_copy: function, FormView in 37.
- organizer_events: function, stays until Chapter 67
  makes organizer roles per community.
- event_organizers: function, stays until Chapter 67
  (add-by-email form behind re-authentication).
- remove_organizer: function, stays (one-off POST).

registrations
- register: function, stays (one-off POST action).
- RegistrationDetailsView: View class since 35; gains
  the event's questions in 38.
- my_registrations: function, ListView in 36.
- cancel_registration: function, a class in 37.
- attendees: function, stays until Chapter 41 adds the
  download (a report, not a list of one model).

accounts
- profile: function, FormView in 37 (proposed; not yet
  in Chapter 37's plan).

## Consequences

- Eleven views become classes by Chapter 37; eight stay
  functions, each with a reason above.
- Each converted page's table shows any change in its
  answers, so a change is a decision, not an accident.
- The event page no longer records a refused POST to a
  hidden draft: the method is refused (405) before the
  event is loaded. 405 is the same for every number.
- Chapter 37's LoginRequiredMixin and Chapter 39's
  LoginRequiredMiddleware put sign-in before the method
  check; the tables will show it, and those chapters say
  so.

## Revisit

Chapter 49 (the API), where OPTIONS matters for browsers'
cross-origin checks, and whenever a page in the "stays"
list gains a second handler.

## Update, Chapter 36

Four views converted, each after its method table:

- event_list became EventListView (ListView), one
  filtered list a page at a time; it now answers 405
  to methods other than GET and HEAD (rule 3).
- EventDetailView became a DetailView; its table did
  not change.
- event_manage became MyEventsView (ListView with
  PermissionRequiredMixin). The mixin replaces the two
  decorators and gives the same answers: sign in for a
  visitor, 403 for a member without change_event. Rule
  2 is read as "the decorators, or a mixin the table
  shows answers the same".
- my_registrations became MyRegistrationsView
  (ListView with LoginRequiredMixin).

## Update, Chapter 37

Superseded in part by the user's decision of 24 November
2026: every view becomes a class over time, converted
when a chapter next changes it. "Small functions for
one-off actions" (option C) no longer describes the end
state; the views listed above as "stays" convert when a
chapter changes them.

Converted here, each after its method table:

- event_create became EventCreateView (CreateView); its
  add_event check stays a recorded refusal, in dispatch().
- event_edit became EventUpdateView (UpdateView); post()
  keeps save_edit(), so the form is checked on the
  locked row (Chapter 33).
- event_delete became EventDeleteView (DeleteView) with
  http_method_names = ['get', 'post']: DeleteView would
  answer DELETE without form_valid().
- event_copy became EventCopyView (FormView).
- cancel_registration became CancelRegistrationView
  (DetailView with post()).
- profile became ProfileView (FormView).

Rule 2 for editing views: LoginRequiredMixin first, then
ManageEventMixin, then the generic view, with
http_method_names = ['get', 'post']. A signed-out
visitor now gets the sign-in page for every method,
where the functions answered 405 first; the tables
declare it, and Chapter 39's middleware does the same.

## Update, Chapter 38

- attendees became AttendeesView (ListView with
  LoginRequiredMixin), after its method table, because
  this chapter changed it; it now answers 405 to methods
  other than GET and HEAD.
- AnswersView (FormView) is new: a member changes their
  answers until the event starts.
- RegistrationDetailsView builds its form at run time
  from the event's questions.

## Update, Chapter 39

- LoginRequiredMiddleware answers visitors first, so
  rule 2's LoginRequiredMixin is gone from every view,
  and login_required from every function. Rule 2 for
  editing views becomes: ManageEventMixin, then the
  generic view, with http_method_names = ['get', 'post'].
- home, EventListView, and EventDetailView are marked
  login_not_required, the classes on dispatch().
- Register and the details page answer a visitor with
  the sign-in page for every method: eleven table rows
  changed, declared in registrations/tests/test_methods.py.

## Update, Chapter 41

- AttendeesView and AttendeesDownloadView share
  attendees_of() for the refusal and
  registrations/table.py for the columns.
- AttendeesDownloadView is a View with get() only:
  GET, HEAD, and OPTIONS, as the list.

## Update, Chapter 49: API views

- Context: the API has two kinds of resource. Public
  reads (the event list and one event) answer GET only;
  the organizer's own events answer list, create, read,
  change, publish, cancel, and delete.
- Options compared, against the same tests: APIView with
  hand-written methods; DRF generic views, one per
  address; a ModelViewSet with DefaultRouter.
- Decision (D49.1): public reads stay generic views
  (PublicRead), with http_method_names = ['get', 'head'].
  The organizer's events are one GenericViewSet with only
  the actions the contract lists, routed by SimpleRouter:
  no PUT, no format-suffix addresses, no API root, and
  DELETE only through delete_by(), which refuses anything
  but a draft. Each action calls the model method the
  site's page calls (Chapters 48 and 49).
- Not chosen: ModelViewSet with DefaultRouter. With no
  more than the project's defaults, it let a signed-in
  member who organizes nothing delete a published event
  (204), answered PUT, and added addresses nobody planned:
  format suffixes (.json) and an API root.
- Rule: every API view states its methods; a router only
  routes actions a viewset defines.
- Revisit: if the API grows to many resources with the
  same actions, where a ModelViewSet's defaults fit.
