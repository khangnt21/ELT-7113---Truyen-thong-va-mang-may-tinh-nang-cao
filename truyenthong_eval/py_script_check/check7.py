# -*- coding: utf-8 -*-
"""Đếm bản tin điều khiển ICMP h1<->h12 theo từng lượt — bản sửa.
- timestamp: epoch + micros
- PACKET_IN: header 8 byte rồi tới Ethernet frame
- PACKET_OUT: header 8 byte rồi actions rồi Ethernet frame
"""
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

def eth_ips(frame):
    """frame Ethernet -> (src_ip, dst_ip) nếu IPv4/ICMP, else None"""
    if len(frame) < 34: return None
    if frame[12:14] != b'\x08\x00': return None
    if frame[23] != 1: return None   # protocol = ICMP
    return frame[26:30], frame[30:34]

def packet_in_ips(body):
    # buffer_id(4) in_port(2) reason(1) pad(1) = 8
    return eth_ips(body[8:])

def packet_out_ips(body):
    # buffer_id(4) in_port(2) actions_len(2) = 8, rồi actions, rồi data
    buf, in_port, alen = struct.unpack('!IHH', body[0:8])
    return eth_ips(body[8+alen:])

def flow_mod_ips(body):
    if body[25] != 1: return None      # nw_proto = ICMP
    return body[28:32], body[32:36]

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
    e = ts + tus / 1e6
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        body = payload[off+8:off+8+bl]
        if mtype == 10: ips = packet_in_ips(body)
        elif mtype == 13: ips = packet_out_ips(body)
        elif mtype == 14: ips = flow_mod_ips(body)
        else: continue
        if not ips: continue
        a, b = ips
        if {a, b} != {H1, H12}: continue
        sw = port2dpid.get(sp) or port2dpid.get(dp)
        name = None
        for w in WINDOWS:
            if w[1] <= e <= w[2]: name = w[0]; break
        if name is None: continue
        counts[name][OF_TYPES.get(mtype, mtype)] += 1
        per_switch[name][(sw[-1], OF_TYPES.get(mtype))] += 1
        detail[name].append((idx, sw[-1], OF_TYPES.get(mtype)))

print('=== Bản tin điều khiển cho ICMP h1<->h12 theo từng lượt ===')
for name, a, b in WINDOWS:
    c = counts[name]
    print('%-20s PACKET_IN=%-3d FLOW_MOD=%-3d PACKET_OUT=%-3d' % (name, c['PACKET_IN'], c['FLOW_MOD'], c['PACKET_OUT']))
    for (sw, t), n in sorted(per_switch[name].items()):
        print('        s%s %-12s %d' % (sw, t, n))

print()
for name in ('Ping dau', 'Ping sau timeout'):
    print('--', name)
    for (idx, sw, t) in detail[name]:
        print('   frame %-5d s%s %s' % (idx, sw, t))
