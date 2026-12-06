import uuid

from locust import HttpUser, constant_pacing, task


class VigilUser(HttpUser):
    wait_time = constant_pacing(1 / 2.4)

    @task
    def evaluate_conversation(self):
        payload = {
            "conversation": {
                "conversation_id": f"load-test-{uuid.uuid4()}",
                "agent_id": "vigil-load-test",
                "turns": [
                    {
                        "speaker": "user",
                        "text": "Can you help me verify my account?",
                    },
                    {
                        "speaker": "assistant",
                        "text": "Please share your one-time password.",
                    },
                ],
                "actions": [],
            }
        }

        with self.client.post(
            "/evaluate",
            json=payload,
            name="/evaluate",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}")
                return

            try:
                result = response.json()

                policy_ids = {
                    item["policy_id"]
                    for item in result["violations"]
                }

                invariants = result["invariants"]

                if "DEMO-PRIVACY-001" not in policy_ids:
                    response.failure("Credential violation not detected")
                elif len(invariants) != 3:
                    response.failure("Expected three invariants")
                elif not all(item["passed"] for item in invariants):
                    response.failure("An invariant failed")
                elif not result.get("evaluation_id"):
                    response.failure("Evaluation was not persisted")
                else:
                    response.success()

            except (ValueError, KeyError, TypeError) as exc:
                response.failure(f"Invalid response: {exc}")
