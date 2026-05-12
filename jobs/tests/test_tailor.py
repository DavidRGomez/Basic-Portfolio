from unittest.mock import MagicMock, patch

import pytest

from jobsearch.models import Application, Job


@pytest.fixture()
def tmp_app_dirs(tmp_path, monkeypatch):
    monkeypatch.setattr("jobsearch.config.DATA_DIR", tmp_path / "data")
    monkeypatch.setattr("jobsearch.config.OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr("jobsearch.config.APPLICATIONS_DIR", tmp_path / "output" / "applications")
    monkeypatch.setattr("jobsearch.config.RECRUITERS_DIR", tmp_path / "output" / "recruiter_drafts")
    monkeypatch.setattr("jobsearch.config.CREDENTIALS_DIR", tmp_path / "credentials")
    monkeypatch.setattr("jobsearch.storage.APPLICATIONS_DIR", tmp_path / "output" / "applications")
    monkeypatch.setattr("jobsearch.storage.OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr("jobsearch.storage.CANDIDATES_PATH", tmp_path / "output" / "candidates.json")
    monkeypatch.setattr(
        "jobsearch.tailor.MASTER_RESUME_PATH", tmp_path / "data" / "master_resume.md"
    )
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "master_resume.md").write_text("# Test Resume\n\n- React, Node.")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    yield tmp_path


def _fake_response(text: str):
    content_block = MagicMock()
    content_block.type = "text"
    content_block.text = text
    usage = MagicMock()
    usage.input_tokens = 100
    usage.output_tokens = 50
    usage.cache_creation_input_tokens = 30
    usage.cache_read_input_tokens = 0
    resp = MagicMock()
    resp.content = [content_block]
    resp.usage = usage
    return resp


def test_tailor_writes_files_and_passes_cache_control(tmp_app_dirs, monkeypatch):
    fake_client = MagicMock()
    fake_client.messages.create.return_value = _fake_response(
        "===RESUME===\n# Tailored\n- bullet\n===COVER_LETTER===\nDear hiring team,\n\nThanks.\n===END===\n"
    )

    with patch("jobsearch.tailor._client", return_value=fake_client), patch(
        "jobsearch.render.render_markdown_to_pdf", return_value="fake.pdf"
    ):
        from jobsearch.tailor import tailor_for_job

        job = Job(
            job_id="abc",
            source="test",
            company="Acme",
            title="Engineer",
            url="https://x/1",
            description="React role",
        )
        app = Application(job=job)
        result = tailor_for_job(app, render_pdf=True)

    call_kwargs = fake_client.messages.create.call_args.kwargs
    system_blocks = call_kwargs["system"]
    assert any("cache_control" in block for block in system_blocks)
    assert any("CANDIDATE MASTER RESUME" in block["text"] for block in system_blocks)

    out_dir = tmp_app_dirs / "output" / "applications" / "abc"
    assert (out_dir / "tailored_resume.md").read_text().startswith("# Tailored")
    assert "Dear hiring team" in (out_dir / "cover_letter.md").read_text()
    assert app.status == "tailored"
    assert app.tailored_at is not None
    assert "out_dir" in result


def test_classify_email_parses_json(tmp_app_dirs):
    fake_client = MagicMock()
    fake_client.messages.create.return_value = _fake_response(
        '{"kind": "rejection", "company": "Acme", "summary": "no thanks"}'
    )
    with patch("jobsearch.tailor._client", return_value=fake_client):
        from jobsearch.tailor import classify_email

        out = classify_email("Sorry", "We've decided to move on.", ["Acme"])

    assert out["kind"] == "rejection"
    assert out["company"] == "Acme"
