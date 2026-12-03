import unittest
from datetime import datetime, timedelta, timezone
from .strategy import moving_average, run_backtest, RollingSMA
from statistics import mean

class StrategyTests(unittest.TestCase):
    def test_sma_reference_and_incremental(self):
        values = [1,2,3,4,5,6]
        self.assertEqual(moving_average(values,3), [None,None,2,3,4,5])
        for n in range(1,len(values)+1):
            self.assertEqual(moving_average(values[:n],3), moving_average(values,3)[:n])

    def test_no_lookahead_and_accounting(self):
        values = [10,10,10,12,14,8,7]
        start = datetime(2026,1,1,tzinfo=timezone.utc)
        rows = [{'candle_time': (start+timedelta(minutes=i)).isoformat(), 'open':p, 'close':p,
                 'is_complete':1} for i,p in enumerate(values)]
        result = run_backtest(rows,2,3,100,1)
        self.assertEqual([(t['side'],t['price']) for t in result['trades']], [('BUY',14),('SELL',7)])
        self.assertEqual(result['account']['shares'],0)
        self.assertEqual(result['account']['cash'],49)
        self.assertEqual(result['account']['realized_pnl'],-51)
        # Incomplete last bar must not affect signals or fills
        rows[-1]['is_complete']=0
        self.assertEqual(len(run_backtest(rows,2,3)['trades']),1)

    def test_independent_reference_and_stream(self):
        values = [10,10,10,12,14,8,7,11,15,9,6]
        rows = [{'candle_time': (datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(minutes=i)).isoformat(),
                 'open': p, 'close': p, 'is_complete': 1} for i,p in enumerate(values)]
        reference = lambda w: [None if i+1<w else mean(values[i+1-w:i+1]) for i in range(len(values))]
        fast, slow = reference(2), reference(3)
        for w in (2,3):
            rolling = RollingSMA(w)
            self.assertEqual([rolling.update(p) for p in values], moving_average(values,w))
            self.assertEqual(moving_average(values,w), reference(w))
        signals = ['HOLD'] * len(values)
        for i in range(3,len(values)):
            before, after = fast[i-1]-slow[i-1], fast[i]-slow[i]
            if before <= 0 < after: signals[i] = 'BUY'
            if before >= 0 > after: signals[i] = 'SELL'
        result = run_backtest(rows,2,3,100,1)
        self.assertEqual([x['signal'] for x in result['indicators']], signals)
        for n in range(1,len(rows)+1):
            self.assertEqual(run_backtest(rows[:n],2,3)['indicators'], result['indicators'][:n])
        open_position = run_backtest(rows[:5],2,3,100,1)
        self.assertEqual(open_position['account']['cash'],15)
        self.assertEqual(open_position['account']['shares'],6)
        self.assertEqual(open_position['account']['unrealized_pnl'],-1)
        self.assertEqual(open_position['account']['total_equity'],99)
        self.assertEqual(open_position['orders'][0]['status'],'filled')
        self.assertEqual(run_backtest(rows[:4],2,3,100,1)['orders'][0]['status'],'pending')

    def test_parameters(self):
        with self.assertRaises(ValueError):
            run_backtest([],10,10)

if __name__ == '__main__':
    unittest.main()
