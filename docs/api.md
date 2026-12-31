# API

Any program that can send HTTP requests can add readings. Make a token on the
**Account** page (see the [user guide](user-guide.md#api-tokens)) and send it
with every request:

```bash
curl https://pritisk.zen.si/api/readings/ \
    -H "Authorization: Bearer pritisk_..." \
    -H "Content-Type: application/json" \
    -d '{"systolic": 121, "diastolic": 79, "pulse": 61}'
```

[openapi.json](openapi.json) describes the API in full, in a form from which
clients can be generated.

## Endpoints

| Method and path | Does |
|---|---|
| `GET /api/me` | Says whose token this is. Good for checking a token. |
| `GET /api/readings/` | Lists readings, oldest first. |
| `POST /api/readings/` | Adds a reading. |
| `GET /api/readings/{id}/` | Returns one reading. |
| `PUT /api/readings/{id}/` | Corrects a reading. |
| `DELETE /api/readings/{id}/` | Deletes a reading. |

The list takes three optional filters: `from` and `to` (dates, both included)
and `period` (`morning` or `evening`).

Tokens and login codes cannot be managed through the API.

## Saying when

A reading needs `systolic`, `diastolic` and `pulse`. There are three ways to
say when it was taken:

| Send | Meaning |
|---|---|
| nothing | Now. |
| `measured_at` | An exact time, such as `2027-01-05T07:30:00+01:00`. |
| `date` and `period` | A day and `morning` or `evening`, when the time is not known. |

- A time without an offset is in your own time zone, the one on the **Account**
  page.
- With a date and a period, the time is taken to be 08:00 for `morning` and
  20:00 for `evening`, in your time zone. If that is still to come today, it is
  the current time.
- With an exact time, the date and the label are worked out in your time zone.
  Before noon is morning, the rest is evening. Send `period` as well to choose
  the label yourself.
- Readings can be as old as you like, but not from the future. An exact time
  may be up to two minutes ahead, because clocks differ. This evening begins at
  noon.
- Unknown fields are refused, so that a misspelt `measured_at` cannot turn an
  old reading into a new one.

When correcting a reading with `PUT`, leaving out the time keeps it as it is.

The answer looks like this. `measured_at` is `null` only for old readings that
were stored without a time.

```json
{
  "id": 42,
  "date": "2027-01-05",
  "period": "morning",
  "measured_at": "2027-01-05T07:30:00+01:00",
  "systolic": 121,
  "diastolic": 79,
  "pulse": 61
}
```

## Trying again

If a request fails halfway, send it again with the same `measured_at`. The same
numbers for the same time are stored once: the first request answers `201`, a
repeated one `200` with the stored reading. The same goes for a time that was
assumed from `date` and `period`.

## Errors

Every error has the same shape. The code is stable; the message is for people
and may change.

```json
{
  "error": {
    "code": "PRT-READ-0001",
    "message": "A reading cannot be from the future.",
    "details": {}
  }
}
```

| Code | Status | Meaning |
|---|---|---|
| `PRT-CORE-0001` | 500 | Something broke on the server. |
| `PRT-CORE-0002` | 422 | A field is missing, unknown or of the wrong type. `details.fields` says which. |
| `PRT-CORE-0003` | 404 | There is no such reading, or it is not yours. |
| `PRT-CORE-0004` | 400 | The body is not valid JSON. |
| `PRT-ACC-0001` | 401 | No token was sent. |
| `PRT-ACC-0002` | 401 | The token is unknown or revoked, or the account is locked. |
| `PRT-ACC-0003` | 403 | The web page's session has expired. Clients with a token never see this. |
| `PRT-READ-0001` | 422 | The reading is from the future. |
| `PRT-READ-0002` | 422 | The date is before 1900. |
| `PRT-READ-0003` | 422 | Both `date` and `measured_at` were sent. |
| `PRT-READ-0004` | 422 | `date` was sent without `period`. |
| `PRT-READ-0005` | 422 | Systolic pressure is not between 40 and 300. |
| `PRT-READ-0006` | 422 | Diastolic pressure is not between 20 and 200. |
| `PRT-READ-0007` | 422 | Pulse is not between 20 and 300. |
| `PRT-READ-0008` | 422 | Systolic pressure is not higher than diastolic. |
