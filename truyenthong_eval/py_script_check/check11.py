# -*- coding: utf-8 -*-
"""Đếm PACKET_IN/FLOW_MOD/PACKET_OUT cho ICMP h1<->h12 theo từng lượt (decode đúng)."""
import struct, sys, collections
sys.path.insert(0, '.')
from pcap_check import read_pcap, eth_ipv4_tcp, parse_openflow, OF_TYPES

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'
H1 = bytes([10,0,0,1]); H12 = bytes([10,0,0,12])
frames = read_pcap(EVID + r'\control.pcap')

port2switch = {}
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        if mtype == 6:
            port2switch[sp] = payload[off+8:off+16].hex()[-1]

def eth_ips(fr):
    if len(fr) < 34 or fr[12:14] != b'\x08\x00' or fr[23] != 1: return None
    return fr[26:30], fr[30:34]

def packet_in_ips(b): return eth_ips(b[10:])
def packet_out_ips(b):
    alen = struct.unpack('!H', b[6:8])[0]
    return eth_ips(b[8+alen:])
def flow_mod_ips(b):
    if b[25] != 1: return None
    return b[28:32], b[32:36]

WINDOWS = [('Ping dau',1797563516.774,1797563516.811),
           ('Năm ping tiep',1797563516.811,1797563517.655),
           ('Chờ',1797563517.655,1797563529.704),
           ('Ping sau timeout',1797563529.704,1797563529.780)]
cnt = collections.defaultdict(collections.Counter)
bysw = collections.defaultdict(collections.Counter)
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    e = ts + tus/1e6
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        b = payload[off+8:off+8+bl]
        ips = {10: packet_in_ips, 13: packet_out_ips, 14: flow_mod_ips}.get(mtype, lambda x: None)(b)
        if not ips: continue
        if {ips[0], ips[1]} != {H1, H12}: continue
        for name, a, z in WINDOWS:
            if a <= e <= z:
                cnt[name][OF_TYPES[mtype]] += 1
                bysw[name][(port2switch.get(sp) or port2switch.get(dp), OF_TYPES[mtype])] += 1
                break
for name, a, z in WINDOWS:
    c = cnt[name]
    print('%-20s PACKET_IN=%-3d FLOW_MOD=%-3d PACKET_OUT=%-3d' % (name, c['PACKET_IN'], c['FLOW_MOD'], c['PACKET_OUT']))
    for (sw, t), n in sorted(bysw[name].items()):
        print('       s%s %-12s %d' % (sw, t, n))
