import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from dataset.ikea_policy import pipeline
from dataset.ikea_policy.config import DatasetConfig


@pytest.mark.parametrize("mode", ["full", "archive", "refresh", "index"])
def test_pipeline_modes(tmp_path, monkeypatch, mode):
    config = DatasetConfig(project_root=tmp_path, _env_file=None, firecrawl_api_key="test-key")
    calls = []
    archive = Path("local.zip") if mode == "archive" else None

    async def crawl(config, *, refresh_map):
        calls.append(("crawl", refresh_map))

    def convert(config, archive):
        calls.append(("convert", archive))
        return [SimpleNamespace(canonical_document_id="001")]

    def index(config):
        calls.append(("index",))
        return SimpleNamespace(count_rows=lambda: 1)

    monkeypatch.setattr(pipeline, "crawl", crawl)
    monkeypatch.setattr(pipeline, "convert_documents", convert)
    monkeypatch.setattr(pipeline, "build_index", index)

    asyncio.run(
        pipeline.run_pipeline(config, archive=archive, refresh_map=mode == "refresh", index_only=mode == "index")
    )
    expected = [("index",)]
    if mode != "index":
        expected.insert(0, ("convert", archive))
        if mode != "archive":
            expected.insert(0, ("crawl", mode == "refresh"))
    assert calls == expected
