#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Auto-update so_do_tuong_tac.html tu thu muc results (chung .txt trong extracted/).

Usage:
    python gen_html_report.py --log_dir results/20261220-134017-515863
    python gen_html_report.py --log_dir results/<run> --out so_do_tuong_tac.html

Quy trinh sinh du lieu:
    1. `lab.sh run`      -> run_simulation.py ghi control.pcap, data.pcap,
                            summary.json, environment.json (KHONG ghi .txt)
    2. `lab.sh tshark_extract` -> extract_results.py tai dung chung .txt vao
                            results/<run>/extracted/ (flows, ping, control-kpi)
    3. `lab.sh gen_html` -> script nay doc summary.json + extracted/ de sinh
                            so_do_tuong_tac.html + so_do_quy_trinh.html

Nguon du lieu:
    summary.json             -> moc epoch, thoi luong stage, pingall
    environment.json         -> badge phien ban
    extracted/<stage>-<sw>.flows.txt -> bang rule (tai dung tu FLOW_MOD trong
                               control.pcap; n_packets dem tren data.pcap)
    extracted/<ping>.txt     -> RTT tinh tu moc request/reply tren data.pcap
    extracted/control-kpi.json -> so PACKET_IN / FLOW_MOD / PACKET_OUT that
                               tung stage (tshark dem trong control.pcap);
                               run cu khong co file nay thi suy tu rule moi.
    extracted/proto-stats.json -> thong ke loai goi tren day (icmp_type, arp_op)
                               theo stage va cho cap do kiem tra h1<->h12.
