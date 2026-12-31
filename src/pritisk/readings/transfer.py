"""Readings in and out of JSON files.

The format is that of the tool Pritisk grew out of, plus an optional exact
time. A file from that tool can be imported again and again as it grows.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from enum import StrEnum
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from pydantic import ConfigDict
from pydantic import ValidationError as SchemaError

from pritisk.accounts.models import User
from pritisk.core.errors import PritiskError
from pritisk.readings.models import Reading
from pritisk.readings.schemas import ReadingIn
from pritisk.readings.services import Measurement, Moment, resolve_moment

SCHEMA_VERSION = 1

# The original tool writes a script that assigns the data to a variable.
_ASSIGNMENT = re.compile(r"\Awindow\.\w+\s*=\s*")

# What readings have in common when they claim to be the same one.
type Slot = datetime | tuple[date, str]


class ImportedReading(ReadingIn):
    """An entry of a file. Unlike in the API, unknown fields are ignored."""

    model_config = ConfigDict(extra="ignore")


class Kind(StrEnum):
    """What importing an entry would do."""

    NEW = "new"
    CHANGED = "changed"
    UNCHANGED = "unchanged"
    CLASH = "clash"
    INVALID = "invalid"


@dataclass(slots=True)
class Entry:
    """A valid entry of a file and what is to become of it."""

    moment: Moment
    measurement: Measurement
    kind: Kind = Kind.NEW
    # The stored reading it matches, if there is one.
    reading: Reading | None = None
    # The file has no time, so the one in the moment is only a guess.
    time_assumed: bool = False


@dataclass(frozen=True, slots=True)
class Problem:
    """An entry that cannot be imported."""

    position: int
    content: str
    message: str


@dataclass(slots=True)
class Plan:
    """What importing a file would do."""

    entries: list[Entry] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)

    def of(self, kind: Kind) -> list[Entry]:
        """Return the entries of one kind, in the order of the file."""
        return [entry for entry in self.entries if entry.kind is kind]

    @property
    def counts(self) -> dict[str, int]:
        """The number of entries of each kind."""
        found = Counter(entry.kind for entry in self.entries)
        return {
            **{kind.value: found[kind] for kind in Kind},
            Kind.INVALID.value: len(self.problems),
        }


def export_readings(user: User) -> dict[str, Any]:
    """Describe all of a user's readings, oldest first."""
    measurements = []
    for reading in Reading.objects.filter(user=user).select_related("user"):
        entry = reading.as_dict()
        if entry["measured_at"] is None:
            del entry["measured_at"]
        measurements.append(entry)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "source": "pritisk",
        "measurements": measurements,
    }


def parse_file(text: str) -> list[Any]:
    """Return the entries in a file, not yet checked one by one."""
    text = _ASSIGNMENT.sub("", text.strip()).removesuffix(";")
    try:
        document = json.loads(text)
    except (ValueError, RecursionError) as exc:
        raise ValidationError(_("This is not a JSON file.")) from exc
    entries = document.get("measurements") if isinstance(document, dict) else None
    if not isinstance(entries, list):
        raise ValidationError(_("There is no list of measurements in this file."))
    if document.get("schemaVersion", SCHEMA_VERSION) != SCHEMA_VERSION:
        raise ValidationError(_("This file is in a format that is not known here."))
    return entries


def _read_entry(user: User, raw: object) -> Entry:
    """Check one entry against the rules every reading follows."""
    given = ImportedReading.model_validate(raw)
    measurement = Measurement(given.systolic, given.diastolic, given.pulse)
    if given.measured_at is None:
        # Here, no time at all does not mean now.
        if given.date is None:
            raise ValueError
        moment = resolve_moment(user.zone, day=given.date, period=given.period)
        return Entry(moment, measurement, time_assumed=True)
    moment = resolve_moment(
        user.zone, measured_at=given.measured_at, period=given.period
    )
    if given.date is not None:
        # An export says which day a reading was entered under. That can be
        # the neighbouring one if the user has since changed time zones.
        if abs(given.date - moment.date) > timedelta(days=1):
            raise ValueError
        moment = replace(moment, date=given.date)
    return Entry(moment, measurement)


