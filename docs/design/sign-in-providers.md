# Sign-in with Google and GitHub

Otahque shows a provider's button only when that provider's client ID is
set. With neither set, the sign-in and sign-up pages say so and link here
(#146). Email sign-in always works.

## The four names

Set them in `.env` beside `manage.py`, never in Git:

| Name | What it is |
|---|---|
| `DJANGO_GOOGLE_CLIENT_ID` | The OAuth client ID from Google Cloud |
| `DJANGO_GOOGLE_SECRET` | That client's secret |
| `DJANGO_GITHUB_CLIENT_ID` | The OAuth app's client ID from GitHub |
| `DJANGO_GITHUB_SECRET` | That app's client secret |

A provider with an empty client ID stays hidden (`config/settings/base.py`,
`SOCIALACCOUNT_PROVIDERS`). Restart the server after changing `.env`.

## Callback URLs for a local run

Register these with the provider when you create the client or app:

- Google: `http://127.0.0.1:8000/accounts/google/login/callback/`
- GitHub: `http://127.0.0.1:8000/accounts/github/login/callback/`

For a deployment, use its own address in place of
`http://127.0.0.1:8000`.

## Secrets

A client secret is a password. It goes only in `.env` or in the
deployment's secret settings, never in Git, a fixture, or a test.
