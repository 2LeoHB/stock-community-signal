"""유튜브에 접속하지 않고 지어낸 댓글로 시험한다. 실행: python3 -m unittest discover tests"""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from stock_signal import comments as c

NOW = datetime.now(timezone.utc)


def thread(text, days=1):
    t = (NOW - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"snippet": {"topLevelComment": {"snippet": {"textDisplay": text, "publishedAt": t}}}}


class ReadComment(unittest.TestCase):
    def check(self, sign, *texts):
        for text in texts:
            v, words = c.read_comment(text)
            self.assertEqual((v > 0) - (v < 0), sign, f"{text} -> {v} {words}")

    def test_positive(self):
        self.check(1, "내일 떡상 가즈아", "오늘 추매했습니다", "20만원 간다", "+32% 익절", "손절 안 한다", "떡락 끝났다", "곱버스 탄 사람들 물렸네")

    def test_negative(self):
        self.check(-1, "8층에 사람 있어요 구조대 언제 옴 ㅠㅠ", "-32%인데 답이 없다", "언제 오르냐", "안 오른다", "사지 마세요", "인버스 떡상 가즈아", "공매도 때문에 무섭다")

    def test_neutral(self):
        self.check(0, "영상 잘 봤습니다 감사합니다", "좋은 정보네요 최고예요", "구독하고 갑니다", "영상 올라왔네", "점심 뭐 먹지", "수익률이 궁금해요")


class Belongs(unittest.TestCase):
    def test_belongs(self):
        both = {"samsung", "hynix"}
        self.assertTrue(c.belongs("떡상 가자", "samsung", {"samsung"}))
        self.assertFalse(c.belongs("떡상 가자", "samsung", both))
        self.assertTrue(c.belongs("삼전 떡상", "samsung", both))
        self.assertFalse(c.belongs("하이닉스 떡상", "samsung", {"samsung"}))
        self.assertFalse(c.belongs("삼전 팔고 하이닉스 샀다", "samsung", {"samsung"}))


class Main(unittest.TestCase):
    def run_main(self, call, old=None):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "comments.json"
            if old:
                out.write_text(json.dumps(old), encoding="utf-8")
            with mock.patch.object(c, "OUT", out), mock.patch.object(c, "call", call), \
                    mock.patch.dict("os.environ", {"YOUTUBE_API_KEY": "k"}), mock.patch("builtins.print"):
                code = c.main()
            return code, out.read_text(encoding="utf-8") if out.exists() else None

    @staticmethod
    def fake(path, key, **params):
        if path == "search":
            return {"items": [{"id": {"videoId": "vid1"}, "snippet": {"title": "비밀제목 삼성전자 주가 전망"}},
                              {"id": {"videoId": "vid2"}, "snippet": {"title": "오늘의 요리"}}]}
        assert params["videoId"] == "vid1"
        return {"items": [thread(f"{i}번째 떡상 가즈아") for i in range(12)] + [
            thread("0번째 떡상 가즈아"), thread("떡상 정보는 텔레그램"), thread("오래된 떡락", 9), thread("하이닉스 떡락")]}

    def test_aggregate_only(self):
        day = lambda n: str((NOW.astimezone(c.KST) - timedelta(days=n)).date())
        old = {"stocks": {"samsung": {"days": [[day(40), 1, 1], [day(2), 55, 30], [day(0), 9, 9]]}}}
        code, text = self.run_main(self.fake, old)
        s = json.loads(text)["stocks"]
        self.assertEqual(code, 0)
        self.assertEqual((s["samsung"]["n"], s["samsung"]["pos"], s["samsung"]["videos"]), (12, 12, 1))
        self.assertGreater(s["samsung"]["score"], 80)
        self.assertEqual([d[0] for d in s["samsung"]["days"]], [day(2), day(0)])
        self.assertIsNone(s["hynix"]["score"])
        for secret in ("번째", "비밀제목", "vid1"):  # 원문, 제목, 영상 번호는 남지 않아야 한다
            self.assertNotIn(secret, text)

    def test_quota_keeps_old(self):
        def broken(path, key, **params):
            raise c.Stop("유튜브 API 오류: quotaExceeded")
        code, text = self.run_main(broken, {"stocks": {}, "updated": "이전"})
        self.assertEqual((code, json.loads(text)["updated"]), (1, "이전"))


if __name__ == "__main__":
    unittest.main()
