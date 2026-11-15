"""Test T4.3/T4.4: parser .eml + rule EML_*."""

from pathlib import Path

from app.analyzers.email import (
    analyze_email_rules,
    email_auth_all_fail,
    parse_eml,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _parse(name: str):
    return parse_eml((FIXTURES / name).read_bytes())


def _codes(parsed):
    return {i.code for i in analyze_email_rules(parsed).indicators}


def test_parse_header_phish():
    p = _parse("phish_spf_fail.eml")
    assert p.from_domain == "bca-verifikasi.example"
    assert p.reply_to_domain == "freemail.example"
    assert p.return_path_domain == "mailer-xyz.example"
    assert p.auth["spf"] == "fail"
    assert p.auth["dmarc"] == "fail"
    assert p.subject
    assert p.received_hops >= 1


def test_rule_phish_lengkap():
    codes = _codes(_parse("phish_spf_fail.eml"))
    assert "EML_SPF_FAIL" in codes
    assert "EML_DMARC_FAIL" in codes
    assert "EML_FROM_REPLYTO_MISMATCH" in codes
    assert "EML_LINK_MISMATCH" in codes
    assert "EML_DANGEROUS_ATTACHMENT" in codes


def test_auth_all_fail_false_karena_dkim_none():
    # Fixture: spf=fail, dkim=none, dmarc=fail -> bukan "semua fail".
    assert email_auth_all_fail(_parse("phish_spf_fail.eml")) is False


def test_auth_all_fail_true_ketika_semua_fail():
    raw = (
        b"From: a@b.example\r\n"
        b"Authentication-Results: mx; spf=fail; dkim=fail; dmarc=fail\r\n\r\nHi\r\n"
    )
    assert email_auth_all_fail(parse_eml(raw)) is True


def test_legit_email_aman():
    p = _parse("legit_newsletter.eml")
    assert p.auth["spf"] == "pass"
    codes = _codes(p)
    assert "EML_SPF_FAIL" not in codes
    assert "EML_DMARC_FAIL" not in codes
    assert email_auth_all_fail(p) is False


def test_email_kosong_tidak_crash():
    p = parse_eml(b"")
    assert p.from_domain is None
    analyze_email_rules(p)  # tidak raise


def test_email_tanpa_from_tidak_crash():
    raw = b"Subject: tanpa pengirim\r\n\r\nHalo\r\n"
    p = parse_eml(raw)
    assert p.from_domain is None
    analyze_email_rules(p)


def test_charset_rusak_tidak_crash():
    # body dengan byte invalid utf-8 tapi header charset utf-8
    raw = (
        b"From: a@b.example\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n"
        b"\xff\xfe invalid bytes \x00"
    )
    p = parse_eml(raw)
    analyze_email_rules(p)


def test_lampiran_tidak_disimpan_isi_hanya_metadata():
    p = _parse("phish_spf_fail.eml")
    assert len(p.attachments) == 1
    att = p.attachments[0]
    assert att["filename"] == "form_verifikasi.html"
    assert att["extension"] == ".html"
    assert att["size"] > 0
    assert len(att["sha256"]) == 64
