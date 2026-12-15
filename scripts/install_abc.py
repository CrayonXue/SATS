#!/usr/bin/env python3
"""Build the locked Berkeley ABC source on Linux/WSL and test its SATS interface."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=min(os.cpu_count() or 1, 4))
    parser.add_argument('--archive', type=Path, help='Use an already downloaded source archive (hash is still checked)')
    args = parser.parse_args()
    if sys.platform != 'linux':
        parser.error('Run this installer inside Linux or WSL Ubuntu.')
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    required = ['make', 'gcc', 'g++', 'tar'] + ([] if args.archive else ['curl'])
    missing = [name for name in required if shutil.which(name) is None]
    if missing:
        parser.error('Missing build tools: ' + ', '.join(missing) +
                     '. On Ubuntu: sudo apt-get install build-essential curl ca-certificates')
    lock = json.loads((ROOT / 'dependencies.json').read_text(encoding='utf-8'))['abc']
    # Build on the native Linux temporary filesystem, including when ROOT is on /mnt/c.
    with tempfile.TemporaryDirectory(prefix='sats-abc-build-') as directory:
        work = Path(directory)
        archive = work / 'source.tar.gz'
        if args.archive:
            shutil.copyfile(args.archive, archive)
        else:
            subprocess.run(['curl', '--fail', '--location', '--retry', '3',
                            '--connect-timeout', '30', '--max-time', '1800',
                            '--output', str(archive), lock['archive_url']], check=True)
        if sha256(archive) != lock['archive_sha256']:
            raise RuntimeError('ABC source archive SHA-256 mismatch; nothing installed')
        subprocess.run(['tar', '-xzf', str(archive), '-C', str(work)], check=True)
        source = work / ('abc-' + lock['commit'])
        command = ['make', '-j' + str(args.jobs), *lock['make_args'], 'abc']
        # GCC 8 provides C++17 filesystem in a separate compatibility library.
        # Probe the actual linker instead of assuming a compiler version.
        probe = work / 'filesystem.cpp'
        probe.write_text('#include <filesystem>\nint main() { return std::filesystem::current_path().empty(); }\n')
        probe_command = ['g++', '-std=c++17', str(probe), '-o', str(work / 'filesystem-test')]
        check = subprocess.run(probe_command, capture_output=True, text=True)
        if check.returncode:
            compatibility = subprocess.run([*probe_command, '-lstdc++fs'], capture_output=True, text=True)
            if compatibility.returncode:
                raise RuntimeError('C++17 filesystem linker probe failed: ' + compatibility.stderr)
            command.insert(-1, 'LDFLAGS=-lstdc++fs')
            print('C++17 filesystem requires -lstdc++fs; recording compatibility flag in build_command.', flush=True)
        # Ignore ambient Make/ABC flags so the manifest controls build options.
        env = {k: v for k, v in os.environ.items()
               if not k.startswith('ABC_') and k not in
               ('MAKEFLAGS', 'MFLAGS', 'MAKEOVERRIDES', 'CFLAGS', 'CXXFLAGS', 'CPPFLAGS', 'LDFLAGS', 'LIBS')}
        print('Building ABC ' + lock['commit'], flush=True)
        subprocess.run(command, cwd=source, env=env, check=True)
        binary = source / 'abc'
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT))
        from algo.abc_backend import ABCSearchBackend
        from algo.esop_tools import equivalent, minterms
        points = frozenset([0, 1, 3, 7, 12, 17, 31, 42])
        for quality in (1, 2, 4, 8):
            backend = ABCSearchBackend(str(binary), quality, time.perf_counter() + 30)
            candidates = list(backend.iter_candidates(6, points))
            if ({item['source'] for item in candidates} != {'abc_normal', 'abc_quantum'}
                    or not all(equivalent(item['cover'], minterms(6, points), 6) for item in candidates)):
                raise RuntimeError('ABC EXORCISM support verification failed; nothing installed')
        metadata = {
            'source': lock,
            'abc_sha256': sha256(binary),
            'platform': platform.platform(),
            'machine': platform.machine(),
            'python': sys.version,
            'build_command': command,
            'toolchain': {name: subprocess.check_output([name, '--version'], text=True).splitlines()[0]
                          for name in ('gcc', 'g++', 'make')},
            'smoke_test': {'qualities': [1, 2, 4, 8], 'objectives': ['normal', 'quantum'],
                           'exact_support_verified': True},
        }
        destination = ROOT / 'tools'
        destination.mkdir(exist_ok=True)
        # Only replace the installed binary after the build and interface tests succeed.
        with tempfile.TemporaryDirectory(prefix='.abc-install-', dir=destination) as staging:
            staging = Path(staging)
            shutil.copy2(binary, staging / 'abc')
            (staging / 'abc').chmod(0o755)
            shutil.copy2(source / 'copyright.txt', staging / 'abc-copyright.txt')
            (staging / 'abc-build.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
            for name in ('abc', 'abc-copyright.txt', 'abc-build.json'):
                os.replace(staging / name, destination / name)
        print('Installed: ' + str(destination / 'abc'))
        print('SHA-256: ' + metadata['abc_sha256'])
        print('Verified all four qualities with normal and quantum EXORCISM objectives.')


if __name__ == '__main__':
    main()
