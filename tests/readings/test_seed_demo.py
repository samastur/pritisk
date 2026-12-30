import re
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.test import Client
from pytest_django import Settings

from pritisk.accounts.models import User
from pritisk.readings.models import Reading
from pritisk.readings.services import Measurement


@pytest.mark.django_db
def test_a_demo_user_has_years_of_valid_readings(settings: Settings) -> None:
    """The command creates the user, a login code and the readings."""
    settings.DEBUG = True
    out = StringIO()
    call_command("seed_demo", "demo", "--years", "2", stdout=out)
    code = re.search(r"Login code: (\S+)", out.getvalue())
    assert code
    assert Client().login(login_code=code[1])
    readings = Reading.objects.filter(user__username="demo")
    assert readings.count() > 700
    for reading in readings:
        assert Measurement(*reading.values)


def test_real_readings_are_never_mixed_with_invented_ones(
    ana: User, settings: Settings
) -> None:
    """The command refuses production, and users who have readings."""
    with pytest.raises(CommandError, match="Not here"):
        call_command("seed_demo", "Ana")
    settings.DEBUG = True
    call_command("seed_demo", "Ana", "--years", "1", stdout=StringIO())
    with pytest.raises(CommandError, match="already has readings"):
        call_command("seed_demo", "Ana")
