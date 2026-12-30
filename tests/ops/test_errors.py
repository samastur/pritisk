from pritisk.ops.errors import RELEASE_IS_CURRENT, RELEASE_NOT_RECORDED, OpsError


def test_an_ops_error_leads_with_its_code_and_ends_with_details() -> None:
    """The code can be searched for and the details say where."""
    error = OpsError(RELEASE_NOT_RECORDED, release="v1.0.0")
    assert str(error) == (
        "PRT-OPS-0002: That release has never run against this database, "
        "so there is nothing to roll back to. (release=v1.0.0)"
    )
    assert error.error_code is RELEASE_NOT_RECORDED


def test_an_ops_error_without_details_is_just_code_and_message() -> None:
    """No empty brackets."""
    assert str(OpsError(RELEASE_IS_CURRENT)) == (
        "PRT-OPS-0003: That release is already the current one."
    )
