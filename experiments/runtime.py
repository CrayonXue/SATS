"""Run each case in a supervised process with configurable resources.

cpu_cores defaults to 1; use another positive integer or None for no binding.
CPU affinity is supported on Windows and Linux. memory_mib defaults to None;
set it to 2048 on Linux for the paper's per-process address-space limit.
The search budget in seconds and supervisor timeout apply in every mode.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from .verification import require, verify

ROOT = Path(__file__).resolve().parents[1]


def _windows_affinity(mask=None):
    """Read or set the current process affinity using the Windows API."""
    import ctypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.argtypes = []
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    handle = kernel.GetCurrentProcess()
    if mask is not None:
        kernel.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        kernel.SetProcessAffinityMask.restype = ctypes.c_int
        if not kernel.SetProcessAffinityMask(handle, mask):
            raise ctypes.WinError(ctypes.get_last_error())
        return
    process_mask, system_mask = ctypes.c_size_t(), ctypes.c_size_t()
    kernel.GetProcessAffinityMask.argtypes = [ctypes.c_void_p,
                                             ctypes.POINTER(ctypes.c_size_t),
                                             ctypes.POINTER(ctypes.c_size_t)]
    kernel.GetProcessAffinityMask.restype = ctypes.c_int
    if not kernel.GetProcessAffinityMask(handle, ctypes.byref(process_mask), ctypes.byref(system_mask)):
        raise ctypes.WinError(ctypes.get_last_error())
    return process_mask.value


def _available_cpus():
    if os.name == 'nt':
        mask = _windows_affinity()
        return [cpu for cpu in range(mask.bit_length()) if mask & (1 << cpu)]
    require(hasattr(os, 'sched_getaffinity'),
            'CPU binding is unavailable on this platform; set cpu_cores to null')
    return sorted(os.sched_getaffinity(0))


def _apply_resources(cpus, memory_mib):
    if cpus is not None:
        if os.name == 'nt':
            _windows_affinity(sum(1 << cpu for cpu in cpus))
        else:
            os.sched_setaffinity(0, set(cpus))
    if memory_mib is not None:
        import resource
        memory = memory_mib * 1024**2
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))


class _WindowsJob:
    """Own the solver process tree so a timeout also stops ABC descendants."""
    def __init__(self):
        import ctypes
        self.ctypes = ctypes
        self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        signatures = {
            'CreateJobObjectW': ([ctypes.c_void_p, ctypes.c_wchar_p], ctypes.c_void_p),
            'OpenProcess': ([ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong], ctypes.c_void_p),
            'AssignProcessToJobObject': ([ctypes.c_void_p, ctypes.c_void_p], ctypes.c_int),
            'TerminateJobObject': ([ctypes.c_void_p, ctypes.c_uint], ctypes.c_int),
            'CloseHandle': ([ctypes.c_void_p], ctypes.c_int),
        }
        for name, (args, result) in signatures.items():
            function = getattr(self.kernel, name)
            function.argtypes, function.restype = args, result
        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())

    def attach(self, process):
        # PROCESS_SET_QUOTA | PROCESS_TERMINATE, required for job assignment.
        handle = self.kernel.OpenProcess(0x0101, False, process.pid)
        if not handle:
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        try:
            if not self.kernel.AssignProcessToJobObject(self.handle, handle):
                raise self.ctypes.WinError(self.ctypes.get_last_error())
        finally:
            self.kernel.CloseHandle(handle)

    def terminate(self):
        if self.handle:
            try:
                if not self.kernel.TerminateJobObject(self.handle, 1):
                    raise self.ctypes.WinError(self.ctypes.get_last_error())
            finally:
                self.kernel.CloseHandle(self.handle)
                self.handle = None


def _stop_worker(process, job=None):
    try:
        if os.name == 'nt':
            try:
                if job is not None:
                    job.terminate()
            finally:
                if process.poll() is None:
                    process.kill()
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    finally:
        process.wait()


def save(path, record):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.partial')
    temporary.write_text(json.dumps(record, sort_keys=True) + '\n', encoding='utf-8')
    os.replace(temporary, path)


def execute(case, config, method, output, abc=None):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.with_suffix('.lock')
    with lock.open('x') as file:
        file.write(str(os.getpid()))
    try:
        _execute(case, config, method, output, abc)
    finally:
        lock.unlink()


def _execute(case, config, method, output, abc=None):
    """Reuse complete records with matching inputs, method and solver settings."""
    output = Path(output)
    settings = dict(config)
    cores = settings.setdefault('cpu_cores', 1)
    memory_mib = settings.setdefault('memory_mib', None)
    require(cores is None or type(cores) is int and cores > 0,
            'cpu_cores must be a positive integer or null')
    require(memory_mib is None or type(memory_mib) is int and memory_mib > 0,
            'memory_mib must be a positive integer or null')
    require(memory_mib is None or sys.platform.startswith('linux'),
            'The address-space memory limit requires Linux; set memory_mib to null')
    identity = dict(case=case, settings=settings, method=method)
    if method in ('abc', 'sats_abc'):
        require(abc is not None and Path(abc).is_file(), 'Supply --abc with an executable path')
        abc = str(Path(abc).resolve())
    else:
        abc = None
    if output.exists():
        previous = json.loads(output.read_bytes())
        require(all(previous['identity'][key] == value for key, value in identity.items()),
                f'Existing output has different inputs/method/settings {output}')
        require(previous['status'] == 'complete', f'Previous run failed, use a fresh output path {output}')
        return
    cpus = None
    environment = os.environ.copy()
    if cores is not None:
        available = _available_cpus()
        require(cores <= len(available), f'Requested {cores} CPUs, but only {len(available)} are available')
        cpus = available[:cores]
        environment.update({name: str(cores) for name in
                            ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')})
    process_options = ({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt'
                       else {'start_new_session': True})
    with tempfile.TemporaryDirectory(prefix='sats_case_') as folder:
        request = Path(folder) / 'request.json'
        incumbent = Path(folder) / 'incumbent.json'
        ready = Path(folder) / 'ready.json'
        request.write_text(json.dumps(dict(identity=identity, abc=abc, incumbent=str(incumbent),
                                          ready=str(ready), cpus=cpus)))
        with (Path(folder) / 'error.txt').open('w+') as error:
            process = subprocess.Popen([sys.executable, '-B', '-m', 'experiments.runtime', str(request)],
                                       cwd=ROOT, stdin=subprocess.PIPE,
                                       stdout=subprocess.DEVNULL, stderr=error,
                                       env=environment, **process_options)
            job = None
            deadline = time.monotonic() + 60  # Worker initialization allowance.
            try:
                if os.name == 'nt':
                    job = _WindowsJob()
                    job.attach(process)
                # Release only after the entire future Windows process tree is managed.
                process.stdin.write(b'\n')
                process.stdin.close()
                while process.poll() is None and time.monotonic() < deadline:
                    if ready.exists():
                        deadline = json.loads(ready.read_bytes())['deadline'] + .05
                    time.sleep(.01)
            finally:
                process.stdin.close()
                _stop_worker(process, job)
            error.seek(0)
            diagnostic = error.read()
        solution = json.loads(incumbent.read_bytes()) if incumbent.exists() else None
    status = 'complete'
    if diagnostic or solution is None:
        status = 'failed'
    else:
        require(solution['accepted_seconds'] <= config['seconds'], 'Late incumbent')
    save(output, dict(identity=identity, status=status, solution=solution, error=diagnostic))
    require(status == 'complete', f'Case failed, inspect {output}')


def worker(request):
    require(sys.stdin.read(1) == "\n", "Supervisor startup interrupted")
    from algo.sats import sats
    from algo.abc_backend import ABCSearchBackend, ABCExorcism
    from algo.abc_only import optimize_cover_only
    from algo.epoe import synthesize, score

    spec = json.loads(Path(request).read_bytes())
    case, config = spec['identity']['case'], spec['identity']['settings']
    method = spec['identity']['method']
    _apply_resources(spec['cpus'], config['memory_mib'])
    started = time.perf_counter()
    deadline = started + config['seconds']
    save(spec['ready'], dict(deadline=time.monotonic() + config['seconds']))
    best = float('inf')

    def accept(result):
        nonlocal best
        if result['total_cost'] >= best or time.perf_counter() >= deadline:
            return
        solution = dict(total_cost=result['total_cost'], gates=result.get('gates', ()),
                        cover=result.get('cover'), terms=result.get('terms'),
                        cover_source=result.get('cover_source'))
        verify(case['n'], case['points'], solution, method)
        elapsed = time.perf_counter() - started
        if elapsed >= config['seconds']:
            return
        best = solution['total_cost']
        solution['accepted_seconds'] = elapsed
        save(spec['incumbent'], solution)

    restart = 0
    while time.perf_counter() < deadline:
        seed = case['seed'] + restart
        quality = (config['quality_cycle'][restart % len(config['quality_cycle'])]
                   if method in ('abc', 'sats_abc') else None)
        remaining = deadline - time.perf_counter()
        try:
            if method.startswith('sats_'):
                backend = ABCSearchBackend(spec['abc'], quality, deadline) if method == 'sats_abc' else None
                result = sats(case['n'], case['points'], method=method.removeprefix('sats_'),
                              backend=backend, seed=seed, time_limit=remaining, on_improvement=accept,
                              **{k: config[k] for k in ('max_states', 'candidate_budget', 'beam_width',
                                                       'heuristic_weight', 'cache_size')})
            elif method == 'abc':
                backend = ABCExorcism(spec['abc'], (quality,), remaining / 2)
                result = optimize_cover_only(case['n'], case['points'], backend=backend,
                                             seed=seed, on_improvement=accept)
            else:
                result = score(case['n'], synthesize(case['n'], case['points'], seed))
            accept(result)
        except (TimeoutError, subprocess.TimeoutExpired):
            pass
        restart += 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request')
    worker(parser.parse_args().request)
