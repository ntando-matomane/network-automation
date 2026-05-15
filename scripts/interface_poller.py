"""
interface_poller.py — Bulk Interface Status Poller
===================================================
Connects to every device in config/devices.yaml over SSH,
runs 'show interfaces status' (or 'show ip interface brief'),
parses the output, and writes a CSV report to reports/.

Usage:
    python scripts/interface_poller.py

Output:
    reports/interface_status_YYYY-MM-DD.csv
"""

import csv
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

# Allow running from project root or scripts/ directory
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.utils import load_devices, load_settings, ssh_connect, get_logger, ensure_reports, date_str

REPORT_FILENAME = f"interface_status_{date_str()}.csv"
CSV_HEADERS = ["Device", "Interface", "IP Address", "Status", "Protocol", "Description"]

logger = get_logger("interface_poller")


# ── Parsers ───────────────────────────────────────────────────────────────────

def parse_ip_interface_brief(output: str, device_name: str) -> list:
    """
    Parse 'show ip interface brief' output into a list of dicts.

    Example IOS output line:
      GigabitEthernet0/0     192.168.1.1     YES NVRAM  up                    up
    """
    results = []
    # Skip header lines and blank lines
    lines = [l for l in output.splitlines() if l.strip() and "Interface" not in l]

    pattern = re.compile(
        r'^(?P<interface>\S+)\s+'
        r'(?P<ip>\S+)\s+'
        r'\S+\s+\S+\s+'
        r'(?P<status>up|down|administratively down)\s+'
        r'(?P<protocol>up|down)',
        re.IGNORECASE
    )

    for line in lines:
        m = pattern.match(line.strip())
        if m:
            results.append({
                "Device":      device_name,
                "Interface":   m.group("interface"),
                "IP Address":  m.group("ip"),
                "Status":      m.group("status"),
                "Protocol":    m.group("protocol"),
                "Description": "",
            })

    return results


def parse_show_interfaces_status(output: str, device_name: str) -> list:
    """
    Parse 'show interfaces status' output (Catalyst switches).

    Example IOS output line:
      Gi0/1       SERVER-01       connected    1       a-full  a-1000  10/100/1000BaseTX
    """
    results = []
    lines = [l for l in output.splitlines() if l.strip() and "Port" not in l and "---" not in l]

    for line in lines:
        parts = line.split()
        if len(parts) >= 3:
            interface   = parts[0]
            # Description may be blank — status is the word 'connected' or 'notconnect'
            status_idx  = next((i for i, p in enumerate(parts) if p in
                                ("connected", "notconnect", "disabled", "err-disabled")), None)
            if status_idx is None:
                continue

            description = " ".join(parts[1:status_idx]) if status_idx > 1 else ""
            status      = parts[status_idx]
            vlan        = parts[status_idx + 1] if status_idx + 1 < len(parts) else ""

            results.append({
                "Device":      device_name,
                "Interface":   interface,
                "IP Address":  vlan,          # VLAN shown in place of IP for L2 switches
                "Status":      status,
                "Protocol":    "up" if status == "connected" else "down",
                "Description": description,
            })

    return results


# ── Per-device worker ─────────────────────────────────────────────────────────

def poll_device(device: dict) -> list:
    """
    SSH into a device, run show commands, and return parsed interface rows.

    Args:
        device : Device dict from devices.yaml

    Returns:
        List of interface dicts, empty list on failure.
    """
    name = device.get("name", device.get("host", "unknown"))
    conn = ssh_connect(device, logger)

    if conn is None:
        return []

    rows = []
    try:
        # Try 'show interfaces status' first (Layer 2 switches)
        # Fall back to 'show ip interface brief' for routers / L3 switches
        output_status = conn.send_command("show interfaces status", expect_string=r"#")
        if "Invalid input" in output_status or output_status.strip() == "":
            output_brief = conn.send_command("show ip interface brief", expect_string=r"#")
            rows = parse_ip_interface_brief(output_brief, name)
            logger.info(f"  [{name}] Parsed {len(rows)} interfaces via 'show ip interface brief'")
        else:
            rows = parse_show_interfaces_status(output_status, name)
            logger.info(f"  [{name}] Parsed {len(rows)} interfaces via 'show interfaces status'")

    except Exception as e:
        logger.error(f"  [{name}] Error retrieving interface data: {e}")
    finally:
        conn.disconnect()
        logger.info(f"  [{name}] Disconnected.")

    return rows


# ── Report writer ─────────────────────────────────────────────────────────────

def write_csv_report(all_rows: list, filepath: str):
    """Write collected interface rows to a CSV file."""
    ensure_reports()
    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        writer.writeheader()
        writer.writerows(all_rows)
    logger.info(f"\nReport saved: {filepath}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    logger.info("=" * 60)
    logger.info("  INTERFACE STATUS POLLER — Starting")
    logger.info(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    devices  = load_devices()
    settings = load_settings()
    max_w    = settings.get("max_workers", 5)

    logger.info(f"Loaded {len(devices)} device(s). Running with {max_w} parallel workers.\n")

    all_rows = []

    # Poll devices concurrently
    with ThreadPoolExecutor(max_workers=max_w) as executor:
        futures = {executor.submit(poll_device, d): d for d in devices}
        for future in as_completed(futures):
            rows = future.result()
            all_rows.extend(rows)

    if not all_rows:
        logger.warning("No interface data collected. Check device connectivity and credentials.")
        return

    # Summary stats
    up_count   = sum(1 for r in all_rows if r["Status"] in ("up", "connected"))
    down_count = len(all_rows) - up_count
    logger.info(f"\nSummary: {len(all_rows)} interfaces — {up_count} up, {down_count} down/notconnect")

    # Write report
    reports_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports")
    filepath = os.path.join(reports_dir, REPORT_FILENAME)
    write_csv_report(all_rows, filepath)

    logger.info("\nInterface polling complete.")


if __name__ == "__main__":
    main()
