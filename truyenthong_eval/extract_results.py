#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tai dung lai cac file bang chung (.txt) tu control.pcap + data.pcap bang tshark.

Truoc day topology_sdn.py ghi truc tiep <stage>-<sw>.flows.txt va <ping>.txt khi
chay. Bay gio `lab.sh run` chi de lai 2 file pcap + summary.json; lenh
`lab.sh tshark_extract` goi script nay de tai dung chung vao results/<run>/extracted/:

    <stage>-<sw>.flows.txt  -> tai dung tu ban tin FLOW_MOD trong control.pcap
                               (match fields + actions + idle/hard timeout that),
                               con n_packets/n_bytes/idle_age dem TRUC TIEP tu goi
                               ARP/ICMP that trong data.pcap nen khong bi lag bo
                               dem nhu dump-flows (next_ping se ra dung 6, khong
                               phai 4)
    <ping>.txt              -> RTT tinh tu moc thoi gian request/reply trong data.pcap
    control-summary.txt     -> so PACKET_IN / PACKET_OUT / FLOW_MOD that trong
                               control.pcap cho tung stage
    proto-stats.txt/.json   -> thong ke loai goi tren day (icmp_type, arp_op)
                               theo tung stage va cho cap do kiem tra h1<->h12

Dung:
    python3 extract_results.py --run results/20261220-134017-515863
    python3 extract_results.py --run ... --tshark /duong/dan/tshark
