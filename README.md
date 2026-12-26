# SOULNOTE — complete starter

## Windows 11 quick start
1. Install Python 3.11+.
2. Extract this folder to Desktop.
3. Double-click `run.bat`. The first launch installs dependencies.
4. Open `http://127.0.0.1:8010`.

## Included
- Responsive romantic letter creator with animated UI.
- Public, unguessable letter links (no Telegram login required to read).
- SQLite persistence; data survives server restarts.
- Optional image, MP3/audio, and voice-message upload.
- Public page with audio player and copy/share/Telegram share links.
- Upload size/type checks and safe random filenames.

## Make links open outside your computer
`127.0.0.1` works only on this computer. Keep the app running, then install Cloudflare Tunnel (`cloudflared`) and run in a second PowerShell window:

`cloudflared tunnel --url http://127.0.0.1:8010`

Copy the HTTPS `trycloudflare.com` address and put it in `.env` as `BASE_URL`. Restart the app and create a NEW letter. The computer and internet must remain on. Quick tunnels may change URL after restart.

## Telegram bot
The web app works from any Telegram account through its public HTTPS link; a bot token is not required for opening letters. A Telegram bot can be connected later using `BOT_TOKEN` and a bot username. Do not paste bot tokens into public chats or commit `.env`.

## Important
This is a local self-hosted starter, not a guarantee of uninterrupted hosting. Back up `data/soulnote.db` and `data/uploads/`. Do not upload private or illegal content.
