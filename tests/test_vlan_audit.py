"""
tests/test_vlan_audit.py
Unit tests for vlan_audit.py parsers and analysis logic.
Run with: pytest tests/
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.vlan_audit import parse_show_vlan_brief, analyse_vlans
from tests.mock_device import MOCK_VLAN_BRIEF_SWITCH_A, MOCK_VLAN_BRIEF_SWITCH_B


class TestParseShowVlanBrief:

    def test_returns_dict(self):
        result = parse_show_vlan_brief(MOCK_VLAN_BRIEF_SWITCH_A)
        assert isinstance(result, dict)

    def test_correct_vlan_count(self):
        result = parse_show_vlan_brief(MOCK_VLAN_BRIEF_SWITCH_A)
        # VLANs 1, 10, 20, 30 — internal 1002-1005 should be excluded
        assert len(result) == 4

    def test_internal_vlans_excluded(self):
        result = parse_show_vlan_brief(MOCK_VLAN_BRIEF_SWITCH_A)
        for reserved in [1002, 1003, 1004, 1005]:
            assert reserved not in result

    def test_vlan_names_correct(self):
        result = parse_show_vlan_brief(MOCK_VLAN_BRIEF_SWITCH_A)
        assert result[10] == "MANAGEMENT"
        assert result[20] == "DATA"
        assert result[30] == "VOICE"

    def test_vlan_1_present(self):
        result = parse_show_vlan_brief(MOCK_VLAN_BRIEF_SWITCH_A)
        assert 1 in result

    def test_empty_output(self):
        result = parse_show_vlan_brief("")
        assert result == {}

    def test_switch_b_missing_vlan_30(self):
        result = parse_show_vlan_brief(MOCK_VLAN_BRIEF_SWITCH_B)
        assert 30 not in result

    def test_switch_b_vlan_count(self):
        result = parse_show_vlan_brief(MOCK_VLAN_BRIEF_SWITCH_B)
        assert len(result) == 3  # VLANs 1, 10, 20 only


class TestAnalyseVlans:

    def _make_results(self):
        """Build mock device result objects as returned by audit_device()."""
        return [
            {
                "name":  "Core-SW-01",
                "host":  "192.168.1.1",
                "vlans": parse_show_vlan_brief(MOCK_VLAN_BRIEF_SWITCH_A),
                "error": None,
            },
            {
                "name":  "Dist-SW-01",
                "host":  "192.168.1.10",
                "vlans": parse_show_vlan_brief(MOCK_VLAN_BRIEF_SWITCH_B),
                "error": None,
            },
        ]

    def test_returns_dict(self):
        results  = self._make_results()
        analysis = analyse_vlans(results)
        assert isinstance(analysis, dict)

    def test_all_vlans_union(self):
        results  = self._make_results()
        analysis = analyse_vlans(results)
        # Switch A has 1,10,20,30 — Switch B has 1,10,20 — union = {1,10,20,30}
        assert analysis["all_vlans"] == {1, 10, 20, 30}

    def test_mismatch_detected(self):
        results  = self._make_results()
        analysis = analyse_vlans(results)
        # VLAN 30 is on Core-SW-01 but not Dist-SW-01
        assert 30 in analysis["missing_vlans"]

    def test_missing_on_correct_device(self):
        results  = self._make_results()
        analysis = analyse_vlans(results)
        assert "Dist-SW-01" in analysis["missing_vlans"][30]

    def test_no_false_mismatches(self):
        results  = self._make_results()
        analysis = analyse_vlans(results)
        # VLANs 1, 10, 20 exist on both — should NOT be in missing_vlans
        for vlan_id in [1, 10, 20]:
            assert vlan_id not in analysis["missing_vlans"]

    def test_no_name_conflicts_in_mock(self):
        results  = self._make_results()
        analysis = analyse_vlans(results)
        # Both switches use same names for shared VLANs
        assert len(analysis["name_conflicts"]) == 0

    def test_name_conflict_detected(self):
        """Inject a name conflict and verify detection."""
        results = self._make_results()
        # Rename VLAN 10 on second device
        results[1]["vlans"][10] = "MGMT"   # was "MANAGEMENT"
        analysis = analyse_vlans(results)
        assert 10 in analysis["name_conflicts"]

    def test_failed_devices_excluded(self):
        """Devices with errors should not affect analysis."""
        results = self._make_results()
        results.append({
            "name":  "Dead-SW",
            "host":  "192.168.1.99",
            "vlans": {},
            "error": "SSH connection failed",
        })
        analysis = analyse_vlans(results)
        assert "Dead-SW" not in analysis["device_names"]

    def test_device_names_list(self):
        results  = self._make_results()
        analysis = analyse_vlans(results)
        assert "Core-SW-01" in analysis["device_names"]
        assert "Dist-SW-01" in analysis["device_names"]
