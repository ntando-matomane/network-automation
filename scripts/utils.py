"""
utils.py — Shared helpers for the Network Automation Suite.

Provides:
  - load_devices()   : Load device inventory from config/devices.yaml
  - load_settings()  : Load global settings from config/settings.yaml
  - ssh_connect()    : Establish a Netmiko SSH session to a device
  - get_logger()     : Consistent logger setup for all scripts
  - ensure_reports() : Make sure the reports/ directory exists
"""

import os
import sys
import logging
import yaml
from datetime import datetime
from netmiko import ConnectHandler, NetmikoTimeoutException, NetmikoAuthenticationException

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR     = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR   = os.path.join(BASE_DIR, "config")
REPORTS_DIR  = os.path.join(BASE_DIR, "reports")
DEVICES_FILE = os.path.join(CONFIG_DIR, "devices.yaml")
SETTINGS_FILE= os.path.join(CONFIG_DIR, "settings.yaml")


# ── Logger ────────────────────────────────────────────────────────────────────
def get_logger(name: str, level: str = "INFO") -> logging.Logger:
    """
    Return a logger that writes to both console and a daily log file.

    Args:
        name  : Logger name (usually the calling script's __name__)
        level : Logging level string — DEBUG, INFO, WARNING, ERROR

    Returns:
        Configured logging.Logger instance
    """
    ensure_reports()
    log_path = os.path.join(REPORTS_DIR, f"automation_{datetime.now().strftime('%Y-%m-%d')}.log")

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                                datefmt="%Y-%m-%d %H:%M:%S")
        # Console handler
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(fmt)
        logger.addHandler(ch)

        # File handler
        fh = logging.FileHandler(log_path)
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    return logger


# ── Config loaders ────────────────────────────────────────────────────────────
def load_devices() -> list:
    """
    Load device inventory from config/devices.yaml.

    Supports environment variable overrides for credentials:
      NET_USERNAME  — overrides 'username' field in all devices
      NET_PASSWORD  — overrides 'password' field in all devices
      NET_SECRET    — overrides 'secret'   field in all devices (enable password)

    Returns:
        List of device dicts ready to pass to Netmiko ConnectHandler.

    Raises:
        FileNotFoundError : If devices.yaml does not exist.
        ValueError        : If devices.yaml is empty or malformed.
    """
    if not os.path.exists(DEVICES_FILE):
        raise FileNotFoundError(
            f"Device inventory not found: {DEVICES_FILE}\n"
            "Create config/devices.yaml — see config/devices.yaml for the template."
        )

    with open(DEVICES_FILE, "r") as f:
        data = yaml.safe_load(f)

    if not data or "devices" not in data:
        raise ValueError("devices.yaml must contain a top-level 'devices' list.")

    devices = data["devices"]

    # Allow environment variable credential overrides (best practice for CI/CD)
    env_user   = os.environ.get("NET_USERNAME")
    env_pass   = os.environ.get("NET_PASSWORD")
    env_secret = os.environ.get("NET_SECRET")

    for device in devices:
        if env_user:
            device["username"] = env_user
        if env_pass:
            device["password"] = env_pass
        if env_secret:
            device["secret"] = env_secret

    return devices


def load_settings() -> dict:
    """
    Load global settings from config/settings.yaml.
    Falls back to sensible defaults if the file is missing or a key is absent.

    Returns:
        Dict of settings.
    """
    defaults = {
        "timeout":         10,
        "auth_timeout":    10,
        "banner_timeout":  15,
        "backup_dir":      REPORTS_DIR,
        "log_level":       "INFO",
        "max_workers":     5,
    }

    if not os.path.exists(SETTINGS_FILE):
        return defaults

    with open(SETTINGS_FILE, "r") as f:
        file_settings = yaml.safe_load(f) or {}

    return {**defaults, **file_settings}


# ── SSH connection ─────────────────────────────────────────────────────────────
def ssh_connect(device: dict, logger: logging.Logger = None):
    """
    Establish a Netmiko SSH session to a device.

    Args:
        device : Device dict (host, device_type, username, password, [secret])
        logger : Optional logger; creates one if not provided

    Returns:
        Netmiko BaseConnection object on success, or None on failure.
    """
    log = logger or get_logger("ssh_connect")
    host = device.get("host", "unknown")
    name = device.get("name", host)

    # Build connection params — strip non-Netmiko keys
    netmiko_keys = {
        "host", "device_type", "username", "password",
        "secret", "port", "timeout", "auth_timeout", "banner_timeout"
    }
    conn_params = {k: v for k, v in device.items() if k in netmiko_keys}

    # Apply settings-based timeouts if not already in device config
    settings = load_settings()
    conn_params.setdefault("timeout",        settings["timeout"])
    conn_params.setdefault("auth_timeout",   settings["auth_timeout"])
    conn_params.setdefault("banner_timeout", settings["banner_timeout"])

    try:
        log.info(f"Connecting to {name} ({host})...")
        connection = ConnectHandler(**conn_params)

        # Enter enable mode if a secret is provided
        if conn_params.get("secret"):
            connection.enable()

        log.info(f"  Connected to {name}")
        return connection

    except NetmikoAuthenticationException:
        log.error(f"  Authentication failed for {name} ({host}). Check username/password.")
        return None

    except NetmikoTimeoutException:
        log.error(f"  Timeout connecting to {name} ({host}). Device unreachable or SSH not enabled.")
        return None

    except Exception as e:
        log.error(f"  Unexpected error connecting to {name} ({host}): {e}")
        return None


# ── File helpers ───────────────────────────────────────────────────────────────
def ensure_reports():
    """Create the reports/ directory if it does not exist."""
    os.makedirs(REPORTS_DIR, exist_ok=True)


def timestamp() -> str:
    """Return a filesystem-safe timestamp string: YYYY-MM-DD_HH-MM-SS"""
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def date_str() -> str:
    """Return today's date as YYYY-MM-DD."""
    return datetime.now().strftime("%Y-%m-%d")
