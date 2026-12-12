import asyncio
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from dataset.ikea_policy import download
from dataset.ikea_policy.config import DatasetConfig
from dataset.ikea_policy.converter import convert_html
from dataset.ikea_policy.models import SourceRecord
from playwright.async_api import Error, TimeoutError, async_playwright


@pytest.mark.parametrize("available,system,expected", [(3, 16, 3), (None, 8, 8), (None, None, 1)])
def test_concurrency_uses_available_cpus(tmp_path, monkeypatch, available, system, expected):
    monkeypatch.delenv("MAX_CONCURRENCY", raising=False)
    monkeypatch.setattr("os.process_cpu_count", lambda: available)
    monkeypatch.setattr("os.cpu_count", lambda: system)
    assert DatasetConfig(project_root=tmp_path, _env_file=None).max_concurrency == expected
    monkeypatch.setenv("MAX_CONCURRENCY", "2")
    assert DatasetConfig(project_root=tmp_path, _env_file=None).max_concurrency == 2


@pytest.mark.parametrize(
    "html,valid",
    [
        ("<main><p>Return within 30 days.</p></main>", True),
        ('<main><nav>Customer service</nav><div class="skeleton"></div></main>', False),
        ("<body>Loading</body>", False),
    ],
)
def test_cache_requires_convertible_policy_content(tmp_path, html, valid):
    config = DatasetConfig(project_root=tmp_path, _env_file=None)
    source = SourceRecord(document_id="IKEA-US-001", url=config.base_url)
    (config.raw_dir / "IKEA-US-001.html").write_text(html, encoding="utf-8")
    assert not download.is_downloaded(source, config)
    (config.raw_dir / "IKEA-US-001.json").write_text("{}", encoding="utf-8")
    assert download.is_downloaded(source, config) is valid


@pytest.fixture
def browser_mocks(monkeypatch):
    manager = AsyncMock()
    browser = AsyncMock()
    context = browser.new_context.return_value
    manager.__aenter__.return_value = SimpleNamespace(chromium=SimpleNamespace(launch=AsyncMock(return_value=browser)))
    monkeypatch.setattr(download, "async_playwright", lambda: manager)
    return manager, browser, context


def test_workers_refill_without_waiting_for_slow_page(tmp_path, monkeypatch, browser_mocks):
    config = DatasetConfig(project_root=tmp_path, _env_file=None, max_concurrency=2)
    sources = [SourceRecord(document_id=f"IKEA-US-{i:03d}", url=config.base_url) for i in range(1, 6)]
    (config.raw_dir / "IKEA-US-005.html").write_text("<main>Cached policy</main>", encoding="utf-8")
    (config.raw_dir / "IKEA-US-005.json").write_text("{}", encoding="utf-8")
    completed = []
    increments = []
    maximum_active = 0

    async def scenario():
        nonlocal maximum_active
        third_started = asyncio.Event()
        active = set()

        async def fake_download(context, source, config):
            nonlocal maximum_active
            active.add(source.document_id)
            maximum_active = max(maximum_active, len(active))
            if source == sources[0]:
                await asyncio.wait_for(third_started.wait(), timeout=4)
            elif source == sources[2]:
                assert sources[0].document_id in active
                third_started.set()
            await asyncio.sleep(0)
            active.remove(source.document_id)
            completed.append(source.document_id)

        monkeypatch.setattr(download, "download_page", fake_download)
        await download.download_sources(config, sources, on_progress=increments.append)

    asyncio.run(scenario())
    assert maximum_active == 2
    assert sorted(completed) == [source.document_id for source in sources[:4]]
    assert sum(increments) == len(sources)
    manager, browser, context = browser_mocks
    context.close.assert_awaited_once()
    browser.close.assert_awaited_once()
    manager.__aexit__.assert_awaited_once()


