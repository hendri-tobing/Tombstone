"""
Tests for the active parts of the haunted application.
Notice that calculate_tax_2021 and legacy_xml_backup_serializer are NEVER tested or called.
"""

from haunted_app import calculate_active_order, format_receipt, run_dynamic_action


def test_calculate_active_order():
    assert round(calculate_active_order(100.0, 0.1), 2) == 110.0
    assert round(calculate_active_order(50.0, 0.0), 2) == 50.0


def test_format_receipt():
    msg = format_receipt(42, 110.0)
    assert "User #42" in msg
    assert "$110.00" in msg


def test_run_dynamic_action():
    res = run_dynamic_action("dynamic_dispatch")
    assert res == "Worker handled: dynamic_dispatch"
