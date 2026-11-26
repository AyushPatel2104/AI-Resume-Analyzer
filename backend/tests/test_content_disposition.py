from app.services.content_disposition import build_attachment_content_disposition, sanitize_download_filename


def test_ordinary_filename():
    header = build_attachment_content_disposition("resume.pdf")
    assert 'filename="resume.pdf"' in header
    assert "filename*=UTF-8" in header


def test_strips_cr_lf_and_quotes():
    header = build_attachment_content_disposition('evil"\r\nresume.pdf')
    assert "\r" not in header.split("filename*=")[0]
    assert "\n" not in header.split("filename*=")[0]
    ascii_fallback, utf8_name = sanitize_download_filename('evil"\r\nresume.pdf')
    assert '"' not in ascii_fallback
    assert "\r" not in utf8_name
    assert "\n" not in utf8_name


def test_strips_backslashes():
    ascii_fallback, utf8_name = sanitize_download_filename(r"path\to\file.docx")
    assert "\\" not in ascii_fallback
    assert "\\" not in utf8_name
    assert "file.docx" in utf8_name


def test_unicode_filename_star_parameter():
    header = build_attachment_content_disposition("Ayush_रिज़्यूमे.pdf")
    assert "filename*=UTF-8''" in header
    assert "%" in header


def test_empty_filename_defaults_to_resume():
    ascii_fallback, _ = sanitize_download_filename("   ")
    assert ascii_fallback == "resume"