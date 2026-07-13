"""Tests for post rendering logic."""

import pytest

from src.bot.post_renderer import render_channel_post_from_data, render_summary_post


def test_render_channel_post_basic():
    text = render_channel_post_from_data(
        model_short="14 Pro",
        storage_gb=256,
        color="Deep Purple",
        sim_type="sim_esim",
        condition=8.0,
        battery=76,
        defects=None,
        price_usd=400,
    )
    assert "14 Pro" in text
    assert "256" in text
    assert "Deep Purple" in text
    assert "sim+esim" in text
    assert "8.0/10" in text  # condition rendered with decimal
    assert "76%" in text
    assert "400 у.е." in text
    assert "@GadgetMarketby" in text
    # No defects line
    assert "⚠️" not in text


def test_render_channel_post_with_defects():
    text = render_channel_post_from_data(
        model_short="13",
        storage_gb=128,
        color="Midnight",
        sim_type="dual_esim",
        condition=7.5,
        battery=90,
        defects="Царапина на корпусе",
        price_usd=250,
    )
    assert "⚠️ Царапина на корпусе" in text
    assert "2 eSim" in text


def test_render_channel_post_1tb():
    text = render_channel_post_from_data(
        model_short="15 Pro Max",
        storage_gb=1024,
        color="Black Titanium",
        sim_type="dual_sim",
        condition=9.5,
        battery=100,
        defects=None,
        price_usd=900,
    )
    assert "1TB" in text
    assert "1024" not in text


def test_render_summary_truncation():
    """Summary should truncate at max_length and add site link."""

    class FakeDevice:
        storage_gb = 256
        color = "Black"
        price_usd = 400
        channel_message_id = 123

    groups = [("iPhone 14 Pro", [FakeDevice()] * 50)]
    text = render_summary_post(groups, site_url="https://example.com", max_length=500)
    assert len(text) <= 500
    assert "example.com" in text


def test_render_summary_no_truncation():
    class FakeDevice:
        storage_gb = 128
        color = "White"
        price_usd = 300
        channel_message_id = None

    groups = [("iPhone 13", [FakeDevice()])]
    text = render_summary_post(groups, site_url="https://gm.by")
    assert "iPhone 13" in text
    assert "128GB" in text
    assert "300" in text
