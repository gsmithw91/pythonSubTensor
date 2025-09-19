import json
import logging
import os
import sys
import time
from logging import Logger, LogRecord
from logging.handlers import RotatingFileHandler
from typing import Dict, Optional, Callable, Any

_CONTEXT: Dict[str, str] = {}
_MODULE_LEVELS: Dict[str, int] = {}
_CURRENT_FORMAT: str | None = None


def set_context(**kwargs) -> None:
    _CONTEXT.update({k: str(v) for k, v in kwargs.items() if v is not None})


class ConsoleFormatter(logging.Formatter):
    default_fmt = "%(asctime)s %(levelname)s %(name)s - %(message)s"

    def format(self, record: LogRecord) -> str:
        base = super().format(record)
        # Show a few additional structured fields when present (esp. for discord_conversation)
        include = {
            "request_id", "agent", "service",
            "event", "reason", "user_id", "username", "guild_id", "channel_id", "channel_type", "thread_id",
        }
        # Merge context + record extras and filter by include set
        merged = {**_CONTEXT}
        try:
            ex = getattr(record, "extra", {}) or {}
            if isinstance(ex, dict):
                merged.update(ex)
        except Exception:
            pass
        # Some logging frameworks set extra fields directly on the record
        try:
            merged.update({k: v for k, v in record.__dict__.items() if k in include})
        except Exception:
            pass
        extras = {k: v for k, v in merged.items() if k in include and v is not None}
        if extras:
            return f"{base} | " + " ".join(f"{k}={v}" for k, v in extras.items())
        return base


class JsonFormatter(logging.Formatter):
    def format(self, record: LogRecord) -> str:
        payload = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)),
            "level": record.levelname,
            "name": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "func": record.funcName,
            "line": record.lineno,
        }
        payload.update(_CONTEXT)
        extra = getattr(record, "extra", None)
        if isinstance(extra, dict):
            payload.update({k: v for k, v in extra.items() if k not in payload})
        return json.dumps(payload, ensure_ascii=False)


def _level_from_env(value: Optional[str], fallback: int = logging.INFO) -> int:
    if not value:
        return fallback
    try:
        return getattr(logging, value.upper())
    except AttributeError:
        return fallback


def get_logger(name: str, extra: Optional[Dict[str, str]] = None) -> Logger:
    logger = logging.getLogger(name)
    if extra:
        # attach light-weight adapter behavior via record attribute
        def _factory(msg, kwargs):
            kwargs = kwargs or {}
            ex = kwargs.get("extra") or {}
            ex.update(extra)
            kwargs["extra"] = {"extra": ex}
            return msg, kwargs

        class _Adapter:
            def __init__(self, _logger: Logger):
                self._logger = _logger

            def __getattr__(self, item):
                attr = getattr(self._logger, item)
                if item in ("debug","info","warning","error","exception","critical","log"):
                    def wrapped(msg, *a, **kw):
                        m, kw2 = _factory(msg, kw)
                        return attr(m, *a, **kw2)
                    return wrapped
                return attr

        return _Adapter(logger)  # type: ignore
    return logger


