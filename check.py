"""Run the checks every change must pass, as CI does."""
# Usage: uv run python check.py
# Runs Django's system checks, the migration check, and the
# whole test suite, in that order. It stops at the first
# check that fails and exits with that check's code, so CI
# marks the run as failed. Since Chapter 58 the tests run
# twice: all but the browser tests in parallel, then the
# browser tests one after another, because a parallel test
# process may not start the server process Channels' live
# server needs.
import subprocess
import sys

CHECKS = [
    ['manage.py', 'check'],
    ['manage.py', 'makemigrations', '--check', '--dry-run'],
    ['manage.py', 'test', '--parallel',
     '--exclude-tag', 'browser', '--exclude-tag', 'serial'],
    ['manage.py', 'test', '--tag', 'serial'],
    ['manage.py', 'test', '--tag', 'browser'],
]


def main():
    """Run each check; return the first failure's code."""
    for args in CHECKS:
        print('== python', ' '.join(args), flush=True)
        result = subprocess.run([sys.executable, *args])
        if result.returncode:
            print('== failed:', ' '.join(args))
            return result.returncode
    print('== all checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
