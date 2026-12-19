# -*- coding: utf-8 -*-
import struct, sys
sys.path.insert(0, '.')
from pcap_check import read_pcap, eth_ipv4_tcp, parse_openflow

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'
frames = read_pcap(EVID + r'\control.pcap')
for idx, (ts, tus, raw) in enumerate(frames, 1):
    if idx not in (702, 721): continue
    p = eth_ipv4_tcp(raw)
    src, dst, sp, dp, payload, proto = p
    print('=== frame', idx, 'sp', sp, 'dp', dp, 'payload len', len(payload))
    print('payload hex:', payload.hex())
    print('header: ver=%d type=%d len=%d xid=0x%x' % struct.unpack('!BBHI', payload[0:8]))
    print('body hex:', payload[8:].hex())
