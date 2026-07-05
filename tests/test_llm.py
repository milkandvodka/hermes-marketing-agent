import json
from types import SimpleNamespace

from cwt_marketing.config import Settings
from cwt_marketing.llm import LLMService
from cwt_marketing.models import GrowthExperimentPlan


class FakeCompletions:
    def create(self, **kwargs):
        assert kwargs["response_format"] == {"type": "json_object"}
        assert kwargs["max_tokens"] > 0
        payload = {
            "insight": "insight",
            "experiments": [],
            "measurement_loop": [],
            "stop_conditions": [],
            "learning_capture": [],
        }
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
        )


def test_llm_service_validates_structured_output() -> None:
    client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    service = LLMService(Settings(_env_file=None), client=client)

    result = service.json_completion(
        system="system",
        prompt="prompt",
        schema=GrowthExperimentPlan,
    )

    assert isinstance(result, GrowthExperimentPlan)
