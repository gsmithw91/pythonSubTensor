#!/usr/bin/env python3
"""
Runtime configuration store for Discord-managed overrides.

Purpose:
    - Persist stake/wallet/alert/auto-trader overrides that are set via Discord
      commands or bot interactions.
    - Merge overrides with default StakeConfigManager settings so dynamic
      staking tools receive a complete configuration payload.
    - Surface overrides to the orchestrator shared_context so downstream agents
      can reuse Discord-provided context without reloading configuration.
"""

from __future__ import annotations

import json
import os
import threading
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from datetime import datetime

from config.logging_config import get_logger

try:
    from tools.tools_orchestrator import update_shared_context  # type: ignore
except Exception:
    update_shared_context = None  # type: ignore

try:
    from tests.scripts_v2.stake_config_manager import (  # type: ignore
        StakeConfigManager,
        SubnetSettings,
        ValidatorConfig,
    )
except Exception:  # pragma: no cover - fallback safety
    import sys

    try:
        repo_root = Path(__file__).resolve().parents[2]
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))
        from tests.scripts_v2.stake_config_manager import (  # type: ignore
            StakeConfigManager,
            SubnetSettings,
            ValidatorConfig,
        )
    except Exception:
        StakeConfigManager = None  # type: ignore
        SubnetSettings = None  # type: ignore
        ValidatorConfig = None  # type: ignore

# Thread-safe singleton access
_STORE_LOCK = threading.Lock()
_STORE_INSTANCE: Optional["RuntimeConfigStore"] = None

runtime_logger = get_logger("discord.runtime_config", extra={"service": "discord"})


def _now_iso() -> str:
    return datetime.utcnow().isoformat()


