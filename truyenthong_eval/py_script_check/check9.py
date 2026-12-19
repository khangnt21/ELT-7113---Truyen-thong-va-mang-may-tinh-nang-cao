# -*- coding: utf-8 -*-
"""Xác minh PACKET_IN fields (in_port, reason, buffer_id) và hành động PACKET_OUT."""
import struct, sys, datetime
sys.path.insert(0, '.')
from pcap_check import read_pcap, eth_ipv4_tcp, parse_openflow, OF_TYPES

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'
frames = read_pcap(EVID + r'\control.pcap')

def tstr(ts):
    dt = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc) + datetime.timedelta(hours=7)
    return dt.strftime('%H:%M:%S.') + '%06d' % dt.microsecond

TARGETS = {702, 703, 711, 712, 721, 723, 733, 735, 880, 881, 892, 894}
for idx, (ts, tus, raw) in enumerate(frames, 1):
    if idx not in TARGETS: continue
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        body = payload[off+8:off+8+bl]
        d = 'S->C' if sp != 6633 else 'C->S'
        if mtype == 10:
            buf, total_len, in_port, reason, pad = struct.unpack('!LHHBB', body[0:10])
            print('frame %-4d %s PACKET_IN   in_port=%d reason=%d buffer_id=0x%x total_len=%d'
                  % (idx, d, in_port, reason, buf, total_len))
        elif mtype == 13:
            buf, in_port, alen = struct.unpack('!IHH', body[0:8])
            a = body[8:8+alen]
            acts = []
            i = 0
            while i + 4 <= len(a):
                at, al = struct.unpack('!HH', a[i:i+4])
                if al < 4: break
                if at == 0 and al >= 8:
                    acts.append('output:%d' % struct.unpack('!H', a[i+4:i+6])[0])
                else: acts.append('type%d' % at)
                i += al
            print('frame %-4d %s PACKET_OUT  in_port=%d buffer_id=0x%x actions=%s' % (idx, d, in_port, buf, acts))
        elif mtype == 14:
            cookie, cmd, idle, hard, prio, buf, out, flags = struct.unpack('!QHHHHLHH', body[40:64])
            a = body[64:]
            acts = []
            i = 0
            while i + 4 <= len(a):
                at, al = struct.unpack('!HH', a[i:i+4])
                if al < 4: break
                if at == 0 and al >= 8:
                    acts.append('output:%d' % struct.unpack('!H', a[i+4:i+6])[0])
                else: acts.append('type%d' % at)
                i += al
            dl_type = struct.unpack('!H', body[22:24])[0]
            nw_proto = body[25]
            print('frame %-4d %s FLOW_MOD    idle=%d hard=%d prio_wire=%d buf=0x%x in_port=%d actions=%s dl_type=0x%x nw_proto=%d'
                  % (idx, d, idle, hard, prio, buf, struct.unpack('!H', body[4:6])[0], acts, dl_type, nw_proto))
