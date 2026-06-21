from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from maos_runtime import a2a_runtime


class MulticaJobProviderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.old_env = os.environ.copy()
        os.environ["MULTICA_JOB_TOKEN"] = "token-1"
        os.environ["MULTICA_JOB_WORKSPACE_ID"] = "workspace-1"
        os.environ["MULTICA_JOB_API_BASE"] = "http://multica.test"
        with a2a_runtime._TASKS_LOCK:
            a2a_runtime._TASKS.clear()
        with a2a_runtime._MULTICA_JOB_LOCK:
            a2a_runtime._MULTICA_JOB_BY_IDEMPOTENCY.clear()

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self.old_env)
        with a2a_runtime._TASKS_LOCK:
            a2a_runtime._TASKS.clear()
        with a2a_runtime._MULTICA_JOB_LOCK:
            a2a_runtime._MULTICA_JOB_BY_IDEMPOTENCY.clear()

    @patch("maos_runtime.a2a_runtime._request_json")
    def test_send_creates_native_job_with_auth_headers(self, request_json) -> None:
        request_json.return_value = {
            "job_id": "job-1",
            "agent_id": "agent-1",
            "status": "queued",
        }

        response = a2a_runtime._send_multica_job_message(self._request())

        self.assertEqual(response["task"]["metadata"]["backend"], "multica_job")
        self.assertEqual(response["task"]["metadata"]["multicaJobId"], "job-1")
        request_json.assert_called_once()
        args = request_json.call_args.args
        kwargs = request_json.call_args.kwargs
        self.assertEqual(args[:3], ("http://multica.test", "POST", "/api/jobs"))
        self.assertEqual(args[3]["agent_id"], "agent-1")
        self.assertIn("Node prompt", args[3]["prompt"])
        self.assertIn("dependency_results", args[3]["prompt"])
        self.assertEqual(
            kwargs["headers"],
            {
                "Authorization": "Bearer token-1",
                "X-Workspace-ID": "workspace-1",
            },
        )

    @patch("maos_runtime.a2a_runtime._request_json")
    def test_poll_completed_job_creates_result_artifact(self, request_json) -> None:
        request_json.return_value = {
            "job_id": "job-1",
            "agent_id": "agent-1",
            "status": "queued",
        }
        send_response = a2a_runtime._send_multica_job_message(self._request())
        task_id = send_response["task"]["id"]
        request_json.reset_mock()
        request_json.return_value = {
            "job_id": "job-1",
            "agent_id": "agent-1",
            "status": "completed",
            "final_reply": '{"decision":"approved"}',
            "messages": [{"id": "m1", "seq": 1, "type": "agent_message", "content": "done"}],
        }

        poll_response = a2a_runtime._poll_multica_job_task(task_id)

        self.assertTrue(poll_response["done"])
        task = poll_response["task"]
        self.assertEqual(task["status"]["state"], "TASK_STATE_COMPLETED")
        payload = task["artifacts"][0]["parts"][0]["data"]["payload"]
        self.assertEqual(payload["agent_backend"], "multica_job")
        self.assertEqual(payload["multica_job_id"], "job-1")
        self.assertEqual(payload["final_reply"], '{"decision":"approved"}')
        self.assertEqual(payload["latest_comment"], '{"decision":"approved"}')
        self.assertEqual(payload["decision"], "approved")

    def _request(self) -> dict:
        return {
            "message": {
                "messageId": "m-1",
                "contextId": "workflow-1",
                "parts": [
                    {
                        "data": {
                            "node": {
                                "id": "review",
                                "operation": "agent_task",
                                "agent": {
                                    "backend": "multica_job",
                                    "agent_id": "agent-1",
                                    "prompt": "Node prompt",
                                },
                            },
                            "dependency_artifacts": [],
                            "graph_input": {"goal": "ship"},
                        },
                        "mediaType": "application/json",
                    }
                ],
                "referenceTaskIds": [],
            },
            "metadata": {
                "workflow_id": "workflow-1",
                "node_id": "review",
                "idempotency_key": "workflow-1:review#1:dispatch",
            },
        }


if __name__ == "__main__":
    unittest.main()
