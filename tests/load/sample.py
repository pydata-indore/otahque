"""Chapter 67: record database waits and container load.

Run beside a load test:  python tests/load/sample.py NAME
Every two seconds it writes one line to tests/load/results/.
"""
import subprocess
import sys
import time
from pathlib import Path

SQL = (
    "select count(*) filter (where state = 'active'),"
    " count(*) filter (where wait_event_type = 'Lock'),"
    " count(*) from pg_stat_activity"
    " where datname = 'otahque' and pid <> pg_backend_pid()"
)


def run(*args):
    """Run a command and return what it printed."""
    done = subprocess.run(args, capture_output=True, text=True)
    return done.stdout.strip()


def main(name, seconds=100):
    """Write a sample line until the time is over."""
    folder = Path(__file__).parent / 'results'
    folder.mkdir(exist_ok=True)
    with open(folder / f'{name}-samples.txt', 'w') as out:
        out.write('second|active|lock_waits|connections|stats\n')
        start = time.time()
        while time.time() - start < seconds:
            row = run('docker', 'compose', 'exec', '-T', 'db',
                      'psql', '-U', 'otahque', '-tAc', SQL)
            stats = run(
                'docker', 'stats', '--no-stream', '--format',
                '{{.Name}} {{.CPUPerc}} {{.MemUsage}}')
            wanted = ';'.join(
                line.split(' / ')[0]
                for line in stats.splitlines()
                if any(line.startswith(f'ch67-{part}-')
                       for part in ('web', 'db', 'proxy')))
            at = time.time() - start
            out.write(f'{at:.0f}|{row}|{wanted}\n')
            out.flush()
            time.sleep(1)


if __name__ == '__main__':
    main(sys.argv[1])
