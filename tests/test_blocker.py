import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import blocker  # noqa: E402

SITES = ["youtube.com", "www.tiktok.com"]


class HostsTests(unittest.TestCase):
    def test_round_trip_restores_original(self):
        original = "127.0.0.1 localhost\r\n# comment\r\n"
        self.assertEqual(blocker.remove_block(blocker.add_block(original, SITES)), original)

    def test_no_trailing_newline_kept_intact(self):
        original = "127.0.0.1 localhost"
        blocked = blocker.add_block(original, SITES)
        self.assertIn("127.0.0.1 localhost\n", blocked)
        self.assertEqual(blocker.remove_block(blocked), original)

    def test_add_twice_does_not_duplicate(self):
        once = blocker.add_block("x\n", SITES)
        twice = blocker.add_block(once, SITES)
        self.assertEqual(once, twice)
        self.assertEqual(twice.count(blocker.START), 1)

    def test_blocks_ipv4_and_ipv6(self):
        text = blocker.add_block("", ["youtube.com"])
        self.assertIn("0.0.0.0 youtube.com", text)
        self.assertIn(":: youtube.com", text)


class ProcessTests(unittest.TestCase):
    def test_case_insensitive_match(self):
        self.assertEqual(blocker.procs_to_kill(["Steam.exe", "notepad.exe"], ["steam.exe"], []), ["Steam.exe"])

    def test_protected_never_killed(self):
        self.assertEqual(blocker.procs_to_kill(["chrome.exe"], ["chrome.exe"], ["Chrome.exe"]), [])

    def test_duplicates_listed_once(self):
        self.assertEqual(blocker.procs_to_kill(["steam.exe", "steam.exe"], ["steam.exe"], []), ["steam.exe"])


class StateTests(unittest.TestCase):
    def test_save_load_clear(self):
        path = os.path.join(tempfile.mkdtemp(), "state.json")
        self.assertIsNone(blocker.load_state(path))
        blocker.save_state(path, 1234.5)
        self.assertEqual(blocker.load_state(path), 1234.5)
        blocker.clear_state(path)
        self.assertIsNone(blocker.load_state(path))
        blocker.clear_state(path)  # clearing twice is fine

    def test_corrupt_state_is_none(self):
        path = os.path.join(tempfile.mkdtemp(), "state.json")
        with open(path, "w") as f:
            f.write("garbage")
        self.assertIsNone(blocker.load_state(path))


class QuitPhraseTests(unittest.TestCase):
    PHRASE = "I am choosing to stop working early"

    def test_exact_phrase_accepted(self):
        self.assertTrue(blocker.check_quit_phrase(self.PHRASE, self.PHRASE))

    def test_wrong_text_rejected(self):
        self.assertFalse(blocker.check_quit_phrase("let me out", self.PHRASE))

    def test_empty_rejected(self):
        self.assertFalse(blocker.check_quit_phrase("", self.PHRASE))


if __name__ == "__main__":
    unittest.main()
