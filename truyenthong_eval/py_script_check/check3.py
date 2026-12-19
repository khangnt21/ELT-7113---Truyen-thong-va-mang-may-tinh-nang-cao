# -*- coding: utf-8 -*-
"""Kiểm chứng sâu: s2 events, ICMP control counts theo lượt, data.pcap timestamps."""
import struct, sys, collections, json, datetime
sys.path.insert(0, '.')
from pcap_check import read_pcap, eth_ipv4_tcp, parse_openflow, OF_TYPES

EVID = r'c:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval\latex\evidence'

def ts_str(ts, tus):
    dt = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc) + datetime.timedelta(hours=7)
    return dt.strftime('%H:%M:%S.') + '%06d' % (dt.microsecond)

frames = read_pcap(EVID + r'\control.pcap')
print('control.pcap: %d frame' % len(frames))

# --- map switch port -> dpid ---
port2dpid = {}
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        if mtype == 6:
            body = payload[off+8:off+8+24]
            port2dpid[sp] = body[:8].hex()
            nb = struct.unpack('!I', body[8:12])[0]
            nt, na, npo = body[12], body[13], body[14]
            caps = struct.unpack('!I', body[16:20])[0]
            print('FEATURES_REPLY frame %d port %d dpid=%s n_buffers=%d n_tables=%d n_actions=%d n_ports=%d caps=0x%x'
                  % (idx, sp, body[:8].hex(), nb, nt, na, npo, caps))

s2port = [k for k, v in port2dpid.items() if v.endswith('0002')][0]
print('s2 dùng cổng switch:', s2port)

# --- decode ofp_packet_in / ofp_flow_mod / ofp_packet_out ---
def dec_packet_in(body):
    in_port, reason = struct.unpack('!H B', body[0:3])
    buf = struct.unpack('!I', body[3:7])[0]
    return dict(in_port=in_port, reason=reason, buffer_id=buf)

MATCH_LEN = 40  # ofp_match fixed 40 bytes in OpenFlow 1.0

def dec_flow_mod(body):
    wc, in_port = struct.unpack('!LH', body[0:6])
    dl_src = body[6:12].hex()
    dl_dst = body[12:18].hex()
    dl_vlan, dl_vlan_pcp = struct.unpack('!HB', body[18:21])
    dl_type = struct.unpack('!H', body[22:24])[0]
    nw_tos, nw_proto = body[24], body[25]
    nw_src, nw_dst = struct.unpack('!LL', body[28:36])
    tp_src, tp_dst = struct.unpack('!HH', body[36:40])
    rest = body[MATCH_LEN:]
    cookie, cmd, idle, hard, prio, buf, out, flags = struct.unpack('!QHHHHLHH', rest[0:24])
    a = rest[24:]
    acts = []
    i = 0
    while i + 4 <= len(a):
        atype, alen = struct.unpack('!HH', a[i:i+4])
        if alen < 4: break
        if atype == 0 and alen >= 8:
            acts.append('output:%d' % struct.unpack('!H', a[i+4:i+6])[0])
        else:
            acts.append('type%d' % atype)
        i += alen
    return dict(command=cmd, idle=idle, hard=hard, priority=prio,
                buffer_id=hex(buf), out_port=out, actions=acts,
                match=dict(wc='0x%08x' % wc, in_port=in_port, dl_src=dl_src, dl_dst=dl_dst,
                           dl_type=hex(dl_type), nw_proto=nw_proto,
                           nw_src='.'.join(str(b) for b in nw_src.to_bytes(4,'big')),
                           nw_dst='.'.join(str(b) for b in nw_dst.to_bytes(4,'big')),
                           tp_src=tp_src, tp_dst=tp_dst))

def dec_packet_out(body):
    buf, in_port, actions = struct.unpack('!I H H', body[0:8])
    a = body[8:]
    acts = []
    i = 0
    while i + 4 <= len(a):
        atype, alen = struct.unpack('!HH', a[i:i+4])
        if alen < 4: break
        if atype == 0 and alen >= 8:
            port = struct.unpack('!H', a[i+4:i+6])[0]
            acts.append('output:%d' % port)
        elif atype == 0 and alen == 4:
            acts.append('DROP')
        else:
            acts.append('type%d' % atype)
        i += alen
    return dict(buffer_id=buf, in_port=in_port, actions=acts)

print()
print('=== Tất cả bản tin trên kết nối của s2 (port %d) ===' % s2port)
s2rows = []
for idx, (ts, tus, raw) in enumerate(frames, 1):
    p = eth_ipv4_tcp(raw)
    if not p: continue
    src, dst, sp, dp, payload, proto = p
    if proto != 6 or sp is None: continue
    if sp != s2port and dp != s2port: continue
    for (mtype, xid, bo, bl, off) in parse_openflow(payload):
        body = payload[off+8:off+8+bl]
        direction = 'S->C' if sp == s2port else 'C->S'
        extra = ''
        if mtype == 10:
            extra = str(dec_packet_in(body))
        elif mtype == 13:
            extra = str(dec_packet_out(body))
        elif mtype == 14:
            extra = str(dec_flow_mod(body))
        # chỉ in frame trong vùng lượt ping đầu
        if 690 <= idx <= 740 and mtype in (10, 13, 14, 18, 19):
            print('frame %d %s %-14s %s' % (idx, ts_str(ts, tus), OF_TYPES.get(mtype), extra))
