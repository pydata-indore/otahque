# Runbook: encryption keys

Status: Drafted in Chapter 59, for review. Not approved.

OTAHQUE_ENCRYPTION_KEYS holds one or more Fernet keys,
separated by commas, the newest first. They encrypt the
authenticator secrets and recovery-code seeds
(mfa_authenticator) and the webhook secrets
(integrations_webhookendpoint).

## Make a key

    uv run python -c "from cryptography.fernet import Fernet
    print(Fernet.generate_key().decode())"

The command is two lines inside one pair of quotes, in
PowerShell and in Bash. Keep a copy outside the server,
where only the people who run Otahque can read it.
Never commit it.

## First deployment of Chapter 59

The key must be set before migrate runs:
accounts 0009 and integrations 0004 encrypt the rows
already stored. Code without those migrations, or the
migrations without the key, fail: InvalidToken when a
row is read, or ImproperlyConfigured at start-up.

## Replace a key (rotation)

1. Make a new key. Put it first:
   OTAHQUE_ENCRYPTION_KEYS=NEW,OLD
2. Restart Otahque. New rows use NEW; old rows still
   read with OLD.
3. Run: uv run python manage.py rotate_encryption_key
4. Remove OLD: OTAHQUE_ENCRYPTION_KEYS=NEW. Restart.
5. Keep the old key's copy until the backups made before
   step 3 have expired (Chapter 65), then destroy it.

Rotate once a year, and at once if a key may have been
seen by someone who should not have it.

## A key is lost

Rows encrypted with it cannot be read: there is no way
back.

- Authenticators: delete those members' authenticator
  rows; they sign in with their password and set up
  two-factor again. Staff go through the two-factor page.
- Webhook endpoints: an administrator presses Rotate on
  each endpoint and sends the partner the new secret.

## A database copy leaks

The copy alone does not give the secrets; with the key it
does. Rotate the key, then rotate every webhook secret,
and ask members with two-factor to set it up again.
