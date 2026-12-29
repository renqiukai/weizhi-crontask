from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class JobPageTests(TestCase):
    @patch.object(main, "runs_collection")
    @patch.object(main.scheduler, "get_jobs")
    def test_page(self, jobs, runs):
        jobs.return_value = [
            SimpleNamespace(id=i, next_run_time=None,
                            kwargs={"url": "https://example.org", "_cron": "* * * * *"})
            for i in ("c", "b", "a")
        ]
        runs.aggregate.return_value = [{"_id": "b", "status": "failed"}]
        client = TestClient(main.app)
        response = client.get("/job-summaries?size=2").json()
        self.assertEqual(response["total"], 3)
        a, b = response["items"]
        self.assertEqual(a["id"], "a")
        self.assertIsNone(a["latest_run"])
        self.assertEqual(b["latest_run"], {"status": "failed"})
        self.assertNotIn("runs_info", b)
        pipeline = runs.aggregate.call_args.args[0]
        self.assertEqual(pipeline[0]["$match"]["job_id"]["$in"], ["a", "b"])
        self.assertEqual(pipeline[1]["$sort"], {"job_id": 1, "run_at": -1})
        self.assertEqual(client.get("/job-summaries?page=3&size=2").json()["items"], [])
        runs.aggregate.assert_called_once()
        self.assertEqual(client.get("/job-summaries?size=201").status_code, 422)
        self.assertEqual(client.get("/job-summaries?page=0").status_code, 422)
