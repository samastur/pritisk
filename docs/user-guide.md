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

## Adding a reading

Type the three numbers at the top of the **Readings** page and press Enter. The
reading is stored with the current time. Before noon it is a morning reading,
from noon on an evening one.

For an older reading choose **Earlier** and give its date. Add the time if you
know it, otherwise say whether it was morning or evening. There can be several
readings in one morning or evening. A reading cannot lie in the future.

To correct or delete a reading, open the **Table** and choose **Edit**.

## Looking at your readings

Choose the last 30 days, 90 days or year, everything, a calendar year, or any
two dates. The arrows beside the dates step to the period before or after. The
choice is part of the page's address, so you can bookmark it.

- **Time of day** limits everything on the page to mornings or evenings.
- **Average of** sets how many readings or days the weighted average covers.
  The newest counts most.
- When a period holds more readings than fit on the screen, the charts show the
  average of each week or month, and a bar from its lowest to its highest
  value.
- **Compare years** lays the years over each other, month by month.
- **Table** shows the same data as numbers.

Point at a chart to see the values. On a keyboard, move to a chart and use the
arrow keys, Home and End.

The coloured bands follow the American Heart Association's guidance for adults.
They are no substitute for a doctor.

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