class RuntimeConfigStore:
    """Manages runtime configuration overrides for Discord-driven workflows."""

    DEFAULT_WORKFLOW_ID = "discord_runtime_config"

    def __init__(
        self,
        config_path: Optional[Path] = None,
        workflow_state_dir: Optional[Path] = None,
    ) -> None:
        base_path = Path(config_path or "data/discord/runtime_config.json")
        self._config_path = base_path
        self._config_path.parent.mkdir(parents=True, exist_ok=True)

        self._workflow_dir = Path(
            workflow_state_dir
            or os.getenv("WORKFLOW_STATE_DIR", "data/workflows")
        )
        self._workflow_dir.mkdir(parents=True, exist_ok=True)

        self._data: Dict[str, Any] = {}
        self._load()
        runtime_logger.info(
            "Runtime config store initialised",
            extra={
                "config_path": str(self._config_path),
                "workflow_dir": str(self._workflow_dir),
                "workflow_id": self.DEFAULT_WORKFLOW_ID,
            },
        )

    # ---------- Public API ----------

    def get_config(self) -> Dict[str, Any]:
        """Return a deep copy of the persisted runtime overrides."""
        return deepcopy(self._data)

    def get_effective_stake_settings(
        self,
        netuid: Optional[int] = None,
        force_reload_defaults: bool = False,
    ) -> Dict[str, Any]:
        """
        Merge StakeConfigManager defaults with runtime overrides.

        Args:
            netuid: Optional subnet filter. If provided, only include data for
                that subnet in validators/subnet overrides.
            force_reload_defaults: Reload the base StakeConfigManager instead
                of using cached defaults.
        """
        defaults = self._load_stake_defaults(force_reload=force_reload_defaults)
        overrides = deepcopy(self._data.get("overrides", {}).get("stake", {}))

        merged = {
            "wallet": {
                "name": overrides.get("wallet", {}).get("name") or defaults["wallet"]["name"],
                "hotkey": overrides.get("wallet", {}).get("hotkey") or defaults["wallet"]["hotkey"],
            },
            "stake_to_self": overrides.get("stake_to_self", defaults["stake_to_self"]),
            "defaults": {**defaults["defaults"], **overrides.get("defaults", {})},
            "validators": deepcopy(defaults["validators"]),
            "subnet_settings": deepcopy(defaults["subnet_settings"]),
        }

        # Apply validator overrides
        for key, value in (overrides.get("validators") or {}).items():
            merged["validators"][key] = value

        # Apply subnet settings overrides
        for key, value in (overrides.get("subnet_settings") or {}).items():
            merged["subnet_settings"][key] = value

        # Limit to a specific subnet if requested
        if netuid is not None:
            key = str(netuid)
            merged["validators"] = {
                key: merged["validators"].get(key)
            } if key in merged["validators"] else {}
            merged["subnet_settings"] = {
                key: merged["subnet_settings"].get(key)
            } if key in merged["subnet_settings"] else {}

        # Include utility payloads used by dynamic_manager tools
        merged["config_data"] = self._build_dynamic_manager_config(merged)
        merged["overrides_payload"] = deepcopy(overrides)

        return merged

    def set_wallet_target(self, wallet_name: str, wallet_hotkey: Optional[str] = None) -> Dict[str, Any]:
        """Update wallet target for staking/unstaking operations."""
        wallet_section = self._data.setdefault("overrides", {}).setdefault("stake", {}).setdefault("wallet", {})
        wallet_section["name"] = wallet_name
        if wallet_hotkey:
            wallet_section["hotkey"] = wallet_hotkey
        self._touch()
        self._save()
        payload = {"wallet": wallet_section}
        self._push_shared_context({"discord_overrides": {"stake": payload}})
        runtime_logger.info(
            "Wallet override updated",
            extra={"wallet_name": wallet_section.get("name"), "wallet_hotkey": wallet_section.get("hotkey")},
        )
        return wallet_section

    def set_stake_default(self, key: str, value: Any) -> Dict[str, Any]:
        """
        Set top-level stake defaults (e.g., tolerance, reserve_amount).
        Accepted keys mirror SubnetSettings fields.
        """
        defaults_section = self._data.setdefault("overrides", {}).setdefault("stake", {}).setdefault("defaults", {})
        defaults_section[key] = value
        self._touch()
        self._save()
        self._push_shared_context({"discord_overrides": {"stake": {"defaults": defaults_section}}})
        runtime_logger.info("Stake default override", extra={"key": key, "value": value})
        return defaults_section

    def set_subnet_settings(self, netuid: int, **kwargs: Any) -> Dict[str, Any]:
        """Override subnet-specific settings."""
        net_key = str(netuid)
        subnet_section = self._data.setdefault("overrides", {}).setdefault("stake", {}).setdefault("subnet_settings", {})
        entry = subnet_section.setdefault(net_key, {})
        entry.update({k: v for k, v in kwargs.items() if v is not None})
        self._touch()
        self._save()
        update_payload = {"discord_overrides": {"stake": {"subnet_settings": {net_key: entry}}}}
        self._push_shared_context(update_payload)
        runtime_logger.info("Subnet settings override", extra={"netuid": netuid, "keys": list(kwargs.keys())})
        return entry

    def clear_subnet_settings(self, netuid: int) -> None:
        net_key = str(netuid)
        subnet_section = self._data.setdefault("overrides", {}).setdefault("stake", {}).setdefault("subnet_settings", {})
        if net_key in subnet_section:
            subnet_section.pop(net_key, None)
            self._touch()
            self._save()
            update_payload = {"discord_overrides": {"stake": {"subnet_settings": {net_key: None}}}}
            self._push_shared_context(update_payload)
            runtime_logger.info("Subnet settings cleared", extra={"netuid": netuid})

    def set_validator(self, netuid: int, hotkey: str, name: Optional[str] = None, weight: Optional[float] = None) -> Dict[str, Any]:
        """Override validator selection for a subnet."""
        net_key = str(netuid)
        validators_section = self._data.setdefault("overrides", {}).setdefault("stake", {}).setdefault("validators", {})
        entry: Dict[str, Any] = {"hotkey": hotkey}
        if name:
            entry["name"] = name
        if weight is not None:
            entry["weight"] = weight
        validators_section[net_key] = entry
        self._touch()
        self._save()
        update_payload = {"discord_overrides": {"stake": {"validators": {net_key: entry}}}}
        self._push_shared_context(update_payload)
        runtime_logger.info(
            "Validator override updated",
            extra={"netuid": netuid, "hotkey": entry.get("hotkey"), "name": entry.get("name")},
        )
        return entry

    def clear_validator(self, netuid: int) -> None:
        net_key = str(netuid)
        validators_section = self._data.setdefault("overrides", {}).setdefault("stake", {}).setdefault("validators", {})
        if net_key in validators_section:
            validators_section.pop(net_key, None)
            self._touch()
            self._save()
            update_payload = {"discord_overrides": {"stake": {"validators": {net_key: None}}}}
            self._push_shared_context(update_payload)
            runtime_logger.info("Validator override cleared", extra={"netuid": netuid})

    def get_alert_overrides(self) -> Dict[str, Any]:
        return deepcopy(self._data.get("overrides", {}).get("alerts", {}))

    def update_alert_overrides(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        alerts_section = self._data.setdefault("overrides", {}).setdefault("alerts", {})
        alerts_section.update(updates or {})
        self._touch()
        self._save()
        self._push_shared_context({"discord_overrides": {"alerts": alerts_section}})
        runtime_logger.info("Alert overrides updated", extra={"keys": list((updates or {}).keys())})
        return deepcopy(alerts_section)

    def get_auto_trader_overrides(self) -> Dict[str, Any]:
        return deepcopy(self._data.get("overrides", {}).get("auto_trader", {}))

    def update_auto_trader_overrides(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        auto_section = self._data.setdefault("overrides", {}).setdefault("auto_trader", {})
        auto_section.update(updates or {})
        self._touch()
        self._save()
        self._push_shared_context({"discord_overrides": {"auto_trader": auto_section}})
        runtime_logger.info("Auto-trader overrides updated", extra={"keys": list((updates or {}).keys())})
        return deepcopy(auto_section)

    def build_orchestrator_context(self) -> Dict[str, Any]:
        """Return the context payload pushed to the orchestrator."""
        overrides = deepcopy(self._data.get("overrides", {}))
        return {"discord_overrides": overrides, "source": "discord"}

    def build_dynamic_manager_request(
        self,
        netuid: int,
        amount_tao: float,
        action: str,
        *,
        dry_run: bool = False,
        verbose: bool = False,
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Compose command name and parameters for dynamic manager stake/unstake calls.

        Args:
            netuid: Subnet target.
            amount_tao: TAO amount to stake or unstake.
            action: One of {"stake", "unstake", "rebalance", "stake_info", "wallet_balance"}.
        """
        netuid_int = int(netuid)
        effective = self.get_effective_stake_settings(netuid=netuid_int)
        config_data = effective["config_data"]
        wallet = effective["wallet"]
        validator_entry = effective["validators"].get(str(netuid_int)) or {}
        subnet_entry = effective["subnet_settings"].get(str(netuid_int)) or {}

        # Map action to command/parameters
        command_map = {
            "stake": "dynamic_manager_stake",
            "unstake": "dynamic_manager_unstake",
        }
        if action not in command_map:
            raise ValueError(f"Unsupported dynamic manager action: {action}")

        params: Dict[str, Any] = {
            "netuid": netuid_int,
            "target_tao": float(amount_tao),
            "wallet_name": wallet.get("name"),
            "wallet_hotkey": wallet.get("hotkey"),
            "config_data": config_data,
            "stake_config_overrides": subnet_entry.get("stake_config") if isinstance(subnet_entry, dict) else None,
            "unstake_config_overrides": subnet_entry.get("unstake_config") if isinstance(subnet_entry, dict) else None,
            "dry_run": dry_run,
            "verbose": verbose,
            "orchestrator_context": self.build_orchestrator_context(),
        }

        validator_hotkey = validator_entry.get("hotkey")
        if validator_hotkey:
            params["validator_hotkey"] = validator_hotkey

        tolerance = subnet_entry.get("tolerance") or effective["defaults"].get("tolerance")
        if tolerance is not None:
            params["tolerance"] = tolerance

        adaptive = subnet_entry.get("adaptive")
        if adaptive is None:
            adaptive = effective["defaults"].get("adaptive", True)
        params["adaptive"] = bool(adaptive)

        return command_map[action], params

    # ---------- Internal helpers ----------

    def _load(self) -> None:
        if self._config_path.exists():
            try:
                with open(self._config_path, "r") as f:
                    self._data = json.load(f)
                runtime_logger.info("Loaded runtime overrides", extra={"path": str(self._config_path)})
            except Exception:
                self._data = {}
        else:
            self._data = {}
            runtime_logger.info("Runtime overrides file not found; starting fresh", extra={"path": str(self._config_path)})

        self._data.setdefault("overrides", {})
        self._data.setdefault("metadata", {})

    def _save(self) -> None:
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._config_path, "w") as f:
            json.dump(self._data, f, indent=2)
        runtime_logger.debug("Persisted runtime overrides", extra={"path": str(self._config_path)})

    def _touch(self) -> None:
        self._data.setdefault("metadata", {})["updated_at"] = _now_iso()

    def _load_stake_defaults(self, *, force_reload: bool = False) -> Dict[str, Any]:
        cache_key = "_stake_defaults_cache"
        if not force_reload and cache_key in self.__dict__:
            return deepcopy(self.__dict__[cache_key])

        defaults = {
            "wallet": {"name": "STSCryptoVid", "hotkey": "TestHotKey"},
            "stake_to_self": True,
            "defaults": {
                "tolerance": 0.10,
                "min_tolerance": 0.01,
                "tolerance_step": 0.02,
                "max_iterations": 10,
                "iteration_delay": 2.0,
                "reserve_amount": 0.01,
                "partial": True,
                "adaptive": True,
            },
            "validators": {},
            "subnet_settings": {},
        }

        manager = self._load_stake_manager()
        if manager:
            defaults["wallet"]["name"] = getattr(manager.wallet_config, "name", defaults["wallet"]["name"])
            defaults["wallet"]["hotkey"] = getattr(manager.wallet_config, "hotkey", defaults["wallet"]["hotkey"])
            defaults["stake_to_self"] = bool(getattr(manager, "stake_to_self", True))

            default_settings = getattr(manager, "default_settings", None)
            if default_settings:
                defaults["defaults"] = asdict(default_settings)

            validators = getattr(manager, "validators", {}) or {}
            defaults["validators"] = {
                str(netuid): {
                    "hotkey": cfg.hotkey,
                    **({"name": cfg.name} if getattr(cfg, "name", None) else {}),
                    **({"weight": cfg.weight} if getattr(cfg, "weight", None) not in (None, 1.0) else {}),
                }
                for netuid, cfg in validators.items()
                if isinstance(cfg, ValidatorConfig)
            }

            subnet_settings = getattr(manager, "subnet_settings", {}) or {}
            defaults["subnet_settings"] = {
                str(netuid): asdict(settings)
                for netuid, settings in subnet_settings.items()
                if isinstance(settings, SubnetSettings)
            }

        self.__dict__[cache_key] = defaults
        return deepcopy(defaults)

    def _load_stake_manager(self) -> Optional[StakeConfigManager]:
        if StakeConfigManager is None:
            return None

        # Allow environment override for stake config path
        env_path = os.getenv("STAKE_CONFIG_PATH")
        search_paths = [
            env_path,
            "config/stake_config.yaml",
            "config/stake_config.yml",
            "tests/scripts_v2/config/stake_config.yaml",
            "tests/scripts_v2/stake_config.yaml",
        ]

        for candidate in search_paths:
            if not candidate:
                continue
            path = Path(candidate).expanduser()
            if path.exists():
                try:
                    runtime_logger.info("Loading stake configuration", extra={"path": str(path)})
                    return StakeConfigManager.from_yaml(str(path))
                except Exception as exc:
                    runtime_logger.warning(
                        "Failed to load stake configuration",
                        extra={"path": str(path), "error": str(exc)},
                    )
                    continue

        try:
            runtime_logger.info("Using embedded stake configuration defaults")
            return StakeConfigManager()
        except Exception as exc:
            runtime_logger.error("Stake configuration unavailable", extra={"error": str(exc)})
            return None

    def _build_dynamic_manager_config(self, merged: Dict[str, Any]) -> Dict[str, Any]:
        cfg: Dict[str, Any] = {
            "wallet": {
                "name": merged["wallet"]["name"],
                "hotkey": merged["wallet"]["hotkey"],
            },
            "defaults": {
                **merged["defaults"],
                "stake_to_self": merged.get("stake_to_self", True),
            },
            "validators": merged.get("validators", {}),
            "subnet_settings": merged.get("subnet_settings", {}),
        }
        return cfg

    def _push_shared_context(self, payload: Dict[str, Any]) -> None:
        if update_shared_context is None:
            return

        workflow_id = self.DEFAULT_WORKFLOW_ID
        res: Dict[str, Any]
        try:
            res = update_shared_context(workflow_id, payload, mode="merge")  # type: ignore
            if res and res.get("error"):
                runtime_logger.warning("Shared context update reported error", extra={"error": res.get("error")})
                self._initialize_workflow_state(workflow_id)
                update_shared_context(workflow_id, payload, mode="merge")  # type: ignore
        except Exception:
            # Final fallback: ensure workflow exists for next attempt
            runtime_logger.debug("Shared context update failed; ensuring workflow state exists")
            self._initialize_workflow_state(workflow_id)

    def _initialize_workflow_state(self, workflow_id: str) -> None:
        wf_file = self._workflow_dir / f"{workflow_id}.json"
        if wf_file.exists():
            return
        state = {
            "workflow_id": workflow_id,
            "workflow_name": workflow_id,
            "shared_context": {},
            "status": "initialized",
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }
        with open(wf_file, "w") as f:
            json.dump(state, f, indent=2)
        runtime_logger.info("Created workflow state file", extra={"workflow_id": workflow_id, "path": str(wf_file)})


def get_runtime_config_store() -> RuntimeConfigStore:
    """Return a singleton RuntimeConfigStore instance."""
    global _STORE_INSTANCE
    with _STORE_LOCK:
        if _STORE_INSTANCE is None:
            _STORE_INSTANCE = RuntimeConfigStore()
        return _STORE_INSTANCE


def get_effective_stake_settings(netuid: Optional[int] = None) -> Dict[str, Any]:
    """Convenience helper to fetch merged stake settings."""
    return get_runtime_config_store().get_effective_stake_settings(netuid=netuid)


def build_dynamic_manager_request(netuid: int, amount_tao: float, action: str, dry_run: bool = False) -> Tuple[str, Dict[str, Any]]:
    """Helper to compose dynamic manager command payloads."""
    return get_runtime_config_store().build_dynamic_manager_request(
        netuid=netuid,
        amount_tao=amount_tao,
        action=action,
        dry_run=dry_run,
    )


__all__ = [
    "RuntimeConfigStore",
    "get_runtime_config_store",
    "get_effective_stake_settings",
    "build_dynamic_manager_request",
]
