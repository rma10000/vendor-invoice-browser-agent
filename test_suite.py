from pathlib import Path
import pytest
from agent import InvoiceAgent, Settings


@pytest.fixture()
def test_agent(tmp_path: Path) -> InvoiceAgent:
    cfg = Settings(llm_provider="deterministic", data_dir=tmp_path)
    return InvoiceAgent(cfg)


def test_pii_redaction(test_agent: InvoiceAgent) -> None:
    raw = "Sort Code 20-45-67 Account 87654321 Email billing@vendor.co.uk"
    cleaned = test_agent.redact_pii(raw)
    assert "20-45-67" not in cleaned
    assert "87654321" not in cleaned
    assert "billing@vendor.co.uk" not in cleaned


def test_ssrf_url_blocking(test_agent: InvoiceAgent) -> None:
    # Verify both allowed local addresses pass
    test_agent.check_url("http://127.0.0.1")
    test_agent.check_url("http://localhost:8000/portal")
    # Verify external and metadata addresses are blocked
    with pytest.raises(ValueError):
        test_agent.check_url("http://169.254.169")
    with pytest.raises(ValueError):
        test_agent.check_url("https://example.com")


def test_reconciliation_and_qa(test_agent: InvoiceAgent, tmp_path: Path) -> None:
    good = tmp_path / "INV101.txt"
    good.write_text("Invoice: INV101\nVAT: GB123456789\nTotal: GBP 1200.00\n", encoding="utf-8")

    bad = tmp_path / "INV102.txt"
    bad.write_text("Invoice: INV102\nVAT: MISSING\nTotal: GBP 595.00\n", encoding="utf-8")

    r1 = test_agent.process_file(good)
    r2 = test_agent.process_file(bad)

    assert r1.status == "MATCHED"
    assert r2.status == "NEEDS_REVIEW"
    assert "INV101" in test_agent.ask("Status check")
