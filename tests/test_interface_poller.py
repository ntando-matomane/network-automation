"""
tests/test_interface_poller.py
Unit tests for interface_poller.py parsers.
Run with: pytest tests/
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.interface_poller import parse_ip_interface_brief, parse_show_interfaces_status
from tests.mock_device import MOCK_IP_INTERFACE_BRIEF, MOCK_INTERFACES_STATUS


class TestParseIpInterfaceBrief:

    def test_returns_list(self):
        result = parse_ip_interface_brief(MOCK_IP_INTERFACE_BRIEF, "TestDevice")
        assert isinstance(result, list)

    def test_correct_count(self):
        result = parse_ip_interface_brief(MOCK_IP_INTERFACE_BRIEF, "TestDevice")
        # 5 interfaces in mock: Gi0/0, Gi0/1, Gi0/2, Fa0/0, Lo0
        assert len(result) == 5

    def test_device_name_populated(self):
        result = parse_ip_interface_brief(MOCK_IP_INTERFACE_BRIEF, "Router-01")
        assert all(r["Device"] == "Router-01" for r in result)

    def test_up_interfaces(self):
        result = parse_ip_interface_brief(MOCK_IP_INTERFACE_BRIEF, "TestDevice")
        up_ifaces = [r for r in result if r["Status"] == "up"]
        # Gi0/0, Gi0/1, Lo0 are up
        assert len(up_ifaces) == 3

    def test_down_interfaces(self):
        result = parse_ip_interface_brief(MOCK_IP_INTERFACE_BRIEF, "TestDevice")
        down_ifaces = [r for r in result if r["Status"] in ("down", "administratively down")]
        assert len(down_ifaces) == 2

    def test_ip_address_captured(self):
        result = parse_ip_interface_brief(MOCK_IP_INTERFACE_BRIEF, "TestDevice")
        gi00 = next(r for r in result if "GigabitEthernet0/0" in r["Interface"])
        assert gi00["IP Address"] == "192.168.1.1"

    def test_csv_headers_present(self):
        result = parse_ip_interface_brief(MOCK_IP_INTERFACE_BRIEF, "TestDevice")
        required = {"Device", "Interface", "IP Address", "Status", "Protocol"}
        assert required.issubset(set(result[0].keys()))

    def test_empty_output(self):
        result = parse_ip_interface_brief("", "TestDevice")
        assert result == []

    def test_loopback_captured(self):
        result = parse_ip_interface_brief(MOCK_IP_INTERFACE_BRIEF, "TestDevice")
        names = [r["Interface"] for r in result]
        assert any("Loopback" in n for n in names)


class TestParseShowInterfacesStatus:

    def test_returns_list(self):
        result = parse_show_interfaces_status(MOCK_INTERFACES_STATUS, "TestSwitch")
        assert isinstance(result, list)

    def test_correct_count(self):
        result = parse_show_interfaces_status(MOCK_INTERFACES_STATUS, "TestSwitch")
        # 6 interface lines in mock
        assert len(result) == 6

    def test_connected_status(self):
        result = parse_show_interfaces_status(MOCK_INTERFACES_STATUS, "TestSwitch")
        connected = [r for r in result if r["Status"] == "connected"]
        assert len(connected) == 4   # Gi0/1, Gi0/2, Gi0/3, Gi0/5

    def test_notconnect_status(self):
        result = parse_show_interfaces_status(MOCK_INTERFACES_STATUS, "TestSwitch")
        notconn = [r for r in result if r["Status"] == "notconnect"]
        assert len(notconn) == 2     # Gi0/4, Gi0/6

    def test_protocol_derived(self):
        result = parse_show_interfaces_status(MOCK_INTERFACES_STATUS, "TestSwitch")
        connected_iface = next(r for r in result if r["Status"] == "connected")
        assert connected_iface["Protocol"] == "up"

    def test_description_captured(self):
        result = parse_show_interfaces_status(MOCK_INTERFACES_STATUS, "TestSwitch")
        gi01 = next(r for r in result if r["Interface"] == "Gi0/1")
        assert "UPLINK" in gi01["Description"].upper() or gi01["Description"] != ""

    def test_empty_output(self):
        result = parse_show_interfaces_status("", "TestSwitch")
        assert result == []
