import json,unittest
from evaluate_pack import evaluate

class FakeService:
    def snapshot(self):return object()
    def handle(self,args):
        return json.dumps({
            "ok":{"matched":True,"candidates":[{"id":"bad"},{"id":"good"}]},
            "empty":{"matched":False,"candidates":[]},
            "error":{"error":"unavailable"}
        }[args["query"]])

class EvaluationTests(unittest.TestCase):
    def test_candidate_metrics(self):
        cases=[
            {"name":"positive","args":{"query":"ok"},"acceptable":["good"],"forbidden":["bad"]},
            {"name":"negative","args":{"query":"empty"},"acceptable":[]},
            {"name":"failure","args":{"query":"error"},"acceptable":[]}
        ]
        s=evaluate(FakeService(),cases)["summary"]
        self.assertEqual((s["positive"],s["negative"],s["top1"],s["hit"],s["bad_top1"],s["bad_candidates"],s["rejected"],s["errors"]),(1,2,0,1,1,1,1,1))
    def test_empty_candidates_on_positive(self):
        s=evaluate(FakeService(),[{"name":"miss","args":{"query":"empty"},"acceptable":["good"]}])["summary"]
        self.assertEqual((s["top1"],s["hit"],s["rejected"],s["errors"]),(0,0,0,0))
