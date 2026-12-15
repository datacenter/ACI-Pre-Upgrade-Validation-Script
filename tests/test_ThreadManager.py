from __future__ import print_function
import importlib
import threading
import time

import pytest

script = importlib.import_module("aci-preupgrade-validation-script")

# Python 2 starts threads via the name-mangled `__bootstrap`.
_thread_bootstrap = getattr(threading.Thread, "_Thread__bootstrap", None) or threading.Thread._bootstrap


class StalledStartThread(script.CustomThread):
    """A thread whose OS thread cannot reach the start event until `release` is set.

    This mimics a thread start stuck under memory pressure.
    """

    def __init__(self, *args, **kwargs):
        self.release = threading.Event()
        self.finished = threading.Event()
        self.start_count = 0
        super(StalledStartThread, self).__init__(*args, **kwargs)

    def start(self, timeout=0.2):
        self.start_count += 1
        super(StalledStartThread, self).start(timeout)

    def _bootstrap(self):
        self.release.wait()
        _thread_bootstrap(self)

    _Thread__bootstrap = _bootstrap

    def run(self):
        try:
            super(StalledStartThread, self).run()
        finally:
            self.finished.set()


def test_stalled_start_is_cancelled_and_late_thread_skips_target(capsys):
    ran = []
    thread = StalledStartThread(target=lambda: ran.append(True), name="stalled")
    thread.daemon = True

    with pytest.raises(RuntimeError, match="can't start new thread"):
        thread.start()
    assert thread.cancelled
    assert not thread.is_alive()
    with pytest.raises(RuntimeError, match="only be started once"):
        thread.start()
    assert thread.start_count == 2

    thread.release.set()
    assert thread.finished.wait(5)
    assert ran == []
    assert "Traceback" not in capsys.readouterr().err


def _stalling_generator(tm, stall_count, stalled_threads, attempts, stall_name=None):
    """Return a ThreadManager._generate_thread replacement whose first
    `stall_count` threads (only those for `stall_name`, if given) stall on start."""
    original_generate_thread = tm._generate_thread

    def generate_thread(target, args=(), kwargs=None, use_semaphore=False):
        attempts.append(target.__name__)
        if len(stalled_threads) < stall_count and stall_name in (None, target.__name__):
            thread = StalledStartThread(target=target, name=target.__name__, args=args, kwargs=kwargs or {})
            thread.daemon = True
            stalled_threads.append(thread)
            return thread
        return original_generate_thread(target, args, kwargs, use_semaphore)

    return generate_thread


def test_start_retries_with_fresh_thread_after_stalled_start():
    ran = []
    failed = []

    def check_task():
        ran.append(True)

    tm = script.ThreadManager(funcs=[check_task], common_kwargs={}, callback_on_start_failure=failed.append)
    tm.queue_interval = 0.01
    stalled_threads, attempts = [], []
    tm._generate_thread = _stalling_generator(tm, 1, stalled_threads, attempts)

    tm.start()
    tm.join()
    tm.threads[0].join(5)

    stalled_threads[0].release.set()
    assert stalled_threads[0].finished.wait(5)
    assert len(attempts) == 2
    assert tm.threads[0] is not stalled_threads[0]
    assert ran == [True]
    assert failed == []


def test_waiting_for_a_thread_slot_does_not_spend_queue_time():
    ran = []
    failed = []

    def slot_holder():
        time.sleep(2)

    def check_task():
        ran.append(True)

    tm = script.ThreadManager(
        funcs=[slot_holder, check_task], common_kwargs={}, max_threads=1, callback_on_start_failure=failed.append
    )
    tm.queue_timeout = 1
    tm.queue_interval = 0.01
    stalled_threads, attempts = [], []
    tm._generate_thread = _stalling_generator(tm, 1, stalled_threads, attempts, stall_name="check_task")

    tm.start()
    tm.join()
    assert failed == []
    tm.threads[1].join(5)

    stalled_threads[0].release.set()
    assert stalled_threads[0].finished.wait(5)
    assert ran == [True]


global_timeout = False


def task1(data=""):
    time.sleep(2)
    if not global_timeout:
        print("Thread task1: Finishing with data {}".format(data))


def task2(data=""):
    time.sleep(2.5)
    if not global_timeout:
        print("Thread task2: Finishing with data {}".format(data))


def task3(data=""):
    time.sleep(1)
    if not global_timeout:
        print("Thread task3: Finishing with data {}".format(data))


def task4(data=""):
    time.sleep(5)
    if not global_timeout:
        print("Thread task4: Finishing with data {}".format(data))


def task5(data=""):
    time.sleep(5)
    if not global_timeout:
        print("Thread task5: Finishing with data {}".format(data))


def test_ThreadManager(capsys):
    global global_timeout
    tm = script.ThreadManager(
        funcs=[task1, task2, task3, task4, task5],
        common_kwargs={"data": "common_data"},
        monitor_timeout=1,
        max_threads=2,
        callback_on_timeout=lambda x: print("Timeout. Abort {}".format(x))
    )
    tm.start()
    tm.join()

    # Join each task thread to ensure any in-progress prints complete before
    # capsys.readouterr() is called.  Without this there is a race where a
    # thread passes the `if not global_timeout` check and then tries to print
    # after pytest has already torn down the captured stdout fd, causing
    # OSError: [Errno 9] Bad file descriptor.
    for thread in tm.threads:
        try:
            thread.join(timeout=1.5)
        except RuntimeError:
            pass  # thread was never started

    if tm.is_timeout():
        global_timeout = True

    expected_output = """\
Timeout. Abort task1
Timeout. Abort task2
Thread task1: Finishing with data common_data
Thread task2: Finishing with data common_data
Thread task3: Finishing with data common_data
"""
    captured = capsys.readouterr()
    assert captured.out == expected_output