def _read_entries(user: User, raw_entries: Iterable[object]) -> Plan:
    """Sort the entries into usable ones and problems."""
    plan = Plan()
    for position, raw in enumerate(raw_entries, start=1):
        try:
            plan.entries.append(_read_entry(user, raw))
        except PritiskError as exc:
            message = str(exc.error_code.message)
        except (SchemaError, ValueError):
            message = str(_("This is not a complete reading."))
        else:
            continue
        content = json.dumps(raw, ensure_ascii=False)
        plan.problems.append(Problem(position, content[:200], message))
    return plan


def _match(entries: Sequence[Entry], stored: Sequence[Reading]) -> set[int]:
    """Decide about the entries for one slot; return the readings they match."""
    free = list(stored)
    undecided = []
    for entry in entries:
        values = entry.measurement
        numbers = (values.systolic, values.diastolic, values.pulse)
        twin = next((reading for reading in free if reading.values == numbers), None)
        if twin is None:
            undecided.append(entry)
        else:
            free.remove(twin)
            entry.kind, entry.reading = Kind.UNCHANGED, twin
    if len(entries) > 1 or len(free) > 1:
        for entry in undecided:
            entry.kind = Kind.CLASH
    elif undecided and free:
        undecided[0].kind, undecided[0].reading = Kind.CHANGED, free[0]
    return {entry.reading.pk for entry in entries if entry.reading is not None}


def plan_import(user: User, raw_entries: Iterable[object]) -> Plan:
    """Work out what an import would do, without doing it.

    An entry with an exact time matches a reading of that time, any other a
    reading of the same date and label. If a single entry meets a single
    reading, the file is right. If there are several on either side, nobody
    can tell which belongs to which, unless they are equal: that is a clash,
    and it is left to the user.
    """
    plan = _read_entries(user, raw_entries)
    timed: defaultdict[Slot, list[Entry]] = defaultdict(list)
    labelled: defaultdict[Slot, list[Entry]] = defaultdict(list)
    for entry in plan.entries:
        moment = entry.moment
        if entry.time_assumed or moment.measured_at is None:
            labelled[moment.date, moment.period].append(entry)
        else:
            timed[moment.measured_at].append(entry)

    stored: defaultdict[Slot, list[Reading]] = defaultdict(list)
    # Ordered: within a label, readings without a time come first.
    for reading in Reading.objects.filter(user=user):
        stored[reading.date, reading.period].append(reading)
        if reading.measured_at is not None:
            stored[reading.measured_at].append(reading)

    # Exact times first. What they match is no longer there for labels.
    taken: set[int] = set()
    for slots in (timed, labelled):
        for slot, entries in slots.items():
            free = [reading for reading in stored[slot] if reading.pk not in taken]
            taken |= _match(entries, free)
    return plan


@transaction.atomic
def run_import(
    user: User, raw_entries: Iterable[object], *, keep_clashes: bool = False
) -> Plan:
    """Add what is new and correct what has changed. Never delete anything.

    With *keep_clashes*, clashing entries are added as further readings.
    """
    plan = plan_import(user, raw_entries)
    adding = plan.of(Kind.NEW) + (plan.of(Kind.CLASH) if keep_clashes else [])
    Reading.objects.bulk_create(
        Reading(
            user=user,
            date=entry.moment.date,
            period=entry.moment.period,
            measured_at=entry.moment.measured_at,
            systolic=entry.measurement.systolic,
            diastolic=entry.measurement.diastolic,
            pulse=entry.measurement.pulse,
        )
        for entry in adding
    )
    for entry in plan.of(Kind.CHANGED):
        if entry.reading is not None:
            entry.reading.systolic = entry.measurement.systolic
            entry.reading.diastolic = entry.measurement.diastolic
            entry.reading.pulse = entry.measurement.pulse
            entry.reading.save()
    return plan
