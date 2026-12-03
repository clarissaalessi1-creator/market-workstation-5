import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from . import main

class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        db = patch.object(main, 'DB', Path(self.tmp.name)/'test.sqlite3')
        db.start()
        self.addCleanup(db.stop)
        main.init_db()

    def candle(self, minute, close=100):
        stamp = f'2026-01-05T14:{minute:02d}:00+00:00'
        return dict(symbol='AAPL', time=stamp, open=100, high=max(100,close),
                    low=min(100,close), close=close, volume=10, source='test fixture',
                    source_time=stamp, received_at='2026-01-05T15:00:00+00:00',
                    is_complete=True)

    def test_duplicate(self):
        row = self.candle(30)
        main.save_candles([row])
        self.assertEqual(main.save_candles([row])['duplicates'], 1)
        self.assertEqual(len(main.stored_candles()), 1)
        self.assertEqual(len(main.events()), 1)

    def test_revision(self):
        main.save_candles([self.candle(30)])
        self.assertEqual(main.save_candles([self.candle(30, 105)])['revised'], 1)
        row = main.stored_candles()[0]
        self.assertEqual((row['close'], row['revision']), (105, 2))
        self.assertEqual([e['event_type'] for e in main.events()], ['revised','inserted'])

    def test_late_arrival(self):
        main.save_candles([self.candle(32)])
        main.save_candles([self.candle(30)])
        rows = main.stored_candles()
        self.assertEqual([r['candle_time'] for r in rows], [self.candle(30)['time'], self.candle(32)['time']])
        self.assertEqual([e['candle_time'] for e in main.events()], [self.candle(30)['time'], self.candle(32)['time']])
