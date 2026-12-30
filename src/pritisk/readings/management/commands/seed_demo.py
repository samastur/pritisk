from __future__ import annotations

import math
import random
from argparse import ArgumentParser
from datetime import date, datetime, timedelta
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from pritisk.accounts.models import User
from pritisk.readings.models import Reading
from pritisk.readings.services import resolve_moment

MORNING, EVENING = 7, 20
SKIPPED = 0.2


def invent(user: User, last: date, years: int) -> list[Reading]:
    """Make up plausible readings for some years, the same ones every time.

    Pressure drifts down over the years and up a little in winter. Some
    days are missing, and evenings begin in the second half.
    """
    chance = random.Random(years)  # noqa: S311  (nothing here is a secret)
    readings = []
    days = round(years * 365.25)
    for age in range(days, 0, -1):
        day = last - timedelta(days=age)
        winter = math.cos((day.timetuple().tm_yday - 15) / 365 * math.tau)
        base = 122 + 10 * age / days + 3 * winter
        for hour in (MORNING, EVENING):
            if chance.random() < SKIPPED or (hour == EVENING and age > days / 2):
                continue
            moment = resolve_moment(
                user.zone,
                measured_at=datetime(
                    day.year, day.month, day.day, hour, chance.randrange(60)
                ),
            )
            readings.append(
                Reading(
                    user=user,
                    date=moment.date,
                    period=moment.period,
                    measured_at=moment.measured_at,
                    systolic=round(chance.gauss(base, 5)),
                    diastolic=round(chance.gauss(base * 0.68, 4)),
                    pulse=round(chance.gauss(62 + 2 * winter, 5)),
                )
            )
    return readings


class Command(BaseCommand):
    help = "Give a user invented readings to develop with. Development only."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("username", help="Created if there is no such user.")
        parser.add_argument("--years", type=int, default=4)

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("This command makes up health data. Not here.")
        user, created = User.objects.get_or_create(username=options["username"])
        if Reading.objects.filter(user=user).exists():
            raise CommandError(f"{user} already has readings.")
        today = timezone.now().astimezone(user.zone).date()
        readings = Reading.objects.bulk_create(invent(user, today, options["years"]))
        self.stdout.write(f"Invented {len(readings)} readings for {user}.")
        if created:
            self.stdout.write(f"Login code: {user.issue_login_code()}")
