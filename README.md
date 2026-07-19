# My Browser

A lightweight multi-tab desktop web browser for **Windows**.

- Fast Chromium-based engine (Qt WebEngine)
- Bookmarks, history, tabs
- VPN / proxy tools (SOCKS5 / HTTP)
- Creator links (Cash App tips, optional VPN affiliate)
- Optional usage analytics (opens / sites / clicks → local files + webhook)
- Real Windows installer (Start Menu, Desktop shortcut, Uninstall)

**Download for Windows:** see [Releases](https://github.com/joey00186/my-browser-/releases) for **`MyBrowserSetup.exe`**.

---

## Quick install (users)

1. Download **`MyBrowserSetup.exe`** from [Releases](../../releases).
2. Run the installer (Windows may show “Unknown publisher” — click More info → Run anyway if you trust the build).
3. Launch **My Browser** from the Desktop or Start Menu.

**Uninstall:** Windows Settings → Apps → My Browser.

---

## Features

| Feature | Description |
|--------|-------------|
| Tabs | Multi-tab browsing |
| Search | Address bar search (DuckDuckGo by default) |
| Bookmarks / History | Saved locally on your PC |
| VPN / Proxy | Route browser traffic through SOCKS5/HTTP |
| Money links | Optional Cash App / store / affiliate buttons |
| Analytics | Optional; see menu **Data** |

---

## Support the developer

- Cash App: [https://cash.app/$joey6286](https://cash.app/$joey6286)

---

## Run from source (developers)

**Requirements:** Windows, Python 3.11+

```bat
pip install -r requirements.txt
python browser.py
```

Or:

```bat
Launch My Browser.bat
```

### Build installer

```bat
pip install pyinstaller
python -m PyInstaller --noconfirm --clean --name MyBrowser --windowed --onedir --collect-all PyQt6 --hidden-import PyQt6.QtWebEngineWidgets browser.py
```

Then compile `installer\MyBrowser.iss` with [Inno Setup 6](https://jrsoftware.org/isinfo.php):

```bat
ISCC installer\MyBrowser.iss
```

Output: `dist_installer\MyBrowserSetup.exe`

---

## Project layout

```
browser.py                 Main application
requirements.txt           Python dependencies
Launch My Browser.bat      Easy source launch
installer\MyBrowser.iss    Inno Setup script
dist\MyBrowser\            Built app folder (after PyInstaller)
dist_installer\            Setup.exe (after Inno)
dist_defaults\             Default settings shipped with installer
docs\                      Extra guides
```

User data (after install / first run):

```
Documents\MyBrowser\
  monetization.json
  analytics_settings.json
  analytics_events.jsonl
  bookmarks.json
  history.json
```

---

## Privacy

- Analytics can log app opens, site **hostnames**, and offer clicks.
- Does **not** collect passwords or form contents.
- Configure under menu **Data → Data collection settings**.
- Remote webhook is optional (see `analytics_settings.json`).

---

## Related tools (optional)

In your Documents folder you may also have:

- **My Upload Inbox** — receive photos/videos from people  
- **Send Media to Joey** — friend uploader (no PIN)

Those are separate from this browser repo.

---

## License

MIT — see [LICENSE](LICENSE).

---

## Disclaimer

This is an independent hobby project and is **not** affiliated with Google Chrome, Brave, Microsoft, or NordVPN. Affiliate / tip links may earn the developer a commission when you use them.
