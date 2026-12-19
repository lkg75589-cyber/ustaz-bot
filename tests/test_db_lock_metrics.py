import ast
import math
import sys
import threading
import time
import unittest
from collections import deque
from contextlib import contextmanager
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "bot.py"


class FakeLogger:
    def __init__(self):
        self.warnings = []
        self.debugs = []

    def warning(self, *args):
        self.warnings.append(args)

    def debug(self, *args, **kwargs):
        self.debugs.append((args, kwargs))


class FakeLock:
    def __init__(self, delay=0):
        self._lock = threading.Lock()
        self.delay = delay

    def acquire(self):
        if self.delay:
            time.sleep(self.delay)
        return self._lock.acquire()

    def release(self):
        return self._lock.release()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *_args):
        self.release()

    def locked(self):
        return self._lock.locked()


class FakeConnection:
    def __init__(self):
        self.row_factory = None
        self.executed = []
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def execute(self, sql):
        self.executed.append(sql)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class FakeSQLite:
    Row = object

    def __init__(self):
        self.connections = []

    def connect(self, *_args, **_kwargs):
        connection = FakeConnection()
        self.connections.append(connection)
        return connection


def load_db_helpers(enabled=True, wait_delay=0, wait_threshold=1, hold_threshold=1):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    wanted = {"db", "_record_db_lock_metrics", "db_lock_metrics_snapshot"}
    nodes = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in wanted
    ]
    namespace = {
        "contextmanager": contextmanager,
        "threading": threading,
        "sqlite3": FakeSQLite(),
        "DB_PATH": "test.sqlite3",
        "time": time,
        "sys": sys,
        "math": math,
        "deque": deque,
        "log": FakeLogger(),
        "_DB_LOCK": FakeLock(wait_delay),
        "_DB_LOCK_METRICS_ENABLED": enabled,
        "_DB_LOCK_WARN_WAIT_MS": wait_threshold,
        "_DB_LOCK_WARN_HOLD_MS": hold_threshold,
        "_DB_LOCK_METRICS": deque(maxlen=512),
        "_DB_LOCK_METRICS_GUARD": threading.Lock(),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


class DatabaseLockMetricsTests(unittest.TestCase):
    def test_records_wait_and_hold_percentiles_and_emits_threshold_warning(self):
        helpers = load_db_helpers(enabled=True, wait_delay=0.01, wait_threshold=1, hold_threshold=1)
        with helpers["db"]():
            time.sleep(0.006)
        snapshot = helpers["db_lock_metrics_snapshot"]()
        self.assertEqual(snapshot["samples"], 1)
        self.assertGreaterEqual(snapshot["wait_p95_ms"], 8)
        self.assertGreaterEqual(snapshot["hold_p95_ms"], 4)
        self.assertEqual(len(helpers["log"].warnings), 1)
        self.assertFalse(helpers["_DB_LOCK"].locked())

    def test_disabled_metrics_preserve_database_behavior_without_samples(self):
        helpers = load_db_helpers(enabled=False)
        with helpers["db"]() as connection:
            connection.execute("SELECT 1")
        self.assertTrue(connection.committed)
        self.assertTrue(connection.closed)
        self.assertEqual(helpers["db_lock_metrics_snapshot"]()["samples"], 0)
        self.assertEqual(helpers["log"].warnings, [])

    def test_query_exception_rolls_back_closes_connection_and_releases_lock(self):
        helpers = load_db_helpers(enabled=True)
        with self.assertRaisesRegex(RuntimeError, "synthetic failure"):
            with helpers["db"]() as connection:
                raise RuntimeError("synthetic failure")
        self.assertTrue(connection.rolled_back)
        self.assertTrue(connection.closed)
        self.assertFalse(helpers["_DB_LOCK"].locked())
        self.assertEqual(helpers["db_lock_metrics_snapshot"]()["samples"], 1)

    def test_metrics_are_bounded_and_contain_no_query_content(self):
        helpers = load_db_helpers(enabled=True)
        for index in range(600):
            helpers["_record_db_lock_metrics"](index, index / 2, "db_caller")
        snapshot = helpers["db_lock_metrics_snapshot"]()
        self.assertEqual(snapshot["samples"], 512)
        self.assertNotIn("sql", snapshot)
        self.assertNotIn("question", snapshot)


if __name__ == "__main__":
    unittest.main()
