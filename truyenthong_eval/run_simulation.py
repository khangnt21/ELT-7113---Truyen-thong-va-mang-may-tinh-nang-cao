#!/usr/bin/env python3
"""Run POX, control capture, and the Mininet report experiment."""
import argparse
import datetime
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def find_mininet():
    for candidate in ('/usr/bin/python3', '/usr/bin/python2'):
        if Path(candidate).exists() and subprocess.call(
                [candidate, '-c', 'import mininet'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
            return candidate
    raise RuntimeError('No interpreter can import Mininet')


def wait_capture(process, logfile):
    for _ in range(50):
        if process.poll() is not None:
            raise RuntimeError('Control capture failed; see ' + str(logfile))
        if 'listening on' in logfile.read_text(errors='replace'):
            return
        time.sleep(0.1)
    raise RuntimeError('Control capture did not become ready')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check local prerequisites only')
    args = parser.parse_args()
    interpreter = find_mininet()
    for program in ('ovs-vsctl', 'ovs-ofctl', 'tcpdump', 'ping'):
        if shutil.which(program) is None:
            raise RuntimeError('Missing program: ' + program)
    if not (ROOT / 'pox/pox.py').is_file():
        raise RuntimeError('Missing pox/pox.py')
    print('Mininet interpreter:', interpreter, flush=True)
    conflicts = [name for name in ('s1', 's2', 's3')
                 if Path('/sys/class/net', name).exists()]
    if conflicts:
        raise RuntimeError('Existing lab uses %s. Stop it before running this lab.' %
                           ', '.join(conflicts))
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 6633))
    if args.check:
        print('Prerequisites OK. Running the experiment requires sudo.')
        return
    if os.geteuid() != 0:
        raise RuntimeError('Run: sudo /usr/bin/python3 run_simulation.py')
    subprocess.check_output(['ovs-vsctl', '--timeout=5', 'show'])
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    directory = ROOT / 'results' / stamp
    directory.mkdir(parents=True)
    processes = []
    handles = []
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1', LC_ALL='C')

    def start(command, name):
        handle = (directory / name).open('w')
        handles.append(handle)
        process = subprocess.Popen(command, cwd=str(ROOT), env=env,
                                   stdout=handle, stderr=subprocess.STDOUT)
        processes.append(process)
        return process

    try:
        commands = {
            'os': ['cat', '/etc/os-release'],
            'mininet': ['mn', '--version'],
            'ovs': ['ovs-vsctl', '--version'],
            'python_pox': ['/usr/bin/python3', '--version'],
            'python_mininet': [interpreter, '--version'],
            'pox_commit': ['git', '-C', str(ROOT / 'pox'), 'rev-parse', 'HEAD'],
        }
        versions = {}
        for name, command in commands.items():
            versions[name] = subprocess.check_output(
                command, stderr=subprocess.STDOUT, env=env).decode().strip()
        (directory / 'environment.json').write_text(json.dumps(versions, indent=2))
        capture = start(['tcpdump', '-i', 'lo', '-n', '-s', '0', '-U', '-Z', 'root',
                         '-w', str(directory / 'control.pcap'), 'tcp port 6633'],
                        'control-capture.log')
        wait_capture(capture, directory / 'control-capture.log')
        controller = start(['/usr/bin/python3', 'pox/pox.py', 'log.level', '--DEBUG',
                            'openflow.of_01', '--address=127.0.0.1', '--port=6633',
                            'forwarding.l2_learning'], 'pox.log')
        # Check POX's log without introducing a probe TCP session into the PCAP.
        for _ in range(100):
            if controller.poll() is not None:
                raise RuntimeError('POX exited; see pox.log')
            if 'Listening on' in (directory / 'pox.log').read_text(errors='replace'):
                break
            time.sleep(0.1)
        else:
            raise RuntimeError('POX did not listen within 10 seconds; see pox.log')
        print('Evidence directory:', directory, flush=True)
        worker = start([interpreter, 'topology_sdn.py', '--results', str(directory)],
                       'mininet.log')
        deadline = time.monotonic() + 600
        while worker.poll() is None:
            if controller.poll() is not None or capture.poll() is not None:
                raise RuntimeError('POX or tcpdump exited during the experiment')
            if time.monotonic() > deadline:
                raise RuntimeError('Experiment exceeded 10 minutes; see mininet.log')
            time.sleep(0.2)
        if worker.returncode:
            raise RuntimeError('Mininet failed; see ' + str(directory / 'mininet.log'))
        summary = json.loads((directory / 'summary.json').read_text())
        print('Pingall:', json.dumps(summary['pingall']), flush=True)
        print('Finished. PCAPs, flow dumps, timestamps and logs:', directory, flush=True)
    finally:
        # Stop the worker first so it can remove only its own network.
        for process in reversed(processes):
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
        for handle in handles:
            handle.close()
        if 'SUDO_UID' in os.environ and 'SUDO_GID' in os.environ:
            uid, gid = int(os.environ['SUDO_UID']), int(os.environ['SUDO_GID'])
            for path in [directory, *directory.rglob('*')]:
                os.chown(str(path), uid, gid)
            os.chown(str(directory.parent), uid, gid)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print('ERROR:', exc, file=sys.stderr)
        sys.exit(1)
