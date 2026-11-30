"""Download one public short from an explicitly supported platform."""

import logging
import re
import shutil
import time
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin, urlsplit

import httpx

from app import pipeline

FILENAME = "short.mp4"
MAX_BYTES = min(pipeline.MAX_BYTES or 100 * 1024**2, 100 * 1024**2)
MAX_DURATION = min(pipeline.MAX_DURATION or 180, 180)
PLATFORMS = {
    "Youtube": "YouTube Shorts",
    "Instagram": "Instagram Reels",
    "SnapchatSpotlight": "Snapchat Spotlight",
}
logger = logging.getLogger("clipstudio")


def short_url(value: str) -> tuple[str, str]:
    try:
        url = urlsplit(value.strip())
        if url.scheme not in {"https", "http"} or url.username or url.password or url.port is not None:
            raise ValueError
        host = url.hostname
        if host in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
            if host == "youtu.be" and re.fullmatch(r"/[\w-]{11}/?", url.path, re.ASCII):
                return pipeline.youtube_url(value), "Youtube"
            if host != "youtu.be" and (
                url.path == "/watch" or re.fullmatch(r"/shorts/[\w-]{11}/?", url.path, re.ASCII)
            ):
                return pipeline.youtube_url(value), "Youtube"
        if host in {"instagram.com", "www.instagram.com"} and (
            reel := re.fullmatch(r"/(?:[A-Za-z0-9_.]+/)?reels?/([A-Za-z0-9_-]{1,64})/?", url.path)
        ):
            return f"https://www.instagram.com/reel/{reel[1]}/", "Instagram"
        if host in {"snapchat.com", "www.snapchat.com"} and (
            spotlight := re.fullmatch(r"/(?:@[A-Za-z0-9_.-]+/)?spotlight/([A-Za-z0-9_]{1,256})/?", url.path)
        ):
            return f"https://www.snapchat.com/spotlight/{spotlight[1]}", "SnapchatSpotlight"
    except ValueError:
        pass
    raise ValueError("Paste a direct link to a YouTube Short, Instagram Reel, or Snapchat Spotlight.")


def unavailable(platform: str) -> ValueError:
    return ValueError(
        f"Could not download this video from {platform}. "
        "Check that the link opens publicly and try again. The platform may block some downloads."
    )


class SpotlightMetadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.metadata = {}

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            values = dict(attrs)
            if values.get("property") and values.get("content"):
                self.metadata.setdefault(values["property"], values["content"])


def spotlight(url: str, source: Path, progress) -> str:
    # Spotlight pages publish an MP4 URL in their standard Open Graph metadata.
    platform = PLATFORMS["SnapchatSpotlight"]
    deadline = time.monotonic() + 120
    try:
        with httpx.Client(timeout=15) as client:
            page_url = url
            for _ in range(4):
                with client.stream("GET", page_url) as response:
                    if response.is_redirect:
                        page_url = urljoin(page_url, response.headers["location"])
                        page = urlsplit(page_url)
                        if page.scheme != "https" or short_url(page_url)[0] != url:
                            raise unavailable(platform)
                        continue
                    response.raise_for_status()
                    page = bytearray()
                    for chunk in response.iter_bytes(64 * 1024):
                        if len(page) + len(chunk) > 2 * 1024**2 or time.monotonic() > deadline:
                            raise unavailable(platform)
                        page.extend(chunk)
                    break
            else:
                raise unavailable(platform)

            parser = SpotlightMetadata()
            parser.feed(page.decode("utf-8", errors="replace"))
            media_url = parser.metadata.get("og:video:secure_url") or parser.metadata.get("og:video", "")
            try:
                media = urlsplit(media_url)
                port = media.port
            except ValueError:
                raise unavailable(platform) from None
            if (
                parser.metadata.get("og:video:type") != "video/mp4"
                or media.scheme != "https"
                or media.username is not None
                or media.password is not None
                or port is not None
                or not (media.hostname or "").endswith(".sc-cdn.net")
            ):
                raise unavailable(platform)
            with client.stream("GET", media_url) as response:
                response.raise_for_status()
                size = response.headers.get("content-length", "")
                total = int(size) if size.isdecimal() else 0
                if total > MAX_BYTES:
                    raise ValueError("This video exceeds the download size limit.")
                received = 0
                with source.open("wb") as output:
                    for chunk in response.iter_bytes(64 * 1024):
                        received += len(chunk)
                        if received > MAX_BYTES:
                            raise ValueError("This video exceeds the download size limit.")
                        if time.monotonic() > deadline:
                            raise unavailable(platform)
                        output.write(chunk)
                        if total:
                            progress(15 + int(70 * min(received / total, 1)), "Fetching the video…")
    except (httpx.HTTPError, KeyError):
        raise unavailable(platform) from None
    return parser.metadata.get("og:title") or platform


