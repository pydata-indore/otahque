"""The groups Otahque expects, with their permissions."""
# Chapter 41: one list, read by the ensure_groups command
# and by the tests. The migration that first made the
# groups (accounts/migrations/0004_groups.py) keeps its own
# copy, because a migration must not import application
# code: it describes the database as it was then.
GROUPS = {
    'Organizers': [
        'events.add_event', 'events.change_event',
    ],
    'Administrators': [
        'accounts.change_user', 'accounts.view_user',
        'admin.view_logentry', 'audit.view_auditevent',
        'events.change_event',
        'events.add_organizerassignment',
        'events.change_organizerassignment',
        'events.view_organizerassignment',
        'events.delete_event', 'events.manage_organizers',
        'events.view_event',
        'registrations.view_registration',
        'registrations.view_registrationquestion',
        # Chapter 52: partners' webhook endpoints.
        'integrations.manage_webhooks',
        # Chapter 59: what browsers report the CSP blocked.
        'audit.view_cspreport',
    ],
}
