# -*- coding: utf-8 -*-
"""Hexdump thô frame đầu của data.pcap để xác định sự thật về địa chỉ hợp lệ."""
import struct, sys, datetime
sys.path.insert(0, '.')
from pcap_check import read_pcap

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'

for name in ('data.pcap', 'control.pcap'):
    d = open(EVID + '\\' + name, 'rb').read()
    print('===', name, 'magic', d[:4].hex(), 'len', len(d))
    if d[:4] in (b'\x4d\x3c\xb2\xa1', b'\xa1\xb2\x3c\x4d'):
        print('   -> độ phân giải NANOSECOND')
    elif d[:4] in (b'\x4d\x3c\x2b\x2a', b'\x2a\x2b\x3c\x4d'):
        print('   -> độ phân giải NANOSECOND (magic 2)')
    else:
        print('   -> độ phân giải MICROSECOND')

frames = read_pcap(EVID + r'\data.pcap')
for i in (0, 1, 2, 3):
    ts, tus, raw = frames[i]
    dt = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc) + datetime.timedelta(hours=7)
    print()
    print('frame %d  ts=%d tus=%d  (%s.%06d)' % (i+1, ts, tus, dt.strftime('%H:%M:%S'), dt.microsecond))
    print('  eth dst=%s src=%s type=0x%04x' % (raw[0:6].hex(':'), raw[6:12].hex(':'), struct.unpack('!H', raw[12:14])[0]))
    print('  arp raw[14:42] =', raw[14:42].hex())
    print('  htype=0x%04x ptype=0x%04x hlen=%d plen=%d oper=%d' % (
        struct.unpack('!H', raw[14:16])[0], struct.unpack('!H', raw[16:18])[0],
        raw[18], raw[19], struct.unpack('!H', raw[20:22])[0]))
    print('  sha=%s spa=%s tha=%s tpa=%s' % (
        raw[22:28].hex(':'), '.'.join(str(b) for b in raw[28:32]),
        raw[32:38].hex(':'), '.'.join(str(b) for b in raw[38:42])))
    print('  full hex:', raw.hex())
