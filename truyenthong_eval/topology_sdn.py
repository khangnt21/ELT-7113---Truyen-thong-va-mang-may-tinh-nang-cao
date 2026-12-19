#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Topology from Bao_cao_OpenFlow10_POX.docx; supports Mininet on Python 2/3."""
from __future__ import print_function

import argparse
import datetime
import io
import json
import os
import re
import signal
import subprocess
import time

from mininet.cli import CLI
from mininet.log import setLogLevel
from mininet.net import Mininet
from mininet.node import OVSSwitch, RemoteController
from mininet.topo import Topo


class ReportTopology(Topo):
    def build(self):
        switches = [self.addSwitch('s%d' % n, dpid='%016x' % n,
                                   protocols='OpenFlow10', failMode='secure')
                    for n in range(1, 4)]
        for n in range(1, 13):
            host = self.addHost('h%d' % n, ip='10.0.0.%d/24' % n,
                                mac='02:00:00:00:00:%02x' % n)
            self.addLink(host, switches[(n - 1) // 4],
                         port1=0, port2=(n - 1) % 4 + 1)
        self.addLink(switches[0], switches[1], port1=5, port2=5)
        self.addLink(switches[1], switches[2], port1=6, port2=5)


def write_text(path, text):
    with io.open(path, 'w', encoding='utf-8') as handle:
        if not isinstance(text, type(u'')):
            text = text.decode('utf-8', 'replace')
        handle.write(text)


def command(args):
    return subprocess.check_output(args).decode('utf-8', 'replace')


def experiment(net, directory):
    summary = {'stages': [], 'flows': {}, 'pings': {}}
    capture = None
    capture_log = open(os.path.join(directory, 'data-capture.log'), 'w')

    def mark(name):
        stamp = {'name': name, 'epoch': time.time(),
                 'utc': datetime.datetime.utcnow().isoformat() + 'Z'}
        summary['stages'].append(stamp)
        print('STAGE: %s %s' % (name, stamp['utc']))
        write_text(os.path.join(directory, 'summary.json'),
                   json.dumps(summary, indent=2, sort_keys=True))

    def dump(stage):
        summary['flows'][stage] = {}
        for switch in net.switches:
            text = command(['ovs-ofctl', '-O', 'OpenFlow10',
                            'dump-flows', switch.name])
            write_text(os.path.join(directory, '%s-%s.flows.txt' %
                                    (stage, switch.name)), text)
            rows = []
            for line in text.splitlines():
                if ('nw_src=10.0.0.1,' in line and
                        'nw_dst=10.0.0.12,' in line and
                        re.search(r'\bicmp\b', line)):
                    match = re.search(r'n_packets=(\d+)', line)
                    rows.append({'raw': line,
                                 'n_packets': int(match.group(1)) if match else None})
            summary['flows'][stage][switch.name] = rows

    def ping(name, count, interval=None):
        mark(name + '_start')
        cmd = 'ping -n -c %d -W 2 ' % count
        if interval is not None:
            cmd += '-i %s ' % interval
        text = net.get('h1').cmd(cmd + '10.0.0.12')
        write_text(os.path.join(directory, name + '.txt'), text)
        match = re.search(r'(\d+) packets transmitted, (\d+) received', text)
        if not match:
            raise RuntimeError('Cannot parse ping result: ' + text)
        summary['pings'][name] = {'sent': int(match.group(1)),
                                  'received': int(match.group(2))}
        dump(name)
        mark(name + '_end')

    try:
        # Disable unrelated IPv6 traffic; IPv4 ARP stays dynamic.
        for host in net.hosts:
            host.cmd('sysctl -qw net.ipv6.conf.all.disable_ipv6=1')
            host.cmd('sysctl -qw net.ipv6.conf.default.disable_ipv6=1')
        capture = subprocess.Popen(
            ['tcpdump', '-i', 's1-eth5', '-n', '-s', '0', '-U', '-Z', 'root',
             '-w', os.path.join(directory, 'data.pcap'), 'arp or icmp'],
            stdout=capture_log, stderr=capture_log)
        deadline = time.time() + 5
        while time.time() < deadline:
            if capture.poll() is not None:
                raise RuntimeError('Data capture failed; see data-capture.log')
            with open(os.path.join(directory, 'data-capture.log')) as handle:
                if 'listening on' in handle.read():
                    break
            time.sleep(0.1)
        else:
            raise RuntimeError('Data capture did not become ready')
        mark('baseline')
        dump('baseline')
        for switch in net.switches:
            write_text(os.path.join(directory, switch.name + '-ports.txt'),
                       command(['ovs-ofctl', '-O', 'OpenFlow10', 'show', switch.name]))
        ping('first_ping', 1)
        ping('next_ping', 5, '0.2')
        mark('idle_wait_start')
        time.sleep(12)
        dump('after_idle')
        mark('idle_wait_end')
        ping('after_timeout_ping', 1)
        mark('pingall_start')
        loss = net.pingAll(timeout='2')
        total = len(net.hosts) * (len(net.hosts) - 1)
        lost = int(round(loss * total / 100.0))
        summary['pingall'] = {'sent': total, 'received': total - lost,
                              'lost': lost, 'loss_percent': loss}
        summary['status'] = 'completed'
        mark('completed')
        print(json.dumps(summary['pingall'], sort_keys=True))
    except BaseException as exc:
        summary['status'] = 'failed'
        summary['error'] = str(exc)
        raise
    finally:
        if capture is not None and capture.poll() is None:
            capture.send_signal(signal.SIGINT)
            capture.wait()
        capture_log.close()
        write_text(os.path.join(directory, 'summary.json'),
                   json.dumps(summary, indent=2, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', help='Run the report experiment and save evidence here')
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error('Mininet requires root; use sudo with this interpreter')
    conflicts = [name for name in ('s1', 's2', 's3')
                 if os.path.exists('/sys/class/net/' + name)]
    if conflicts:
        parser.error('Existing lab interfaces: %s. Stop that lab first.' % ', '.join(conflicts))
    if args.results and not os.path.isdir(args.results):
        os.makedirs(args.results)
    setLogLevel('info')
    net = Mininet(topo=ReportTopology(), controller=None, switch=OVSSwitch,
                  autoStaticArp=False, build=False)
    try:
        net.addController('c0', controller=RemoteController,
                          ip='127.0.0.1', port=6633)
        net.build()
        net.start()
        if not net.waitConnected(timeout=15):
            raise RuntimeError('Not all switches connected to POX within 15 seconds')
        if args.results:
            experiment(net, os.path.abspath(args.results))
        else:
            CLI(net)
    finally:
        net.stop()


if __name__ == '__main__':
    main()
