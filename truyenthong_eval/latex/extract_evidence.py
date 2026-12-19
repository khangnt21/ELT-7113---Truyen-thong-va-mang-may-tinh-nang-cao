#!/usr/bin/env python3
"""Extract traceable report tables from the saved experiment (stdlib only)."""
import collections
import datetime as dt
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import shutil
import struct

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'results/20261218-101151-157387'
RAW = HERE / 'evidence'
GENERATED = HERE / 'generated'
TZ = dt.timezone(dt.timedelta(hours=7))
NAMES = {0: 'HELLO', 2: 'ECHO_REQUEST', 3: 'ECHO_REPLY',
         5: 'FEATURES_REQUEST', 6: 'FEATURES_REPLY', 9: 'SET_CONFIG',
         10: 'PACKET_IN', 12: 'PORT_STATUS', 13: 'PACKET_OUT',
         14: 'FLOW_MOD', 16: 'STATS_REQUEST', 17: 'STATS_REPLY',
         18: 'BARRIER_REQUEST', 19: 'BARRIER_REPLY'}


def tex(value):
    substitutions = {'\\': r'\textbackslash{}', '_': r'\_', '%': r'\%',
                     '&': r'\&', '#': r'\#', '{': r'\{', '}': r'\}',
                     '$': r'\$', '^': r'\textasciicircum{}', '~': r'\textasciitilde{}'}
    return ''.join(substitutions.get(c, c) for c in str(value))


def clock(epoch):
    return dt.datetime.fromtimestamp(epoch, TZ).strftime('%H:%M:%S.%f')


def pcap(path):
    data = path.read_bytes()
    magic = data[:4]
    formats = {b'\xd4\xc3\xb2\xa1': ('<', 1e6), b'\xa1\xb2\xc3\xd4': ('>', 1e6),
               b'\x4d\x3c\xb2\xa1': ('<', 1e9), b'\xa1\xb2\x3c\x4d': ('>', 1e9)}
    endian, scale = formats[magic]
    linktype = struct.unpack_from(endian + 'I', data, 20)[0]
    assert linktype == 1, 'This extractor expects Ethernet PCAP'
    offset, number = 24, 0
    while offset < len(data):
        sec, fraction, length, original = struct.unpack_from(endian + 'IIII', data, offset)
        offset += 16
        packet = data[offset:offset + length]
        assert len(packet) == length == original, 'Truncated capture'
        number += 1
        yield {'frame': number, 'epoch': sec + fraction / scale, 'bytes': packet}
        offset += length


def ip(value):
    return str(ipaddress.IPv4Address(value))


def mac(value):
    return ':'.join('%02x' % b for b in value)


def ethernet(data):
    if len(data) < 14:
        return {}
    result = {'src_mac': mac(data[6:12]), 'dst_mac': mac(data[:6])}
    kind = struct.unpack_from('!H', data, 12)[0]
    if kind == 0x0806 and len(data) >= 42:
        result.update(protocol='ARP', operation=struct.unpack_from('!H', data, 20)[0],
                      src_ip=ip(data[28:32]), dst_ip=ip(data[38:42]))
    elif kind == 0x0800 and len(data) >= 34:
        result.update(protocol='IPv4', src_ip=ip(data[26:30]), dst_ip=ip(data[30:34]))
        header = (data[14] & 15) * 4
        if data[23] == 1 and len(data) >= 14 + header + 8:
            typ, code, _, ident, seq = struct.unpack_from('!BBHHH', data, 14 + header)
            result.update(protocol='ICMP', icmp_type=typ, icmp_code=code,
                          identifier=ident, sequence=seq)
    return result


def actions(data):
    result = []
    while data:
        typ, length = struct.unpack_from('!HH', data)
        assert 4 <= length <= len(data)
        if typ == 0:
            port = struct.unpack_from('!H', data, 4)[0]
            result.append({65529: 'TABLE', 65531: 'FLOOD', 65532: 'ALL',
                           65533: 'CONTROLLER'}.get(port, str(port)))
        else:
            result.append('action_type_%d' % typ)
        data = data[length:]
    return result


def openflow(data):
    version, typ, length, xid = struct.unpack_from('!BBHI', data)
    result = {'version': version, 'type': typ, 'name': NAMES.get(typ, str(typ)),
              'length': length, 'xid': xid}
    assert version == 1 and length == len(data)
    if typ == 6:
        result.update(dpid='%016x' % struct.unpack_from('!Q', data, 8)[0],
                      n_buffers=struct.unpack_from('!I', data, 16)[0])
    elif typ == 10:
        buff, total, port, reason = struct.unpack_from('!IHHB', data, 8)
        result.update(buffer_id=buff, total_length=total, in_port=port,
                      reason=reason, packet=ethernet(data[18:]))
    elif typ == 13:
        buff, port, alen = struct.unpack_from('!IHH', data, 8)
        result.update(buffer_id=buff, in_port=port, actions=actions(data[16:16 + alen]),
                      packet=ethernet(data[16 + alen:]))
    elif typ == 14:
        match = data[8:48]
        result.update(in_port=struct.unpack_from('!H', match, 4)[0],
                      src_mac=mac(match[6:12]), dst_mac=mac(match[12:18]),
                      ethertype=struct.unpack_from('!H', match, 22)[0],
                      ip_protocol=match[25], src_ip=ip(match[28:32]), dst_ip=ip(match[32:36]),
                      icmp_type=struct.unpack_from('!H', match, 36)[0],
                      icmp_code=struct.unpack_from('!H', match, 38)[0])
        command, idle, hard, priority, buff = struct.unpack_from('!HHHHI', data, 56)
        result.update(command=command, idle_timeout=idle, hard_timeout=hard,
                      priority=priority, buffer_id=buff, actions=actions(data[72:]))
    return result


