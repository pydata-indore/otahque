# Capacity report

Measured 28 and 29 December 2026 on one laptop. It is not
a promise about any other machine, or about a number of users.

## Profile (assumptions, not observed traffic)

- 500 members ask for 100 places within about one minute.
- 50 visitors read public pages at the same time.
- Each member is already signed in.

## Where it ran

- One Windows laptop: 8 CPUs, 11.6 GiB for Docker.
  The load generator ran on the same machine.
- Django 6.1.4, Python 3.14.9, PostgreSQL 18.7,
  psycopg 3.3.9, psycopg-pool 3.3.3, Locust 2.48.0.
- Demo data: 1,000 members, 120 events, 2,806 places at the
  start. Each run added one event and 100 places.

## Result: register, 95th percentile (two runs each)

| Setup | Run 1 | Run 2 |
|---|---:|---:|
| 1 web process, pool 4 | 23 s | 20 s |
| 1 web process, pool 16 | 26 s | 21 s |
| 4 web processes, pool 4 | 2.4 s | 5.1 s |

Every run: 100 places, 400 "full", no failed request.

## Reading

- The web process was the busy part. With one process the
  database never had more than 7 active connections.
- A larger pool did not help. It let more requests wait on
  the event row lock.
- Four web processes cut the p95 register time to under a
  quarter of the one-process figure.

## Held to two processors (29 December)

The same profile, with the containers held on two of the
laptop's processors, as a stand-in for the server.

| Web processes | p95, run 1 | p95, run 2 | Web memory |
|---:|---:|---:|---:|
| 1 | 18 s | 16 s | 170 to 190 MiB |
| 2 | 14 s | 10 s | about 300 MiB |
| 3 | 12 s | 13 s | about 450 MiB |
| 4 | 9.9 s | 9.8 s | about 550 MiB |

Every run: 100 places. One connection was reset in one
four-process run. One earlier one-process run had a p95 of
30 s and 7 pool timeouts; the cause was not found.

## Choice

Production starts four web processes (`WEB_REPLICAS`). The
whole stack used about 0.9 GiB without the storage emulator.
Check times and memory on the server after the next release.

## Live updates

300 open pages, one web process: all 300 heard of a new
place. The last heard after 2.45 s, 0.27 s and 0.41 s.

## Not measured

- The production server itself (2 CPUs, 2 GB of memory).
- A memory limit, or more than four web processes.
- Sign-in under load (password hashing).
- A network between the members and the server.
- Runs longer than 90 seconds, or a larger database.
- Live updates with four web processes.

## Measure again

Before an event expected to fill within minutes, after a
change to registration, and on a new server size.