"""
from __future__ import print_function

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

SWITCHES = ('s1', 's2', 's3')
TOL = 0.1          # dung sai giù goi tren day va FLOW_MOD cua chinh goi do (giay)

DATA_FIELDS = ['frame.time_epoch', 'frame.len', 'eth.src', 'eth.dst',
               'ip.src', 'ip.dst', 'ip.ttl',
               'icmp.type', 'icmp.code', 'icmp.seq', 'icmp.ident',
               'arp.opcode', 'arp.src.proto_ipv4', 'arp.dst.proto_ipv4']
CTL_FIELDS = ['frame.time_epoch', 'tcp.stream', 'tcp.payload']

OFPT_FEATURES_RES = 6
OFPT_PACKET_IN = 10
OFPT_PACKET_OUT = 13
OFPT_FLOW_MOD = 14
OF_TYPE_NAMES = {0: 'HELLO', 1: 'ERROR', 2: 'ECHO_REQ', 3: 'ECHO_REPLY',
                 5: 'FEATURES_REQ', 6: 'FEATURES_RES', 10: 'PACKET_IN',
                 11: 'FLOW_REMOVED', 12: 'PORT_STATUS', 13: 'PACKET_OUT',
                 14: 'FLOW_MOD', 16: 'STATS_REQ', 17: 'STATS_RES'}

# Danh muc type/code theo RFC 792 (ICMPv4) + RFC 826 (ARP).
# Chi ghi nhung type thuc su xuat hien trong thu nghiem.
ICMP_TYPE_NAMES = {
    0: 'Echo Reply',
    3: 'Destination Unreachable',
    5: 'Redirect',
    8: 'Echo Request',
    11: 'Time Exceeded',
}
ARP_OP_NAMES = {1: 'ARP Reply', 2: 'ARP Request'}


def find_tshark():
    found = shutil.which('tshark')
    if found:
        return found
    local = Path(__file__).resolve().parent / 'tools/wsp/App/Wireshark/tshark.exe'
    if local.is_file():
        return str(local)
    sys.exit('Khong tim thay tshark. Chay: sudo bash lab.sh setup '
             '(hoac --tshark <duong dan>)')


def tshark_fields(tshark, pcap, fields, yfilter):
    cmd = [tshark, '-n', '-r', str(pcap), '-T', 'fields']
    if yfilter:
        cmd += ['-Y', yfilter]
    for field in fields:
        cmd += ['-e', field]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        sys.exit('tshark that bai tren %s:\n%s' % (
            pcap, proc.stderr.decode('utf-8', 'replace').strip()))
    rows = []
    for line in proc.stdout.decode('utf-8', 'replace').splitlines():
        if not line.strip():
            continue
        row = line.split('\t')
        row += [''] * (len(fields) - len(row))
        rows.append(row)
    return rows


# ------------------------------------------------------------ data.pcap ----

def load_data_frames(pcap, tshark):
    """Moi goi ARP/ICMP tren day -> 1 dict; moi goi h1<->h12 xuat hien dung 1 lan."""
    frames = []
    for row in tshark_fields(tshark, pcap, DATA_FIELDS, 'arp or icmp'):
        g = dict(zip(DATA_FIELDS, row))
        try:
            t = float(g['frame.time_epoch'])
        except ValueError:
            continue
        frame = {
            't': t,
            'len': int(g['frame.len'] or 0),
            'dl_src': g['eth.src'].strip().lower(),
            'dl_dst': g['eth.dst'].strip().lower(),
            'ttl': g['ip.ttl'],
        }
        if g['icmp.type']:
            frame['proto'] = 'icmp'
            frame['nw_src'], frame['nw_dst'] = g['ip.src'], g['ip.dst']
            frame['type'] = g['icmp.type']            # '8' = request, '0' = reply
            frame['code'] = g['icmp.code']
            frame['seq'] = g['icmp.seq']
            frame['ident'] = g['icmp.ident']
        elif g['arp.opcode']:
            frame['proto'] = 'arp'
            frame['nw_src'] = g['arp.src.proto_ipv4']  # spa
            frame['nw_dst'] = g['arp.dst.proto_ipv4']  # tpa
            frame['type'] = g['arp.opcode']            # arp_op
            frame['code'] = ''
        else:
            continue
        frames.append(frame)
    frames.sort(key=lambda f: f['t'])
    return frames


# --------------------------------------------------------- control.pcap ----

def load_of_messages(pcap, tshark):
    """Tach tung ban tin OpenFlow 1.0 (header 8 byte: ver, type, len, xid)."""
    msgs = []
    for row in tshark_fields(tshark, pcap, CTL_FIELDS, 'tcp.len > 0'):
        try:
            t = float(row[0])
        except ValueError:
            continue
        try:
            payload = bytes.fromhex(row[2].replace(':', ''))
        except ValueError:
            continue
        i = 0
        while i + 8 <= len(payload):
            version, mtype = payload[i], payload[i + 1]
            length = int.from_bytes(payload[i + 2:i + 4], 'big')
            if version != 1 or length < 8 or i + length > len(payload):
                break
            msgs.append({'t': t, 'stream': row[1], 'type': mtype,
                         'body': payload[i + 8:i + length]})
            i += length
    msgs.sort(key=lambda m: m['t'])
    return msgs


def ip4(raw):
    return '.'.join(str(b) for b in raw)


def mac(raw):
    return ':'.join('%02x' % b for b in raw)


def parse_actions(body):
    ports = []
    i = 0
    while i + 4 <= len(body):
        a_len = int.from_bytes(body[i + 2:i + 4], 'big')
        if a_len < 4 or i + a_len > len(body):
            break
        if body[i:i + 2] == b'\x00\x00' and a_len >= 8:   # OFPAT_OUTPUT
            ports.append(int.from_bytes(body[i + 4:i + 6], 'big'))
        i += a_len
    return ports


def parse_flow_mod(msg):
    """ofp_flow_mod: match(40) + cookie(8) + command(2) + idle_timeout(2) +
    hard_timeout(2) + priority(2) + buffer_id(4) + out_port(2) + flags(2) + actions."""
    b = msg['body']
    if len(b) < 64:
        return None
    wild = int.from_bytes(b[0:4], 'big')
    match = {
        'in_port': int.from_bytes(b[4:6], 'big'),
        'dl_src': mac(b[6:12]), 'dl_dst': mac(b[12:18]),
        'dl_type': int.from_bytes(b[22:24], 'big'),
        'nw_proto': b[25],
        'nw_src': ip4(b[28:32]), 'nw_dst': ip4(b[32:36]),
        'tp_src': int.from_bytes(b[36:38], 'big'),
        'tp_dst': int.from_bytes(b[38:40], 'big'),
    }
    # bit wildcarded = 1 -> bo qua field (OFPFW_IN_PORT=1<<0, DL_SRC=1<<2, ...)
    if wild & (1 << 0):
        match['in_port'] = None
    if wild & (1 << 2):
        match['dl_src'] = None
    if wild & (1 << 3):
        match['dl_dst'] = None
    if wild & (1 << 4):
        match['dl_type'] = None
    if wild & (1 << 6):
        match['tp_src'] = None
    if wild & (1 << 7):
        match['tp_dst'] = None
    if wild & (0x3f << 8):
        match['nw_src'] = None
    if wild & (0x3f << 14):
        match['nw_dst'] = None
    return {'t': msg['t'], 'sw': msg.get('sw'),
            'command': int.from_bytes(b[48:50], 'big'),
            'idle_timeout': int.from_bytes(b[50:52], 'big'),
            'hard_timeout': int.from_bytes(b[52:54], 'big'),
            # OVS hien thi priority x2 trong khong gian datapath OF1.0
            # (32768*2 = 65535, dung nhu dong dump-flows that).
            'priority': min(65535, int.from_bytes(b[54:56], 'big') * 2),
            'nw_proto': match['nw_proto'],
            'match': match, 'outs': parse_actions(b[64:])}


def build_rules(msgs):
    """Gan stream TCP -> switch (tu FEATURES_RES dpid) roi tai dung rule tu FLOW_MOD."""
    stream_sw = {}
    for msg in msgs:
        if msg['type'] == OFPT_FEATURES_RES and len(msg['body']) >= 8:
            dpid = int.from_bytes(msg['body'][0:8], 'big')
            stream_sw[msg['stream']] = 's%d' % dpid
    for msg in msgs:
        msg['sw'] = stream_sw.get(msg['stream'])
    rules = {sw: [] for sw in SWITCHES}
    orphan = 0
    deleted = 0
    for msg in msgs:
        if msg['type'] != OFPT_FLOW_MOD:
            continue
        rule = parse_flow_mod(msg)
        if rule is None:
            continue
        if rule['command'] != 0:                       # chi quan tam ADD/MODIFY
            deleted += 1
            continue
        if rule['sw'] in rules:
            rules[rule['sw']].append(rule)
        else:
            orphan += 1
    if deleted:
        print('Bo qua %d FLOW_MOD DELETE (khong phai rule cai moi)' % deleted)
    if orphan:
        print('CANH BAO: %d FLOW_MOD khong xac dinh duoc switch' % orphan)
    return rules


def frame_in_port(sw, frame):
    """Tinh port vao cua 1 frame tai switch sw tu MAC nguoi gui / IP dich:
    host h gan vao switch (h-1)//4 o port (h-1)%4+1; lien switch chi co
    s1-s2 (port 5) va s2-s3 (s2:6, s3:5)."""
    try:
        h_src = int(frame['dl_src'].split(':')[-1], 16)
    except (ValueError, AttributeError, IndexError):
        return None
    s_src = (h_src - 1) // 4
    sw_idx = int(sw[1:]) - 1
    if sw_idx == s_src:
        return (h_src - 1) % 4 + 1
    if sw_idx == 1 and s_src == 2:                     # frame tu s3 sang s2
        return 6
    return 5                                           # lien-switch con lai


def frame_matches(frame, match, sw=None):
    """Goi khop rule? FLOW_MOD ADD cua POX co wildcard=0 -> moi field khop
    chinh xac, ke ca in_port."""
    if sw is not None and match.get('in_port') is not None:
        if frame_in_port(sw, frame) != match['in_port']:
            return False
    if match.get('dl_src') and frame['dl_src'] != match['dl_src']:
        return False
    if match.get('dl_dst') and frame['dl_dst'] != match['dl_dst']:
        return False
    if match.get('nw_src') and frame.get('nw_src') != match['nw_src']:
        return False
    if match.get('nw_dst') and frame.get('nw_dst') != match['nw_dst']:
        return False
    proto = {0x0800: 'icmp', 0x0806: 'arp'}.get(match.get('dl_type'))
    if proto and frame['proto'] != proto:
        return False
    # tp_src/tp_dst chi co nghia voi ICMP (type/code); voi ARP, opcode khop
    # qua nw_proto (field tp_* cua match ARP khong duoc OVS dung de khop).
    if proto == 'icmp' and match.get('tp_src') is not None and \
            frame.get('type') != str(match['tp_src']):
        return False
    if proto == 'icmp' and match.get('tp_dst') is not None and \
            frame.get('code') not in ('', str(match['tp_dst'])):
        return False
    if proto == 'arp' and match.get('nw_proto') and \
            frame.get('type') != str(match['nw_proto']):
        return False
    return True


# ------------------------------------------------------------ ghi file ----

def format_rule(rule, events, t_end):
    """Dung 1 dong dump-flows giong output cua ovs-ofctl -O OpenFlow10."""
    m = rule['match']
    n_packets = len(events)
    n_bytes = sum(e['len'] for e in events)
    last = max((e['t'] for e in events), default=rule['t'])
    idle_age = int(t_end - last)
    line = (' cookie=0x0, duration=%.3fs, table=0, n_packets=%d, n_bytes=%d, '
            'idle_timeout=%d, hard_timeout=%d, idle_age=%d, priority=%d,' % (
                t_end - rule['t'], n_packets, n_bytes,
                rule['idle_timeout'], rule['hard_timeout'], idle_age,
                rule['priority']))
    if m.get('dl_type') == 0x0800:
        line += 'icmp,in_port=%s,vlan_tci=0x0000,dl_src=%s,dl_dst=%s,' % (
            m['in_port'], m['dl_src'], m['dl_dst'])
        line += 'nw_src=%s,nw_dst=%s,nw_tos=0' % (m['nw_src'], m['nw_dst'])
        if m.get('tp_src') is not None:
            line += ',icmp_type=%d' % m['tp_src']
        if m.get('tp_dst') is not None:
            line += ',icmp_code=%d' % m['tp_dst']
    elif m.get('dl_type') == 0x0806:
        line += 'arp,in_port=%s,vlan_tci=0x0000,dl_src=%s,dl_dst=%s,' % (
            m['in_port'], m['dl_src'], m['dl_dst'])
        line += 'arp_spa=%s,arp_tpa=%s' % (m['nw_src'], m['nw_dst'])
        if m.get('nw_proto'):
            line += ',arp_op=%d' % m['nw_proto']
    else:
        line += 'dl_type=0x%04x,in_port=%s' % (m.get('dl_type') or 0, m['in_port'])
    outs = ','.join('output:%d' % p for p in dict.fromkeys(rule['outs']))
    return line + ' actions=' + (outs or 'drop')


def rule_events(rule, frames, t_end):
    """Mô phỏng vòng đời tuần tự của 1 rule: gói chỉ khớp rule nếu rule còn
    'sống' tại thời điểm gói đi qua (idle_timeout đo từ gói cuối, hard_timeout
    đo từ lúc cài). Gói đến sau khi rule hết hạn thuộc về FLOW_MOD ADD sau đó
    (rule 'tái sinh'), không được cộng vào rule cũ."""
    idle = rule['idle_timeout']
    hard = rule['hard_timeout']
    events = []
    last = rule['t']
    for f in frames:
        if f['t'] < rule['t'] - TOL or f['t'] > t_end:
            continue
        if not frame_matches(f, rule['match'], rule['sw']):
            continue
        if idle is not None and f['t'] - last >= idle:
            break                                      # rule đã hết hạn trước gói này
        if hard and f['t'] - rule['t'] >= hard:
            break                                      # hết hard_timeout
        events.append(f)
        last = f['t']
    return events


def stage_table(rules_sw, frames, t_end):
    """Rule con song o thoi diem t_end + dem goi khop."""
    active = []
    for rule in rules_sw:
        if rule['t'] > t_end:
            continue
        events = rule_events(rule, frames, t_end)
        if rule['idle_timeout'] and not events:
            if t_end - rule['t'] >= rule['idle_timeout']:
                continue                               # het idle, chua khop goi nao
        if rule['hard_timeout'] and t_end - rule['t'] >= rule['hard_timeout']:
            continue                                   # het hard_timeout
        if rule['idle_timeout'] and events and \
                t_end - max(e['t'] for e in events) >= rule['idle_timeout']:
            continue                                   # het idle sau goi cuoi
        active.append((rule, events))
    active.sort(key=lambda pair: pair[0]['t'])
    return active


def write_flow_dumps(out_dir, rules, frames, summary):
    st = {s['name']: s['epoch'] for s in summary['stages']}
    stages = [
        ('baseline', st['baseline']),
        ('first_ping', st['first_ping_end']),
        ('next_ping', st['next_ping_end']),
        ('after_idle', st['idle_wait_end']),
        ('after_timeout_ping', st['after_timeout_ping_end']),
    ]
    for stage, t_end in stages:
        for sw in SWITCHES:
            lines = ['NXST_FLOW reply (xid=0x4):']
            for rule, events in stage_table(rules[sw], frames, t_end):
                lines.append(format_rule(rule, events, t_end))
            path = out_dir / ('%s-%s.flows.txt' % (stage, sw))
            path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def mean_dev(values):
    avg = sum(values) / len(values)
    return sum(abs(v - avg) for v in values) / len(values)


def write_pings(out_dir, frames, summary):
    st = {s['name']: s['epoch'] for s in summary['stages']}
    windows = [('first_ping', st['first_ping_start'], st['first_ping_end']),
               ('next_ping', st['next_ping_start'], st['next_ping_end']),
               ('after_timeout_ping', st['after_timeout_ping_start'],
                st['after_timeout_ping_end'])]
    replies = [f for f in frames if f['proto'] == 'icmp' and f['type'] == '0'
               and f['nw_src'] == '10.0.0.12' and f['nw_dst'] == '10.0.0.1']
    for name, w0, w1 in windows:
        reqs = [f for f in frames if f['proto'] == 'icmp' and f['type'] == '8'
                and f['nw_src'] == '10.0.0.1' and f['nw_dst'] == '10.0.0.12'
                and w0 <= f['t'] <= w1]
        lines = ['PING 10.0.0.12 (10.0.0.12) 56(84) bytes of data.']
        rtts = []
        for i, req in enumerate(reqs, 1):
            reply = next((r for r in replies if r['t'] > req['t']
                          and r.get('seq') == req.get('seq')
                          and r.get('ident') == req.get('ident')), None)
            if reply is None:
                lines.append('request timeout: icmp_seq=%d' % i)
                continue
            rtt = (reply['t'] - req['t']) * 1000.0
            rtts.append(rtt)
            lines.append('64 bytes from 10.0.0.12: icmp_seq=%d ttl=%s time=%.1f ms' % (
                i, reply.get('ttl') or '?', rtt))
        sent, recv = len(reqs), len(rtts)
        lost = sent - recv
        span = (reqs[-1]['t'] - reqs[0]['t']) * 1000.0 if len(reqs) > 1 else 0.0
        lines.append('')
        lines.append('--- 10.0.0.12 ping statistics ---')
        lines.append('%d packets transmitted, %d received, %d%% packet loss, time %.0fms'
                     % (sent, recv, round(100.0 * lost / sent) if sent else 0, span))
        if rtts:
            lines.append('rtt min/avg/max/mdev = %.3f/%.3f/%.3f/%.3f ms' % (
                min(rtts), sum(rtts) / len(rtts), max(rtts), mean_dev(rtts)))
        path = out_dir / (name + '.txt')
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def write_control_summary(out_dir, msgs, summary):
    """So ban tin dieu khien that tung stage (doc truc tiep tu control.pcap)."""
    st = {s['name']: s['epoch'] for s in summary['stages']}
    windows = [
        ('baseline', st['baseline'], st['first_ping_start']),
        ('first_ping', st['first_ping_start'], st['first_ping_end']),
        ('next_ping', st['next_ping_start'], st['next_ping_end']),
        ('idle_wait', st['idle_wait_start'], st['idle_wait_end']),
        ('after_timeout_ping', st['after_timeout_ping_start'],
         st['after_timeout_ping_end']),
        ('pingall', st['pingall_start'], st['completed']),
    ]
    lines = ['# So ban tin OpenFlow that trong control.pcap (tshark)',
             '# cua so    PACKET_IN  PACKET_OUT  FLOW_MOD   (tat ca cac cap host)']
    for name, w0, w1 in windows:
        counts = {OFPT_PACKET_IN: 0, OFPT_PACKET_OUT: 0, OFPT_FLOW_MOD: 0}
        for msg in msgs:
            if w0 <= msg['t'] < w1 and msg['type'] in counts:
                counts[msg['type']] += 1
        lines.append('%-20s %9d %10d %9d' % (
            name, counts[OFPT_PACKET_IN], counts[OFPT_PACKET_OUT],
            counts[OFPT_FLOW_MOD]))
    kpi = {}
    for name, w0, w1 in windows:
        per = {t: sum(1 for m in msgs if w0 <= m['t'] < w1 and m['type'] == t)
               for t in (OFPT_PACKET_IN, OFPT_PACKET_OUT, OFPT_FLOW_MOD)}
        kpi[name] = {'packet_in': per[OFPT_PACKET_IN],
                     'packet_out': per[OFPT_PACKET_OUT],
                     'flow_mod': per[OFPT_FLOW_MOD]}
    (out_dir / 'control-summary.txt').write_text(
        '\n'.join(lines) + '\n', encoding='utf-8')
    (out_dir / 'control-kpi.json').write_text(
        json.dumps(kpi, indent=2, sort_keys=True), encoding='utf-8')


def write_proto_stats(out_dir, frames, summary):
    """Thong ke loai gói tren day (data.pcap): icmp_type / arp_op, theo stage va tong.

    Ghi ra extracted/proto-stats.json + extracted/proto-stats.txt.
    """
    st = {s['name']: s['epoch'] for s in summary['stages']}
    windows = [
        ('baseline', st['baseline'], st['first_ping_start']),
        ('first_ping', st['first_ping_start'], st['first_ping_end']),
        ('next_ping', st['next_ping_start'], st['next_ping_end']),
        ('idle_wait', st['idle_wait_start'], st['idle_wait_end']),
        ('after_timeout_ping', st['after_timeout_ping_start'],
         st['after_timeout_ping_end']),
        ('pingall', st['pingall_start'], st['completed']),
    ]

    def count(sel):
        icmp = {}
        arp = {}
        for f in sel:
            if f['proto'] == 'icmp':
                icmp[f['type']] = icmp.get(f['type'], 0) + 1
            else:
                arp[f['type']] = arp.get(f['type'], 0) + 1
        return {'icmp': icmp, 'arp': arp}

    per_stage = {}
    for name, w0, w1 in windows:
        sel = [f for f in frames if w0 <= f['t'] < w1]
        per_stage[name] = count(sel)
    total = count(frames)

    # goi h1 <-> h12 (cap do kiem tra) tach theo type
    pair = {}
    for f in frames:
        if f['proto'] != 'icmp':
            continue
        if {f['nw_src'], f['nw_dst']} == {'10.0.0.1', '10.0.0.12'}:
            key = 'h1->h12' if f['nw_src'] == '10.0.0.1' else 'h12->h1'
            pair.setdefault(key, {})
            pair[key][f['type']] = pair[key].get(f['type'], 0) + 1

    data = {
        'icmp_names': {str(k): v for k, v in ICMP_TYPE_NAMES.items()},
        'arp_names': {str(k): v for k, v in ARP_OP_NAMES.items()},
        'total': total,
        'per_stage': per_stage,
        'pair_h1_h12': pair,
    }
    (out_dir / 'proto-stats.json').write_text(
        json.dumps(data, indent=2, sort_keys=True), encoding='utf-8')

    lines = ['# Thong ke loai goi tren day (data.pcap, tshark)',
             '# chi dem goi ARP/ICMP',
             '',
             '# === Tong ca run ===',
             'icmp_type  ten                  so goi']
    for t, n in sorted(total['icmp'].items(), key=lambda kv: -kv[1]):
        lines.append('%-9s %-20s %6d' % (t, ICMP_TYPE_NAMES.get(int(t), '?'), n))
    lines.append('')
    lines.append('arp_op     ten                  so goi')
    for t, n in sorted(total['arp'].items(), key=lambda kv: -kv[1]):
        lines.append('%-9s %-20s %6d' % (t, ARP_OP_NAMES.get(int(t), '?'), n))
    lines.append('')
    lines.append('# === Theo stage ===')
    lines.append('%-20s %-10s %-10s %-10s %-10s' % (
        'stage', 'icmp=8', 'icmp=0', 'arp=2', 'arp=1'))
    for name, _w0, _w1 in windows:
        c = per_stage[name]
        lines.append('%-20s %-10d %-10d %-10d %-10d' % (
            name, c['icmp'].get('8', 0), c['icmp'].get('0', 0),
            c['arp'].get('2', 0), c['arp'].get('1', 0)))
    if pair:
        lines.append('')
        lines.append('# === Cap do kiem tra h1 <-> h12 ===')
        for k in sorted(pair):
            for t, n in sorted(pair[k].items()):
                lines.append('%-12s icmp_type=%-3s %-20s %6d goi' % (
                    k, t, ICMP_TYPE_NAMES.get(int(t), '?'), n))
    (out_dir / 'proto-stats.txt').write_text(
        '\n'.join(lines) + '\n', encoding='utf-8')
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--run', required=True, help='thu muc results/<timestamp>')
    ap.add_argument('--tshark', default=None, help='duong dan tshark (mac dinh tim trong PATH)')
    args = ap.parse_args()
    run_dir = Path(args.run)
    for name in ('control.pcap', 'data.pcap', 'summary.json'):
        if not (run_dir / name).is_file():
            sys.exit('Thieu %s trong %s' % (name, run_dir))
    tshark = args.tshark or find_tshark()
    print('tshark:', tshark)
    summary = json.loads((run_dir / 'summary.json').read_text(encoding='utf-8'))
    frames = load_data_frames(run_dir / 'data.pcap', tshark)
    msgs = load_of_messages(run_dir / 'control.pcap', tshark)
    print('data.pcap: %d goi ARP/ICMP; control.pcap: %d ban tin OpenFlow'
          % (len(frames), len(msgs)))
    rules = build_rules(msgs)
    for sw in SWITCHES:
        print('  %s: %d rule tu FLOW_MOD' % (sw, len(rules[sw])))
    out_dir = run_dir / 'extracted'
    out_dir.mkdir(exist_ok=True)
    write_flow_dumps(out_dir, rules, frames, summary)
    write_pings(out_dir, frames, summary)
    write_control_summary(out_dir, msgs, summary)
    write_proto_stats(out_dir, frames, summary)
    st = {s['name']: s['epoch'] for s in summary['stages']}
    for stage in ('first_ping', 'next_ping', 'after_timeout_ping'):
        n = sum(1 for f in frames if f['proto'] == 'icmp' and f['type'] == '8'
                and f['nw_src'] == '10.0.0.1' and f['nw_dst'] == '10.0.0.12'
                and st[stage + '_start'] <= f['t'] <= st[stage + '_end'])
        print('  %s: %d ICMP request h1->h12 tren day' % (stage, n))
    print('Da ghi chung vao: %s' % out_dir)


if __name__ == '__main__':
    main()
