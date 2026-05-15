"""
config_backup.py — SSH Configuration Backup Retrieval
======================================================
Connects to every device in config/devices.yaml over SSH,
runs 'show running-config', and saves a timestamped .txt
backup file per device to reports/backups/.

Usage:
    python scripts/config_backup.py

Output:
    reports/backups/<DeviceName>_<YYYY-MM-DD_HH-MM-SS>.txt
    reports/backups/backup_manifest_<YYYY-MM-DD>.csv
"""

import csv
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.utils import load_devices, load_settings, ssh_connect, get_logger, ensure_reports, timestamp, date_str

logger = get_logger("config_backup")

# Backup subdirectory inside reports/
BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKUP_DIR  = os.path.join(BASE_DIR, "reports", "backups")
MANIFEST    = os.path.join(BACKUP_DIR, f"backup_manifest_{date_str()}.csv")


# ── Per-device worker ─────────────────────────────────────────────────────────

def backup_device(device: dict) -> dict:
    """
    SSH into a device, retrieve running config, save to file.

    Args:
        device : Device dict from devices.yaml

    Returns:
        Result dict: {name, host, status, filepath, size_lines, error}
    """
    name = device.get("name", device.get("host", "unknown"))
    host = device.get("host", "unknown")
    result = {
        "Device Name": name,
        "Host":        host,
        "Status":      "FAILED",
        "File":        "",
        "Lines":       0,
        "Timestamp":   datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Error":       "",
    }

    conn = ssh_connect(device, logger)
    if conn is None:
        result["Error"] = "SSH connection failed"
        return result

    try:
        logger.info(f"  [{name}] Retrieving running configuration...")

        # 'show running-config' can be slow on large configs — allow up to 60s
        config_output = conn.send_command(
            "show running-config",
            expect_string=r"end",
            read_timeout=60,
        )

        if not config_output or len(config_output.strip()) < 10:
            result["Error"] = "Empty or invalid config returned"
            return result

        # Build filename: DeviceName_YYYY-MM-DD_HH-MM-SS.txt
        safe_name = name.replace(" ", "_").replace("/", "-")
        filename  = f"{safe_name}_{timestamp()}.txt"
        filepath  = os.path.join(BACKUP_DIR, filename)

        os.makedirs(BACKUP_DIR, exist_ok=True)
        with open(filepath, "w") as f:
            # Write a header comment block
            f.write(f"! ============================================================\n")
            f.write(f"! Device      : {name}\n")
            f.write(f"! Host        : {host}\n")
            f.write(f"! Backup Time : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"! Script      : config_backup.py — Network Automation Suite\n")
            f.write(f"! ============================================================\n!\n")
            f.write(config_output)

        line_count = config_output.count("\n")
        result["Status"] = "SUCCESS"
        result["File"]   = filepath
        result["Lines"]  = line_count

        logger.info(f"  [{name}] Backup saved: {filename} ({line_count} lines)")

    except Exception as e:
        result["Error"] = str(e)
        logger.error(f"  [{name}] Backup failed: {e}")
    finally:
        conn.disconnect()
        logger.info(f"  [{name}] Disconnected.")

    return result


# ── Manifest writer ───────────────────────────────────────────────────────────

def write_manifest(results: list):
    """Write a CSV manifest of all backup results for audit trail purposes."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    headers = ["Device Name", "Host", "Status", "File", "Lines", "Timestamp", "Error"]
    with open(MANIFEST, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(results)
    logger.info(f"Manifest saved: {MANIFEST}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    logger.info("=" * 60)
    logger.info("  CONFIG BACKUP — Starting")
    logger.info(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    devices  = load_devices()
    settings = load_settings()
    max_w    = settings.get("max_workers", 5)

    logger.info(f"Loaded {len(devices)} device(s). Backup directory: {BACKUP_DIR}\n")
    os.makedirs(BACKUP_DIR, exist_ok=True)

    results = []

    with ThreadPoolExecutor(max_workers=max_w) as executor:
        futures = {executor.submit(backup_device, d): d for d in devices}
        for future in as_completed(futures):
            results.append(future.result())

    # Summary
    success = sum(1 for r in results if r["Status"] == "SUCCESS")
    failed  = len(results) - success
    logger.info(f"\nBackup Summary: {success} succeeded, {failed} failed out of {len(results)} devices.")

    if failed > 0:
        for r in results:
            if r["Status"] == "FAILED":
                logger.warning(f"  FAILED: {r['Device Name']} ({r['Host']}) — {r['Error']}")

    write_manifest(results)
    logger.info("\nConfig backup complete.")


if __name__ == "__main__":
    main()
