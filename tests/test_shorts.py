import shutil
from pathlib import Path

import httpx
import pytest
import yt_dlp

from app import pipeline, shorts


@pytest.mark.parametrize(
    "url,canonical,key",
    [
        ("https://youtube.com/shorts/dQw4w9WgXcQ?si=test", "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "Youtube"),
        ("https://youtu.be/dQw4w9WgXcQ?feature=shared", "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "Youtube"),
        ("https://instagram.com/test/reel/C64Xa_?igsh=test", "https://www.instagram.com/reel/C64Xa_/", "Instagram"),
        ("https://www.snapchat.com/@alice/spotlight/aBc_123?foo=bar",
         "https://www.snapchat.com/spotlight/aBc_123", "SnapchatSpotlight"),
    ],
)
def test_public_video_links_select_the_expected_platform(url, canonical, key):
    assert shorts.short_url(url) == (canonical, key)
    if key == "SnapchatSpotlight":
        return
    with yt_dlp.YoutubeDL({"allowed_extractors": [key]}) as downloader:
        assert list(downloader._ies) == [key]
        assert downloader.get_info_extractor(key).suitable(canonical)


@pytest.mark.parametrize(
    "url",
    [
        "file:///tmp/video.mp4",
        "https://instagram.com.evil.example/reel/abc",
        "https://user:pass@www.instagram.com/reel/abcd",
        "https://www.youtube.com/playlist?list=123",
        "https://www.youtube.com/live/dQw4w9WgXcQ",
        "https://www.snapchat.com:443/spotlight/ab",
        "https://www.snapchat.com/spotlight/abc/../other",
        "https://www.instagram.com/stories/alice",
    ],
)
def test_non_video_or_indirect_links_are_rejected(url):
    with pytest.raises(ValueError, match="Paste a direct link"):
        shorts.short_url(url)


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg is required")
def test_download_saves_only_valid_mp4_and_cleans_up_rejected_files(tmp_path, monkeypatch):
    fixture = tmp_path / "fixture.mp4"
    pipeline.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=green:s=64x64:r=10:d=1",
        "-c:v", "libx264", str(fixture),
    ])

    class Downloader:
        def __init__(self, options):
            self.options = options

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def extract_info(self, url, download):
            assert self.options["allowed_extractors"] == ["Instagram"]
            assert url == "https://www.instagram.com/reel/abc123/"
            assert download is True
            path = Path(self.options["outtmpl"].replace("%(ext)s", "mp4"))
            shutil.copyfile(fixture, path)
            self.options["progress_hooks"][0]({
                "status": "downloading", "filename": str(path), "downloaded_bytes": path.stat().st_size,
            })
            return {"title": "Test Reel"}

    monkeypatch.setattr(yt_dlp, "YoutubeDL", Downloader)
    job = tmp_path / "job"
    job.mkdir()
    assert shorts.fetch("https://www.instagram.com/reel/abc123/", job, lambda *a: None) == "Test Reel"
    assert list(job.iterdir()) == [job / shorts.FILENAME]
    assert (job / shorts.FILENAME).read_bytes() == fixture.read_bytes()

    monkeypatch.setattr(shorts, "MAX_BYTES", 1)
    job = tmp_path / "failed"
    job.mkdir()
    with pytest.raises(ValueError, match="size limit"):
        shorts.fetch("https://www.instagram.com/reel/abc123/", job, lambda *a: None)
    assert not list(job.iterdir())


def test_spotlight_reads_the_public_mp4_without_following_unrelated_urls(monkeypatch, tmp_path):
    url = "https://www.snapchat.com/spotlight/public_1"
    media = "https://cf-st.sc-cdn.net/d/example?q=public"
    requested = []
    client = httpx.Client

    def responses(request):
        requested.append(str(request.url))
        if str(request.url) == url:
            return httpx.Response(302, headers={"Location": "/@alice/spotlight/public_1"})
        if request.url.path == "/@alice/spotlight/public_1":
            return httpx.Response(200, text=f"""
                <meta property="og:title" content="Test Spotlight">
                <meta property="og:video:type" content="video/mp4">
                <meta property="og:video:secure_url" content="{media}">
            """)
        assert str(request.url) == media
        return httpx.Response(200, content=b"media bytes")

    monkeypatch.setattr(shorts.httpx, "Client", lambda **options: client(
        transport=httpx.MockTransport(responses), **options,
    ))
    source = tmp_path / "source.mp4"
    assert shorts.spotlight(url, source, lambda *a: None) == "Test Spotlight"
    assert source.read_bytes() == b"media bytes"
    assert requested == [url, "https://www.snapchat.com/@alice/spotlight/public_1", media]

    requested.clear()
    media = "https://sc-cdn.net.evil.example/video.mp4"
    with pytest.raises(ValueError, match="Could not download"):
        shorts.spotlight(url, source, lambda *a: None)
    assert len(requested) == 2
