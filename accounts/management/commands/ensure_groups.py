"""Create Otahque's groups, or put back their permissions."""
# Chapter 41. Usage:
#     uv run python manage.py ensure_groups --check
#     uv run python manage.py ensure_groups
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.roles import GROUPS


def name_of(permission):
    """Return a permission's name, such as events.add_event."""
    app_label = permission.content_type.app_label
    return f'{app_label}.{permission.codename}'


def permission(name):
    """Return the permission named like events.add_event."""
    app_label, codename = name.split('.')
    return Permission.objects.get(
        content_type__app_label=app_label, codename=codename,
    )


class Command(BaseCommand):
    """Compare each group with accounts/roles.py; fix it."""

    help = ("Create Otahque's groups, or put back their "
            'permissions; --check only reports.')

    def add_arguments(self, parser):
        """Add --check, which changes nothing."""
        parser.add_argument(
            '--check', action='store_true',
            help='Report differences; change nothing.',
        )

    def handle(self, *args, check=False, **options):
        """Report each difference, then fix it unless --check."""
        found = 0
        with transaction.atomic():
            for group_name, names in GROUPS.items():
                wanted = {permission(name) for name in names}
                group = Group.objects.filter(
                    name=group_name
                ).first()
                held = set(group.permissions.all()
                           if group else [])
                lines = ([f'{group_name}: no such group']
                         if group is None else [])
                lines += [f'{group_name}: missing {name_of(p)}'
                          for p in wanted - held]
                lines += [f'{group_name}: extra {name_of(p)}'
                          for p in held - wanted]
                for line in sorted(lines):
                    self.stdout.write(line)
                found += len(lines)
                if lines and not check:
                    group = group or Group.objects.create(
                        name=group_name
                    )
                    group.permissions.set(wanted)
        if not found:
            self.stdout.write('Both groups match roles.py.')
        elif check:
            raise CommandError(
                f'{found} difference(s); run without --check '
                'to fix them.'
            )
        else:
            self.stdout.write(f'Fixed {found} difference(s).')
