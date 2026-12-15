"""Berkeley ABC EXORCISM interfaces for SATS and direct ESOP minimization."""
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from .esop_tools import normalize, validate_points


class ABCSearchBackend:
    """Run normal and quantum ABC objectives under one absolute deadline."""

    def __init__(self, command, quality, deadline):
        self.command = [command] if isinstance(command, (str, os.PathLike)) else list(command)
        if not self.command:
            raise ValueError('ABC command must not be empty')
        if Path(self.command[0]).is_file():
            self.command[0] = str(Path(self.command[0]).resolve())
        if quality not in (1, 2, 4, 8):
            raise ValueError('ABC quality must be 1, 2, 4 or 8')
        if not math.isfinite(deadline):
            raise ValueError('ABC requires a finite absolute deadline')
        self.quality = quality
        self.deadline = deadline

    def iter_candidates(self, n, points):
        points = validate_points(n, points)
        if not points:
            yield dict(cover=(), source="abc_normal", quality=self.quality)
            return
        with tempfile.TemporaryDirectory(prefix='qos_search_abc_') as directory:
            root = Path(directory)
            lines = [f'.i {n}', '.o 1', '.type esop', f'.p {len(points)}']
            lines += [''.join(str(x >> i & 1) for i in range(n)) + ' 1'
                      for x in sorted(points)]
            (root / 'input.esop').write_text('\n'.join(lines + ['.e', '']), encoding='ascii')
            for quantum in (False, True):
                remaining = self.deadline - time.perf_counter()
                if remaining <= 0:
                    return
                source = 'abc_quantum' if quantum else 'abc_normal'
                output = root / f'output_{self.quality}_{int(quantum)}.esop'
                command = (f'&exorcism -Q {self.quality} -V 0 '
                           f'{"-q " if quantum else ""}input.esop {output.name}')
                run = subprocess.run(self.command + ['-c', command], cwd=directory,
                                     capture_output=True, text=True, timeout=remaining)
                if run.returncode or not output.exists():
                    raise RuntimeError('ABC &exorcism failed: ' + (run.stdout + run.stderr)[-3000:])
                cubes = []
                for raw in output.read_text().splitlines():
                    fields = raw.split('#', 1)[0].split()
                    if not fields or fields[0].startswith('.'):
                        continue
                    if (len(fields) != 2 or len(fields[0]) != n or fields[1] != '1'
                            or set(fields[0]) - set('01-')):
                        raise ValueError('unsupported ABC ESOP output: ' + raw)
                    mask = sum(1 << i for i, ch in enumerate(fields[0]) if ch != '-')
                    value = sum(1 << i for i, ch in enumerate(fields[0]) if ch == '1')
                    cubes.append((mask, value))
                cover = normalize(cubes, n)
                yield dict(cover=cover, source=source, quality=self.quality)


class ABCExorcism:
    """Run real ABC &exorcism, both default and quantum-cost objectives.

    Missing executables/errors are reported, never silently replaced by a toy
    minimizer. command may be a list such as [sys.executable, wrapper_script].
    Files use relative safe names; subprocess is always invoked without a shell.
    """
    def __init__(self, command=None, qualities=(1,), timeout=30):
        if command is None:
            names = ['abc', 'berkeley-abc', 'yosys-abc']
            executable = next((shutil.which(x) for x in names if shutil.which(x)), None)
            if executable is None:
                directory = Path(sys.executable).parent
                executable = next((str(directory / (x + '.exe')) for x in names
                                   if (directory / (x + '.exe')).exists()), None)
            executable = os.environ.get('QOS_ABC', executable)
            if executable is None:
                raise FileNotFoundError('ABC with &exorcism required; set QOS_ABC or pass command=')
            command = [executable]
        self.command = [command] if isinstance(command, (str, os.PathLike)) else list(command)
        self.qualities = tuple(qualities)
        if not self.qualities or any(q not in (1, 2, 4, 8) for q in self.qualities) or timeout <= 0:
            raise ValueError('qualities must be 1, 2, 4 or 8 and timeout must be positive')
        self.timeout = timeout

    def covers(self, n, points):
        return list(self.iter_covers(n, points))

    def iter_covers(self, n, points):
        """Run both objectives per quality with an independent per-call timeout."""
        points = validate_points(n, points)
        if not points:
            yield ()
            return
        seen = set()
        for quality in self.qualities:
            runner = ABCSearchBackend(self.command, quality, time.perf_counter() + self.timeout)
            for item in runner.iter_candidates(n, points):
                cover = item["cover"]
                if cover not in seen:
                    seen.add(cover)
                    yield cover
                runner.deadline = time.perf_counter() + self.timeout
