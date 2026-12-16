"""Turnless distribution checks. These run without a display, network or account."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from freefall.clock import SessionClock
from freefall.cursor_lease import CursorBusy, cursor_lease
from freefall.commands import Rejected, parse_line
from freefall.config import Config
from freefall.tasks import TaskStore
from freefall.telemetry import Telemetry
from freefall.update import cmd_update


class TurnlessDistributionTests(TestCase):
    def test_input_events_never_create_a_run_log(self):
        with TemporaryDirectory() as directory:
            runs = Path(directory) / "runs"
            recorder = Telemetry(runs, SessionClock(), enabled=True)
            recorder.event("input", text="sample")
            recorder.close()
            self.assertFalse(runs.exists())

    def test_concurrent_sessions_do_not_share_tasks(self):
        first = TaskStore(session="first")
        second = TaskStore(session="second")
        self.addCleanup(first.close)
        self.addCleanup(second.close)
        first.add("First window")
        self.assertIsNone(second.active())
        second.add("Second window")
        self.assertEqual(first.active().title, "First window")

    def test_update_commands_stop_before_contacting_the_feed(self):
        with patch("freefall.update.check") as check, patch("freefall.update.download") as download:
            for action in ("check", "download"):
                self.assertEqual(cmd_update(SimpleNamespace(update_cmd=action, json=True)), 1)
            check.assert_not_called()
            download.assert_not_called()

    def test_quoted_screen_labels_remain_part_of_the_answer(self):
        for label in ("Turn on notifications", "Select", "Welcome"):
            description = f'The page shows "{label}" near the top.'
            parsed = parse_line(f'answer "{description}"')
            self.assertEqual(parsed.args["text"], description)
        self.assertIsInstance(parse_line('answer "Please "enter your password" now."'), Rejected)

    def test_cursor_is_exclusive_and_released_after_an_error(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "test stop"):
                with cursor_lease(Path(directory)):
                    with self.assertRaises(CursorBusy), cursor_lease(Path(directory)):
                        self.fail("competing run acquired the cursor")
                    raise ValueError("test stop")
            with cursor_lease(Path(directory)):
                pass

    def test_default_model_uses_codex_and_offline_checks(self):
        config = Config()
        self.assertEqual(config.provider, "chatgpt:default")
        self.assertEqual(config.decider, "local")