def setup_logging() -> None:
    # Prefer YAML config when available, with env var overrides for compatibility
    cfg = {}
    try:
        from config.loader import load_config as _load_cfg
        cfg = _load_cfg()
    except Exception:
        cfg = {}

    level_name = os.getenv("LOG_LEVEL") or ((cfg.get("logging") or {}).get("level") if isinstance(cfg.get("logging"), dict) else None)
    level = _level_from_env(level_name, logging.INFO)
    fmt = (os.getenv("LOG_FORMAT") or ((cfg.get("logging") or {}).get("format") if isinstance(cfg.get("logging"), dict) else None) or "console").lower()
    log_file = os.getenv("LOG_FILE") or ((cfg.get("logging") or {}).get("file") if isinstance(cfg.get("logging"), dict) else None)
    stake_exec_file = os.getenv("STAKE_EXEC_LOG_FILE", "logs/stake_exec.log")
    # Dedicated conversation log for Discord (YAML-supported)
    convo_cfg = {}
    try:
        convo_cfg = ((cfg.get("logging") or {}).get("discord_conversation") or {}) if isinstance(cfg.get("logging"), dict) else {}
    except Exception:
        convo_cfg = {}
    discord_convo_file = os.getenv("DISCORD_CONVO_LOG_FILE") or (convo_cfg.get("file") if isinstance(convo_cfg, dict) else None) or "logs/discord_conversation.log"
    module_levels = os.getenv("LOG_MODULE_LEVELS") or ((cfg.get("logging") or {}).get("module_levels") if isinstance(cfg.get("logging"), dict) else "")

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level)

    global _CURRENT_FORMAT
    _CURRENT_FORMAT = fmt
    if fmt == "json":
        console_formatter = JsonFormatter()
    else:
        console_formatter = ConsoleFormatter(ConsoleFormatter.default_fmt)

    console = logging.StreamHandler(stream=sys.stdout)
    console.setFormatter(console_formatter)
    console.setLevel(level)
    root.addHandler(console)

    if log_file:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        file_handler = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=3)
        file_handler.setLevel(level)
        file_handler.setFormatter(JsonFormatter())
        root.addHandler(file_handler)

    # Optional dedicated Discord conversation log file for structured transcripts
    # Captures records only from the 'discord_conversation' logger
    try:
        if discord_convo_file:
            os.makedirs(os.path.dirname(discord_convo_file), exist_ok=True)

            class _DiscordConvoOnly(logging.Filter):
                def filter(self, record: LogRecord) -> bool:  # type: ignore[override]
                    return (record.name or "").startswith("discord_conversation")

            convo_handler = RotatingFileHandler(discord_convo_file, maxBytes=5_000_000, backupCount=5)
            convo_level_name = os.getenv("DISCORD_CONVO_LOG_LEVEL") or (convo_cfg.get("level") if isinstance(convo_cfg, dict) else None)
            convo_handler.setLevel(_level_from_env(convo_level_name, logging.INFO))
            # Use JSON for easier downstream analysis
            convo_handler.setFormatter(JsonFormatter())
            convo_handler.addFilter(_DiscordConvoOnly())
            root.addHandler(convo_handler)
    except Exception:
        # Non-fatal; continue with base logging
        pass

    # Optional dedicated stake execution log file for high-signal tracing
    # Captures records from stake/btcli tooling to a separate rotating file
    try:
        if stake_exec_file:
            os.makedirs(os.path.dirname(stake_exec_file), exist_ok=True)

            class _StakeOnly(logging.Filter):
                def filter(self, record: LogRecord) -> bool:  # type: ignore[override]
                    name_ok = any(s in (record.name or "") for s in ("stake_tools", "stake_tools_enhanced", "btcli_tools"))
                    try:
                        ex = getattr(record, "extra", {}) or {}
                        svc = ex.get("service") or record.__dict__.get("service")
                    except Exception:
                        svc = None
                    svc_ok = (svc == "stake")
                    return name_ok or svc_ok

            stake_handler = RotatingFileHandler(stake_exec_file, maxBytes=3_000_000, backupCount=3)
            # Use human-readable console format for quick grepping
            stake_handler.setFormatter(ConsoleFormatter(ConsoleFormatter.default_fmt))
            stake_handler.setLevel(_level_from_env(os.getenv("STAKE_EXEC_LOG_LEVEL"), logging.DEBUG))
            stake_handler.addFilter(_StakeOnly())
            root.addHandler(stake_handler)
    except Exception:
        # Non-fatal; continue with base logging
        pass

    # Quiet noisy third-party loggers (defaults)
    # Note: Users can still override any of these via LOG_MODULE_LEVELS or the admin API.
    for noisy in (
        "urllib3",
        "werkzeug",
        "sqlalchemy.engine",
        "botocore",
        "matplotlib",
        "httpx",
        # Discord library can be very verbose; suppress debug by default
        "discord",
        "discord.http",
        "discord.gateway",
        "discord.client",
        "discord.webhook",
        "discord.webhook.async_",
        # Occasional low-signal asyncio debug
        "asyncio",
    ):
        try:
            logging.getLogger(noisy).setLevel(logging.WARNING)
        except Exception:
            pass

    # Per-module overrides
    if module_levels:
        for part in module_levels.split(','):
            if '=' in part:
                mod, lvl = part.split('=', 1)
                resolved = _level_from_env(lvl.strip(), logging.INFO)
                logging.getLogger(mod.strip()).setLevel(resolved)
                _MODULE_LEVELS[mod.strip()] = resolved

    # Optional SQLA echo passthrough
    if (os.getenv("LOG_SQLA_ECHO") or str(((cfg.get("logging") or {}).get("sqla_echo") if isinstance(cfg.get("logging"), dict) else 0))).lower() in ("1", "true", "True"):
        logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO)


# Backward-compatible decorator used by some tools
def log_tool_wrapper(tool_name: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        from logs.logger import log_tool_call  # reuse existing structured helper
        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
                log_tool_call(tool_name, kwargs, result, success=True)
                return result
            except Exception as e:
                log_tool_call(tool_name, kwargs, None, success=False, error=str(e))
                raise
        wrapper.__name__ = func.__name__
        wrapper.__doc__ = func.__doc__
        return wrapper
    return decorator


# ---------- Runtime controls ----------

def update_root_level(level_name: str) -> None:
    level = _level_from_env(level_name, logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)
    for h in root.handlers:
        try:
            h.setLevel(level)
        except Exception:
            pass


def update_module_levels(levels: Dict[str, str]) -> None:
    for mod, lvl in levels.items():
        resolved = _level_from_env(lvl, logging.INFO)
        logging.getLogger(mod).setLevel(resolved)
        _MODULE_LEVELS[mod] = resolved


def set_console_format(fmt: str) -> None:
    fmt = (fmt or "console").lower()
    global _CURRENT_FORMAT
    _CURRENT_FORMAT = fmt
    formatter = JsonFormatter() if fmt == "json" else ConsoleFormatter(ConsoleFormatter.default_fmt)
    root = logging.getLogger()
    for h in root.handlers:
        try:
            h.setFormatter(formatter)
        except Exception:
            pass


def get_current_logging_config() -> Dict[str, Any]:
    root = logging.getLogger()
    inv = {v: k for k, v in logging._nameToLevel.items()}  # type: ignore[attr-defined]
    root_level_name = inv.get(root.getEffectiveLevel(), str(root.getEffectiveLevel()))
    module_levels_named = {mod: inv.get(level, str(level)) for mod, level in _MODULE_LEVELS.items()}
    return {
        "root_level": root_level_name,
        "module_levels": module_levels_named,
        "format": _CURRENT_FORMAT or "console",
    }
