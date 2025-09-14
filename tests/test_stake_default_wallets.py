import os

def test_wallet_defaults_injection(monkeypatch):
    # Force mock mode to avoid real btcli calls
    monkeypatch.setenv("MOCK_STAKE_EXEC", "1")

    # Provide a YAML-like default via env fallback for this test
    # If YAML is present, it will override; otherwise env is used by helpers
    monkeypatch.setenv("COLDKEY_WALLET_NAME", "TestWalletDefault")

    from tools import stakeTools as st

    # When no wallet_name passed, helpers should inject default
    bal = st.wallet_balance_json()
    assert isinstance(bal, dict)
    rows = bal.get("rows") or []
    assert rows and rows[0].get("wallet") == "TestWalletDefault"

    # stake_list_json should run and not raise; in mock it returns structure
    res = st.stake_list_json()
    assert isinstance(res, dict)

def test_btcli_wrappers_default(monkeypatch):
    monkeypatch.setenv("MOCK_STAKE_EXEC", "1")
    monkeypatch.setenv("COLDKEY_WALLET_NAME", "TestWalletDefault")

    from tools.tools_btcli import btcli_wallet_balance, btcli_stake_list

    wb = btcli_wallet_balance()
    assert isinstance(wb, dict)

    sl = btcli_stake_list()
    assert isinstance(sl, dict)

