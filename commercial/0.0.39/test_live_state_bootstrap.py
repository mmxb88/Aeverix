"""Exercise production initializers only on disposable directories and fixtures."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import test_live_render_runtime as fixtures
from server.live_render_runtime import STORES, compose
from server.live_state_bootstrap import initialize, READY, INTENT


class BootstrapTests(TestCase):
    def setUp(self):
        fixture = fixtures.RenderLiveRuntimeTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.env, self.source, self.state = fixture.env, fixture.source, fixture.path

    def new(self, env=None):
        initialize(self.env if env is None else env, source=self.source, state=self.state)

    def test_once_then_refuse_without_overwriting(self):
        self.new()
        self.assertEqual({p.name for p in self.state.iterdir()}, {*STORES, READY})
        self.assertTrue(all((p.stat().st_mode & 0o777) == 0o600 for p in self.state.iterdir()))
        compose(self.env, source=self.source, state=self.state)
        before = {p.name:p.read_bytes() for p in self.state.iterdir()}
        with self.assertRaises(ValueError):
            self.new()
        self.assertEqual(before, {p.name:p.read_bytes() for p in self.state.iterdir()})

    def test_invalid_or_mixed_config_leaves_empty_directory(self):
        for setting in ({'AEVRIX_SANDBOX_SECRET':'synthetic'}, {'RENDER_SERVICE_ID':'wrong'},
                        {'AEVRIX_LIVE_GOOGLE_SECRET':''}):
            with self.subTest(setting=setting), self.assertRaises(ValueError):
                self.new(dict(self.env, **setting))
            self.assertEqual(list(self.state.iterdir()), [])

    def test_interrupted_publish_fails_closed_and_cannot_replace_files(self):
        target = self.state / STORES[0]
        with patch('server.live_state_bootstrap.os.link', side_effect=OSError('fixture')):
            with self.assertRaises(OSError):
                self.new()
        self.assertTrue((self.state/INTENT).is_file())
        self.assertFalse((self.state/READY).exists())
        self.assertFalse(target.exists())
        with self.assertRaises(ValueError):
            self.new()
        self.assertEqual({p.name for p in self.state.iterdir()}, {INTENT})

    def test_different_path_and_busy_operator_are_refused(self):
        import fcntl
        import os
        with TemporaryDirectory() as root:
            alias = Path(root)/'alias'
            alias.symlink_to(self.state, target_is_directory=True)
            with self.assertRaises(ValueError):
                initialize(self.env, source=self.source, state=alias)
        fd = os.open(self.state, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                self.new()
        finally:
            os.close(fd)
        self.assertEqual(list(self.state.iterdir()), [])

    def test_live_path_requires_committed_marker_and_no_pending_marker(self):
        with patch('server.live_render_runtime.STATE', self.state), patch.object(Path, 'is_mount', return_value=True):
            with self.assertRaises(ValueError):
                compose(self.env, source=self.source, state=self.state)
            self.new()
            compose(self.env, source=self.source, state=self.state)
            pending = self.state/INTENT
            pending.touch(mode=0o600)
            with self.assertRaises(ValueError):
                compose(self.env, source=self.source, state=self.state)
