# -*- coding: utf-8 -*-
"""Tính tcp.stream theo CÁCH WIRESHARK (thứ tự kết nối TCP xuất hiện lần đầu)
và so sánh với chỉ số stream mà extract_evidence.py dùng."""
import struct, sys
sys.path.insert(0, '.')
from pcap_check import read_pcap, eth_ipv4_tcp

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'
frames = read_pcap(EVID + r'\control.pcap')

# --- Cách Wireshark: TCP stream index = thứ tự xuất hiện của connection (4-tuple đã khửa) ---
ws = {}          # key -> stream index
order = []
first_frame = {}
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    if 6633 not in (sp, dp): continue
    key = tuple(sorted(((src, sp), (dst, dp))))
    if key not in ws:
        ws[key] = len(ws)
        order.append(key)
        first_frame[key] = idx
        # client port = cổng khác 6633
        client = dp if sp == 6633 else sp

# --- Cách extract_evidence.py: key = sorted(endpoints) theo (ip, port) ---
ex = {}
ex_order = []
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    if 6633 not in (sp, dp): continue
    key = tuple(sorted(((src, sp), (dst, dp))))
    if key not in ex:
        ex[key] = len(ex)
        ex_order.append(key)

# map switch -> port (từ FEATURES_REPLY)
port2dpid = {}
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    for i in range(0, len(payload) - 8):
        ver, mt, ln, xid = struct.unpack_from('!BBHI', payload, i)
        if ver == 1 and mt == 6 and ln >= 24:
            port2dpid[sp] = payload[i+8:i+16].hex()
            break

print('%-6s %-6s %-10s %-8s %-12s' % ('port', 'DPID', 'ws_stream', 'ex_stream', 'frame đầu'))
for key in ws:
    port = key[0][1] if key[0][1] != 6633 else key[1][1]
    dpid = port2dpid.get(port, '?')
    print('%-6d %-6s %-10d %-8d %-12d' % (port, dpid[-2:], ws[key], ex[key], first_frame[key]))

print()
print('Kết luận:')
for key in ws:
    port = key[0][1] if key[0][1] != 6633 else key[1][1]
    dpid = port2dpid.get(port, '?')
    if dpid != '?':
        print('  switch s%s (client port %d): wireshark_stream=%d  extractor_stream=%d  %s'
              % (dpid[-1], port, ws[key], ex[key],
                 'GIỐNG' if ws[key] == ex[key] else 'KHÁC'))