@pytest.mark.parametrize("cancel", [False, True])
def test_workers_clean_up_before_browser_on_error_or_cancellation(tmp_path, monkeypatch, browser_mocks, cancel):
    config = DatasetConfig(project_root=tmp_path, _env_file=None, max_concurrency=2)
    sources = [SourceRecord(document_id=f"IKEA-US-{i:03d}", url=config.base_url) for i in range(1, 4)]
    events = []
    manager, browser, context = browser_mocks
    context.close.side_effect = lambda: events.append("context closed")
    browser.close.side_effect = lambda: events.append("browser closed")

    async def scenario():
        second_started = asyncio.Event()

        async def fake_download(context, source, config):
            try:
                if source == sources[0]:
                    await second_started.wait()
                    if not cancel:
                        raise RuntimeError("Failed navigation")
                else:
                    second_started.set()
                await asyncio.Event().wait()
            finally:
                events.append(source.document_id)

        monkeypatch.setattr(download, "download_page", fake_download)
        task = asyncio.create_task(download.download_sources(config, sources))
        await second_started.wait()
        if cancel:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            with pytest.raises(ExceptionGroup) as error:
                await task
            assert isinstance(error.value.exceptions[0], RuntimeError)

    asyncio.run(scenario())
    assert set(events[:2]) == {source.document_id for source in sources[:2]}
    assert events[2:] == ["context closed", "browser closed"]
    manager.__aexit__.assert_awaited_once()


def test_browser_waits_for_hydration_and_closes_pages(tmp_path):
    config = DatasetConfig(project_root=tmp_path, _env_file=None, render_wait_seconds=0.1, timeout_ms=1_000)
    source = SourceRecord(document_id="IKEA-US-001", url=config.base_url)
    skeleton = '<main><nav>Customer service</nav><div class="skeleton" style="height:20px">Loading</div></main>'
    hydrated = (
        skeleton
        + """<script>
        setTimeout(() => {
            document.querySelector('main').innerHTML = `<h1>Returns & exchanges</h1>
                <style>h1 { color: blue; }</style>
                <button aria-expanded="false" aria-controls="answer" onclick="
                    this.setAttribute('aria-expanded', 'true');
                    setTimeout(() => document.getElementById('answer').hidden = false, 100);
                ">Can I return it?</button>
                <div id="answer" hidden>Within 30 days — keep your receipt.</div>`;
        }, 150);
    </script>"""
    )

    async def scenario():
        async with async_playwright() as playwright:
            try:
                browser = await playwright.chromium.launch()
            except Error as exc:
                if "Executable doesn't exist" in str(exc):
                    pytest.skip("Install Chromium with: playwright install chromium")
                raise
            try:
                context = await browser.new_context()
                pages = []
                context.on("page", pages.append)

                async def serve(route):
                    await route.fulfill(
                        content_type="text/html; charset=utf-8",
                        body=f"<html><head><title>Head-only title</title></head><body>{hydrated}</body></html>",
                    )

                await context.route("**/*", serve)
                await download.download_page(context, source, config)
                raw = (config.raw_dir / "IKEA-US-001.html").read_bytes()
                metadata = json.loads((config.raw_dir / "IKEA-US-001.json").read_text(encoding="utf-8"))
                assert "Within 30 days — keep your receipt." in convert_html(raw)
                assert all(markup not in raw for markup in (b"<script", b"<style", b"Head-only title", b"skeleton"))
                assert metadata["sha256"] == hashlib.sha256(raw).hexdigest()
                assert pages[-1].is_closed()

                async def never_ready(route):
                    await route.fulfill(content_type="text/html", body=skeleton)

                await context.unroute("**/*", serve)
                await context.route("**/*", never_ready)
                missing = source.model_copy(update={"document_id": "IKEA-US-002"})
                with pytest.raises(TimeoutError):
                    await download.download_page(context, missing, config)
                assert pages[-1].is_closed()
                assert not (config.raw_dir / "IKEA-US-002.html").exists()

                task = asyncio.create_task(download.download_page(context, missing, config))
                async with asyncio.timeout(5):
                    while len(pages) < 3:
                        await asyncio.sleep(0.01)
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
                assert pages[-1].is_closed()
                await context.close()
            finally:
                await browser.close()

    asyncio.run(scenario())