def fetch_with_ytdlp(url: str, extractor: str, source: Path, progress) -> str:
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    platform = PLATFORMS[extractor]
    rejected = None

    def accept(info, *, incomplete=False):
        nonlocal rejected
        if info.get("live_status") in {"is_live", "is_upcoming"} or info.get("is_live"):
            rejected = "Live streams and premieres are not supported."
        elif (info.get("duration") or 0) > MAX_DURATION:
            rejected = f"Choose a video up to {MAX_DURATION} seconds long."
        elif (info.get("filesize") or info.get("filesize_approx") or 0) > MAX_BYTES:
            rejected = "This video exceeds the download size limit."
        return rejected

    downloaded = {}

    def report(event):
        if event.get("status") not in {"downloading", "finished"}:
            return
        downloaded[event["filename"]] = event.get("downloaded_bytes") or event.get("total_bytes") or 0
        if sum(downloaded.values()) > MAX_BYTES:
            raise ValueError("This video exceeds the download size limit.")
        total = event.get("total_bytes") or event.get("total_bytes_estimate")
        if total:
            progress(15 + int(70 * min(downloaded[event["filename"]] / total, 1)), "Fetching the video…")

    options = {
        "allowed_extractors": [extractor],
        "format": "bv[ext=mp4][width<=?1080]+(ba[ext=m4a]/ba)/b[ext=mp4]/bv[ext=mp4]",
        "merge_output_format": "mp4",
        "outtmpl": str(source.with_suffix(".%(ext)s")),
        "noplaylist": True,
        "match_filter": accept,
        "max_filesize": MAX_BYTES,
        "progress_hooks": [report],
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "socket_timeout": 20,
        "retries": 1,
        "fragment_retries": 1,
        "js_runtimes": {"node": {}},
    }
    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
    except DownloadError:
        logger.info("The %s extractor could not fetch a public video.", platform)
        info = None
    if rejected:
        raise ValueError(rejected)
    if not info or not source.is_file():
        raise unavailable(platform)
    return str(info.get("title") or platform)


def fetch(url: str, folder: Path, progress) -> str:
    url, extractor = short_url(url)
    if shutil.disk_usage(folder).free < 256 * 1024**2 + 2 * MAX_BYTES:
        raise ValueError("There is not enough free disk space to save this video.")

    with TemporaryDirectory(dir=folder) as work:
        source = Path(work) / FILENAME
        title = (
            spotlight(url, source, progress)
            if extractor == "SnapchatSpotlight"
            else fetch_with_ytdlp(url, extractor, source, progress)
        )
        if source.stat().st_size > MAX_BYTES:
            raise ValueError("This video exceeds the download size limit.")
        progress(92, "Checking the MP4…")
        try:
            media = pipeline.probe(source, min_duration=0)
        except (ValueError, RuntimeError):
            raise ValueError("The platform did not return a playable MP4 within the server limits.") from None
        if media["duration"] > MAX_DURATION:
            raise ValueError(f"Choose a video up to {MAX_DURATION} seconds long.")
        source.replace(folder / FILENAME)
        return title[:200]