def control_messages(path):
    streams, directions, messages = {}, {}, []
    for record in pcap(path):
        p = record['bytes']
        if len(p) < 54 or p[12:14] != b'\x08\x00' or p[23] != 6:
            continue
        ihl = (p[14] & 15) * 4
        off = 14 + ihl
        sport, dport, seq = struct.unpack_from('!HHI', p, off)
        if 6633 not in (sport, dport):
            continue
        endpoints = ((ip(p[26:30]), sport), (ip(p[30:34]), dport))
        key = tuple(sorted(endpoints))
        if key not in streams:
            streams[key] = len(streams)
        stream = streams[key]
        thl = (p[off + 12] >> 4) * 4
        iplen = struct.unpack_from('!H', p, 16)[0]
        payload = p[off + thl:14 + iplen]
        if not payload:
            continue
        state = directions.setdefault((stream, sport), {'next': seq, 'buffer': b'', 'owners': []})
        if seq < state['next']:
            payload = payload[state['next'] - seq:]
            seq = state['next']
        if not payload:
            continue
        assert seq == state['next'], 'TCP gap/out-of-order segment requires a full reassembler'
        state['next'] += len(payload)
        state['buffer'] += payload
        state['owners'].extend([(record['frame'], record['epoch'])] * len(payload))
        while len(state['buffer']) >= 8:
            length = struct.unpack_from('!H', state['buffer'], 2)[0]
            assert length >= 8
            if len(state['buffer']) < length:
                break
            msg = openflow(state['buffer'][:length])
            msg.update(stream=stream, source_port=sport, destination_port=dport,
                       start_frame=state['owners'][0][0], frame=state['owners'][length - 1][0],
                       epoch=state['owners'][length - 1][1])
            messages.append(msg)
            state['buffer'] = state['buffer'][length:]
            del state['owners'][:length]
    assert all(not state['buffer'] for state in directions.values()), 'Incomplete OpenFlow message'
    by_stream = {m['stream']: 's%d' % int(m['dpid'], 16)
                 for m in messages if m['type'] == 6}
    for msg in messages:
        msg['switch'] = by_stream.get(msg['stream'], 'unidentified')
    return sorted(messages, key=lambda x: (x['frame'], x['source_port']))


