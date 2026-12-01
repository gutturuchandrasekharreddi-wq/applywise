from contextlib import ExitStack
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from applywise import database
from applywise.main import app


class ApplyWiseAPITest(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        directory = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.object(database, "DATABASE_PATH", Path(directory) / "test.db"))
        database.initialize_database()
        self.client = stack.enter_context(TestClient(app))

    def test_tracking_lifecycle(self):
        saved = self.client.post("/api/applications", json={"company": "Example", "role": "Python"})
        self.assertEqual(saved.status_code, 201)
        path = f"/api/applications/{saved.json()['id']}"
        updated = self.client.patch(path, json={"status": "interview", "notes": None})
        self.assertEqual(updated.json()["status"], "interview")
        rows = self.client.get("/api/applications", params={"q": "python", "status": "interview"})
        self.assertEqual(len(rows.json()), 1)
        self.assertEqual(self.client.get("/api/overview").json()["total"], 1)
        self.assertEqual(self.client.delete(path).status_code, 204)
        self.assertEqual(self.client.patch(path, json={}).status_code, 404)

    def test_patch_rejects_explicit_null_for_required_fields(self):
        saved = self.client.post("/api/applications", json={"company": "Example", "role": "Python"})
        path = f"/api/applications/{saved.json()['id']}"
        for field in ("company", "role", "status"):
            with self.subTest(field=field):
                self.assertEqual(self.client.patch(path, json={field: None}).status_code, 422)
        self.assertEqual(self.client.get("/api/applications").json()[0]["company"], "Example")

    def test_match_reports_weighted_overlap(self):
        response = self.client.post("/api/match", json={
            "resume_text": "Built Python and FastAPI applications with SQLite.",
            "job_description": "Python FastAPI developer with Docker deployment.",
        })
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertTrue(0 < result["score"] < 100)
        self.assertIn("python", result["matched_terms"])
        self.assertIn("docker", result["missing_terms"])
