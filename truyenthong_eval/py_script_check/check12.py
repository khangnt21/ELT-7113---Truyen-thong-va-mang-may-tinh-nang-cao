# -*- coding: utf-8 -*-
"""3 FLOW_MOD trong cửa sổ chờ: ARP hay ICMP?"""
import struct, sys
sys.path.insert(0, '.')
from pcap_check import read_pcap, eth_ipv4_tcp, parse_openflow

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'
frames = read_pcap(EVID + r'\control.pcap')
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    e = ts + tus/1e6
    if not (1797563517.655 <= e <= 1797563529.704): continue
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        if mtype != 14: continue
        b = payload[off+8:off+8+bl]
        dl_type = struct.unpack('!H', b[22:24])[0]
        nw_proto = b[25]
        nw_src = '.'.join(str(x) for x in b[28:32])
        nw_dst = '.'.join(str(x) for x in b[32:36])
        if {b[28:32], b[32:36]} != {bytes([10,0,0,1]), bytes([10,0,0,12])}: continue
        in_port = struct.unpack('!H', b[4:6])[0]
        acts = []
        a = b[64:]
        i = 0
        while i + 4 <= len(a):
            at, al = struct.unpack('!HH', a[i:i+4])
            if al < 4: break
            acts.append('output:%d' % struct.unpack('!H', a[i+4:i+6])[0] if (at == 0 and al >= 8) else 'type%d' % at)
            i += al
        print('frame %-5d %.6f dl_type=0x%04x nw_proto=%d nw_src=%s nw_dst=%s in_port=%d actions=%s'
              % (idx, e, dl_type, nw_proto, nw_src, nw_dst, in_port, acts))
