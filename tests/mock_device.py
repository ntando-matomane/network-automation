"""
tests/mock_device.py — Mock Netmiko responses for unit testing.
No real network devices needed to run the test suite.
"""

# ── Mock 'show ip interface brief' output ─────────────────────────────────────
MOCK_IP_INTERFACE_BRIEF = """
Interface              IP-Address      OK? Method Status                Protocol
GigabitEthernet0/0     192.168.1.1     YES NVRAM  up                    up
GigabitEthernet0/1     10.0.0.1        YES NVRAM  up                    up
GigabitEthernet0/2     unassigned      YES unset  administratively down down
FastEthernet0/0        unassigned      YES unset  down                  down
Loopback0              172.16.0.1      YES NVRAM  up                    up
"""

# ── Mock 'show interfaces status' output ──────────────────────────────────────
MOCK_INTERFACES_STATUS = """
Port      Name               Status       Vlan       Duplex  Speed Type
Gi0/1     UPLINK-CORE        connected    1          a-full a-1000 10/100/1000BaseTX
Gi0/2     SERVER-01          connected    10         a-full a-1000 10/100/1000BaseTX
Gi0/3     PRINTER            connected    20         a-half  a-100 10/100BaseTX
Gi0/4                        notconnect   1            auto   auto 10/100/1000BaseTX
Gi0/5     MGMT               connected    30         a-full a-1000 10/100/1000BaseTX
Gi0/6                        notconnect   1            auto   auto 10/100/1000BaseTX
"""

# ── Mock 'show vlan brief' output — Switch A ──────────────────────────────────
MOCK_VLAN_BRIEF_SWITCH_A = """
VLAN Name                             Status    Ports
---- -------------------------------- --------- -------------------------------
1    default                          active    Gi0/4, Gi0/6
10   MANAGEMENT                       active    Gi0/2
20   DATA                             active    Gi0/3
30   VOICE                            active    Gi0/5
1002 fddi-default                     act/unsup
1003 token-ring-default               act/unsup
1004 fddinet-default                  act/unsup
1005 trnet-default                    act/unsup
"""

# ── Mock 'show vlan brief' output — Switch B (VLAN 30 missing = mismatch) ─────
MOCK_VLAN_BRIEF_SWITCH_B = """
VLAN Name                             Status    Ports
---- -------------------------------- --------- -------------------------------
1    default                          active    Gi0/1, Gi0/2
10   MANAGEMENT                       active    Gi0/3
20   DATA                             active    Gi0/4
1002 fddi-default                     act/unsup
1003 token-ring-default               act/unsup
"""

# ── Mock 'show running-config' snippet ────────────────────────────────────────
MOCK_RUNNING_CONFIG = """
Building configuration...

Current configuration : 2847 bytes
!
version 15.2
service timestamps debug datetime msec
service timestamps log datetime msec
no service password-encryption
!
hostname Core-SW-01
!
enable secret 5 $1$abc$XXXXXXXXXXXXXXXXXXXXXXX
!
interface GigabitEthernet0/1
 description UPLINK-TO-DIST
 switchport trunk encapsulation dot1q
 switchport mode trunk
!
interface GigabitEthernet0/2
 description SERVER-FARM
 switchport access vlan 10
 switchport mode access
 spanning-tree portfast
!
interface Vlan1
 ip address 192.168.1.1 255.255.255.0
 no shutdown
!
ip default-gateway 192.168.1.254
!
end
"""