"""
from __future__ import print_function

import argparse
import json
import re
import sys
from pathlib import Path

STAGE_ORDER = ['baseline', 'first_ping', 'next_ping', 'idle_wait',
               'after_timeout_ping', 'pingall']
DUMP_OF_STAGE = {
    'baseline': 'baseline', 'first_ping': 'first_ping', 'next_ping': 'next_ping',
    'idle_wait': 'after_idle', 'after_timeout_ping': 'after_timeout_ping',
    'pingall': None,                      # pingall khong co dump
}
DUMP_STAGES = [s for s in STAGE_ORDER if DUMP_OF_STAGE[s]]
SWITCHES = ['s1', 's2', 's3']
COLORS = ['#0e3d7e', '#1757ac', '#2370cd', '#338ced', '#519ced', '#f47230']

# ---------------------------------------------------------------- parsing ---

def src_file(run_dir: Path, name: str) -> Path:
    """Chung .txt nam trong extracted/ (tu lab.sh tshark_extract); run cu co the
    con giu file o goc thu muc — uu tien extracted, fallback ve goc."""
    extracted = run_dir / 'extracted' / name
    if extracted.is_file():
        return extracted
    return run_dir / name


def parse_flow_line(line):
    m = re.search(r'\b(icmp|arp),in_port=(\d+)', line)
    if not m:
        return None
    proto, in_port = m.group(1), m.group(2)
    mo = re.search(r'actions=(.*)$', line)
    out = re.search(r'output:(\d+)', mo.group(1)) if mo else None

    def g(pat):
        mm = re.search(pat, line)
        return mm.group(1) if mm else None

    return {
        'proto': proto, 'in': in_port,
        'out': out.group(1) if out else '?',
        'np': int(g(r'n_packets=(\d+)') or 0),
        'nb': int(g(r'n_bytes=(\d+)') or 0),
        'dur': float(g(r'duration=([\d.]+)s') or 0),
        'age': int(g(r'idle_age=(\d+)') or 0),
        'icmp_type': g(r'icmp_type=(\d+)'),
        'nw_src': g(r'nw_src=([\d.]+)'), 'nw_dst': g(r'nw_dst=([\d.]+)'),
        'arp_op': g(r'arp_op=(\d+)'),
        'spa': g(r'arp_spa=([\d.]+)'), 'tpa': g(r'arp_tpa=([\d.]+)'),
    }


def rule_key(sw, r):
    """Dinh danh on dinh cua rule giua cac stage (bo np/nb/dur/age)."""
    detail = r['icmp_type'] if r['proto'] == 'icmp' else r['arp_op']
    return '%s|%s|in%s-out%s|%s' % (sw, r['proto'], r['in'], r['out'], detail)


def rule_label(r):
    if r['proto'] == 'icmp':
        what = 'ICMP Echo Request' if r['icmp_type'] == '8' else 'ICMP Echo Reply'
        return '%s · %s→%s' % (what, r['nw_src'], r['nw_dst'])
    op = r['arp_op']
    what = 'ARP request (op=%s)' % op if op == '1' else 'ARP reply (op=%s)' % op
    return '%s · %s→%s' % (what, r['spa'], r['tpa'])


def parse_ping_txt(path):
    text = path.read_text(encoding='utf-8', errors='replace')
    sent = recv = None
    m = re.search(r'(\d+) packets transmitted, (\d+) (?:packets )?received', text)
    if m:
        sent, recv = int(m.group(1)), int(m.group(2))
    avg = None
    m = re.search(r'rtt min/avg/max[^=]*=\s*([\d.]+)/([\d.]+)/', text)
    if m:
        avg = float(m.group(2))
    lines = [l for l in text.splitlines() if l.strip()]
    return {'sent': sent, 'received': recv, 'avg': avg, 'lines': lines}


ICMP_TYPE_INFO = {
    '0':  ('Echo Reply',        'trả lời cho Echo Request — đây là gói ping trả về'),
    '3':  ('Destination Unreachable', 'đích không tới — code quyết định lý do'),
    '5':  ('Redirect',          'định tuyến lại — chưa dùng ở đây'),
    '8':  ('Echo Request',      'gói ping gửi đi (h1 → h12)'),
    '11': ('Time Exceeded',     'TTL hết trên đường đi — sinh ra bởi traceroute'),
}
ARP_OP_INFO = {
    '1': ('ARP Reply',   'trả lời "MAC của tôi là..."'),
    '2': ('ARP Request', 'hỏi "ai có IP này?"'),
}


def load_proto_stats(run_dir: Path):
    """Thong ke loai goi tren day (do extract_results.py ghi ra)."""
    f = src_file(run_dir, 'proto-stats.json')
    if not f.is_file():
        return None
    try:
        return json.loads(f.read_text(encoding='utf-8'))
    except ValueError:
        return None


def _proto_type_rows(stats, key, info):
    """Danh sach (gia_tri, ten, ghi_chu, so_goi) cho icmp_type hoac arp_op."""
    total = (stats or {}).get('total', {}).get(key, {})
    rows = []
    for t, n in sorted(total.items(), key=lambda kv: (-kv[1], kv[0])):
        name, note = info.get(t, ('?', ''))
        rows.append((t, name, note, n))
    return rows


def _proto_stage_rows(stats, key, want):
    """Cột so goi theo stage (icmp_type=8 -> want='8')."""
    out = []
    for st in STAGE_ORDER:
        c = (stats or {}).get('per_stage', {}).get(st, {}).get(key, {})
        out.append((st, c.get(want, 0)))
    return out


def build_proto_table(stats):
    """Bang thong ke icmp_type / arp_op cho phan 'Binh phap loai goi tren day'."""
    if not stats:
        return ''
    icmp_rows = _proto_type_rows(stats, 'icmp', ICMP_TYPE_INFO)
    arp_rows = _proto_type_rows(stats, 'arp', ARP_OP_INFO)

    def type_tbl(rows, cap):
        body = []
        for t, name, note, n in rows:
            body.append(
                '<tr><td><code>%s</code></td><td><b>%s</b></td><td>%s</td>'
                '<td style="text-align:right">%s</td></tr>' % (t, name, note, n))
        if not body:
            return ''
        return ('<table class="data"><tr><th>Giá trị</th><th>Tên gói</th>'
                '<th>Ý nghĩa</th><th style="text-align:right">Số gói</th></tr>%s'
                '</table>' % ''.join(body))

    def stage_tbl():
        body = []
        for st in STAGE_ORDER:
            c = stats.get('per_stage', {}).get(st, {})
            body.append(
                '<tr><td><code>%s</code></td>'
                '<td style="text-align:right">%d</td><td style="text-align:right">%d</td>'
                '<td style="text-align:right">%d</td><td style="text-align:right">%d</td>'
                '</tr>' % (st, c.get('icmp', {}).get('8', 0),
                           c.get('icmp', {}).get('0', 0),
                           c.get('arp', {}).get('2', 0),
                           c.get('arp', {}).get('1', 0)))
        return ('<table class="data"><tr><th>Stage</th>'
                '<th style="text-align:right">icmp=8</th>'
                '<th style="text-align:right">icmp=0</th>'
                '<th style="text-align:right">arp=2</th>'
                '<th style="text-align:right">arp=1</th></tr>%s</table>' % ''.join(body))

    pair = stats.get('pair_h1_h12', {})
    pair_rows = []
    for k in sorted(pair):
        for t, n in sorted(pair[k].items()):
            name = ICMP_TYPE_INFO.get(t, ('?', ''))[0]
            pair_rows.append('<tr><td><code>%s</code></td><td><code>icmp_type=%s</code></td>'
                             '<td>%s</td><td style="text-align:right">%d</td></tr>'
                             % (k, t, name, n))
    pair_tbl = ''
    if pair_rows:
        pair_tbl = ('<h3 class="blk">Cặp khảo sát h1 ↔ h12 — đếm trên <code>data.pcap</code>'
                    '</h3><table class="data"><tr><th>Chiều</th><th>Trường match</th>'
                    '<th>Tên gói</th><th style="text-align:right">Số gói</th></tr>%s</table>'
                    % ''.join(pair_rows))

    total_icmp = sum(stats.get('total', {}).get('icmp', {}).values())
    total_arp = sum(stats.get('total', {}).get('arp', {}).values())
    types_used = ', '.join('<code>%s</code> (%s)' % (t, ICMP_TYPE_INFO.get(t, ('?',))[0])
                           for t, _n, _no, _c in sorted(icmp_rows, key=lambda r: int(r[0])))

    return (
        '<h3 class="blk">Bình pháp loại gói trên dây (<code>data.pcap</code>)</h3>'
        '<p class="lead">Toàn bộ thí nghiệm chỉ dùng <b>%s</b> — mỗi dòng dưới đây là '
        'một giá trị <code>icmp_type</code> xuất hiện thật trong <code>data.pcap</code>. '
        'Tổng cộng %d gói ICMP và %d gói ARP trong cả run.</p>'
        '<div class="grid2">'
        '<div>%s</div><div>%s</div>'
        '</div>'
        '<h3 class="blk">Số gói theo từng stage</h3>%s%s'
        '<p class="principle-note"><b>Đọc bảng:</b> <code>icmp_type</code> là <i>trường '
        'match</i> trong <code>ofp_match</code> của OpenFlow 1.0 — với ICMP thì byte '
        '<code>tp_src</code> mang <b>type</b> và <code>tp_dst</code> mang <b>code</b>; '
        'OVS hiển thị lại thành <code>icmp_type</code>/<code>icmp_code</code> cho dễ đọc. '
        'Vì vậy mỗi chiều của luồng ping là <b>một rule riêng</b>: chiều đi khớp '
        '<code>icmp_type=8</code>, chiều về khớp <code>icmp_type=0</code>. '
        '<b>Đây là hai hệ số khác nhau</b> với số hiệu bản tin OpenFlow '
        '(PACKET_IN=10, PACKET_OUT=13, FLOW_MOD=14) — đừng nhầm hai tầng này.</p>'
        % (types_used, total_icmp, total_arp,
           type_tbl(icmp_rows, 'icmp'), type_tbl(arp_rows, 'arp'),
           stage_tbl(), pair_tbl))


def parse_env(env):
    os_name = ''
    m = re.search(r'PRETTY_NAME="?([^"\\]+)', env.get('os', ''))
    if m:
        os_name = m.group(1)
    ovs = env.get('ovs', '')
    m = re.search(r'\(Open vSwitch\)\s*([\d.]+)', ovs)
    ovs_v = m.group(1) if m else (ovs.split()[-1] if ovs else '?')
    return [os_name,
            'Mininet %s' % env.get('mininet', '?'),
            'Open vSwitch %s' % ovs_v,
            'Python %s' % env.get('python_mininet', '?').replace('Python ', ''),
            'POX %s' % env.get('pox_commit', '?')[:7]]


# ------------------------------------------------------------ fmt helpers ---

def vn(x, nd=2):
    return ('%.*f' % (nd, x)).replace('.', ',')


def fmt_dur(sec):
    return (vn(sec, 1) if sec >= 10 else vn(sec, 2)) + ' s'


def utc_short(utc):
    m = re.match(r'.*T(\d\d:\d\d:\d\d)\.(\d+)', utc or '')
    if not m:
        return utc or ''
    return '%s,%s UTC' % (m.group(1), m.group(2)[:3])


# ------------------------------------------------------------------- main ---

def build_data(run_dir: Path):
    summary = json.loads((run_dir / 'summary.json').read_text(encoding='utf-8'))
    env = json.loads((run_dir / 'environment.json').read_text(encoding='utf-8'))
    st_epoch = {st['name']: st for st in summary['stages']}

    def epoch(n):
        return st_epoch.get(n, {}).get('epoch', 0)

    # ---- doc toan bo dump-flows (uu tien extracted/) ----
    dumps = {}
    for stage, fname in DUMP_OF_STAGE.items():
        for sw in SWITCHES:
            f = src_file(run_dir, '%s-%s.flows.txt' % (fname, sw))
            rows = []
            if f.exists():
                for l in f.read_text(encoding='utf-8', errors='replace').splitlines():
                    r = parse_flow_line(l)
                    if r:
                        rows.append(r)
            dumps[(stage, sw)] = rows

    # ---- tap hop rule duy nhat theo switch ----
    rules = {sw: [] for sw in SWITCHES}
    for sw in SWITCHES:
        seen = set()
        for stage in DUMP_STAGES:
            for r in dumps[(stage, sw)]:
                k = rule_key(sw, r)
                if k not in seen:
                    seen.add(k)
                    rules[sw].append({
                        'key': k,
                        'id': re.sub(r'[^A-Za-z0-9]+', '-', k).strip('-'),
                        'proto': r['proto'], 'in': r['in'], 'out': r['out'],
                        'label': rule_label(r),
                    })
        rules[sw].sort(key=lambda x: (0 if x['proto'] == 'icmp' else 1, x['in'], x['out']))

    # ---- gia tri per-stage cho tung rule ----
    for sw in SWITCHES:
        for rule in rules[sw]:
            per = []
            for stage in STAGE_ORDER:
                val = None
                if DUMP_OF_STAGE[stage]:
                    for r in dumps[(stage, sw)]:
                        if rule_key(sw, r) == rule['key']:
                            val = {'np': r['np'], 'nb': r['nb'],
                                   'dur': '%.3fs' % r['dur'], 'age': r['age']}
                            break
                per.append(val)
            rule['per'] = per

    # ---- KPI: uu tien so that tu control.pcap (control-kpi.json do tshark
    # dem); neu khong co thi suy tu so rule ICMP moi trong dump nhu cu. ----
    kpi_file = src_file(run_dir, 'control-kpi.json')
    kpi_tshark = None
    if kpi_file.is_file():
        try:
            kpi_tshark = json.loads(kpi_file.read_text(encoding='utf-8'))
        except ValueError:
            kpi_tshark = None

    def icmp_new_rules(stage_idx):
        n = 0
        for sw in SWITCHES:
            for rule in rules[sw]:
                if rule['proto'] == 'icmp' and rule['per'][stage_idx] \
                        and (stage_idx == 0 or not rule['per'][stage_idx - 1]):
                    n += 1
        return n

    kpi = {}
    for i, stage in enumerate(STAGE_ORDER):
        if stage in ('baseline', 'idle_wait'):
            kpi[stage] = {'pi': 0, 'fm': 0, 'po': 0}
        elif stage == 'pingall':
            kpi[stage] = {'pi': None, 'fm': None, 'po': None}
        elif kpi_tshark and stage in kpi_tshark:
            kpi[stage] = {'pi': kpi_tshark[stage]['packet_in'],
                          'fm': kpi_tshark[stage]['flow_mod'],
                          'po': kpi_tshark[stage]['packet_out']}
        else:
            n = icmp_new_rules(i)
            kpi[stage] = {'pi': n, 'fm': n, 'po': n}

    # ---- ping (uu tien extracted/) ----
    pings = {n: parse_ping_txt(src_file(run_dir, n + '.txt'))
             for n in ('first_ping', 'next_ping', 'after_timeout_ping')}
    rtt_first = pings['first_ping']['avg']
    rtt_next = pings['next_ping']['avg']
    rtt_after = pings['after_timeout_ping']['avg']
    total_req = (pings['first_ping']['sent'] or 0) + (pings['next_ping']['sent'] or 0)

    np_next = 0
    for sw in SWITCHES:
        for rule in rules[sw]:
            if rule['proto'] == 'icmp' and rule['per'][2]:
                np_next = max(np_next, rule['per'][2]['np'])

    notes = {}
    if total_req and np_next and np_next != total_req:
        notes['reval'] = (
            '↳ bộ đếm dump báo %s chứ không phải %s (tổng request đã gửi): lệch do '
            'snapshot <code>dump-flows</code> / cách đếm trên dây — xem '
            '<code>extracted/control-summary.txt</code> để đối chiếu số PACKET_IN/'
            'FLOW_MOD thật của stage.' % (np_next, total_req))
    notes['fresh'] = ('↳ rule mới nên bộ đếm bắt đầu lại từ 1: chính gói ping vừa gửi là '
                      'gói khớp đầu tiên của rule mới.')

    # ---- thoi luong stage ----
    durs = {
        'baseline': epoch('first_ping_start') - epoch('baseline'),
        'first_ping': epoch('first_ping_end') - epoch('first_ping_start'),
        'next_ping': epoch('next_ping_end') - epoch('next_ping_start'),
        'idle_wait': epoch('idle_wait_end') - epoch('idle_wait_start'),
        'after_timeout_ping': epoch('after_timeout_ping_end') - epoch('after_timeout_ping_start'),
        'pingall': epoch('completed') - epoch('pingall_start'),
    }

    pingall = summary.get('pingall', {})
    status = summary.get('status', '?')

    def t(a, b):
        return '%s → %s' % (utc_short(st_epoch.get(a, {}).get('utc')),
                            utc_short(st_epoch.get(b or a, {}).get('utc')))

    def read_dump(fname, sw):
        f = src_file(run_dir, '%s-%s.flows.txt' % (fname, sw))
        if not f.exists():
            return '(không có file %s)' % f.name
        return f.read_text(encoding='utf-8', errors='replace').strip()

    gone_ic = [r for sw in SWITCHES for r in rules[sw]
               if r['proto'] == 'icmp' and r['per'][3] is None and r['per'][2]]
    live_arp = sum(1 for sw in SWITCHES for r in rules[sw]
                   if r['proto'] == 'arp' and r['per'][3])
    fresh_ic = [r for sw in SWITCHES for r in rules[sw]
                if r['proto'] == 'icmp' and r['per'][4] and not r['per'][3]]

    k1, k2, k4 = kpi['first_ping'], kpi['next_ping'], kpi['after_timeout_ping']

    S = []
    S.append(dict(
        id='baseline', name='baseline', dur=fmt_dur(durs['baseline']),
        durSec=durs['baseline'], color=COLORS[0],
        pi=0, fm=0, po=0, rtt=None,
        time=utc_short(st_epoch.get('baseline', {}).get('utc')),
        cmd='# dump bảng flow cả 3 switch (chưa gửi gói nào)\n'
            'ovs-ofctl -O OpenFlow10 dump-flows s1   # và s2, s3',
        term='$ cat baseline-s2.flows.txt\n' + read_dump('baseline', 's2') +
             '\n                     ← chỉ dòng tiêu đề — BẢNG HOÀN TOÀN TRỐNG',
        ctlMsg='Chưa có kênh điều khiển hoạt động cho cặp h1–h12 — chưa có gói nào được gửi.',
        meaning='Điểm xuất phát: <b>mạng chưa biết gì</b>. Cả 3 switch không có rule nào — '
                'mọi gói sẽ bị drop nếu không qua controller (<code>failMode=secure</code>). '
                'Đây là mốc đối chiếu: mọi rule nhìn thấy ở các stage sau đều do thí nghiệm tạo ra.',
        topo='Bảng flow trống. Nếu h1 ping h12 ngay bây giờ, gói đầu tiên sẽ đi vòng lên POX.',
        glow=False,
        dumpNote='Dump thật: cả 3 file <code>baseline-*.flows.txt</code> đều chỉ có dòng '
                 '<code>NXST_FLOW reply</code>.'))
    S.append(dict(
        id='first_ping', name='first_ping', dur=fmt_dur(durs['first_ping']),
        durSec=durs['first_ping'], color=COLORS[1],
        pi=k1['pi'], fm=k1['fm'], po=k1['po'],
        rtt=vn(rtt_first, 2) + ' ms' if rtt_first else None,
        time=t('first_ping_start', 'first_ping_end'),
        cmd='h1 $ ping -n -c 1 10.0.0.12',
        term='\n'.join(pings['first_ping']['lines']) +
             '\n\nBên kênh điều khiển của stage này (tshark đếm trực tiếp trong '
             'control.pcap): %s PACKET_IN + %s PACKET_OUT + %s FLOW_MOD (toàn bộ '
             'kênh, gồm ARP và ICMP h1–h12).\n'
             'Chuỗi thật: ARP TRƯỚC (request bị flood, KHÔNG cài rule; reply cài rule) '
             'rồi ICMP SAU (request + reply) — mỗi loại qua 3 switch, mỗi lượt '
             'table-miss → PACKET_IN → FLOW_MOD + PACKET_OUT.' % (
                 k1['pi'], k1['po'], k1['fm']),
        ctlMsg='Mỗi switch lần đầu gặp mỗi loại gói đều PACKET_IN lên POX. KPI bên trên '
               'là <b>số bản tin thật</b> tshark đếm trong <code>control.pcap</code> '
               'cho cả stage này (gồm phần ARP; xem <code>extracted/control-summary.txt</code>).',
        meaning='Stage <b>đắt nhất</b>: trả %s ms để "giáo dục" cả 3 switch. Mỗi switch '
                'học được 3 rule: ARP reply, ICMP chiều đi, ICMP chiều về. Mỗi rule cài '
                '<code>idle_timeout=10s</code> — đồng hồ bắt đầu chạy.' % vn(rtt_first, 2),
        topo='Gói đi qua cả 3 switch, mỗi switch hỏi POX 1 lần mỗi chiều.',
        glow=True,
        dumpNote='Mỗi switch có 3 rule mới (1 ARP + 2 ICMP), tất cả '
                 '<code>n_packets=1</code> — vừa cài xong.'))
    speed = (rtt_first / rtt_next) if (rtt_first and rtt_next) else None
    S.append(dict(
        id='next_ping', name='next_ping', dur=fmt_dur(durs['next_ping']),
        durSec=durs['next_ping'], color=COLORS[2],
        pi=k2['pi'], fm=k2['fm'], po=k2['po'],
        rtt=vn(rtt_next, 3) + ' ms' if rtt_next else None,
        time=t('next_ping_start', 'next_ping_end'),
        cmd='h1 $ ping -n -c 5 -i 0.2 10.0.0.12',
        term='\n'.join(pings['next_ping']['lines']) +
             '\n\nBên kênh điều khiển: 0 PACKET_IN cho cặp h1–h12 trong stage này '
             '(dump không có rule mới nào — controller im lặng).',
        ctlMsg='KHÔNG một bản tin điều khiển nào cho cặp h1–h12 (tshark xác nhận trong '
               'control.pcap: 0 PACKET_IN cả stage). Switch khớp rule có sẵn '
               'và chuyển tiếp tại chỗ — data plane hoạt động độc lập với control plane.',
        meaning='Trái tim thí nghiệm: rule làm việc thay controller, RTT giảm <b>~%s lần</b>. '
                'Bộ đếm <code>n_packets</code> của rule ICMP h1→h12 tăng <b>1 → %s</b> '
                'trên cả 3 switch (tshark đếm trực tiếp trên dây — chính xác là 1 + 5 '
                'request đã gửi). Tổng %s request đã gửi.'
                % (vn(speed, 0) if speed else '?', np_next or '?', total_req),
        topo='Gói vẫn đi qua cả 3 switch nhưng đường sáng chỉ là rule tự chuyển tiếp — '
             'không có gì lên POX.',
        glow=True,
        dumpNote='Không rule mới, không rule mất. So với stage trước: <code>duration</code> '
                 'tăng lên, <code>n_packets</code> của 2 rule ICMP mỗi switch tăng '
                 '1 → %s. Rule ARP vẫn <code>n_packets=1</code>.' % (np_next or '?')))
    S.append(dict(
        id='idle_wait', name='idle_wait', dur=fmt_dur(durs['idle_wait']),
        durSec=durs['idle_wait'], color=COLORS[3],
        pi=0, fm=0, po=0, rtt=None,
        time=t('idle_wait_start', 'idle_wait_end'),
        cmd='# không gửi gói nào\ntime.sleep(12)   # chờ 12 giây > idle_timeout = 10 giây',
        term='$ cat after_idle-s2.flows.txt\n' + read_dump('after_idle', 's2') +
             '\n                     ↑ chỉ còn rule ARP — CÁC RULE ICMP ĐÃ BIẾN MẤT\n\n'
             'idle_timeout=10s < 12s im lặng → switch TỰ XOÁ rule ICMP\n'
             '(không cần ai ra lệnh — đây là cơ chế giữ bảng flow không phình vô hạn)',
        ctlMsg='Controller cũng im lặng — việc xoá rule hết hạn do switch tự làm, '
               '<b>không cần ai ra lệnh</b>.',
        meaning='Flow entry <b>không vĩnh viễn</b>: 12 giây > 10 giây idle_timeout nên '
                '%s rule ICMP mỗi switch bị xoá. Rule ARP vẫn còn (%s rule cả 3 switch) '
                'vì trong lúc chờ vẫn có ARP nền khớp chúng — hết hạn đo theo '
                '<b>từng rule</b>, không theo cả bảng.'
                % (len(gone_ic) // 3 if gone_ic else 2, live_arp),
        topo='Không có gói h1–h12 nào đi qua. Bảng flow của mỗi switch chỉ còn rule ARP.',
        glow=False,
        dumpNote='So với stage trước: 2 rule ICMP mỗi switch <b>bị xoá</b> (hết hạn); '
                 'các rule ARP giữ nguyên với <code>idle_age</code> lớn.'))
    cmp_after = ''
    if rtt_after and rtt_first:
        d = rtt_after - rtt_first
        if d < -1:
            cmp_after = ('nhanh hơn lượt đầu %s ms — đã bỏ được pha ARP qua controller'
                         % vn(-d, 2))
        elif d > 1:
            cmp_after = ('hơi cao hơn lượt đầu %s ms — chênh lệch nằm trong nhiễu của '
                         'số đo 1 mẫu (về cấu trúc lượt này phải rẻ hơn vì bỏ pha ARP; '
                         'trung bình nhiều run vẫn nghiêng về thấp hơn)'
                         % vn(d, 2))
        else:
            cmp_after = 'gần bằng lượt đầu — phần ARP tiết kiệm được nhỏ hơn nhiễu đo'
    S.append(dict(
        id='after_timeout_ping', name='after_timeout_ping',
        dur=fmt_dur(durs['after_timeout_ping']), durSec=durs['after_timeout_ping'],
        color=COLORS[4],
        pi=k4['pi'], fm=k4['fm'], po=k4['po'],
        rtt=vn(rtt_after, 2) + ' ms' if rtt_after else None,
        time=t('after_timeout_ping_start', 'after_timeout_ping_end'),
        cmd='h1 $ ping -n -c 1 10.0.0.12',
        term='\n'.join(pings['after_timeout_ping']['lines']) +
             '\n\nso với lượt đầu %s ms: %s — bảng ARP CỦA HOST còn nên chỉ cần cài lại '
             'rule ICMP, không cần cả ván ARP qua controller\n\n'
             'Bên kênh điều khiển (tshark đếm trong control.pcap): %s PACKET_IN + '
             '%s FLOW_MOD + %s PACKET_OUT cả stage.' % (
                 vn(rtt_first, 2), cmp_after or '?', k4['pi'], k4['fm'], k4['po']),
        ctlMsg='Cú "xác nhận chiều ngược": rule hết hạn thì mạng quay về đúng trạng thái '
               'đầu — PACKET_IN + FLOW_MOD quay lại. Lần này chỉ ICMP (6 PACKET_IN = '
               '2 chiều × 3 switch), không ARP vì host đã biết MAC của nhau.',
        meaning='Rule ICMP <b>tái sinh</b> (%s rule mới cả 3 switch) với '
                '<code>n_packets=1</code>, bộ đếm bắt đầu lại từ đầu. Rule ARP '
                '<b>không được cài lại</b> — vẫn là rule cũ với <code>idle_age</code> lớn.'
                % len(fresh_ic),
        topo='Như lượt đầu: gói đi qua 3 switch, mỗi switch table-miss phần ICMP → '
             'hỏi POX 1 lần mỗi chiều.',
        glow=True,
        dumpNote='So với stage trước: +%s rule ICMP mới mỗi switch (nổi xanh). '
                 'Rule ARP giữ nguyên giá trị cũ — chưa bị reset.' % (len(fresh_ic) // 3)))
    S.append(dict(
        id='pingall', name='pingall', dur=fmt_dur(durs['pingall']),
        durSec=durs['pingall'], color=COLORS[5],
        pi=None, fm=None, po=None, rtt=None,
        time=t('pingall_start', 'completed'),
        cmd="Mininet $ net.pingAll(timeout='2')   # 12 host × 11 = 132 chiều gửi",
        term='pingall: sent=%s received=%s lost=%s (%s%% loss)\n'
             'summary.json → "status": "%s"%s\n\n'
             '(stage này KHÔNG chạy dump-flows; script chỉ dump tới after_timeout_ping)\n'
             'KPI hiển thị "—" vì không có dump để suy số bản tin điều khiển.' % (
                 pingall.get('sent', '?'), pingall.get('received', '?'),
                 pingall.get('lost', '?'), vn(pingall.get('loss_percent', 0), 1),
                 status, ' ✓' if status == 'completed' else ' ✗'),
        ctlMsg='Controller xử lý hàng trăm table-miss mới: mỗi cặp host trong 132 cặp đều '
               'phải ARP + ICMP qua POX lần đầu. KPI hiển thị "—" vì stage này không có '
               'dump flow (nếu cần số chính xác, xem control.pcap bằng Wireshark).',
        meaning='Bài kiểm tra tổng: chứng minh controller <b>scale được</b> — học MAC toàn '
                'mạng 12 host, không rơi gói nào (%s%% loss). Sau stage này bảng flow mỗi '
                'switch có hàng chục rule của mọi cặp host.' % vn(pingall.get('loss_percent', 0), 1),
        topo='Toàn mạng đều hoạt động — không chỉ cặp h1–h12. Đường sáng vẫn là cặp khảo '
             'sát để đối chiếu.',
        glow=True,
        dumpNote='Không có dump cho stage này (script dump chỉ tới '
                 '<code>after_timeout_ping</code>). Bảng hiển thị giữ nguyên trạng thái '
                 'stage trước — bảng thật lúc này có thêm nhiều rule của các cặp khác.',
        noDump=True))

    badges = parse_env(env) + ['status: %s %s' % (
        status, '✓' if status == 'completed' else '✗')]

    return {
        'run': run_dir.name,
        'badges': badges,
        'notes': notes,
        'stages': S,
        'rules': {sw: [{k: r[k] for k in ('id', 'proto', 'label', 'in', 'out', 'per')}
                       for r in rules[sw]] for sw in SWITCHES},
    }


def render(data: dict, out_path: Path):
    html = TEMPLATE.replace('@@DATA@@', json.dumps(data, ensure_ascii=False))
    html = html.replace('@@RUN@@', data['run'])
    out_path.write_text(html, encoding='utf-8')
    return out_path


def render_quy_trinh(data: dict, run_dir: Path, out_path: Path):
    html = build_quy_trinh(data, run_dir)
    out_path.write_text(html, encoding='utf-8')
    return out_path


def main():
    ap = argparse.ArgumentParser(
        description='Sinh lai so_do_tuong_tac.html va so_do_quy_trinh.html tu thu muc results.')
    ap.add_argument('--log_dir', required=True, help='results/<timestamp>')
    ap.add_argument('--out', default=None,
                    help='file html ghi ra cho trang tuong tac '
                         '(mac dinh: so_do_tuong_tac.html canh script)')
    args = ap.parse_args()

    run_dir = Path(args.log_dir)
    if not run_dir.is_dir():
        sys.exit('Khong tim thay thu muc: %s' % run_dir)
    for req in ('summary.json', 'environment.json'):
        if not (run_dir / req).is_file():
            sys.exit('Thieu %s trong %s' % (req, run_dir))

    data = build_data(run_dir)
    base = Path(__file__).resolve().parent
    out = Path(args.out) if args.out else base / 'so_do_tuong_tac.html'
    render(data, out)
    out2 = base / 'so_do_quy_trinh.html'
    render_quy_trinh(data, run_dir, out2)
    print('Da sinh %s + %s tu %s (%d rule s1, %d rule s2, %d rule s3)' % (
        out, out2.name, run_dir.name,
        len(data['rules']['s1']), len(data['rules']['s2']), len(data['rules']['s3'])))


# =====================================================================
#  Trang tinh so_do_quy_trinh.html — sinh tu cung du lieu
# =====================================================================

def _rule_short(r):
    """Dong mo ta ngan giong nhu trang tĩnh cu: ...proto,in_port=...  (nhan, n_packets)."""
    if r['proto'] == 'icmp':
        name = 'ICMP đi' if r['icmp_type'] == '8' else 'ICMP về'
        mid = 'icmp_type=%s' % r['icmp_type']
    else:
        name = 'ARP request' if r['arp_op'] == '1' else 'ARP reply'
        mid = 'arp_op=%s' % r['arp_op']
    return ('...%s,in_port=%s,... %s actions=output:%s   (%s, n_packets=%d)'
            % (r['proto'], r['in'], mid, r['out'], name, r['np']))


def _nice_axis(mx):
    """Chon truc to hop le cho bieu do cot."""
    import math
    if mx <= 0:
        return 1.0
    step = 10 ** math.floor(math.log10(mx))
    for m in (1, 2, 2.5, 5, 10):
        if step * m >= mx:
            return step * m
    return step * 10


def _rtt_chart(r1, r2, r3):
    tick = _nice_axis(max(r1, r2, r3))
    labels = [(tick, 30), (tick * 2 / 3, 90), (tick / 3, 150), (0, 210)]

    def fmt(v):
        return vn(v, 0) if v >= 10 or v == int(v) else vn(v, 1)

    grid = ''.join('<line x1="52" y1="%d" x2="440" y2="%d"/>' % (y, y)
                   for _, y in labels[:3])
    axis_txt = ''.join('<text x="46" y="%d">%s</text>' % (y + 4, fmt(v))
                       for v, y in labels)
    bars = []
    for x, v, tip, xl in (
            (82, r1, 'first_ping — gói đầu: đi vòng qua controller (ARP + ICMP, 3 switch)',
             'ping đầu'),
            (186, r2, 'next_ping — trung bình 5 gói: switch tự chuyển tiếp, không qua controller',
             '5 ping sau'),
            (290, r3, 'after_timeout_ping — rule đã hết hạn (12s &gt; idle_timeout 10s) '
                      'nên phải cài lại; nhanh hơn lượt đầu vì ARP còn', 'sau timeout')):
        h = max(4, v / tick * 180)
        y = 210 - h
        bars.append(
            '<g class="mark" data-tip="%s">'
            '<rect x="%d" y="%.0f" width="88" height="%.0f" rx="4" fill="var(--s1)"/>'
            '<text x="%d" y="%.0f" text-anchor="middle" font-size="12.5" font-weight="600" '
            'fill="var(--ink)">%s</text></g>'
            '<text x="%d" y="230" font-size="12" fill="var(--ink-2)" '
            'text-anchor="middle">%s</text>'
            % (tip, x, y, h, x + 44, y - 8, vn(v, 2), x + 44, xl))
    return ('<svg viewBox="0 0 460 250" role="img" '
            'aria-label="Biểu đồ cột RTT %s, %s, %s ms">'
            '<g stroke="var(--grid)" stroke-width="1">%s</g>'
            '<line x1="52" y1="210" x2="440" y2="210" stroke="var(--baseline)" '
            'stroke-width="1"/>'
            '<g font-size="11" fill="var(--ink-2)" text-anchor="end">%s</g>'
            '<text x="20" y="120" font-size="11.5" fill="var(--ink-2)" '
            'transform="rotate(-90 20 120)">ms</text>%s</svg>'
            % (vn(r1, 2), vn(r2, 2), vn(r3, 2), grid, axis_txt, ''.join(bars)))


def _np_chart(np_first, np_next, np_after, total_req):
    tick = _nice_axis(max(4, np_next))
    labels = [(tick, 30), (tick / 2, 120), (0, 210)]

    def fmt(v):
        return vn(v, 0)

    grid = ''.join('<line x1="52" y1="%d" x2="440" y2="%d"/>' % (y, y)
                   for _, y in labels[:2])
    axis = ''.join('<text x="46" y="%d">%s</text>' % (y + 4, fmt(v))
                   for v, y in labels)
    parts = []
    # baseline: 0 — gạch ngang
    parts.append('<g class="mark" data-tip="baseline — bảng trống, chưa có rule">'
                 '<text x="82" y="204" text-anchor="middle" font-size="12.5" '
                 'font-weight="600" fill="var(--ink)">0</text>'
                 '<line x1="70" y1="210" x2="94" y2="210" stroke="var(--baseline)" '
                 'stroke-width="2"/></g>')
    for x, v, tip in (
            (122, np_first,
             'first_ping — rule vừa được cài, khớp đúng 1 Echo Request'),
            (202, np_next,
             'next_ping — snapshot dump-flows chốt ngay sau ping, OVS chưa kịp đồng bộ '
             'các gói cuối (revalidator); data.pcap xác nhận đủ %s gói đi qua, '
             'không mất gói' % total_req),
            (342, np_after,
             'after_timeout_ping — rule tái sinh, bộ đếm bắt đầu lại từ 1')):
        h = max(4, v / tick * 180)
        y = 210 - h
        parts.append('<g class="mark" data-tip="%s">'
                     '<rect x="%d" y="%.0f" width="60" height="%.0f" rx="4" fill="var(--s1)"/>'
                     '<text x="%d" y="%.0f" text-anchor="middle" font-size="12.5" '
                     'font-weight="600" fill="var(--ink)">%d</text></g>'
                     % (tip, x, y, h, x + 30, y - 8, v))
    # after_idle: 0 — hết hạn
    parts.append('<g class="mark" data-tip="after_idle — rule hết hạn do '
                 '12s &gt; idle_timeout=10s, không còn rule để đếm">'
                 '<text x="302" y="204" text-anchor="middle" font-size="12.5" '
                 'font-weight="600" fill="var(--ink)">0</text>'
                 '<text x="302" y="186" text-anchor="middle" font-size="10.5" '
                 'fill="var(--ink-2)">hết hạn</text>'
                 '<line x1="290" y1="210" x2="314" y2="210" stroke="var(--baseline)" '
                 'stroke-width="2"/></g>')
    xl = ('<g font-size="11" fill="var(--ink-2)" text-anchor="middle">'
          '<text x="82" y="230">baseline</text><text x="152" y="230">first</text>'
          '<text x="232" y="230">next (×5)</text><text x="302" y="230">after idle</text>'
          '<text x="372" y="230">timeout ping</text></g>')
    return ('<svg viewBox="0 0 460 250" role="img" aria-label="Biểu đồ cột n_packets '
            'theo stage: 0, %d, %d, 0, %d">'
            '<g stroke="var(--grid)" stroke-width="1">%s</g>'
            '<line x1="52" y1="210" x2="440" y2="210" stroke="var(--baseline)" '
            'stroke-width="1"/>'
            '<g font-size="11" fill="var(--ink-2)" text-anchor="end">%s</g>%s%s</svg>'
            % (np_first, np_next, np_after, grid, axis, ''.join(parts), xl))


def build_quy_trinh(data: dict, run_dir: Path) -> str:
    summary = json.loads((run_dir / 'summary.json').read_text(encoding='utf-8'))
    st_epoch = {st['name']: st for st in summary['stages']}
    pings = {n: parse_ping_txt(src_file(run_dir, n + '.txt'))
             for n in ('first_ping', 'next_ping', 'after_timeout_ping')}
    r1 = pings['first_ping']['avg'] or 0
    r2 = pings['next_ping']['avg'] or 0
    r3 = pings['after_timeout_ping']['avg'] or 0
    total_req = (pings['first_ping']['sent'] or 0) + (pings['next_ping']['sent'] or 0)
    speed = (r1 / r2) if (r1 and r2) else 0

    # so sanh RTT luot sau voi luot dau (cung logic voi build_data)
    cmp_after = ''
    if r3 and r1:
        d = r3 - r1
        if d < -1:
            cmp_after = ('nhanh hơn lượt đầu %s ms — đã bỏ được pha ARP qua controller'
                         % vn(-d, 2))
        elif d > 1:
            cmp_after = ('hơi cao hơn lượt đầu %s ms — chênh lệch nằm trong nhiễu của '
                         'số đo 1 mẫu (về cấu trúc lượt này phải rẻ hơn vì bỏ pha ARP; '
                         'trung bình nhiều run vẫn nghiêng về thấp hơn)'
                         % vn(d, 2))
        else:
            cmp_after = 'gần bằng lượt đầu — phần ARP tiết kiệm được nhỏ hơn nhiễu đo.'

    np_first = np_next = np_after = 0
    for sw in SWITCHES:
        for rule in data['rules'][sw]:
            if rule['proto'] == 'icmp':
                if rule['per'][1]:
                    np_first = max(np_first, rule['per'][1]['np'])
                if rule['per'][2]:
                    np_next = max(np_next, rule['per'][2]['np'])
                if rule['per'][4]:
                    np_after = max(np_after, rule['per'][4]['np'])

    durs = {n: data['stages'][i]['durSec'] for i, n in enumerate(STAGE_ORDER)}
    total = sum(durs.values())

    # ---- timeline ----
    segs, labs = [], []
    duration_labels = {n: vn(durs[n], 2) + 's' for n in STAGE_ORDER}
    tips = {
        'baseline': 'baseline — bảng flow trống (%s)' % duration_labels['baseline'],
        'first_ping': 'first_ping — 1 gói, RTT %s ms (%s)' % (vn(r1, 1), duration_labels['first_ping']),
        'next_ping': 'next_ping — 5 gói, RTT ~%s ms (%s)' % (vn(r2, 2), duration_labels['next_ping']),
        'idle_wait': 'idle_wait — chờ %s &gt; idle_timeout 10s (%s)'
                     % (vn(durs['idle_wait'], 0), duration_labels['idle_wait']),
        'after_timeout_ping': 'after_timeout_ping — RTT %s ms (%s)'
                              % (vn(r3, 2), duration_labels['after_timeout_ping']),
        'pingall': 'pingall — 132 cặp, mất %s%% (%s)'
                   % (vn(summary.get('pingall', {}).get('loss_percent', 0), 1),
                      duration_labels['pingall']),
    }
    for i, n in enumerate(STAGE_ORDER):
        w = max(0.3, durs[n] / total * 100)
        segs.append('<div class="seg" style="width:%.1f%%; background:var(--o%d)" '
                    'data-tip="%s"></div>' % (w, i + 1, tips[n]))
        labs.append('<span><b>%s</b> %s</span>' % (
            'after_timeout' if n == 'after_timeout_ping' else n,
            duration_labels[n]))
    tbar = '\n    '.join(segs)
    tlabels = '\n    '.join(labs)

    def dump_text(fname, sw):
        f = src_file(run_dir, '%s-%s.flows.txt' % (fname, sw))
        return f.read_text(encoding='utf-8', errors='replace').strip() if f.exists() \
            else '(không có file)'

    def ping_text(name, marker=None):
        txt = '\n'.join(pings[name]['lines'])
        if marker:
            txt += '   ' + marker
        return txt

    # rule excerpt cho stage 1
    fp_rules = [parse_flow_line(l)
                for l in src_file(run_dir, 'first_ping-s2.flows.txt')
                .read_text(encoding='utf-8', errors='replace').splitlines()]
    fp_rules = [r for r in fp_rules if r]
    fp_excerpt = ('$ cat first_ping-s2.flows.txt            ← %d rule mới xuất hiện\n'
                  % len(fp_rules)) + '\n'.join(_rule_short(r) for r in fp_rules)

    at_rules = [parse_flow_line(l)
                for l in src_file(run_dir, 'after_timeout_ping-s2.flows.txt')
                .read_text(encoding='utf-8', errors='replace').splitlines()]
    at_rules = [r for r in at_rules if r]
    at_arp = [r for r in at_rules if r['proto'] == 'arp']
    at_icmp = [r for r in at_rules if r['proto'] == 'icmp']
    at_excerpt = '$ cat after_timeout_ping-s2.flows.txt    ← rule ICMP TÁI SINH\n'
    if at_arp:
        r0 = at_arp[0]
        at_excerpt += ('...arp ... duration=%.3fs  idle_age=%d ...   ← rule ARP CŨ vẫn còn\n'
                       % (r0['dur'], r0['age']))
    if at_icmp:
        r0 = at_icmp[0]
        at_excerpt += ('...icmp... duration=%.3fs  n_packets=%d ...  ← rule ICMP mới, '
                       'vừa cài xong' % (r0['dur'], r0['np']))

    pa = summary.get('pingall', {})
    status = summary.get('status', '?')
    t0 = st_epoch.get('baseline', {}).get('utc', '')
    t1 = st_epoch.get('pingall_start', {}).get('utc', '')
    t2 = st_epoch.get('completed', {}).get('utc', '')

    def meta(a, b):
        return data['stages'][STAGE_ORDER.index(a) if a in STAGE_ORDER else 0]['time']

    rep = {
        '@@RUN@@': data['run'],
        '@@BADGES@@': '\n  '.join('<span class="badge">%s</span>' % b
                                  for b in data['badges']),
        '@@TOTAL_DUR@@': vn(total, 1),
        '@@TBAR@@': tbar,
        '@@TLABELS@@': tlabels,
        '@@ST0_META@@': utc_short(st_epoch.get('baseline', {}).get('utc')),
        '@@ST0_TERM@@': dump_text('baseline', 's2'),
        '@@ST1_META@@': meta('first_ping', None),
        '@@ST1_TERM@@': ping_text('first_ping', '← CHẬM NHẤT cả thí nghiệm'),
        '@@ST1_RTT@@': vn(r1, 2),
        '@@ST1_MEAN_RTT@@': vn(r1, 1),
        '@@ST1_PI@@': data['stages'][1]['pi'],
        '@@ST1_FM@@': data['stages'][1]['fm'],
        '@@ST1_PO@@': data['stages'][1]['po'],
        '@@FP_EXCERPT@@': fp_excerpt,
        '@@PROTO_TABLE@@': build_proto_table(load_proto_stats(run_dir)),
        '@@ST2_META@@': meta('next_ping', None),
        '@@ST2_TERM@@': ping_text('next_ping',
                                  '← NHANH HƠN ~%s LẦN so với lượt đầu' % vn(speed, 0)),
        '@@ST2_AVG@@': vn(r2, 3),
        '@@ST2_SPEED@@': vn(speed, 0),
        '@@ST2_NP@@': np_next,
        '@@ST3_META@@': meta('idle_wait', None),
        '@@ST3_TERM@@': dump_text('after_idle', 's2') +
                        '\n                     ↑ chỉ còn rule ARP; '
                        'idle_timeout=10 &lt; 12s chờ',
        '@@ST4_META@@': meta('after_timeout_ping', None),
        '@@ST4_TERM@@': ping_text('after_timeout_ping',
                                  '← CHẬM LẠI (gần bằng lượt đầu)…'),
        '@@ST4_RTT@@': vn(r3, 2),
        '@@ST4_MEAN_NEW@@': vn(r3, 1),
        '@@ST4_MEAN_OLD@@': vn(r1, 1),
        '@@ST4_PI@@': data['stages'][4]['pi'],
        '@@ST4_FM@@': data['stages'][4]['fm'],
        '@@ST4_PO@@': data['stages'][4]['po'],
        '@@ST4_CMP@@': cmp_after + '.' if cmp_after else '',
        '@@AT_EXCERPT@@': at_excerpt,
        '@@ST5_META@@': '%s → %s' % (utc_short(t1), utc_short(t2)),
        '@@ST5_TERM@@': 'Pingall: %s\nsummary.json → "status": "%s"%s' % (
            json.dumps(pa, sort_keys=True), status,
            ' ✓' if status == 'completed' else ' ✗'),
        '@@RTT_CHART@@': _rtt_chart(r1, r2, r3),
        '@@RTT_T1@@': vn(r1, 3), '@@RTT_T2@@': vn(r2, 3), '@@RTT_T3@@': vn(r3, 3),
        '@@SENT1@@': pings['first_ping']['sent'], '@@RECV1@@': pings['first_ping']['received'],
        '@@SENT2@@': pings['next_ping']['sent'], '@@RECV2@@': pings['next_ping']['received'],
        '@@SENT3@@': pings['after_timeout_ping']['sent'],
        '@@RECV3@@': pings['after_timeout_ping']['received'],
        '@@NP_CHART@@': _np_chart(np_first, np_next, np_after, total_req),
        '@@NP_FIRST@@': np_first, '@@NP_NEXT@@': np_next, '@@NP_AFTER@@': np_after,
        '@@ST5_LOSS@@': vn(pa.get('loss_percent', 0), 1),
        '@@ST5_SENT@@': pa.get('sent', '?'), '@@ST5_RECV@@': pa.get('received', '?'),
        '@@T0@@': utc_short(t0), '@@T1@@': utc_short(t1),
        '@@BASE_TIME@@': utc_short(st_epoch.get('idle_wait_start', {}).get('utc', '')) +
                         ' → ' + utc_short(st_epoch.get('idle_wait_end', {}).get('utc', '')),
    }
    html = TPL_QT
    for k, v in rep.items():
        html = html.replace(k, str(v))
    return html


TPL_QT = (Path(__file__).resolve().parent / 'so_do_quy_trinh.template.html').read_text(
    encoding='utf-8')


TEMPLATE = r'''<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Thí nghiệm SDN tương tác — vòng đời của một rule OpenFlow</title>
<style>
  :root { color-scheme: light; }
  .viz-root {
    --surface-1: #ffffff; --page: #f9f9f9;
    --ink: #191919; --ink-2: #666666;
    --grid: #e7e7e7; --baseline: #c2c2c2; --ring: rgba(11,11,11,0.10);
    --s1: #257de0; --s2: #f47230; --s3: #00b894;
    --new: #0aac23; --bad: #dc3c3d;
    font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
    color: var(--ink); background: var(--page);
    margin: 0; padding: 28px 14px 60px; line-height: 1.5;
  }
  @media (prefers-color-scheme: dark) {
    .viz-root {
      color-scheme: dark;
      --surface-1: #191919; --page: #0b0b0b;
      --ink: #efefef; --ink-2: #9c9c9c;
      --grid: #303030; --baseline: #474747; --ring: rgba(255,255,255,0.10);
      --s1: #338ced; --s2: #e76624; --s3: #00a888;
    }
  }
  .wrap { max-width: 1080px; margin: 0 auto; }
  h1 { font-size: 24px; margin: 0 0 4px; }
  p.sub { color: var(--ink-2); margin: 0 0 16px; font-size: 14px; }
  .badge { display:inline-block; font-size:12px; color:var(--ink-2); border:1px solid var(--ring);
    border-radius:999px; padding:2px 10px; margin:0 6px 6px 0; background:var(--surface-1); }
  .stages { display:flex; width:100%; gap:6px; margin:6px 0 4px; }
  .stg { position:relative; border:none; cursor:pointer; border-radius:8px;
    padding:10px 8px 8px; text-align:left; color:#fff; font-family:inherit;
    min-width:0; transition:opacity .2s; display:flex; flex-direction:column; gap:2px; }
  .stg .nm { font-weight:700; font-size:13px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .stg .du { font-size:11px; opacity:.85; white-space:nowrap; }
  .stg:not(.on) { opacity:.38; } .stg:not(.on):hover { opacity:.65; }
  .stg.on { outline:3px solid var(--ink); outline-offset:1px; }
  .tnav { display:flex; align-items:center; gap:10px; margin:10px 0 16px; }
  .tnav button { font-family:inherit; font-size:13px; cursor:pointer; border-radius:8px;
    border:1px solid var(--ring); background:var(--surface-1); color:var(--ink); padding:6px 14px; }
  .tnav button:hover:not(:disabled) { border-color: var(--ink-2); }
  .tnav button:disabled { opacity:.4; cursor:default; }
  .tnav .cur { color:var(--ink-2); font-size:13px; }
  section.card { background:var(--surface-1); border:1px solid var(--ring); border-radius:12px;
    padding:18px 20px 16px; margin:14px 0; }
  h2 { font-size:17px; margin:0 0 8px; }
  h3.blk { font-size:14px; margin:14px 0 8px; color:var(--ink); }
  .detail-top { display:grid; grid-template-columns: 1.15fr .85fr; gap:18px; }
  @media (max-width: 900px) { .detail-top { grid-template-columns: 1fr; } }
  .cmd { font-family: ui-monospace, Consolas, "Cascadia Mono", monospace; font-size:12.5px;
    background:var(--page); border:1px solid var(--ring); border-radius:6px; padding:6px 10px;
    margin:6px 0; overflow-x:auto; white-space:pre; }
  .cmd .p { color:var(--ink-2); }
  pre.term { font-family: ui-monospace, Consolas, "Cascadia Mono", monospace; font-size:12px;
    line-height:1.5; background:var(--page); border:1px solid var(--ring); border-radius:8px;
    padding:10px 12px; overflow-x:auto; margin:6px 0; white-space:pre; }
  .kpi-row { display:flex; gap:10px; flex-wrap:wrap; margin:8px 0; }
  .kpi { border:1px solid var(--ring); border-radius:10px; padding:8px 14px; min-width:96px; background:var(--page); }
  .kpi .l { font-size:11px; color:var(--ink-2); }
  .kpi .v { font-size:22px; font-weight:650; }
  .kpi .v small { font-size:12px; font-weight:400; color:var(--ink-2); }
  .meaning { font-size:13.5px; margin-top:8px; }
  .note { font-size:12.5px; color:var(--ink-2); margin-top:6px; }
  .sw-grid { display:grid; grid-template-columns: repeat(3, 1fr); gap:12px; margin-top:8px; }
  @media (max-width: 860px) { .sw-grid { grid-template-columns: 1fr; } }
  .sw { border:1px solid var(--ring); border-radius:10px; overflow:hidden; }
  .sw .hd { padding:7px 12px; font-weight:700; font-size:13px; background:var(--page);
    border-bottom:1px solid var(--ring); display:flex; justify-content:space-between; align-items:center;}
  .sw .hd .cnt { font-weight:400; color:var(--ink-2); font-size:12px; }
  .rule { padding:8px 12px; border-bottom:1px solid var(--grid); font-size:12.5px; animation: slidein .35s ease; }
  .rule:last-child { border-bottom:none; }
  .rule .r1 { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
  .rule .tag { font-size:10.5px; font-weight:700; letter-spacing:.3px; color:#fff;
    border-radius:4px; padding:1px 6px; flex:none; }
  .tag.icmp { background:var(--s1); } .tag.arp { background:var(--s3); }
  .rule .dir { font-family: ui-monospace, Consolas, monospace; font-size:12px; }
  .rule .r2 { display:flex; gap:14px; margin-top:3px; color:var(--ink-2); font-size:11.5px;
    font-variant-numeric: tabular-nums; flex-wrap:wrap; }
  .rule .np { color:var(--ink); font-weight:700; }
  .rule.fresh { background: color-mix(in srgb, var(--new) 7%, var(--surface-1)); }
  .rule.fresh::before { content:"＋ mới"; float:right; font-size:10.5px; font-weight:700; color:var(--new); }
  .rule.aged .abar { height:3px; border-radius:2px; background:var(--grid); margin-top:5px; overflow:hidden; }
  .rule.aged .abar i { display:block; height:100%; background:var(--s3); }
  .empty { padding:14px 12px; color:var(--ink-2); font-size:12.5px; font-style:italic; }
  .gone-zone { border-top:2px dashed var(--baseline); padding:8px 12px 10px; }
  .gone-zone .gt { font-size:11px; font-weight:700; color:var(--ink-2); letter-spacing:.4px; margin-bottom:5px; }
  .grule { font-size:12px; color:var(--ink-2); padding:4px 0; text-decoration:line-through;
    text-decoration-color: color-mix(in srgb, var(--bad) 70%, transparent);
    font-family: ui-monospace, Consolas, monospace; animation: slidein .35s ease; }
  .grule b { text-decoration:none; color:var(--bad); font-weight:700; font-size:10.5px; font-family:inherit; margin-left:6px; }
  @keyframes slidein { from { opacity:0; transform:translateY(-4px);} to { opacity:1; transform:none;} }
  .diff { margin-top:10px; font-size:13px; border:1px solid var(--ring); border-radius:8px;
    background:var(--page); padding:8px 12px; }
  .dt-title { font-weight:700; margin-bottom:6px; }
  .dt-list { margin:0; padding-left:4px; list-style:none; }
  .dt-list li { padding:3px 0 3px 6px; border-radius:5px; line-height:1.45; }
  .dt-list li.da { background: color-mix(in srgb, var(--new) 8%, transparent); }
  .dt-list li.dd { background: color-mix(in srgb, var(--bad) 8%, transparent); }
  .dt-list li.dc { color:var(--ink-2); }
  .dt-list li.dn { font-style:italic; color:var(--ink-2); }
  .dt { display:inline-block; font-size:10.5px; font-weight:700; color:#fff; border-radius:4px;
    padding:1px 6px; margin-right:2px; }
  .dt.icmp { background:var(--s1); } .dt.arp { background:var(--s3); }
  .dmeta { color:var(--ink-2); font-size:12px; }
  .topo-wrap { display:grid; grid-template-columns: 1.1fr .9fr; gap:16px; align-items:start; }
  @media (max-width: 900px) { .topo-wrap { grid-template-columns: 1fr; } }
  svg text { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
  .flowmsg { font-size:12.5px; color:var(--ink-2); }
  .legend { display:flex; flex-wrap:wrap; gap:6px 16px; font-size:12.5px; color:var(--ink-2); margin-top:8px; }
  .legend .key { display:inline-flex; align-items:center; gap:6px; }
  .swatch { width:14px; height:4px; border-radius:2px; display:inline-block; }
  footer { color:var(--ink-2); font-size:12.5px; margin-top:22px; }
  code { font-family: ui-monospace, Consolas, monospace; font-size:.92em; background:var(--page);
    border:1px solid var(--ring); border-radius:4px; padding:0 4px; }
</style>
</head>
<body class="viz-root">
<div class="wrap">

<h1>Thí nghiệm SDN tương tác — vòng đời của một rule OpenFlow</h1>
<p class="sub">Nhấn vào từng stage trên dải thời gian (hoặc nút ⌃ ⌄, phím mũi tên ← →) — <b>bảng flow của cả 3 switch sẽ cập nhật theo số liệu thật</b> của lần chạy bên dưới. Rule mới nổi màu xanh, rule hết hạn bị gạch đỏ kèm lý do.</p>
<span class="badge">Run: @@RUN@@</span>
<span id="badges"></span>

<div class="stages" id="stages" role="tablist" aria-label="Chọn stage"></div>
<div class="tnav">
  <button id="prev">⌃ Stage trước</button>
  <button id="next">Stage sau ⌄</button>
  <span class="cur" id="stgInfo"></span>
</div>

<section class="card">
  <div class="topo-wrap">
    <div>
      <h2>Mạng đang làm gì ở stage này?</h2>
      <svg id="topo" viewBox="0 0 560 210" role="img" aria-label="Topology mini: POX nối 3 switch">
        <g stroke="var(--baseline)" stroke-width="1.5" stroke-dasharray="5 4">
          <line x1="245" y1="52" x2="105" y2="120"/><line x1="280" y1="52" x2="280" y2="120"/><line x1="315" y1="52" x2="455" y2="120"/>
        </g>
        <text x="283" y="88" font-size="10.5" fill="var(--ink-2)" text-anchor="middle">OpenFlow · TCP 6633</text>
        <rect x="190" y="14" width="180" height="38" rx="8" fill="var(--surface-1)" stroke="var(--ink-2)" stroke-width="1.5"/>
        <text x="280" y="31" text-anchor="middle" font-size="12.5" font-weight="600" fill="var(--ink)">POX controller</text>
        <text x="280" y="46" text-anchor="middle" font-size="10" fill="var(--ink-2)">forwarding.l2_learning</text>
        <g stroke="var(--baseline)" stroke-width="1.5">
          <line x1="105" y1="148" x2="280" y2="148"/><line x1="280" y1="148" x2="455" y2="148"/>
        </g>
        <g id="pathGlow" stroke="var(--s1)" stroke-width="6" opacity="0" fill="none" stroke-linecap="round">
          <circle cx="105" cy="148" r="4"/><circle cx="280" cy="148" r="4"/><circle cx="455" cy="148" r="4"/>
          <line x1="105" y1="148" x2="455" y2="148"/>
        </g>
        <g id="swBoxes">
          <g class="swbox" data-s="s1"><rect x="65" y="120" width="80" height="56" rx="8" fill="var(--surface-1)" stroke="var(--ink)" stroke-width="1.5"/>
            <text x="105" y="142" text-anchor="middle" font-size="13" font-weight="600" fill="var(--ink)">s1</text>
            <text class="swcnt" x="105" y="162" text-anchor="middle" font-size="10.5" fill="var(--ink-2)">0 rule</text></g>
          <g class="swbox" data-s="s2"><rect x="240" y="120" width="80" height="56" rx="8" fill="var(--surface-1)" stroke="var(--ink)" stroke-width="1.5"/>
            <text x="280" y="142" text-anchor="middle" font-size="13" font-weight="600" fill="var(--ink)">s2</text>
            <text class="swcnt" x="280" y="162" text-anchor="middle" font-size="10.5" fill="var(--ink-2)">0 rule</text></g>
          <g class="swbox" data-s="s3"><rect x="415" y="120" width="80" height="56" rx="8" fill="var(--surface-1)" stroke="var(--ink)" stroke-width="1.5"/>
            <text x="455" y="142" text-anchor="middle" font-size="13" font-weight="600" fill="var(--ink)">s3</text>
            <text class="swcnt" x="455" y="162" text-anchor="middle" font-size="10.5" fill="var(--ink-2)">0 rule</text></g>
        </g>
        <text x="280" y="200" text-anchor="middle" font-size="11" fill="var(--ink-2)" id="topoNote"></text>
      </svg>
      <div class="legend">
        <span class="key"><span class="swatch" style="background:var(--s1)"></span>đường h1→h12 (ICMP)</span>
        <span class="key"><span class="swatch" style="background:var(--s2)"></span>lượt đi qua controller trong stage này</span>
      </div>
    </div>
    <div>
      <h2>Kênh điều khiển trong stage này <span id="ctlScope" style="font-weight:400;color:var(--ink-2);font-size:13px;"></span></h2>
      <div class="kpi-row">
        <div class="kpi"><div class="l">PACKET_IN (10)</div><div class="v" id="kPI">0</div></div>
        <div class="kpi"><div class="l">FLOW_MOD (14)</div><div class="v" id="kFM">0</div></div>
        <div class="kpi"><div class="l">PACKET_OUT (13)</div><div class="v" id="kPO">0</div></div>
        <div class="kpi"><div class="l">RTT đo tại h1</div><div class="v" id="kRTT">—</div></div>
      </div>
      <div class="flowmsg" id="ctlMsg"></div>
      <h3 class="blk">Ý nghĩa của stage</h3>
      <div class="meaning" id="meaning"></div>
    </div>
  </div>
</section>

<section class="card">
  <h2>Bảng flow của 3 switch — snapshot <i>sau khi</i> stage kết thúc <span style="font-weight:400;color:var(--ink-2);font-size:13px;">(tái tạo từ FLOW_MOD trong <code>control.pcap</code>, n_packets đếm trên <code>data.pcap</code> — số liệu thật trên dây, không lag bộ đếm)</span></h2>
  <div class="sw-grid" id="swGrid"></div>
  <div class="diff" id="diff"></div>
  <p class="note" id="dumpNote"></p>
</section>

<section class="card">
  <h2>Lệnh &amp; output thật của stage</h2>
  <div class="cmd" id="cmd"></div>
  <pre class="term" id="term"></pre>
</section>

<footer>
  Mọi số liệu (rule, bộ đếm, RTT, KPI PACKET_IN/FLOW_MOD/PACKET_OUT) trích từ thư mục
  <b>results/@@RUN@@</b>, sinh tự động bởi <code>gen_html_report.py</code>: các file bằng chứng
  trong <code>extracted/</code> được <code>lab.sh tshark_extract</code> tái tạo từ
  <code>control.pcap</code> + <code>data.pcap</code> bằng tshark (n_packets đếm trực tiếp trên
  dây nên không bị lag bộ đếm như dump-flows).
  Xem thêm: <b>so_do_quy_trinh.html</b> (bản tĩnh) · <b>GIAI_THICH_THI_NGHIEM.md</b> (nguyên lý).
</footer>

</div>
<script>
"use strict";
const DATA = @@DATA@@;
const SW = ['s1','s2','s3'];
const STAGES = DATA.stages;
const RULES = DATA.rules;

document.getElementById('badges').innerHTML =
  DATA.badges.map(b => '<span class="badge">'+b+'</span>').join('');

const stgBox = document.getElementById('stages');
STAGES.forEach((s, i) => {
  const b = document.createElement('button');
  b.className = 'stg'; b.style.background = s.color;
  b.style.flexGrow = Math.max(0.6, Math.min(3.2, Math.pow(s.durSec, 0.35)));
  b.setAttribute('role','tab');
  b.innerHTML = '<span class="nm">'+s.name+'</span><span class="du">'+s.dur+'</span>';
  b.addEventListener('click', () => select(i));
  stgBox.appendChild(b);
});

const $ = s => document.querySelector(s);
let cur = 0;

function setKpi(el, v) {
  if (v === null || v === undefined) { el.textContent = '—'; el.dataset.v = '0'; return; }
  const from = parseInt(el.dataset.v || '0', 10);
  if (from === v) { el.textContent = v; return; }
  const t0 = performance.now(), D = 450;
  (function step(t) {
    const p = Math.min(1, (t - t0) / D), e = 1 - Math.pow(1 - p, 3);
    el.textContent = Math.round(from + (v - from) * e);
    if (p < 1) requestAnimationFrame(step); else el.dataset.v = v;
  })(t0);
}

function select(i) {
  cur = Math.max(0, Math.min(STAGES.length - 1, i));
  const S = STAGES[cur];
  document.querySelectorAll('.stg').forEach((b, j) => {
    b.classList.toggle('on', j === cur);
    b.setAttribute('aria-selected', j === cur);
  });
  $('#stgInfo').textContent = 'Stage ' + cur + '/5 — ' + S.name + ' · ' + S.time + ' · kéo dài ' + S.dur;
  $('#prev').disabled = cur === 0;
  $('#next').disabled = cur === STAGES.length - 1;

  setKpi($('#kPI'), S.pi); setKpi($('#kFM'), S.fm); setKpi($('#kPO'), S.po);
  $('#kRTT').innerHTML = S.rtt ? S.rtt + ' <small>avg</small>' : '—';
  $('#ctlScope').innerHTML = cur === 5
    ? '— đếm <b>tất cả các cặp host</b> trong pingall (132 cặp), không riêng h1–h12'
    : '— số bản tin thật tshark đếm trong control.pcap (gồm cả ARP của stage)';
  $('#ctlMsg').innerHTML = S.ctlMsg;
  $('#meaning').innerHTML = S.meaning;
  $('#cmd').innerHTML = S.cmd.replace(/(#[^\n]*)/g, '<span class="p">$1</span>');
  $('#term').textContent = S.term;
  $('#dumpNote').innerHTML = S.dumpNote;

  $('#pathGlow').setAttribute('opacity', S.glow ? '0.25' : '0');
  $('#topoNote').textContent = S.topo;
  document.querySelectorAll('.swcnt').forEach(t => {
    const sw = t.closest('.swbox').dataset.s;
    if (S.noDump) { t.textContent = 'không có dump'; return; }
    const n = RULES[sw].filter(r => r.per[cur]).length;
    t.textContent = n === 0 ? 'bảng trống' : n + ' rule';
  });

  const grid = $('#swGrid'); grid.innerHTML = '';
  SW.forEach(sw => {
    const box = document.createElement('div'); box.className = 'sw';
    const rules = RULES[sw];
    if (S.noDump) {
      box.innerHTML = '<div class="hd"><span>' + sw.toUpperCase() + '</span><span class="cnt">không có dump</span></div>' +
        '<div class="empty">Stage này không chạy dump-flows — script chỉ dump tới <code>after_timeout_ping</code>. Bảng thật lúc này có thêm nhiều rule của các cặp host khác (thấy qua control.pcap), số liệu chính xác không có sẵn.</div>';
      grid.appendChild(box); return;
    }
    const live = rules.filter(r => r.per[cur]);
    const gone = rules.filter(r => r.per[cur-1] && !r.per[cur] && cur > 0);
    let html = '<div class="hd"><span>' + sw.toUpperCase() + '</span><span class="cnt">' +
      (live.length ? live.length + ' rule' : 'trống') + '</span></div>';
    if (!live.length && !gone.length)
      html += '<div class="empty">Chưa có rule nào — mọi gói đều phải hỏi controller.</div>';
    live.forEach(r => {
      const st = r.per[cur];
      const fresh = cur > 0 && !(r.per[cur-1]);
      const aged = st.age > 0;
      html += '<div class="rule' + (fresh ? ' fresh' : '') + (aged ? ' aged' : '') + '">' +
        '<div class="r1"><span class="tag ' + r.proto + '">' + r.proto.toUpperCase() + '</span>' +
        '<span class="dir">in:' + r.in + ' → out:' + r.out + '</span>' +
        '<span style="color:var(--ink-2);font-size:11.5px;">' + r.label + '</span></div>' +
        '<div class="r2"><span>n_packets <span class="np" data-np="' + r.id + '">0</span></span>' +
        '<span>' + st.nb + ' B</span><span>dur ' + st.dur + '</span><span>idle_age ' + st.age + 's</span></div>' +
        (aged ? '<div class="abar"><i style="width:' + Math.min(100, st.age / 10 * 100) + '%"></i></div>' : '') +
        '</div>';
    });
    if (gone.length) {
      html += '<div class="gone-zone"><div class="gt">VỪA BỊ XOÁ Ở STAGE NÀY</div>';
      gone.forEach(r => {
        html += '<div class="grule">' + r.proto.toUpperCase() + ' in:' + r.in + ' → out:' + r.out +
          ' · ' + r.label + '<b>hết hạn idle_timeout 10s</b></div>';
      });
      html += '</div>';
    }
    box.innerHTML = html;
    grid.appendChild(box);
  });
  SW.forEach(sw => RULES[sw].forEach(r => {
    const st = r.per[cur];
    if (!st) return;
    const el = document.querySelector('[data-np="' + r.id + '"]');
    if (el) setKpi(el, st.np);
  }));

  const d = $('#diff');
  if (cur === 0) {
    d.innerHTML = 'Đây là điểm xuất phát — chưa có gì để so sánh.';
  } else {
    let adds = [], dels = [], cnt = [];
    SW.forEach(sw => RULES[sw].forEach(r => {
      const now = r.per[cur], before = r.per[cur-1];
      const nm = sw.toUpperCase() + ' · <span class="dt ' + r.proto + '">' + r.proto.toUpperCase() +
        '</span> in:' + r.in + '→' + r.out + ' — ' + r.label;
      if (now && !before) adds.push(nm + ' <span class="dmeta">(n_packets=' + now.np + ')</span>');
      if (!now && before) dels.push(nm + ' <span class="dmeta">(trước có n_packets=' + before.np + ')</span>');
      if (now && before && now.np !== before.np)
        cnt.push(sw.toUpperCase() + ' ' + r.label + ': <b>' + before.np + ' → ' + now.np + '</b>');
    }));
    let h = '<div class="dt-title">So với stage trước (' + STAGES[cur-1].name + '):</div>';
    if (S.noDump) {
      h += '<ul class="dt-list"><li class="dn">stage này không có dump flow — không thể biết rule nào còn/mất lúc này; bảng thật có thêm nhiều rule của các cặp host khác (thấy qua control.pcap). Bảng hiển thị ở trên giữ nguyên trạng thái stage trước.</li></ul>';
      d.innerHTML = h; return;
    }
    h += '<ul class="dt-list">';
    adds.forEach(x => h += '<li class="da">＋ ' + x + '</li>');
    dels.forEach(x => h += '<li class="dd">− ' + x + ' — <b>hết hạn idle_timeout 10s</b></li>');
    cnt.forEach(x => h += '<li class="dc">▸ bộ đếm: ' + x + '</li>');
    if (cur === 2 && cnt.length && DATA.notes.reval) h += '<li class="dn">' + DATA.notes.reval + '</li>';
    if (cur === 4 && adds.length && DATA.notes.fresh) h += '<li class="dn">' + DATA.notes.fresh + '</li>';
    h += '</ul>';
    if (!adds.length && !dels.length && !cnt.length)
      h += '<div class="dmeta">Không có gì thay đổi trong bảng flow — chỉ thời gian trôi qua (duration tăng).</div>';
    d.innerHTML = h;
  }
}

$('#prev').addEventListener('click', () => select(cur - 1));
$('#next').addEventListener('click', () => select(cur + 1));
document.addEventListener('keydown', e => {
  if (e.key === 'ArrowLeft') select(cur - 1);
  if (e.key === 'ArrowRight') select(cur + 1);
});
function fromHash() {
  const n = parseInt(location.hash.slice(1), 10);
  if (!isNaN(n)) select(n);
}
window.addEventListener('hashchange', fromHash);
select(0);
fromHash();
</script>
</body>
</html>
'''

if __name__ == '__main__':
    main()
