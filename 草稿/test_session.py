import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from pandas.testing import assert_frame_equal
from data_session import DataSession
from data_cleaner import remove_duplicates


class SessionTests(unittest.TestCase):
    def test_load_isolated_commit_undo_reset(self):
        frame = pd.DataFrame({"a": [1, 1, 2]})
        session = DataSession()
        session.load(frame, "sample")
        frame.iloc[0, 0] = 99
        self.assertEqual(session.current.iloc[0, 0], 1)
        original = session.current.copy()
        session.commit(remove_duplicates(session.current), "去重")
        self.assertEqual(len(session.current), 2)
        session.undo()
        assert_frame_equal(session.current, original)
        with self.assertRaises(ValueError):
            session.undo()
        session.commit(session.current.iloc[:1].copy(), "截取")
        session.reset()
        assert_frame_equal(session.current, original)
        session.undo()
        self.assertEqual(len(session.current), 1)

    def test_empty_and_duplicate_validation(self):
        session = DataSession()
        for action in (session.undo, session.reset, lambda: session.commit(pd.DataFrame(), "")):
            with self.assertRaises(ValueError):
                action()
        with self.assertRaises(ValueError):
            session.load(pd.DataFrame([[1, 2]], columns=["a", "a"]), "bad")
