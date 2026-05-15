# Network Automation Script Suite

A Python-based network automation library for Cisco IOS devices, built with **Netmiko** and **Paramiko**.  
Automates common network engineering tasks: interface polling, configuration backups, and VLAN auditing — across multiple devices simultaneously.

---

##  Project Structure

```
network-automation/
├── scripts/
│   ├── interface_poller.py       # Bulk interface status polling
│   ├── config_backup.py          # SSH configuration backup retrieval
│   ├── vlan_audit.py             # Automated VLAN audit reporting
│   └── utils.py                  # Shared helpers (SSH connect, logging)
├── config/
│   ├── devices.yaml              # Device inventory (IPs, credentials)
│   └── settings.yaml             # Global settings (timeouts, paths)
├── reports/                      # Auto-generated output reports (CSV/TXT)
├── tests/
│   ├── test_interface_poller.py
│   ├── test_vlan_audit.py
│   └── mock_device.py            # Mock Netmiko responses for unit tests
├── docs/
│   └── USAGE.md                  # Detailed usage guide
├── requirements.txt
├── .gitignore
└── README.md
```

---

##  Features

| Script | What It Does |
|---|---|
| `interface_poller.py` | Connects to all devices in inventory, retrieves interface status, exports a CSV report |
| `config_backup.py` | SSHs into each device, pulls `show running-config`, saves timestamped backup files |
| `vlan_audit.py` | Queries VLAN databases across all switches, detects mismatches, generates audit report |

---

##  Requirements

- Python 3.8+
- Cisco IOS devices accessible over SSH (port 22)
- SSH enabled on devices: `ip ssh version 2`

---

##  Quick Start

### 1. Clone the repository
```bash
git clone https://github.com/ntando-matomane/network-automation.git
cd network-automation
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure your devices
Edit `config/devices.yaml` with your device IPs and credentials:
```yaml
devices:
  - host: 192.168.1.1
    name: Core-SW-01
    device_type: cisco_ios
    username: admin
    password: your_password
```

>  **Security tip:** Use environment variables for credentials in production.  
> See `docs/USAGE.md` for the environment variable approach.

### 4. Run a script
```bash
# Poll all interface statuses
python scripts/interface_poller.py

# Backup all device configs
python scripts/config_backup.py

# Run a full VLAN audit
python scripts/vlan_audit.py
```

Reports are saved to the `reports/` folder automatically.

---

##  Sample Output

**Interface Poller — `reports/interface_status_2024-11-01.csv`**
```
Device,Interface,Status,Protocol,Speed,Duplex
Core-SW-01,GigabitEthernet0/1,up,up,1000Mb/s,full
Core-SW-01,GigabitEthernet0/2,down,down,auto,auto
Dist-SW-02,FastEthernet0/5,up,up,100Mb/s,full
```

**VLAN Audit — `reports/vlan_audit_2024-11-01.txt`**
```
=== VLAN AUDIT REPORT — 2024-11-01 14:32:05 ===
Devices scanned : 4
Total VLANs found : 12
Mismatches detected : 1

[MISMATCH] VLAN 30 present on Core-SW-01 but MISSING on Dist-SW-02
[OK] VLAN 10 — consistent across all devices
[OK] VLAN 20 — consistent across all devices
```

---

##  Security Notes

- Never commit real passwords to GitHub — use environment variables or a secrets manager
- The `devices.yaml` file in this repo uses placeholder credentials
- Add `devices.yaml` to `.gitignore` if it contains real credentials

---

## Running Tests

```bash
pip install pytest
pytest tests/
```

Tests use mock responses — no real devices required.

---

## Technologies Used

- [Netmiko](https://github.com/ktbyers/netmiko) — Multi-vendor SSH library for network devices
- [Paramiko](https://www.paramiko.org/) — Low-level SSH2 protocol library
- [PyYAML](https://pyyaml.org/) — YAML config file parsing
- [Pandas](https://pandas.pydata.org/) — CSV report generation
- Python standard library: `os`, `datetime`, `logging`, `csv`

---

## Author

**Your Full Name**  
Diploma in PC Support & Networking | Software Development  
[LinkedIn](https://linkedin.com/in/NtandoMatomane) · [GitHub](https://github.com/ntando-matomane)

---

## License

MIT License — free to use, modify, and distribute.
