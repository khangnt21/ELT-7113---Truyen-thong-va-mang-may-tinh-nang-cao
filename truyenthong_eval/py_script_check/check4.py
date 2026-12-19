# -*- coding: utf-8 -*-
"""Kiểm chứng data.pcap + đếm bản tin điều khiển ICMP theo từng lượt."""
import struct, sys, collections, datetime
sys.path.insert(0, '.')
from pcap_check import read_pcap, eth_ipv4_tcp, parse_openflow, OF_TYPES

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'

def tstr(ts, tus):
    dt = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc) + datetime.timedelta(hours=7)
    return dt.strftime('%H:%M:%S.') + '%06d' % (dt.microsecond + tus // 1000)

def eth_payload(raw):
    """-> (ethertype, payload_offset)"""
    et = struct.unpack('!H', raw[12:14])[0]
    off = 14
    while et in (0x8100, 0x88a8):
        et = struct.unpack('!H', raw[off+2:off+4])[0]; off += 4
    return et, off

def parse_arp(raw, off):
    op, sha, spa, tha, tpa = struct.unpack('!H', raw[off+6:off+8]), raw[off+8:off+14], raw[off+14:off+18], raw[off+18:off+24], raw[off+24:off+28]
    return op, sha.hex(':'), '.'.join(str(b) for b in spa), tha.hex(':'), '.'.join(str(b) for b in tpa)

def parse_icmp(raw, off):
    ihl = (raw[off] & 0x0f) * 4
    l4 = off + ihl
    tot = struct.unpack('!H', raw[off+2:off+4])[0]
    end = min(off + tot, len(raw))
    typ, code, chk, ident, seq = struct.unpack('!BBHHH', raw[l4:l4+8])
    src = '.'.join(str(b) for b in raw[off+12:off+16])
    dst = '.'.join(str(b) for b in raw[off+16:off+20])
    return typ, code, ident, seq, src, dst

print('=== data.pcap ===')
dframes = read_pcap(EVID + r'\data.pcap')
print('Tổng frame:', len(dframes))
for idx, (ts, tus, raw) in enumerate(dframes, 1):
    et, off = eth_payload(raw)
    if et == 0x0806:
        op, sha, spa, tha, tpa = parse_arp(raw, off)
        kind = 'ARP Request' if op == 1 else 'ARP Reply'
        print('  frame %d %s %-12s %s -> %s' % (idx, tstr(ts, tus), kind, spa, tpa))
    elif et == 0x0800:
        p = eth_ipv4_tcp(raw)
        if p and p[5] == 1:
            typ, code, ident, seq, src, dst = parse_icmp(raw, off)
            kind = {0:'ICMP Echo Reply', 8:'ICMP Echo Request'}.get(typ, 'ICMP type %d' % typ)
            print('  frame %d %s %-17s %s -> %s ident=%d seq=%d' % (idx, tstr(ts, tus), kind, src, dst, ident, seq))

print()
print('=== Đếm bản tin điều khiển ICMP h1<->h12 theo lượt (control.pcap) ===')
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

def is_icmp_h1_h12(body, mtype):
    """Kiểm tra payload bản tin có chứa ICMP giữa 10.0.0.1 và 10.0.0.12 không."""
    return b'10.0.0.1' in body and b'10.0.0.12' in body and (b'\x08\x00' in body or b'\x00\x08' in body)

WINDOWS = [
  ('Ping dau',  1797563516.774, 1797563516.811),
  ('Năm ping tiep', 1797563516.811, 1797563517.655),
  ('Chờ',      1797563517.655, 1797563529.704),
  ('Ping sau timeout', 1797563529.704, 1797563529.780),
  ('pingall',  1797563529.780, 1797563531.157),
]
counts = {w[0]: collections.Counter() for w in WINDOWS}
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        body = payload[off+8:off+8+bl]
        if not is_icmp_h1_h12(body, mtype): continue
        # tìm cửa sổ
        for name, a, b in WINDOWS:
            if a <= ts <= b:
                counts[name][OF_TYPES.get(mtype, mtype)] += 1
                break
for name, a, b in WINDOWS:
    c = counts[name]
    print('%-20s PACKET_IN=%d FLOW_MOD=%d PACKET_OUT=%d  (tất cả: %s)'
          % (name, c['PACKET_IN'], c['FLOW_MOD'], c['PACKET_OUT'], dict(c)))
