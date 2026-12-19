# -*- coding: utf-8 -*-
"""Đọc PCAP thô, tách Ethernet/IPv4/TCP, ghép stream, tách bản tin OpenFlow.
Dùng để kiểm chứng độc lập các con số trong báo cáo."""
import struct, sys, collections

def read_pcap(path):
    d = open(path, 'rb').read()
    magic = d[:4]
    if magic == b'\xd4\xc3\xb2\xa1': endi = '<'
    elif magic == b'\xa1\xb2\xc3\xd4': endi = '>'
    else: raise ValueError('magic %r' % magic)
    nano = False
    if magic in (b'\x4d\x3c\xb2\xa1', b'\xa1\xb2\x3c\x4d'): nano = True
    vmaj, vmin, tz, sig, snap, link = struct.unpack(endi+'HHiIII', d[4:24])
    off = 24
    frames = []
    while off + 16 <= len(d):
        ts, tus, incl, orig = struct.unpack(endi+'IIII', d[off:off+16])
        off += 16
        data = d[off:off+incl]
        off += incl
        frames.append((ts, tus, data))
    return frames

def eth_ipv4_tcp(frame):
    """-> (ip_src, ip_dst, sport, dport, payload, l4proto) hoặc None"""
    if len(frame) < 14: return None
    ethertype = struct.unpack('!H', frame[12:14])[0]
    off = 14
    while ethertype in (0x8100, 0x88a8):  # VLAN
        if len(frame) < off+4: return None
        ethertype = struct.unpack('!H', frame[off+2:off+4])[0]
        off += 4
    if ethertype != 0x0800: return None
    if len(frame) < off+20: return None
    ihl = (frame[off] & 0x0f) * 4
    if ihl < 20: return None
    total = struct.unpack('!H', frame[off+2:off+4])[0]
    proto = frame[off+9]
    src = '.'.join(str(b) for b in frame[off+12:off+16])
    dst = '.'.join(str(b) for b in frame[off+16:off+20])
    l4 = off + ihl
    end = off + total
    if end > len(frame): end = len(frame)
    if proto != 6: return (src, dst, None, None, frame[l4:end], proto)
    if len(frame) < l4+20: return None
    sport, dport = struct.unpack('!HH', frame[l4:l4+4])
    doff = (frame[l4+12] >> 4) * 4
    payload = frame[l4+doff:end]
    return (src, dst, sport, dport, payload, proto)

OF_TYPES = {0:'HELLO',1:'ERROR',2:'ECHO_REQUEST',3:'ECHO_REPLY',4:'VENDOR',
 5:'FEATURES_REQUEST',6:'FEATURES_REPLY',7:'GET_CONFIG_REQUEST',8:'GET_CONFIG_REPLY',
 9:'SET_CONFIG',10:'PACKET_IN',11:'FLOW_REMOVED',12:'PORT_STATUS',13:'PACKET_OUT',
 14:'FLOW_MOD',15:'PORT_MOD',16:'STATS_REQUEST',17:'STATS_REPLY',18:'BARRIER_REQUEST',
 19:'BARRIER_REPLY',20:'QUEUE_GET_CONFIG_REQUEST',21:'QUEUE_GET_CONFIG_REPLY'}

def parse_openflow(payload):
    """-> list of (type, xid, body_offset, body_len)"""
    out = []
    i = 0
    while i + 8 <= len(payload):
        ver, mtype, length, xid = struct.unpack('!BBHI', payload[i:i+8])
        if ver != 1: break
        if length < 8: break
        out.append((mtype, xid, i+8, length-8, i))
        i += length
    return out

if __name__ == '__main__':
    path = sys.argv[1]
    frames = read_pcap(path)
    print('Tổng frame (tính từ 1):', len(frames))
    # stream identification
    streams = {}
    order = []
    tcp_frames = 0
    of_msgs = 0
    bytype = collections.Counter()
    feat = []
    firsts = {}
    for idx, (ts, tus, raw) in enumerate(frames, 1):
        p = eth_ipv4_tcp(raw)
        if not p: continue
        src, dst, sp, dp, payload, proto = p
        if proto != 6 or sp is None: continue
        tcp_frames += 1
        key = (src, sp, dst, dp)
        if key not in streams:
            streams[key] = len(streams)
            order.append(key)
        s = streams[key]
        for (mtype, xid, bo, bl, off) in parse_openflow(payload):
            of_msgs += 1
            bytype[OF_TYPES.get(mtype, mtype)] += 1
            if mtype == 6:  # FEATURES_REPLY
                b = off+8  # body start
                dpid = payload[b:b+8]
                n_buffers = struct.unpack('!I', payload[b+8:b+12])[0]
                n_tables, n_actions, n_ports = payload[b+12], payload[b+13], payload[b+14]
                feat.append((s, idx, dpid.hex(), n_buffers, n_tables, n_actions, n_ports))
            if (s, mtype) not in firsts:
                firsts[(s, mtype)] = idx
    print('Frame TCP:', tcp_frames, ' Bản tin OpenFlow:', of_msgs)
    print('\nStream (theo thứ tự xuất hiện):')
    for i, k in enumerate(order):
        print('  stream %d: %s:%d -> %s:%d' % (i, k[0], k[1], k[2], k[3]))
    print('\nFEATURES_REPLY:')
    for s, idx, dpid, nb, nt, na, npo in feat:
        print('  stream %d, frame %d, dpid=%s, n_buffers=%d, n_tables=%d, n_actions=%d, n_ports=%d'
              % (s, idx, dpid, nb, nt, na, npo))
    print('\nĐếm bản tin theo loại:')
    for k, v in sorted(bytype.items(), key=lambda x: -x[1]):
        print('  %-24s %d' % (k, v))
    print('\nFrame đầu tiên của mỗi (stream, loại):')
    for (s, mt), idx in sorted(firsts.items()):
        print('  stream %d %-24s frame %d' % (s, OF_TYPES.get(mt, mt), idx))
