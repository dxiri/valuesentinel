"""Tests for the yfinance connector's TTM extraction.

Regression guard for the EBIT bug: _extract_ttm_from_info used to store
yfinance's `operatingMargins` (a ratio, e.g. 0.25) directly as `ebit`
(a dollar amount), inflating EV/EBIT by ~100x. EBIT must now be derived
as totalRevenue * operatingMargins, or None when inputs are missing.
"""

from __future__ import annotations

from valuesentinel.data.yfinance_connector import _extract_ttm_from_info


class TestExtractTtmFromInfo:
    def test_ebit_derived_from_revenue_and_margin(self):
        """EBIT = totalRevenue * operatingMargins, in dollars."""
        info = {
            "totalRevenue": 383_000_000_000,
            "operatingMargins": 0.30,
        }
        ttm = _extract_ttm_from_info(info)
        assert ttm is not None
        assert ttm["ebit"] is not None
        assert abs(ttm["ebit"] - 114_900_000_000) < 1

    def test_ebit_none_when_revenue_missing(self):
        """Missing revenue -> None, never the raw margin ratio."""
        info = {"operatingMargins": 0.30}
        ttm = _extract_ttm_from_info(info)
        assert ttm is not None
        assert ttm["ebit"] is None

    def test_ebit_none_when_margin_missing(self):
        """Missing margin -> None, never the raw margin ratio."""
        info = {"totalRevenue": 383_000_000_000}
        ttm = _extract_ttm_from_info(info)
        assert ttm is not None
        assert ttm["ebit"] is None

    def test_ebit_is_never_the_raw_ratio(self):
        """The bug's signature was ebit == operatingMargins. Assert against it."""
        info = {"totalRevenue": 1_000_000_000, "operatingMargins": 0.42}
        ttm = _extract_ttm_from_info(info)
        assert ttm is not None
        assert ttm["ebit"] != info["operatingMargins"]
        assert ttm["ebit"] == 420_000_000

    def test_empty_info_returns_none(self):
        assert _extract_ttm_from_info({}) is None

    def test_other_fields_passthrough_untouched(self):
        info = {
            "totalRevenue": 383_000_000_000,
            "operatingMargins": 0.30,
            "ebitda": 130_000_000_000,
            "trailingEps": 6.42,
            "forwardEps": 7.10,
            "sharesOutstanding": 15_408_000_000,
        }
        ttm = _extract_ttm_from_info(info)
        assert ttm is not None
        assert ttm["period_type"] == "ttm"
        assert ttm["revenue"] == 383_000_000_000
        assert ttm["ebitda"] == 130_000_000_000
        assert ttm["eps_trailing"] == 6.42
        assert ttm["eps_forward"] == 7.10
        assert ttm["shares_outstanding"] == 15_408_000_000
        # Fields yfinance does not provide for TTM stay explicitly None
        assert ttm["ffo"] is None
        assert ttm["affo"] is None
