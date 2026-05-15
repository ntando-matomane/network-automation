"""
vlan_audit.py — Automated VLAN Audit Reporting
===============================================
Connects to all devices in config/devices.yaml,
retrieves VLAN databases, detects cross-device inconsistencies,
and generates a human-readable audit report.

Usage:
    python scripts/vlan_audit.py

Output:
    reports/vlan_audit_<YYYY-MM-DD>.txt
    reports/vlan_audit_<YYYY-MM-DD>.csv
"""

import csv
import os
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.utils import load_devices, load_settings, ssh_connect, get_logger, ensure_reports, date_str

logger = get_logger("vlan_audit")

BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
TXT_REPORT  = os.path.join(REPORTS_DIR, f"vlan_audit_{date_str()}.txt")
CSV_REPORT  = os.path.join(REPORTS_DIR, f"vlan_audit_{date_str()}.csv")

# VLANs we expect to exist on ALL switches (edit to match your environment)
EXPECTED_VLANS = {1, 10, 20, 30}


# ── Parser ────────────────────────────────────────────────────────────────────

def parse_show_vlan_brief(output: str) -> dict:
    """
    Parse 'show vlan brief' output into {vlan_id: vlan_name}.

    Example IOS output:
        1    default                          active    Gi0/0, Gi0/1
        10   MANAGEMENT                       active    Gi0/2
        20   DATA                             active
        1002 fddi-default                     act/unsup
    """
    vlans = {}
    # Match lines starting with a VLAN ID (1-4094) followed by name and status
    pattern = re.compile(r'^(\d+)\s+(\S+)\s+(active|act/lshut|act/unsup|suspend)', re.MULTILINE)
    for m in pattern.finditer(output):
        vlan_id   = int(m.group(1))
        vlan_name = m.group(2)
        # Skip internal/reserved VLANs (1002-1005)
        if 1002 <= vlan_id <= 1005:
            continue
        vlans[vlan_id] = vlan_name
    return vlans


# ── Per-device worker ─────────────────────────────────────────────────────────

def audit_device(device: dict) -> dict:
    """
    SSH into a device and retrieve its VLAN database.

    Returns:
        {
            "name"  : device display name,
            "host"  : IP address,
            "vlans" : {vlan_id: vlan_name} or empty dict on failure,
            "error" : error string or None,
        }
    """
    name = device.get("name", device.get("host", "unknown"))
    host = device.get("host", "unknown")

    conn = ssh_connect(device, logger)
    if conn is None:
        return {"name": name, "host": host, "vlans": {}, "error": "SSH connection failed"}

    try:
        logger.info(f"  [{name}] Running 'show vlan brief'...")
        output = conn.send_command("show vlan brief", expect_string=r"#")

        if "Invalid input" in output:
            # Device may be a router — try 'show interfaces trunk' fallback
            logger.warning(f"  [{name}] 'show vlan brief' not supported — device may be a router.")
            return {"name": name, "host": host, "vlans": {}, "error": "Command not supported (not a switch?)"}

        vlans = parse_show_vlan_brief(output)
        logger.info(f"  [{name}] Found {len(vlans)} VLAN(s): {sorted(vlans.keys())}")
        return {"name": name, "host": host, "vlans": vlans, "error": None}

    except Exception as e:
        logger.error(f"  [{name}] Error: {e}")
        return {"name": name, "host": host, "vlans": {}, "error": str(e)}
    finally:
        conn.disconnect()
        logger.info(f"  [{name}] Disconnected.")


# ── Analysis ──────────────────────────────────────────────────────────────────

def analyse_vlans(device_results: list) -> dict:
    """
    Cross-reference VLAN data across all devices.

    Returns analysis dict:
        all_vlans       : set of every VLAN ID seen across all devices
        vlan_presence   : {vlan_id: [device_names that have it]}
        vlan_names      : {vlan_id: {device_name: vlan_name}} — detect name mismatches
        missing_vlans   : {vlan_id: [device_names missing it]}
        name_conflicts  : {vlan_id: {device_name: name}} — same VLAN, different names
        expected_missing: VLANs from EXPECTED_VLANS missing on any device
    """
    successful = [r for r in device_results if r["error"] is None and r["vlans"]]
    device_names = [r["name"] for r in successful]

    # Build vlan_presence: which devices have which VLAN
    vlan_presence = defaultdict(list)
    vlan_names    = defaultdict(dict)

    for r in successful:
        for vlan_id, vlan_name in r["vlans"].items():
            vlan_presence[vlan_id].append(r["name"])
            vlan_names[vlan_id][r["name"]] = vlan_name

    all_vlans = set(vlan_presence.keys())

    # Detect VLANs missing on some devices
    missing_vlans = {}
    for vlan_id in all_vlans:
        missing_on = [d for d in device_names if d not in vlan_presence[vlan_id]]
        if missing_on:
            missing_vlans[vlan_id] = missing_on

    # Detect VLAN name conflicts (same ID, different name on different devices)
    name_conflicts = {}
    for vlan_id, name_map in vlan_names.items():
        unique_names = set(name_map.values())
        if len(unique_names) > 1:
            name_conflicts[vlan_id] = name_map

    # Expected VLANs missing anywhere
    expected_missing = {}
    for vlan_id in EXPECTED_VLANS:
        missing_on = [d for d in device_names if d not in vlan_presence.get(vlan_id, [])]
        if missing_on:
            expected_missing[vlan_id] = missing_on

    return {
        "device_names":     device_names,
        "all_vlans":        all_vlans,
        "vlan_presence":    dict(vlan_presence),
        "vlan_names":       dict(vlan_names),
        "missing_vlans":    missing_vlans,
        "name_conflicts":   name_conflicts,
        "expected_missing": expected_missing,
    }


