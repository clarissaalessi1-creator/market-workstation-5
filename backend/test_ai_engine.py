import unittest
from .ai_engine import checked_decision, execute_checked

class AITest(unittest.TestCase):
    def setUp(self):
        self.account = dict(cash=10000.,shares=0,cost_basis=0.,realized_pnl=0.,unrealized_pnl=0.,equity=10000.)
        self.ctx = dict(account=self.account,indicator={"signal":"BUY"})

    def test_invalid_responses(self):
        for raw in ["not JSON",'{"decision":"TRANSFER","explanation":"bad"}','{"decision":"BUY"}']:
            with self.subTest(raw=raw):
                result=checked_decision(self.ctx,lambda _:raw)
                self.assertEqual(result["action"],"skipped")
                self.assertEqual(result["account"],self.account)

    def test_unavailable_service(self):
        def unavailable(_):
            raise RuntimeError("mock provider outage")
        result=checked_decision(self.ctx,unavailable)
        self.assertEqual(result["decision"],"HOLD")
        self.assertEqual(result["account"],self.account)

    def test_disagreement(self):
        result=checked_decision(self.ctx,lambda _:'{"decision":"SELL","explanation":"mock"}')
        self.assertEqual(result["action"],"skipped")

    def test_checked_fill(self):
        result=checked_decision(self.ctx,lambda _:'{"decision":"BUY","explanation":"mock crossover agreement"}')
        self.assertEqual(result["action"],"eligible")
        fill=execute_checked(result,100.)
        self.assertEqual(fill["action"],"filled BUY")
        self.assertEqual(fill["account"]["cash"],9899.)
        self.assertEqual(fill["account"]["shares"],1)
        self.assertEqual(fill["account"]["equity"],9999.)
        self.assertEqual(execute_checked(result,float("nan"))["action"],"skipped")

    def test_audio_missing_key(self):
        from unittest.mock import patch
        from fastapi import HTTPException
        from .main import ai_audio
        with patch.dict("os.environ",{"OPENAI_API_KEY":""}):
            with self.assertRaises(HTTPException) as error:
                ai_audio({"sdp":"v=0"})
            self.assertEqual(error.exception.status_code,503)
