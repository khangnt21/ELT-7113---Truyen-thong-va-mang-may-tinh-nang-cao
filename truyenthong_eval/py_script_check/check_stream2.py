# -*- coding: utf-8 -*-
"""Đếm MỌI tcp.stream trong control.pcap (kể cả không qua 6633) và xác định
chính xác stream của từng switch theo đánh số Wireshark."""
import struct, sys, collections
sys.path.insert(0, '.')
from pcap_check import read_pcap, eth_ipv4_tcp

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'
frames = read_pcap(EVID + r'\control.pcap')

ws = {}
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    key = tuple(sorted(((src, sp), (dst, dp))))
    if key not in ws:
        ws[key] = (len(ws), idx, sp, dp)

print('Tổng tcp.stream trong control.pcap:', len(ws))
for key, (st, ff, sp, dp) in sorted(ws.items(), key=lambda x: x[1][0]):
    on6633 = 6633 in (sp, dp)
    print('  stream %d  frame đầu %-5d %s:%d <-> %s:%d  %s'
          % (st, ff, key[0][0], key[0][1], key[1][0], key[1][1],
             'OpenFlow' if on6633 else 'KHÔNG phải OpenFlow'))

# FEATURES_REPLY chính xác: parse tuần tự bản tin, không quét mù
print()
port2dpid = {}
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    i = 0
    while i + 8 <= len(payload):
        ver, mt, ln, xid = struct.unpack_from('!BBHI', payload, i)
        if ver != 1 or ln < 8: break
        if mt == 6:
            port2dpid[sp] = payload[i+8:i+16].hex()
        i += ln

print('DPID theo client port:')
for port, dpid in sorted(port2dpid.items()):
    print('  port %d -> %s' % (port, dpid))
print()
print('=== Ánh xạ cuối cùng: switch -> tcp.stream của Wireshark ===')
for key, (st, ff, sp, dp) in sorted(ws.items(), key=lambda x: x[1][0]):
    client = dp if sp == 6633 else sp
    if client in port2dpid:
        dpid = port2dpid[client]
        print('  s%s  tcp.stream=%d  client port=%d  FEATURES_REPLY frame=?'
              % (dpid[-1], st, client))
