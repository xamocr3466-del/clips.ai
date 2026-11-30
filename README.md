<!-- coderabbit-ai-generated:v1 -->

# Clipstudio

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:d78eea786b12abf4d85e3855b3cf69ee60ffbefdc6e19eff384b1d2d45985111 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:e0054e2f3e1a0dc439000e165b9ed8487240108a3c41e3ebbc5f60bdb09c7b6c -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:15a55c9181c41c8c7532f4f4717d213572812163452a9ecd808bc4fed6462d7d -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:f07f8d330fb9836e27830ccdbb55684fcc21a51eb6a10f4d33ed785a082793d8 -->

Clipstudio creates vertical Shorts from YouTube videos and uploads, and saves public YouTube Shorts, Instagram Reels, and Snapchat Spotlight videos as MP4s. Everyone signs in with Google. Both tools are free. The built-in clip editor and Whisper run on the server without an external AI API.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:c036cc3246dbd75643ea0297fef09bbcbebb639599a07a336f4b80128d2966f1 -->

## Speed and source preview update

The interface defaults to **Fast** mode. Balanced retains the original base model. Choose **First 5 minutes** for a quick test of a long video; only that part is searched. Entire video remains the default. **720p** reduces export work. Source downloading still fetches the whole video. Model downloads happen once per model; speed depends on your computer, source duration and clip count.

Source cards now show the YouTube thumbnail, title, channel and duration, with a link to watch the original. Metadata appears once YouTube provides it. Thumbnail loading needs access to YouTube image servers. Processing progress shows transcribed audio time and elapsed transcription time. Completed new projects also offer a transcript text download. Old projects remain readable.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:32505da5b28d5c1c45ae5a187de52b00e41050aa337f2f579aa29e5b37a3de2b -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:e797babdd7fd060909fa8b5b17727f431c82c93a75b9f142a8c7896dc3a8d711 -->

When upgrading, stop the old server, open the updated checkout, keep your existing `data` folder, and restart. Earlier projects without a Google owner remain accessible to the verified studio owner. The old `CLIPSTUDIO_LOCAL_MODE` variable no longer bypasses Google sign-in.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:0029584fead91a5f2c9d87b5634f9be9460a1dc781f2e5efc4607404c11ef6c6 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:42b2404f4092f7de1c4bb98222940a6e59b6e0606b6d72210993bd8245e4d409 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:162bb55394afc3f39945797625c2dc24ccb96b91e3e8adaba9beec7ed025ca46 -->

## Free access and existing accounts

Everyone who signs in can create clips without a trial, subscription, or payment. Keep `data/accounts.sqlite3` and `data/session.key` to preserve accounts and access to saved projects when upgrading.

New checkouts are closed. If the studio previously accepted Stripe subscriptions, cancel any remaining renewals in Stripe before rollout; making Clipstudio free does not cancel them at the provider. Existing customers can still reach the Stripe portal with **Manage existing subscription** if the studio retains its Stripe secret key and public URL. Keep existing webhook signing secrets while reconciling past payments.

<!-- /coderabbit-ai-generated:v1 -->

## What it does

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

- Accepts a single YouTube video link or an MP4, MOV, MKV, M4V, or WebM upload.
<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:ea1ee19a49467ddc7591df5d85fef978556e134d6ee4c58cb308ce5a04e146f2 -->

- Uses **Whisper tiny** in Fast mode or **Whisper base** in Balanced mode, on your CPU, with word timestamps. Fast mode may reduce caption accuracy.

<!-- /coderabbit-ai-generated:v1 -->
- Ranks excerpts using speech density, distinctive words, and opening language. Ranking uses transparent rules; transcription is the AI component. It does not predict virality.
- Creates up to 5 nonoverlapping clips, each up to 15, 30, or 60 seconds.
<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:c177bfc95f691cd760aaee2ac923c87099c98425b84f69f91aee060907bc6734 -->

- Exports H.264/AAC MP4 at **1080 × 1920** or **720 × 1280**, 30 fps, with optional burned-in captions.

