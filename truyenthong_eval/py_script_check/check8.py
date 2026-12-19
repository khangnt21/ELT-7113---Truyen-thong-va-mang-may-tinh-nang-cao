# -*- coding: utf-8 -*-
"""Hexdump thô FLOW_MOD frame 723 để xác minh trường priority trên dây."""
import struct, sys
sys.path.insert(0, '.')
from pcap_check import read_pcap, eth_ipv4_tcp, parse_openflow

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'
frames = read_pcap(EVID + r'\control.pcap')
for idx, (ts, tus, raw) in enumerate(frames, 1):
    if idx != 723: continue
    p = eth_ipv4_tcp(raw)
    src, dst, sp, dp, payload, proto = p
    print('frame 723 port %d -> %d' % (sp, dp))
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        print('  msg type=%d xid=0x%x bodylen=%d off=%d' % (mtype, xid, bl, off))
        if mtype != 14: continue
        body = payload[off+8:off+8+bl]
        print('  body hex:', body.hex())
        cookie, cmd, idle, hard, prio, buf, out, flags = struct.unpack('!QHHHHLHH', body[40:64])
        print('  cookie=%d command=%d idle=%d hard=%d PRIORITY=%d buffer=0x%x out_port=%d flags=%d'
              % (cookie, cmd, idle, hard, prio, buf, out, flags))
        print('  match raw (40 byte):', body[0:40].hex())
        print('  actions:', body[64:].hex())
