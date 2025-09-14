import os
import importlib

import pytest


def reload_config_modules():
    # Ensure config loader and manager pick up new env
    import config.config as cfg
    import config.loader as loader
    importlib.reload(loader)
    importlib.reload(cfg)
    return cfg, loader


def test_yaml_wallet_used_when_env_missing(monkeypatch):
    # Point to test YAML we created: config/environments/testwallet.yaml
    monkeypatch.setenv("APP_ENV", "testwallet")
    # Ensure env vars are not set so YAML should be used
    monkeypatch.delenv("COLDKEY_WALLET_NAME", raising=False)
    monkeypatch.delenv("HOTKEY_WALLET_NAME", raising=False)

    cfg, loader = reload_config_modules()

    cold = cfg.get_default_wallet_name()
    hot = cfg.get_default_hotkey_name()

    assert cold == "YAMLCold"
    assert hot == "YAMLHot"


def test_env_overrides_yaml(monkeypatch):
    # Set APP_ENV to testwallet but also provide env overrides
    monkeypatch.setenv("APP_ENV", "testwallet")
    monkeypatch.setenv("COLDKEY_WALLET_NAME", "EnvCold")
    monkeypatch.setenv("HOTKEY_WALLET_NAME", "EnvHot")

    cfg, loader = reload_config_modules()

    cold = cfg.get_default_wallet_name()
    hot = cfg.get_default_hotkey_name()

    assert cold == "EnvCold"
    assert hot == "EnvHot"
