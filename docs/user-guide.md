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

Open **Add a reading** at the top of the **Readings** page, type the three
numbers and press Enter. The reading is stored with the current time. Before
noon it is a morning reading, from noon on an evening one.

For an older reading choose **Earlier** and give its date. Add the time if you
know it, otherwise say whether it was morning or evening: the time is then
taken to be 08:00 or 20:00, or the current time if that is still to come. There
can be several readings in one morning or evening, but two with the same time
and numbers are stored once. A reading cannot lie in the future.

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

To zoom in, drag across the days you are interested in with a mouse or a
trackpad. Escape abandons the drag. To zoom out, choose a period again, such as
**1 year**, which is what the page starts with. On a touch screen a drag reads
the values, so set the two dates instead. **Compare years** cannot be zoomed.

The coloured bands follow the American Heart Association's guidance for adults.
They are no substitute for a doctor.

## Importing and exporting

The **Data** page takes a file exported from Pritisk, or `pressure-data.js` or
`pressure-data.json` from the older tool. It first shows what would happen, and
nothing changes until you confirm.

You can import the same file again after it has grown. Entries are matched by
date and time of day, or by the exact time if they have one:

- **New** entries are added. Those without a time get 08:00 or 20:00, as when
  you [add a reading](#adding-a-reading) yourself. Readings that are already
  here keep the time they have.
- **Corrections** are entries whose numbers differ from yours. The numbers in
  the file replace them.
- Entries that are **already here** are skipped.
- **Clashing** entries share a date and time of day with another one, so there
  is no telling which is right. Often one of them has a mistyped date. They are
  left out unless you ask for them, and then become separate readings.
- Entries that are **not usable** are listed with the reason, such as a date in
  the future.

An import never deletes a reading.

**Download** gives you all your readings as JSON:

```json
{
  "schemaVersion": 1,
  "source": "pritisk",
  "measurements": [
    {
      "date": "2027-01-05",
      "period": "morning",
      "measured_at": "2027-01-05T07:30:00+01:00",
      "systolic": 121,
      "diastolic": 79,
      "pulse": 61
    }
  ]
}
```

`measured_at` is missing only for old readings that were stored without a time.

## Your time zone

The time zone on the **Account** page decides which day a new reading belongs
to and whether it is a morning or an evening one. Changing it does not move the
readings you already have.

## API tokens

A token lets another app read and change your readings. Make one for each app
on the **Account** page and copy it straight away, because it is shown only
once, above the list of tokens. Revoking a token cuts off that app and nothing
else.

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
