# -*- coding: utf-8 -*-
"""Kiểm chứng chi tiết: s2 events, ICMP counts theo lượt, features raw."""
import struct, sys, collections, json
sys.path.insert(0, r'C:\Users\Khang\AppData\Local\Temp\tt_eval')
from pcap_check import read_pcap, eth_ipv4_tcp, parse_openflow, OF_TYPES

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong\latex\evidence'

frames = read_pcap(EVID + r'\control.pcap')

# --- 1. FEATURES_REPLY raw bytes ---
print('=== FEATURES_REPLY raw 24 byte body ===')
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        if mtype == 6:
            body = payload[off+8:off+8+24]
            print('frame %d dpid=%s rest=%s' % (idx, body[:8].hex(), body[8:].hex()))
            n_buffers, n_tables, n_actions, n_ports = struct.unpack('!IBBBB', body[8:13])
            print('   n_buffers=%d n_tables=%d n_actions=%d n_ports=%d' % (n_buffers, n_tables, n_actions, n_ports))
            caps = struct.unpack('!I', body[16:20])[0]
            print('   capabilities=0x%08x' % caps)

# --- 2. xác định switch theo cổng nguồn ---
print()
print('=== Mapping stream/cổng -> DPID ===')
port2dpid = {}
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        if mtype == 6:
            port2dpid[sp] = payload[off+8:off+16].hex()
for k, v in sorted(port2dpid.items()):
    print('  switch port %d -> DPID %s' % (k, v))