def main():
    RAW.mkdir(exist_ok=True)
    GENERATED.mkdir(exist_ok=True)
    for path in SOURCE.iterdir():
        if path.is_file():
            shutil.copy2(path, RAW / path.name)
    code = RAW / 'code'
    code.mkdir(exist_ok=True)
    for name in ('topology_sdn.py', 'run_simulation.py'):
        shutil.copy2(HERE.parent / name, code / name)
    shutil.copy2(HERE.parent / 'pox/pox/forwarding/l2_learning.py', code / 'l2_learning.py')
    summary = json.loads((RAW / 'summary.json').read_text())
    messages = control_messages(RAW / 'control.pcap')
    packets = []
    for record in pcap(RAW / 'data.pcap'):
        packet = ethernet(record.pop('bytes'))
        packets.append(dict(record, **packet))
    (GENERATED / 'decoded_evidence.json').write_text(
        json.dumps({'control': messages, 'data': packets}, indent=2), encoding='utf-8')
    features = [m for m in messages if m['type'] == 6]
    rows = []
    for msg in sorted(features, key=lambda m: m['switch']):
        client = msg['source_port']
        hello = next(m for m in messages if m['stream'] == msg['stream'] and m['type'] == 0
                     and m['source_port'] == client)
        request = next(m for m in messages if m['stream'] == msg['stream'] and m['type'] == 5)
        rows.append('%s & \\code{%s} & %d & %d & %d & %d & %d \\\\' %
                    (msg['switch'], msg['dpid'], msg['stream'], client,
                     hello['frame'], request['frame'], msg['frame']))
    (GENERATED / 'handshake_rows.tex').write_text('\n'.join(rows) + '\n')
    stages = {x['name']: x['epoch'] for x in summary['stages']}
    end = stages['first_ping_end']
    first_data = [p for p in packets if p['epoch'] < end and
                  p.get('protocol') in ('ARP', 'ICMP') and
                  {p.get('src_ip'), p.get('dst_ip')} == {'10.0.0.1', '10.0.0.12'}]
    rows = []
    for p in first_data:
        label = ('ARP Request' if p['operation'] == 1 else 'ARP Reply') if p['protocol'] == 'ARP' else (
            'ICMP Echo Request' if p['icmp_type'] == 8 else 'ICMP Echo Reply')
        rows.append('%d & %s & %s & %s $\\to$ %s \\\\' %
                    (p['frame'], clock(p['epoch']), label, p['src_ip'], p['dst_ip']))
    (GENERATED / 'first_data_rows.tex').write_text('\n'.join(rows) + '\n')
    main_events = [m for m in messages if m['switch'] == 's2' and m['epoch'] < end and (
        (m['type'] in (10, 13) and m.get('packet', {}).get('protocol') in ('ARP', 'ICMP') and
         {m['packet'].get('src_ip'), m['packet'].get('dst_ip')} == {'10.0.0.1', '10.0.0.12'}) or
        (m['type'] == 14 and m.get('src_mac') in ('02:00:00:00:00:01', '02:00:00:00:00:0c')))]
    rows = []
    for m in main_events:
        if m['type'] == 14:
            protocol = 'ICMP' if m['ip_protocol'] == 1 and m['ethertype'] == 0x0800 else 'ARP'
        else:
            protocol = m['packet']['protocol']
        direction = 'S $\\to$ C' if m['source_port'] != 6633 else 'C $\\to$ S'
        detail = 'in=%d' % m['in_port']
        if 'actions' in m:
            detail += ', out=' + ','.join(m['actions'])
        if m['type'] == 14:
            detail += ', idle=10, hard=30'
        rows.append('%d & %s & \\code{%s} & %s & %s & \\code{%s} \\\\' %
                    (m['frame'], clock(m['epoch']), tex(m['name']), direction, protocol, tex(detail)))
    (GENERATED / 's2_events_rows.tex').write_text('\n'.join(rows) + '\n')
    rows = []
    for stage in summary['stages']:
        rows.append('\\code{%s} & %s \\\\' % (tex(stage['name']), clock(stage['epoch'])))
    (GENERATED / 'timeline_rows.tex').write_text('\n'.join(rows) + '\n')
    rows = []
    for switch, ports in [('s1', '1 $\\to$ 5'), ('s2', '5 $\\to$ 6'), ('s3', '5 $\\to$ 4')]:
        get = lambda stage: summary['flows'][stage][switch]
        rows.append('%s & %s & %d & %d & %s & %d \\\\' %
                    (switch, ports, get('first_ping')[0]['n_packets'],
                     get('next_ping')[0]['n_packets'], 'Hết hạn' if not get('after_idle') else 'Còn',
                     get('after_timeout_ping')[0]['n_packets']))
    (GENERATED / 'flow_rows.tex').write_text('\n'.join(rows) + '\n')
    rows = []
    for stage, title in [('first_ping', 'Ping đầu'), ('next_ping', 'Năm ping tiếp'),
                         ('after_timeout_ping', 'Ping sau timeout')]:
        selected = [m for m in messages
                    if stages[stage + '_start'] <= m['epoch'] <= stages[stage + '_end'] and (
                        (m.get('packet', {}).get('protocol') == 'ICMP' and
                         {m['packet']['src_ip'], m['packet']['dst_ip']} == {'10.0.0.1', '10.0.0.12'}) or
                        (m['type'] == 14 and m.get('ethertype') == 2048 and m.get('ip_protocol') == 1 and
                         {m['src_ip'], m['dst_ip']} == {'10.0.0.1', '10.0.0.12'}))]
        counts = [sum(m['type'] == typ for m in selected) for typ in (10, 14, 13)]
        rows.append(title + ' & ' + ' & '.join(map(str, counts)) + r' \\')
    (GENERATED / 'icmp_control_rows.tex').write_text('\n'.join(rows) + '\n')
    # End the last row in the parent table, after LaTeX's input-file hooks.
    # Otherwise booktabs may see those hooks between \\ and \bottomrule.
    for table in GENERATED.glob('*_rows.tex'):
        content = table.read_text().rstrip()
        assert content.endswith('\\\\')
        table.write_text(content[:-2].rstrip() + '\n')
    counts = collections.Counter(m['name'] for m in messages)
    checks = {'features': features, 'first_data': first_data, 's2_first_events': main_events,
              'openflow_message_counts_full_capture': dict(counts),
              'control_pcap_frames': sum(1 for _ in pcap(RAW / 'control.pcap')),
              'data_pcap_frames': len(packets),
              'idle_wait_seconds': stages['idle_wait_end'] - stages['idle_wait_start']}
    (GENERATED / 'checks.json').write_text(json.dumps(checks, indent=2), encoding='utf-8')
    hashes = []
    for path in sorted(RAW.rglob('*')):
        if path.is_file():
            hashes.append(hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + str(path.relative_to(HERE)))
    (HERE / 'SHA256SUMS').write_text('\n'.join(hashes) + '\n')
    print('Extracted %d OpenFlow messages and %d data frames.' % (len(messages), len(packets)))
    print(json.dumps(checks, indent=2))


if __name__ == '__main__':
    main()
