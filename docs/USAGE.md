# Usage Guide — Network Automation Suite

## Table of Contents
1. [Setup](#setup)
2. [Configuring Devices](#configuring-devices)
3. [Using Environment Variables](#using-environment-variables)
4. [Running Each Script](#running-each-script)
5. [Understanding Reports](#understanding-reports)
6. [Running Tests](#running-tests)
7. [Troubleshooting](#troubleshooting)
8. [Preparing Your Cisco Devices for SSH](#preparing-your-cisco-devices-for-ssh)

---

## Setup

```bash
# 1. Clone the repo
git clone https://github.com/ntando-matomane/network-automation.git
cd network-automation

# 2. (Recommended) Create a virtual environment
python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows

# 3. Install dependencies
pip install -r requirements.txt
```

---

## Configuring Devices

Edit `config/devices.yaml`:

```yaml
devices:
  - name:        Core-SW-01          # Friendly label (used in reports)
    host:        192.168.1.1         # IP address or hostname
    device_type: cisco_ios           # Netmiko device type
    username:    admin
    password:    yourpassword
    secret:      enablepassword      # Optional — only if enable mode required
    port:        22                  # Optional — default is 22
```

**Supported device types:**

| device_type | Use for |
|---|---|
| `cisco_ios` | Cisco routers and switches (IOS) |
| `cisco_nxos` | Cisco Nexus switches (NX-OS) |
| `juniper_junos` | Juniper EX-series, SRX |

---

## Using Environment Variables

For production or shared environments, never store passwords in YAML files.

```bash
# Set credentials as environment variables
export NET_USERNAME=admin
export NET_PASSWORD=yourpassword
export NET_SECRET=enablepassword

# Run a script — env vars override devices.yaml credentials
python scripts/interface_poller.py
```

On Windows (Command Prompt):
```cmd
set NET_USERNAME=admin
set NET_PASSWORD=yourpassword
python scripts/interface_poller.py
```

---

## Running Each Script

### Interface Status Poller
Polls all interfaces on all devices and produces a CSV report.

```bash
python scripts/interface_poller.py
```

Output: `reports/interface_status_YYYY-MM-DD.csv`

---

### Config Backup
Retrieves and saves `show running-config` from every device.

```bash
python scripts/config_backup.py
```

Output:
- `reports/backups/<DeviceName>_<timestamp>.txt` — one file per device
- `reports/backups/backup_manifest_YYYY-MM-DD.csv` — audit trail

---

### VLAN Audit
Queries VLAN databases, cross-references for mismatches, generates report.

```bash
python scripts/vlan_audit.py
```

Output:
- `reports/vlan_audit_YYYY-MM-DD.txt` — human-readable audit report
- `reports/vlan_audit_YYYY-MM-DD.csv` — flat CSV for spreadsheet analysis

To define which VLANs **must** exist on all switches, edit the top of `vlan_audit.py`:
```python
EXPECTED_VLANS = {1, 10, 20, 30}
```

---

## Understanding Reports

### Interface Status CSV
| Column | Description |
|---|---|
| Device | Device name from devices.yaml |
| Interface | Interface identifier (e.g. Gi0/1) |
| IP Address | Assigned IP, or VLAN ID for L2 switches |
| Status | `up` / `down` / `administratively down` / `connected` / `notconnect` |
| Protocol | `up` or `down` |
| Description | Interface description if configured |

### VLAN Audit TXT
```
[OK]        VLAN 10   — present and consistent on all devices
[MISMATCH]  VLAN 30   — present on Core-SW-01 but MISSING on Dist-SW-01
[NAME CONFLICT] VLAN 10 — different names on different devices
[WARNING]   VLAN 30   — in EXPECTED_VLANS but missing somewhere
```

---

## Running Tests

```bash
# Run full test suite (no real devices needed)
pytest tests/ -v

# Run a single test file
pytest tests/test_vlan_audit.py -v

# Run with coverage report
pip install pytest-cov
pytest tests/ --cov=scripts --cov-report=term-missing
```

---

## Troubleshooting

**"SSH connection failed / Timeout"**
- Check the device IP is reachable: `ping 192.168.1.1`
- Confirm SSH is enabled on the device (see below)
- Check firewall rules allow port 22

**"Authentication failed"**
- Verify username and password in `devices.yaml` or environment variables
- Check the user has appropriate privilege level on the device

**"Invalid input detected" on show commands**
- The device may be a router, not a switch — `show vlan brief` won't work on routers
- The script will log a warning and skip gracefully

**"ModuleNotFoundError: netmiko"**
- Run `pip install -r requirements.txt` inside your virtual environment

---

## Preparing Your Cisco Devices for SSH

Run these commands on each Cisco IOS device to enable SSH access:

```cisco
! Set hostname and domain (required for key generation)
hostname Core-SW-01
ip domain-name yourdomain.local

! Generate RSA keys (2048-bit recommended)
crypto key generate rsa modulus 2048

! Enable SSH version 2
ip ssh version 2

! Create a local user
username admin privilege 15 secret YourStrongPassword

! Apply SSH to VTY lines
line vty 0 15
 transport input ssh
 login local

! Enable on interface (if not already)
interface vlan 1
 ip address 192.168.1.1 255.255.255.0
 no shutdown
```

Verify SSH is working:
```cisco
show ip ssh
show ssh
```
