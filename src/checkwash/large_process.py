"""Contain each large-range worker and all Git processes it starts."""
from __future__ import annotations

import errno
import os
import signal
import subprocess
import sys


class ProcessTree:
    def __init__(self, argv):
        self.job = None
        self.closed = False
        self.guard_fd = self.lifetime = None
        options = {}
        if os.name == "posix":
            self.guard_fd, self.lifetime = os.pipe()
            if self.guard_fd < 3:
                import fcntl

                inherited = fcntl.fcntl(self.guard_fd, fcntl.F_DUPFD_CLOEXEC, 3)
                os.close(self.guard_fd)
                self.guard_fd = inherited
            options = {"start_new_session": True, "pass_fds": (self.guard_fd,)}
        try:
            self.process = subprocess.Popen(
                argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **options,
            )
        except BaseException:
            if self.lifetime is not None:
                os.close(self.lifetime)
            raise
        finally:
            if self.guard_fd is not None:
                os.close(self.guard_fd)
        if os.name == "nt":
            try:
                self.job = _WindowsJob(self.process)
            except BaseException:
                # The worker cannot start Git until the parent sends its first message.
                self.process.kill()
                self.process.wait()
                self.close()
                raise

    def _signal_group(self, signum):
        """Return False only when the process group is confirmed gone."""
        try:
            os.killpg(self.process.pid, signum)
        except ProcessLookupError:
            return False
        except PermissionError as exc:
            if sys.platform != "darwin" or exc.errno != errno.EPERM:
                raise
            # XNU can find the group but no signalable member while processes
            # are exiting. The supervisor keeps polling until ESRCH or timeout.
        return True

    def alive(self):
        self.process.poll()
        if self.job is not None:
            return self.job.active()
        return self._signal_group(0)

    def stop(self, force):
        if self.job is not None:
            if force:
                self.job.terminate()
            elif self.process.poll() is None:
                self.process.terminate()
        else:
            self._signal_group(signal.SIGKILL if force else signal.SIGTERM)

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.job is not None:
            self.job.close()
        if self.lifetime is not None:
            os.close(self.lifetime)
        self.process.stdin.close()
        self.process.stdout.close()

    def abandon(self):
        """End the wait after forced termination, without blocking on pipe readers."""
        if self.closed:
            return
        self.closed = True
        try:
            self.stop(True)
        finally:
            if self.job is not None:
                self.job.close()
            if self.lifetime is not None:
                os.close(self.lifetime)
            self.process.stdin.close()


def guard_worker(lifetime_fd):
    """A POSIX worker and its Git group must also exit if the outer Action kills the supervisor."""
    if lifetime_fd is None:
        return None
    # The watcher belongs to the group it can kill, so that group's numeric
    # ID cannot be reused underneath it. Run independently of the parser's GIL.
    watch = (
        "import os,select,signal,sys\n"
        "fd=int(sys.argv[1])\n"
        "signal.signal(signal.SIGTERM,signal.SIG_IGN)\n"
        "ready,_,_=select.select([fd,0],[],[])\n"
        "if fd in ready or os.read(0,1)!=b'D': os.killpg(os.getpgrp(),signal.SIGKILL)\n"
    )
    try:
        return subprocess.Popen([sys.executable, "-I", "-B", "-c", watch, str(lifetime_fd)],
                                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                pass_fds=(lifetime_fd,))
    finally:
        os.close(lifetime_fd)


class _WindowsJob:
    """Assignment precedes the start handshake. Closing the job kills its members."""
    def __init__(self, process):
        import ctypes as c
        from ctypes import wintypes as w

        class BasicLimits(c.Structure):
            _fields_ = [
                ("process_time", c.c_int64), ("job_time", c.c_int64), ("flags", w.DWORD),
                ("min_ws", c.c_size_t), ("max_ws", c.c_size_t), ("process_limit", w.DWORD),
                ("affinity", c.c_size_t), ("priority", w.DWORD), ("scheduling", w.DWORD),
            ]

        class Limits(c.Structure):
            _fields_ = [
                ("basic", BasicLimits), ("io_counts", c.c_uint64 * 6),
                ("memory_limits_and_peaks", c.c_size_t * 4),
            ]

        class Accounting(c.Structure):
            _fields_ = [("times", c.c_int64 * 4), ("faults", w.DWORD), ("total", w.DWORD),
                        ("active", w.DWORD), ("terminated", w.DWORD)]

        dll = c.WinDLL("kernel32", use_last_error=True)

        def api(name, result, *arguments):
            function = getattr(dll, name)
            function.restype = result
            function.argtypes = arguments
            def checked(*args):
                value = function(*args)
                if not value:
                    raise c.WinError(c.get_last_error())
                return value
            return checked

        self._close = api("CloseHandle", w.BOOL, w.HANDLE)
        self._terminate = api("TerminateJobObject", w.BOOL, w.HANDLE, w.UINT)
        self._query = api("QueryInformationJobObject", w.BOOL, w.HANDLE, c.c_int,
                          c.c_void_p, w.DWORD, c.c_void_p)
        self.accounting = Accounting()
        self.handle = api("CreateJobObjectW", w.HANDLE, c.c_void_p, w.LPCWSTR)(None, None)
        try:
            limits = Limits()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            api("SetInformationJobObject", w.BOOL, w.HANDLE, c.c_int, c.c_void_p, w.DWORD)(
                self.handle, 9, c.byref(limits), c.sizeof(limits))
            api("AssignProcessToJobObject", w.BOOL, w.HANDLE, w.HANDLE)(self.handle, process._handle)
        except BaseException:
            self.close()
            raise

    def active(self):
        import ctypes
        self._query(self.handle, 1, ctypes.byref(self.accounting), ctypes.sizeof(self.accounting), None)
        return bool(self.accounting.active)

    def terminate(self):
        self._terminate(self.handle, 2)

    def close(self):
        self._close(self.handle)
