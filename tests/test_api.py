"""Tests for library API functions in dbsamizdat.api"""

import os
from unittest.mock import patch

import pytest

from dbsamizdat.api import nuke, refresh, sync
from dbsamizdat.runner import txstyle


@pytest.mark.unit
def test_sync_with_module_names():
    """Test sync() function with samizdatmodules parameter"""
    with patch("dbsamizdat.api._cmd_sync") as mock_sync:
        sync("postgresql:///test", samizdatmodules=["myapp.views"])
        mock_sync.assert_called_once()
        args = mock_sync.call_args[0][0]
        assert args.samizdatmodules == ["myapp.views"]
        assert args.dburl == "postgresql:///test"
        assert args.txdiscipline == txstyle.JUMBO.value


@pytest.mark.unit
def test_sync_with_transaction_style():
    """Test sync() function with custom transaction style"""
    with patch("dbsamizdat.api._cmd_sync") as mock_sync:
        sync("postgresql:///test", transaction_style=txstyle.CHECKPOINT)
        args = mock_sync.call_args[0][0]
        assert args.txdiscipline == txstyle.CHECKPOINT.value


@pytest.mark.unit
def test_refresh_with_belownodes():
    """Test refresh() with belownodes filter"""
    with patch("dbsamizdat.api._cmd_refresh") as mock_refresh:
        refresh("postgresql:///test", belownodes=["users", "orders"])
        args = mock_refresh.call_args[0][0]
        assert "users" in args.belownodes
        assert "orders" in args.belownodes


@pytest.mark.unit
def test_refresh_with_module_names():
    """Test refresh() with samizdatmodules parameter"""
    with patch("dbsamizdat.api._cmd_refresh") as mock_refresh:
        refresh("postgresql:///test", samizdatmodules=["myapp.views"])
        args = mock_refresh.call_args[0][0]
        assert args.samizdatmodules == ["myapp.views"]


@pytest.mark.unit
def test_nuke_function():
    """Test nuke() function"""
    with patch("dbsamizdat.api._cmd_nuke") as mock_nuke:
        nuke("postgresql:///test")
        mock_nuke.assert_called_once()
        args = mock_nuke.call_args[0][0]
        assert args.dburl == "postgresql:///test"


@pytest.mark.unit
def test_nuke_with_module_names():
    """Test nuke() with samizdatmodules parameter"""
    with patch("dbsamizdat.api._cmd_nuke") as mock_nuke:
        nuke("postgresql:///test", samizdatmodules=["myapp.views"])
        args = mock_nuke.call_args[0][0]
        assert args.samizdatmodules == ["myapp.views"]


@pytest.mark.unit
@pytest.mark.parametrize("function", [sync, refresh, nuke])
def test_api_functions_read_dburl_when_called(function, monkeypatch):
    """DBURL set after dbsamizdat.api was imported is the one used."""
    monkeypatch.setenv("DBURL", "postgresql:///set-after-import")
    with patch(f"dbsamizdat.api._cmd_{function.__name__}") as command:
        function()
    assert command.call_args[0][0].dburl == "postgresql:///set-after-import"


@pytest.mark.unit
def test_importing_the_api_does_not_load_a_dotenv_file(monkeypatch):
    import importlib
    import sys
    import types

    import dbsamizdat.api

    calls = []
    fake_dotenv = types.ModuleType("dotenv")
    fake_dotenv.load_dotenv = lambda *args, **kwargs: calls.append("load_dotenv")  # ty: ignore[unresolved-attribute]
    monkeypatch.setitem(sys.modules, "dotenv", fake_dotenv)
    importlib.reload(dbsamizdat.api)
    assert calls == []


@pytest.mark.unit
def test_api_functions_use_provided_dburl_over_env():
    """Test that provided dburl takes precedence over DBURL env var"""
    original_dburl = os.environ.get("DBURL")
    try:
        os.environ["DBURL"] = "postgresql:///env"
        with patch("dbsamizdat.api._cmd_sync") as mock_sync:
            sync("postgresql:///provided")
            args = mock_sync.call_args[0][0]
            assert args.dburl == "postgresql:///provided"
    finally:
        if original_dburl:
            os.environ["DBURL"] = original_dburl
        elif "DBURL" in os.environ:
            del os.environ["DBURL"]


@pytest.mark.unit
def test_api_functions_with_none_dburl():
    """Test that API functions handle None dburl"""
    original_dburl = os.environ.get("DBURL")
    try:
        if "DBURL" in os.environ:
            del os.environ["DBURL"]
        with patch("dbsamizdat.api._cmd_sync") as mock_sync:
            sync(None)
            args = mock_sync.call_args[0][0]
            # With DBURL unset there is no URL to fall back to
            assert args.dburl is None
    finally:
        if original_dburl:
            os.environ["DBURL"] = original_dburl


@pytest.mark.unit
def test_refresh_with_samizdat_belownodes():
    """Test refresh() with Samizdat objects as belownodes"""
    from dbsamizdat import SamizdatView

    class TestView(SamizdatView):
        sql_template = "${preamble} SELECT 1 ${postamble}"

    with patch("dbsamizdat.api._cmd_refresh") as mock_refresh:
        refresh("postgresql:///test", belownodes=[TestView])
        args = mock_refresh.call_args[0][0]
        assert TestView in args.belownodes


@pytest.mark.unit
def test_api_functions_default_verbosity():
    """Test that API functions use default verbosity settings"""
    with patch("dbsamizdat.api._cmd_sync") as mock_sync:
        sync("postgresql:///test")
        args = mock_sync.call_args[0][0]
        assert args.verbosity == 1
        assert args.log_rather_than_print is True
        assert args.in_django is False
