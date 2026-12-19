# -*- coding: utf-8 -*-
"""Đếm bản tin điều khiển ICMP h1<->h12 theo từng lượt — decode đúng cấu trúc OF 1.0."""
import struct, sys, collections, datetime
sys.path.insert(0, '.')
from pcap_check import read_pcap, eth_ipv4_tcp, parse_openflow, OF_TYPES

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'
H1 = bytes([10,0,0,1]); H12 = bytes([10,0,0,12])

frames = read_pcap(EVID + r'\control.pcap')

port2dpid = {}
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        if mtype == 6:
            port2dpid[sp] = payload[off+8:off+16].hex()

def match_ips(body, mtype):
    """-> (src_ip, dst_ip) nếu bản tin mang ICMP giữa h1 và h12."""
    if mtype == 14:  # FLOW_MOD: match 40 byte ở đầu body
        nw_src, nw_dst = body[28:32], body[32:36]
        nw_proto = body[25]
        if nw_proto != 1: return None
        return nw_src, nw_dst
    if mtype in (10, 13):  # PACKET_IN / PACKET_OUT: chứa Ethernet frame ở cuối
        # dò vị trí frame Ethernet: ethertype 0x0800
        i = body.find(b'\x08\x00')
        while i != -1:
            if i >= 14:
                ip = body[i-14:]
                if len(ip) >= 34 and ip[14+9] == 1:  # ICMP
                    return ip[14+12:14+16], ip[14+16:14+20]
            i = body.find(b'\x08\x00', i+1)
    return None

WINDOWS = [
  ('Ping dau',         1797563516.774, 1797563516.811),
  ('Năm ping tiep',   1797563516.811, 1797563517.655),
  ('Chờ',             1797563517.655, 1797563529.704),
  ('Ping sau timeout',1797563529.704, 1797563529.780),
  ('pingall',         1797563529.780, 1797563531.157),
]
counts = {w[0]: collections.Counter() for w in WINDOWS}
per_switch = collections.defaultdict(collections.Counter)
detail = collections.defaultdict(list)

for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        body = payload[off+8:off+8+bl]
        ips = match_ips(body, mtype)
        if not ips: continue
        a, b = ips
        if {a, b} != {H1, H12}: continue
        # xác định switch theo cổng
        sw = port2dpid.get(sp) or port2dpid.get(dp)
        name = None
        for w in WINDOWS:
            if w[1] <= ts <= w[2]: name = w[0]; break
        if name is None: continue
        counts[name][OF_TYPES.get(mtype, mtype)] += 1
        per_switch[name][(sw, OF_TYPES.get(mtype))] += 1
        detail[name].append((idx, sw, OF_TYPES.get(mtype)))

print('=== Bản tin điều khiển cho ICMP h1<->h12 theo từng lượt ===')
for name, a, b in WINDOWS:
    c = counts[name]
    print('%-20s PACKET_IN=%-3d FLOW_MOD=%-3d PACKET_OUT=%-3d' % (name, c['PACKET_IN'], c['FLOW_MOD'], c['PACKET_OUT']))
    for (sw, t), n in sorted(per_switch[name].items()):
        print('        %s %-12s %d' % (sw, t, n))

print()
print('=== Chi tiết lượt đầu và lượt sau timeout ===')
for name in ('Ping dau', 'Ping sau timeout'):
    print('--', name)
    for (idx, sw, t) in detail[name]:
        print('   frame %-5d %s %s' % (idx, sw, t))
