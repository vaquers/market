"""Tests for input validation logic used in bot handlers."""

import pytest


def validate_battery(text: str) -> int:
    """Replicated validation from add_device handler."""
    val = int(text.strip())
    if not 1 <= val <= 100:
        raise ValueError("Battery must be 1-100")
    return val


def validate_price(text: str) -> int:
    val = int(text.strip())
    if val <= 0:
        raise ValueError("Price must be > 0")
    return val


def validate_condition(text: str) -> float:
    val = float(text.strip())
    if not 7.0 <= val <= 10.0:
        raise ValueError("Condition must be 7.0-10.0")
    return val


class TestBatteryValidation:
    def test_valid_values(self):
        assert validate_battery("1") == 1
        assert validate_battery("50") == 50
        assert validate_battery("100") == 100
        assert validate_battery(" 76 ") == 76

    def test_invalid_values(self):
        with pytest.raises(ValueError):
            validate_battery("0")
        with pytest.raises(ValueError):
            validate_battery("101")
        with pytest.raises(ValueError):
            validate_battery("-5")
        with pytest.raises(ValueError):
            validate_battery("abc")


class TestPriceValidation:
    def test_valid_values(self):
        assert validate_price("100") == 100
        assert validate_price("1") == 1
        assert validate_price(" 999 ") == 999

    def test_invalid_values(self):
        with pytest.raises(ValueError):
            validate_price("0")
        with pytest.raises(ValueError):
            validate_price("-100")
        with pytest.raises(ValueError):
            validate_price("abc")


class TestConditionValidation:
    def test_valid_values(self):
        assert validate_condition("7") == 7.0
        assert validate_condition("7.5") == 7.5
        assert validate_condition("10") == 10.0
        assert validate_condition("8.5") == 8.5

    def test_invalid_values(self):
        with pytest.raises(ValueError):
            validate_condition("6.5")
        with pytest.raises(ValueError):
            validate_condition("10.5")
        with pytest.raises(ValueError):
            validate_condition("0")