<!-- /coderabbit-ai-generated:v1 -->
- Offers a blurred background that keeps the whole picture, or a center crop.
- Shows real processing progress, video previews, downloads, and saved project history.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:b1ed90a46e4a7a56ae1b0d307e157c0b710777eea510c7de364bdc8ee2d22742 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:76f9d9337b3d9d9c040b17e12b3b627b79379bfe0211c7410784d2a6809176a7 -->

## Vercel website preview

`vercel.json` deploys the static website from `app/static`. Sign-in and clip creation are disabled until a video service is connected.

To connect the public site, run FastAPI on a server with FFmpeg, durable storage, and HTTPS. Configure Google OAuth for the public website and connect `/api` and `/auth` using a same-origin reverse proxy. The current SQLite and local worker design requires the separate video server.

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:e428e91ed9750a1c4b6fde2e424ff9985d3303ac44e44c300831caf7c84f5c47 -->

## Cloud video server

The Vercel site is a static preview until a separately hosted video server is available. `Dockerfile`, `compose.yaml` and `Caddyfile` prepare one Linux server with FFmpeg, Node.js, the existing app, persistent named volumes, and an HTTPS reverse proxy. The app and its database remain a **single-worker, single-server** service. Docker volumes persist across container restarts but are not backups; back up the database, session key, exports and configuration securely. The Vercel Hobby plan is for personal or non-commercial use.

A real deployment still needs a suitable provider account, Linux server, DNS hostname pointing at that server, inbound ports 80/443, and Docker with Compose. Oracle Always Free capacity and account eligibility are not guaranteed; use only resources labelled Always Free if avoiding charges. Actual ARM hardware and production TLS have not been verified here.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:9742a24045b14dcb18ff3da1c47cc73fe0efec6ad5a841b444d34c5f66bd73ff -->

Copy `.env.example` to `.env` if needed, and keep it private. Set `BACKEND_DOMAIN` to the server hostname without `https://` and `PUBLIC_URL` to the public website origin. Configure a Google **Web application** OAuth client with `<PUBLIC_URL>/auth/callback` as an authorized redirect URI. Use an external OAuth audience for public sign-in and publish the app in Google Auth Platform so access is not limited to listed test users.

<!-- /coderabbit-ai-generated:v1 -->

Run `docker compose up -d --build` on the server. Check `docker compose ps` and `https://<BACKEND_DOMAIN>/api/health`; HTTPS certificates require working DNS and public port access. `CLIPSTUDIO_DATA` and model-cache data use named volumes. Do not delete them while they contain data you need.

Only after the server is reachable, connect Vercel with same-origin rewrites in `vercel.json`: route `/api/:path*` and `/auth/:path*` to `https://<BACKEND_DOMAIN>/api/:path*` and `https://<BACKEND_DOMAIN>/auth/:path*` respectively, then redeploy. Keep the current static-only configuration until the real backend address is known. API and auth responses use private no-store headers for proxy safety. Vercel's external rewrite timeout and provider upload limits can affect large uploads; validate actual limits before release.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:45dc214996bfcdd3c4837127dfcfff3d1bd511e123628817e391c215f2bb2110 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:eba21f142d375bd5975f51cc58b3b47e982af27f301ff1358a13f2be81c5eb43 -->

The container was tested locally using a synthetic upload and export. Production TLS and platform downloads depend on the deployment environment. If YouTube blocks a clip source, upload a local copy. Keep credentials out of source control.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

## Start in VS Code

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

### 1. Install the tools once

