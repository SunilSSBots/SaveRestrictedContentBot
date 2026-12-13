<div align="center">

# ⚡ SaveRestrict Bot v3.0 (PRO)

**High-Speed Telegram Save Restricted Content Bot — 4GB Uploads, Multi-Bot MTProto Engine, Batch Saver & Personal Google Drive**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Pyrogram](https://img.shields.io/badge/Pyrogram-v2%20MTProto-0088CC?style=for-the-badge&logo=telegram&logoColor=white)](https://docs.pyrogram.org)
[![MongoDB](https://img.shields.io/badge/MongoDB-Atlas-47A248?style=for-the-badge&logo=mongodb&logoColor=white)](https://mongodb.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://docker.com)
[![License](https://img.shields.io/badge/License-GPL--3.0-F44336?style=for-the-badge)](LICENSE)

[![Telegram Channel](https://img.shields.io/badge/Telegram_Updates-@SSBotsUpdates-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/SSBotsUpdates)
[![YouTube Channel](https://img.shields.io/badge/YouTube-SunilWebTricks-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](https://www.youtube.com/@SunilWebTricks)
[![Support Bot](https://img.shields.io/badge/Contact_Support-@Sunil__Sharma__2__0__Bot-8A2BE2?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/Sunil_Sharma_2_0_Bot)

</div>

---

## ✨ Key Features

- 🔐 **Save Any Restricted Content** — Public channels, private invite-only channels (`t.me/c/...`), topics & protected media/text posts.
- ⚡ **Ultra-Fast MTProto Engine** — 1MB chunk parallel downloads, multi-bot helper pooling & smart media-group batching (`-i` flag).
- 📦 **Up to 4GB Uploads** — Automatic Premium User Session 4GB upload support + smart FFmpeg video splitting for standard 2GB mode.
- ☁️ **Personal Google Drive (VIP)** — Upload restricted posts directly to your own Google Drive with optional Index links (`/gdrive`).
- 🔑 **In-Bot Session Generator** — Users can securely generate & link their own Telegram session via `/gensession` (with optional encryption).
- 🎨 **Rich Personalization (`/usetting`)** — Custom thumbnail, caption prefix/suffix/replace, custom dump chat, metadata & upload-as-doc toggle.
- 👑 **Complete Admin Suite (`/bsetting`)** — VIP plans, daily free quotas, cooldowns, Force Subscribe, blacklist, broadcast & live runtime settings.
- 🌍 **Multi-Platform Ready** — Built-in healthcheck server (`/` & `/health`) for seamless deploy on **Heroku, Render, Koyeb, Docker & VPS**.

---

## 🚀 Quick Deployment

<div align="center">

[![Deploy to Heroku](https://img.shields.io/badge/Deploy%20to-Heroku-430098?style=for-the-badge&logo=heroku&logoColor=white)](https://heroku.com/deploy?template=https://github.com/SunilSharmaNP/SaveRestrict)
[![Deploy to Render](https://img.shields.io/badge/Deploy%20to-Render-46E3B7?style=for-the-badge&logo=render&logoColor=black)](https://render.com/deploy?repo=https://github.com/SunilSharmaNP/SaveRestrict)
[![Deploy to Koyeb](https://img.shields.io/badge/Deploy%20to-Koyeb-121212?style=for-the-badge&logo=koyeb&logoColor=white)](https://app.koyeb.com/deploy?type=git&repository=github.com/SunilSharmaNP/SaveRestrict&branch=sunil&builder=dockerfile&name=saverestrict-bot&ports=8080;http;/health)

</div>

<details>
<summary><b>🖥️ Deploy on VPS / Docker (Recommended for Max Speed)</b></summary>

```bash
git clone https://github.com/SunilSharmaNP/SaveRestrict && cd SaveRestrict
docker compose up -d --build
```

**Or run directly with Python 3.11+ & FFmpeg:**
```bash
pip3 install -r requirements.txt
export BOT_TOKEN="..." API_ID="..." API_HASH="..." OWNER_ID="..." DATABASE_URL="..."
python3 bot.py
```
</details>

<details>
<summary><b>☁️ Render / Koyeb / Heroku Notes</b></summary>

- **Heroku**: Uses `app.json` + `heroku.yml` (`container` stack) automatically via the button above.
- **Render**: Uses `render.yaml` (`Docker` Web Service) with healthcheck on `/health` (`PORT=8080`).
- **Koyeb**: Select `Dockerfile` builder, expose port `8080`, healthcheck path `/health`, and add required env vars below.

</details>

---

## ⚙️ Environment Variables

| Variable | Required | Description |
| :--- | :---: | :--- |
| `BOT_TOKEN` | ✅ | Telegram Bot Token from [@BotFather](https://t.me/BotFather) |
| `API_ID` | ✅ | Telegram API ID from [my.telegram.org](https://my.telegram.org) |
| `API_HASH` | ✅ | Telegram API Hash from [my.telegram.org](https://my.telegram.org) |
| `OWNER_ID` | ✅ | Your numeric Telegram User ID |
| `DATABASE_URL` | ✅ | MongoDB Atlas URI (`mongodb+srv://...`) |
| `USER_SESSION_STRING` | ⚪ | Pyrogram v2 User Session (enables 4GB uploads & private channels) |
| `LOG_CHANNEL` | ⚪ | Private Channel ID (`-100...`) where Bot & User Session are Admins |
| `HELPER_BOT_TOKENS` | ⚪ | Comma-separated extra Bot Tokens for parallel MTProto speed |
| `OWNER_USERNAME` | ⚪ | Your Telegram username (without `@`) for VIP / Contact buttons |
| `FAST_DOWNLOAD` | ⚪ | `True` (default) for high-speed 1MB-chunk parallel MTProto engine |
| `PORT` | ⚪ | Healthcheck web server port (default `8080`, auto-set on Render/Koyeb) |

> 💡 All other bot settings (Force Sub, VIP Mode, Daily Quota, Start Images, Cooldowns, Banned Keywords, etc.) can be configured live inside Telegram via `/bsetting`.

---

## 🤖 Bot Commands

| User Commands | Description | Admin Commands | Description |
| :--- | :--- | :--- | :--- |
| `/start` | Open Home Menu | `/bsetting` | Admin Control Panel |
| `/dl` | Save Restricted Post to Telegram | `/vip` / `/rmvip` / `/vips` | Manage VIP Premium Users |
| `/gdrive` | Upload Post to Google Drive (VIP) | `/resetquota` | Reset User Daily Quota |
| `/usetting` | Personal Settings & Dump Chat | `/cancelall` | Cancel All Active Tasks |
| `/gensession` | Generate User Session in Bot | `/blacklist` / `/unblacklist` | Ban / Unban Users |
| `/myplan` | Check Quota & VIP Status | `/addsudo` / `/rmsudo` | Manage Sudo Admins (Owner) |
| `/status` / `/cancel` | View Progress / Cancel Task | `/broadcast` | Broadcast Message (Owner) |
| `/stats` / `/ping` / `/help` | System Stats, Latency & Guide | `/log` / `/restart` | View Logs & Restart Bot |

---

## 👨‍💻 Credits & Support

<div align="center">

**Developed & Maintained by `Ꞩᵾꞥīł Ꞩħⱥɍᵯⱥ ƻ.Ꝋ [🇳🇵]`**

📢 **Telegram Updates:** [@SSBotsUpdates](https://t.me/SSBotsUpdates) &nbsp;•&nbsp;
🎬 **YouTube:** [SunilWebTricks](https://www.youtube.com/@SunilWebTricks) &nbsp;•&nbsp;
💬 **Ask Doubts:** [@Sunil_Sharma_2_0_Bot](https://t.me/Sunil_Sharma_2_0_Bot)

⭐ **Star this repository if it helped you!**

</div>
