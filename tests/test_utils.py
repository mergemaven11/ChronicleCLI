from cli import utils


def test_current_datetime_is_utc_iso_string():
    value = utils.current_datetime()
    assert value.endswith("Z")
    assert "T" in value
