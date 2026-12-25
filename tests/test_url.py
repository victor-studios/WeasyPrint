"""Test URLs."""

import re

import pytest

from weasyprint.urls import URLFetcher, shorten_url

from .testing_utils import BASE_URL, FakeHTML, assert_no_logs, capture_logs


@pytest.mark.parametrize(('url', 'base_url'), [
    ('https://weasyprint.org]', BASE_URL),
    ('https://weasyprint.org]', 'https://weasyprint.org]'),
    ('https://weasyprint.org/', 'https://weasyprint.org]'),
])
def test_malformed_url_link(url, base_url):
    """Test malformed URLs."""
    with capture_logs() as logs:
        pdf = FakeHTML(
            string=f'<p><a href="{url}">My Link</a></p>',
            base_url=base_url).write_pdf()

    assert len(logs) == 1
    assert 'Malformed' in logs[0]
    assert ']' in logs[0]

    uris = re.findall(b'/URI \\((.*)\\)', pdf)
    types = re.findall(b'/S (/\\w*)', pdf)
    subtypes = re.findall(b'/Subtype (/\\w*)', pdf)

    assert uris.pop(0) == url.encode()
    assert subtypes.pop(0) == b'/Link'
    assert types.pop(0) == b'/URI'


@assert_no_logs
def test_base_url_in_var():
    # Regression test for #2789.
    FakeHTML(
        string='<p style="--b: url(pattern.png); background-image: var(--b)">',
        base_url=BASE_URL).write_pdf()


@pytest.mark.parametrize(('url', 'short_url'), [
    ('https://weasyprint.org/a,b', 'https://weasyprint.org/a,b'),
    ('pattern.png', 'pattern.png'),
    ('data:image/png,', 'data:image/png,'),
    ('data:,secret', 'data:,… (6 characters)'),
    ('data:image/png;base64,c2VjcmV0', 'data:image/png;base64,… (8 characters)'),
    ('DATA:text/plain,secret,secret', 'DATA:text/plain,… (13 characters)'),
    ('data:secret', 'data:… (6 characters)'),
])
def test_shorten_url(url, short_url):
    assert shorten_url(url) == short_url


@pytest.mark.parametrize(('html', 'message'), [
    ('<img src="data:image/png,secret">',
     "Failed to load image at 'data:image/png,… (6 characters)'"),
    ('<link rel="stylesheet" href="data:text/plain,secret">',
     'Unsupported stylesheet type text/plain for data:text/plain,… (6 characters)'),
])
@assert_no_logs
def test_data_url_content_not_logged(html, message):
    # Regression test for #3079.
    with capture_logs() as logs:
        FakeHTML(string=html, base_url=BASE_URL).write_pdf()
    assert len(logs) == 1
    assert message in logs[0]
    assert 'secret' not in logs[0]


@pytest.mark.parametrize(('html', 'message'), [
    ('<img src="data:image/png,secret">', 'Failed to load image'),
    ('<link rel="stylesheet" href="data:text/css,secret">',
     'Failed to load stylesheet'),
    ('<style>@import "data:text/css,secret"</style>', 'Failed to load stylesheet'),
    ('<link rel="attachment" href="data:text/plain,secret">',
     'Failed to load attachment'),
])
@assert_no_logs
def test_disallowed_data_url_content_not_logged(html, message):
    # Regression test for #3079.
    with capture_logs() as logs:
        FakeHTML(
            string=html, base_url=BASE_URL,
            url_fetcher=URLFetcher(allowed_protocols=('https',))).write_pdf()
    assert len(logs) == 1
    assert message in logs[0]
    assert 'URI uses disallowed protocol: data:' in logs[0]
    assert 'secret' not in logs[0]


@assert_no_logs
def test_data_url_content_not_logged_missing_alt():
    # Regression test for #3079.
    svg = "<svg width='4' height='4'><!--secret--></svg>"
    with capture_logs() as logs:
        FakeHTML(
            string=f'<html lang="en"><img src="data:image/svg+xml,{svg}">',
        ).write_pdf(pdf_tags=True)
    assert len(logs) == 1
    assert 'Image "data:image/svg+xml,… (' in logs[0]
    assert 'secret' not in logs[0]
