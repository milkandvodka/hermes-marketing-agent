from types import SimpleNamespace

import pytest

from cwt_marketing.apify_service import ApifyService
from cwt_marketing.config import Settings


class FakeActor:
    def __init__(self, run: dict):
        self.run = run

    def start(self, *, run_input: dict) -> dict:
        assert run_input
        return self.run


class FakeRun:
    def __init__(self, run: dict):
        self.run = run

    def get(self) -> dict:
        return self.run


class FakeDataset:
    def __init__(self, items: list[dict]):
        self.items = items

    def iterate_items(self):
        yield from self.items


class FakeClient:
    def __init__(self, run: dict, items: list[dict] | None = None):
        self.run_data = run
        self.items = items or []

    def actor(self, actor_id: str) -> FakeActor:
        assert "/" in actor_id
        return FakeActor(self.run_data)

    def run(self, run_id: str) -> FakeRun:
        assert run_id
        return FakeRun(self.run_data)

    def dataset(self, dataset_id: str) -> FakeDataset:
        assert dataset_id
        return FakeDataset(self.items)

    def key_value_store(self, store_id: str) -> SimpleNamespace:
        return SimpleNamespace(get_record=lambda key: None)


def test_run_actor_returns_dataset_items() -> None:
    run = {"id": "run-id", "status": "SUCCEEDED", "defaultDatasetId": "dataset-id"}
    service = ApifyService(Settings(), client=FakeClient(run, [{"id": "one"}]))

    assert service.run_actor("owner/actor", {"query": "value"}) == [{"id": "one"}]


def test_run_actor_surfaces_terminal_failure() -> None:
    run = {"id": "run-id", "status": "FAILED"}
    service = ApifyService(Settings(), client=FakeClient(run))

    with pytest.raises(RuntimeError, match="ended with status FAILED"):
        service.run_actor("owner/actor", {"query": "value"})


def test_run_actor_surfaces_actor_error_dataset() -> None:
    run = {"id": "run-id", "status": "SUCCEEDED", "defaultDatasetId": "dataset-id"}
    service = ApifyService(Settings(), client=FakeClient(run, [{"error": "bad input"}]))

    with pytest.raises(RuntimeError, match="returned an error"):
        service.run_actor("owner/actor", {"query": "value"})