# ── Report writers ────────────────────────────────────────────────────────────

def write_txt_report(device_results: list, analysis: dict, filepath: str):
    """Write a human-readable text audit report."""
    ensure_reports()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    successful = [r for r in device_results if r["error"] is None]
    failed     = [r for r in device_results if r["error"] is not None]

    lines = []
    lines.append("=" * 62)
    lines.append(f"  VLAN AUDIT REPORT — {now}")
    lines.append("=" * 62)
    lines.append(f"Devices scanned     : {len(device_results)}")
    lines.append(f"Successful          : {len(successful)}")
    lines.append(f"Failed / unreachable: {len(failed)}")
    lines.append(f"Total unique VLANs  : {len(analysis['all_vlans'])}")
    lines.append(f"VLANs with mismatches: {len(analysis['missing_vlans'])}")
    lines.append(f"VLAN name conflicts  : {len(analysis['name_conflicts'])}")
    lines.append("")

    if failed:
        lines.append("── FAILED DEVICES ───────────────────────────────────────")
        for r in failed:
            lines.append(f"  [FAILED] {r['name']} ({r['host']}) — {r['error']}")
        lines.append("")

    lines.append("── VLAN CONSISTENCY CHECK ───────────────────────────────")
    sorted_vlans = sorted(analysis["all_vlans"])

    for vlan_id in sorted_vlans:
        present_on = analysis["vlan_presence"].get(vlan_id, [])
        missing_on = analysis["missing_vlans"].get(vlan_id, [])
        names      = analysis["vlan_names"].get(vlan_id, {})
        name_conflict = vlan_id in analysis["name_conflicts"]

        unique_name = list(set(names.values()))[0] if len(set(names.values())) == 1 else "CONFLICT"
        tag = "[MISMATCH]" if missing_on else ("[NAME CONFLICT]" if name_conflict else "[OK]      ")

        lines.append(f"  {tag} VLAN {vlan_id:<5} ({unique_name})")
        if missing_on:
            lines.append(f"            Missing on : {', '.join(missing_on)}")
        if name_conflict:
            for dev, n in analysis["name_conflicts"][vlan_id].items():
                lines.append(f"            {dev}: '{n}'")
    lines.append("")

    if analysis["expected_missing"]:
        lines.append("── EXPECTED VLANs NOT FOUND EVERYWHERE ─────────────────")
        for vlan_id, missing_on in sorted(analysis["expected_missing"].items()):
            lines.append(f"  [WARNING] VLAN {vlan_id} expected on all devices but missing on: {', '.join(missing_on)}")
        lines.append("")

    lines.append("── FULL VLAN INVENTORY PER DEVICE ───────────────────────")
    for r in [x for x in device_results if x["vlans"]]:
        lines.append(f"\n  {r['name']} ({r['host']})")
        lines.append(f"  {'-' * 40}")
        for vid in sorted(r["vlans"].keys()):
            lines.append(f"    VLAN {vid:<5}  {r['vlans'][vid]}")

    lines.append("\n" + "=" * 62)
    lines.append("  End of Report")
    lines.append("=" * 62)

    with open(filepath, "w") as f:
        f.write("\n".join(lines))

    logger.info(f"Text report saved : {filepath}")


def write_csv_report(device_results: list, filepath: str):
    """Write a flat CSV of all VLANs per device for spreadsheet analysis."""
    ensure_reports()
    headers = ["Device", "Host", "VLAN ID", "VLAN Name"]
    rows = []
    for r in device_results:
        if r["vlans"]:
            for vid, vname in sorted(r["vlans"].items()):
                rows.append({
                    "Device":    r["name"],
                    "Host":      r["host"],
                    "VLAN ID":   vid,
                    "VLAN Name": vname,
                })
    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)
    logger.info(f"CSV report saved  : {filepath}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    logger.info("=" * 60)
    logger.info("  VLAN AUDIT — Starting")
    logger.info(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    devices  = load_devices()
    settings = load_settings()
    max_w    = settings.get("max_workers", 5)

    logger.info(f"Loaded {len(devices)} device(s). Expected VLANs: {sorted(EXPECTED_VLANS)}\n")

    device_results = []

    with ThreadPoolExecutor(max_workers=max_w) as executor:
        futures = {executor.submit(audit_device, d): d for d in devices}
        for future in as_completed(futures):
            device_results.append(future.result())

    if not any(r["vlans"] for r in device_results):
        logger.warning("No VLAN data collected from any device.")
        return

    analysis = analyse_vlans(device_results)

    mismatches = len(analysis["missing_vlans"])
    conflicts  = len(analysis["name_conflicts"])
    logger.info(f"\nAnalysis complete: {mismatches} VLAN mismatch(es), {conflicts} name conflict(s).")

    write_txt_report(device_results, analysis, TXT_REPORT)
    write_csv_report(device_results, CSV_REPORT)

    logger.info("\nVLAN audit complete.")


if __name__ == "__main__":
    main()