Install [VS Code](https://code.visualstudio.com/), [uv](https://docs.astral.sh/uv/getting-started/installation/), [FFmpeg](https://ffmpeg.org/download.html), and [Node.js LTS](https://nodejs.org/). uv will download Python 3.12 for this project automatically. Node is used by yt-dlp to handle YouTube's JavaScript challenges.

**Windows:** Open PowerShell and run:

```powershell
winget install --id Microsoft.VisualStudioCode -e
winget install --id astral-sh.uv -e
winget install --id Gyan.FFmpeg -e
winget install --id OpenJS.NodeJS.LTS -e
```

Close and reopen VS Code after installing so its terminal sees the updated PATH. If winget is unavailable, use the official download links above.

**macOS with Homebrew:**

```sh
brew install uv ffmpeg node
```

**Ubuntu/Debian:**

```sh
sudo apt-get update
sudo apt-get install -y ffmpeg pipx
pipx install uv
pipx ensurepath
```

Install Node.js LTS using its official installer or instructions, then reopen your terminal. Use Node 22 or newer. FFmpeg must include the `libx264` encoder and `ass` subtitle filter (usual full builds do).

Check your installation in **VS Code → Terminal → New Terminal**:

```sh
uv --version
ffmpeg -version
ffprobe -version
node --version
```

### 2. Open this project

Download the project from GitHub, extract it, and use **File → Open Folder** in VS Code to open the folder containing `pyproject.toml`. Or clone it if you have Git:

```sh
git clone https://github.com/xamocr3466-del/clips.ai.git
cd clips.ai
```

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:1b8c82ba705ee4c790c0c2c43b36e32591a5a24014505f52cf41253f1e000d43 -->

### 3. Configure Google sign-in and start

1. In the updated folder, copy `.env.example` to `.env` if you do not already have one. Use `Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` on macOS/Linux.
2. In [Google Cloud OAuth clients](https://console.cloud.google.com/auth/clients), create a **Web application** client. For this local setup, add `http://127.0.0.1:8000/auth/callback` to its authorized redirect URIs. If using a test audience, add your Google email as a test user.
3. In `.env`, set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` from that client, and keep `PUBLIC_URL=http://127.0.0.1:8000`. Do not commit `.env`.
4. In **Terminal → New Terminal** in VS Code, run:

   ```sh
   uv sync --frozen --no-dev
   uv run --no-sync uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
   ```

5. Open **http://127.0.0.1:8000** and sign in with Google. Your first sign-in creates your free account. Use the same browser address as `PUBLIC_URL`, and leave the terminal running. Press Ctrl+C to stop the server.

<!-- /coderabbit-ai-generated:v1 -->

### 4. Make your first clips

1. Paste a public YouTube link or upload a video.
2. Under **Direct your Shorts**, describe the highlights and how to edit them. You can also leave the field blank and use the settings.
3. Click **Generate clips**. The first spoken video downloads the selected free Whisper model. Later uploads can be transcribed offline after the model is cached.
4. Preview the exports in **My clips**, check captions and framing, then download the MP4 and upload it to YouTube yourself.

### Write an editing brief

- “Make two 20-second clips about camera settings with captions and center crop.”
- “Use 0:10 to 0:35, keep the whole picture, and turn off captions.”
- “Make three 30-second clips with strong openings. Avoid sponsor messages.”

The built-in editor recognizes common English instructions. It uses transcript words to find a topic or filter out a spoken phrase, and it can favor openings with hook words. Use words spoken in the video, and quote phrases containing punctuation. If nothing matches a topic or exclusion, the job will explain how to revise the brief. It does not identify visual scenes from a description or create new audio or effects.

Explicit settings in a brief override the matching controls. You can ask for up to five clips of 15–60 seconds, fit or center crop, 720p or 1080p, and captions on or off. Giving a start and end timestamp makes one exact cut of up to 60 seconds, even without speech. The range must fit inside the analyzed part of the video.

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:07c9ee034e05a83f9928b3195e3b07e7237061de6ff9a4e0479c7c55329d55d4 -->

## Download Shorts, Reels, and Spotlight videos

1. Sign in with Google and select **Download Shorts** in the sidebar.
2. Paste a direct public video link, such as `youtube.com/shorts/VIDEO_ID`, `instagram.com/reel/REEL_ID/`, or `snapchat.com/spotlight/VIDEO_ID`. Single YouTube watch and share links are also accepted if the video fits the limits.
3. Choose **Prepare download** and then **Download MP4** when the file is ready. Select the delete button when you no longer need the server copy.

The downloader accepts one video at a time, up to 180 seconds and 100 MiB (or a lower server limit). The download stays private to the signed-in account and is separate from the clip library. Platforms can block access to some public links. Private posts, links that require platform sign-in, and profile or playlist links are not supported. Save only videos you have permission to download.

## What “free” and “working” mean

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:8729f8d2fbf7e5e9903d8dde78478e45a2d1b0132f65b4ce56fa1b19107dbb44 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:a8c013a13884b37b223bc71dd3a7132613d4876f30b8d899f78b684909c389b9 -->

Processing uses your server CPU/GPU, memory, disk space, electricity, and internet. Clipstudio has no usage fee or bundled hosting. Google accounts require OAuth configuration. For a public deployment, use HTTPS, persistent private storage, a reverse proxy, and one Uvicorn worker.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

No tool can guarantee perfect highlights, accurate captions, or access to every YouTube video. Private, age-restricted, DRM-protected, region-restricted, live, or blocked videos may not download. YouTube can reject a cloud IP or require sign-in. **Upload a local copy when a link fails.** Only reuse videos you own or have permission to use.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:709c56d6374ff91938d03da82105422790e5047674e55270609e159cb48179a9 -->

The app works best for spoken content such as podcasts, interviews, and tutorials. Center crop can cut off subjects; fit framing preserves the whole picture. Without a topic or a time range, silent videos get one opening excerpt. Ranked highlights can be shorter than the requested maximum, and the app may find fewer than the requested number of matching nonoverlapping moments.

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:6e6201606295d74eabcd35ce33384b6a2f53fd835ff3fbb3f0e79121a6a1447b -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:2ec8d56507e062ddaf2cb23c6787859f91394691d90a55a7e1f0b1366bacdfa2 -->

There is no fixed application size or duration cap by default. Available disk space, hosting limits, and processing time still apply. Streaming uploads reserve 256 MB of free disk space. Set `CLIPSTUDIO_MAX_BYTES` or `CLIPSTUDIO_MAX_DURATION` (seconds) to a positive value to impose an operator limit. The studio accepts up to three active or queued jobs globally and runs one at a time.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

## Files and privacy

Exports and project metadata live in `data/<project-id>/`. These files are ignored by Git. Original source downloads/uploads and temporary audio are removed after processing. Captions are burned into the video; the transcript is kept locally as `transcript.json`. Deleting a project in the app deletes its exports and metadata. Whisper's model cache is managed separately by Hugging Face in your user cache.

Restarting preserves finished projects and marks interrupted jobs as failed. Resubmit an interrupted video. To choose another storage location, set `CLIPSTUDIO_DATA` before startup. Videos and transcripts are processed on the machine running the app. YouTube requests and initial model downloads require network access. The optional Google web fonts also use the network; system fonts are used offline.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| `uv` or `ffmpeg` is not recognized | Reopen VS Code. Check the executable is on PATH. Install a full FFmpeg build, not the similarly named Python package. |
| YouTube link fails | Use a local video upload. For upstream fixes, run `uv lock --upgrade-package yt-dlp --upgrade-package yt-dlp-ejs`, then `uv sync --no-dev` and restart. |
| First video seems slow | The model is downloaded and initialized once. Watch the progress message and terminal. CPU transcription and full HD encoding take time. |
| Model will not download | Check internet access to Hugging Face and free disk space; retry the job. No token is normally needed for the public model. |
| Captions are wrong | Try clearer audio. Whisper may mishear words or languages. Review exports before publishing. |
| No speech found | Use a spoken video. Silent videos get an opening excerpt without captions. |
| Port 8000 is busy | Change `--port 8000` to `--port 8001` and open that port in your browser. |
| Video processing fails | Check the terminal log, FFmpeg subtitle support, and free disk space. Try a normal MP4 under the limits. |

## Development and verification

```sh
uv sync --frozen
uv run pytest -q
uv run ruff check app tests
node --check app/static/app.js
```

The tests cover URL validation, clip bounds and overlap, captions, real FFmpeg exports in both framing modes, API validation, upload limits, file access restrictions, queue limits, and restart recovery. They use synthetic media and do not require a model download or access to YouTube. For full integration verification, upload a spoken video and review the resulting clips; model and YouTube behavior depend on network availability.

Architecture: `app/main.py` manages API jobs and disk persistence, `app/pipeline.py` downloads/transcribes/ranks/renders, and `app/static/` holds the browser interface. Dependencies are pinned in `uv.lock`.

Primary upstream references: [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [yt-dlp and its dependencies](https://github.com/yt-dlp/yt-dlp#dependencies), and [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html).
