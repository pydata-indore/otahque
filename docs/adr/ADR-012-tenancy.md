# ADR-012: One schema with a community column

## Status

Accepted by the user's decision of 25 December 2026
(D67.2). Implementation starts in Chapter 69.

## Context

Several communities will share one installation on one
server. Today 17 models have no notion of a community, and
queries sit in many files. We expect few communities
(an assumption: fewer than 50).

## Options

- A: one schema; a community column on the tables that need
  it; every query scoped to a community.
- B: one PostgreSQL schema per community (django-tenants).
- C: one database per community, chosen by a router.

## Decision

A.

## Why

- One set of migrations, backups, and connections.
- A member is in several communities through ordinary
  foreign keys. Django has none across databases.
- Nothing new to install or keep compatible.

## Consequences

- One forgotten filter leaks data. Each boundary needs a
  test that is refused (docs/testing/isolation.md).
- A community column is added in steps, because old code
  must keep running while it is filled.
- One community cannot be restored by restoring the whole
  database. That needs its own procedure.
- A busy community slows the others.

## Revisit when

A community needs its data separated by contract, or one
community's load or size harms the rest.
