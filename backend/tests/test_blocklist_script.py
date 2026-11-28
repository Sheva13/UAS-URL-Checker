"""Test skrip operasional blocklist (fungsi murni, tanpa jaringan)."""

from scripts.download_blocklist import (
    normalize_domain,
    parse_domain_lines,
    select_domains,
    write_blocklist,
)


def test_normalize_domain_menerima_domain_valid():
    assert normalize_domain(" Example.COM. ") == "example.com"
    assert normalize_domain("sub.example.co.id") == "sub.example.co.id"
    assert normalize_domain("xn--bcher-kva.example") == "xn--bcher-kva.example"


def test_normalize_domain_menolak_input_tidak_valid():
    for raw in (
        "",
        "# komentar",
        "https://example.com/path",
        "example.com/path",
        "user@example.com",
        "*.example.com",
        "127.0.0.1",
        "bad_domain.example",
        "-bad.example",
        "example",
        "a..b.example",
    ):
        assert normalize_domain(raw) is None


def test_parse_domain_lines_dedupe_dan_abaikan_komentar():
    text = "example.com\nEXAMPLE.com\nsub.example.co.id\n# komentar\nbad_domain\n"
    assert parse_domain_lines(text) == {"example.com", "sub.example.co.id"}


def test_select_domains_deterministik_dan_mempertahankan_semua_bila_muat():
    domains = {f"d{index}.example" for index in range(100)}

    assert select_domains(domains, 0, 42) == domains
    assert select_domains(domains, 200, 42) == domains

    first = select_domains(domains, 10, 42)
    second = select_domains(domains, 10, 42)
    assert first == second
    assert len(first) == 10
    assert first <= domains


def test_write_blocklist_atomik_dan_terurut(tmp_path):
    path = tmp_path / "blocklist.txt"

    write_blocklist(path, {"b.example", "a.example"})

    content = path.read_text(encoding="utf-8")
    assert "a.example" in content
    assert "b.example" in content
    assert content.index("a.example") < content.index("b.example")
    assert not list(tmp_path.glob("*.tmp"))
