"""
Tests for the active parts of the haunted application.
The ghosts (calculate_tax_2021, legacy_xml_backup_serializer, ...) are NEVER tested or called.
"""

from haunted_app import (
    Cache,
    calculate_active_order,
    format_receipt,
    process_all,
    run_dynamic_action,
)


def test_calculate_active_order():
    assert round(calculate_active_order(100.0, 0.1), 2) == 110.0
    assert round(calculate_active_order(50.0, 0.0), 2) == 50.0


def test_format_receipt():
    msg = format_receipt(42, 110.0)
    assert "User #42" in msg
    assert "$110.00" in msg


def test_process_all():
    assert process_all([1.234, 5.678]) == [1.23, 5.68]


def test_cache():
    cache = Cache()
    assert cache.get("missing") is None


def test_run_dynamic_action():
    res = run_dynamic_action("dynamic_dispatch")
    assert res == "Worker handled: dynamic_dispatch"
