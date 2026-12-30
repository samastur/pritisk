# User guide

## Signing in

You sign in with a login code: six groups of five letters and digits. There is
no username and no password. Keep the code in a password manager, because
Pritisk stores only a fingerprint of it and cannot show it to you again.

Case, spaces and dashes do not matter when you type it.

A browser stays signed in for half a year. On the **Account** page you can
replace the code at any time. The old one stops working at once and every other
browser is signed out.

If you lose the code, ask whoever runs the site for a new one.

## Your time zone

The time zone on the **Account** page decides which day a new reading belongs
to and whether it is a morning or an evening one. Changing it does not move the
readings you already have.

## API tokens

A token lets another app read and change your readings. Make one for each app
on the **Account** page and copy it straight away, because it is shown only
once. Revoking a token cuts off that app and nothing else.

A token cannot sign in to the site, and it can neither make other tokens nor
change your login code.

## For administrators

Create the first administrator on the command line:

```bash
uv run python manage.py createsuperuser
```

Administrators sign in with a password, through the link on the sign-in page,
and never have a login code. That way a code found on somebody's phone cannot
open the admin.

In the admin, under **Users**:

- **Add user** needs only a name. The login code is shown once, after saving.
- **Issue a new login code** replaces a lost one: tick the user and choose it
  from the actions menu.
- Unticking **active** locks an account, its API tokens included.

The admin does not show anybody's readings.
