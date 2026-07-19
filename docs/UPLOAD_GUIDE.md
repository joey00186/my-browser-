# How to upload My Browser (GitHub + everywhere else)

## What to upload

| File | Size | Who needs it |
|------|------|----------------|
| **`MyBrowserSetup.exe`** | ~191 MB | **Everyone** (Windows install) |
| Source code (this repo) | small | Developers |

**Users only need the Setup.exe.**  
**GitHub** gets the source in the repo + Setup as a **Release** asset (don’t commit the 191 MB exe into the main branch).

---

## Option A — GitHub (recommended)

### 1) Create a repository
1. Go to https://github.com/new  
2. Name: `My-Browser` (or `my-browser`)  
3. Public  
4. **Do not** add README if you already have one (or pull first)

### 2) Upload source (from this folder)

Open PowerShell in this project folder:

```powershell
cd $env:USERPROFILE\Documents\mini-browser
git init
git add README.md LICENSE .gitignore requirements.txt browser.py Launch*.bat installer dist_defaults docs
git add *.md *.txt 2>$null
git status
git commit -m "Initial release: My Browser 1.2.0"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/My-Browser.git
git push -u origin main
```

Replace `YOUR_USERNAME` with your GitHub username.

### 3) Publish the installer as a Release
1. GitHub repo → **Releases** → **Create a new release**  
2. Tag: `v1.2.0`  
3. Title: `My Browser 1.2.0`  
4. Upload file: **`MyBrowserSetup.exe`**  
   - From Desktop, or  
   - `Documents\mini-browser\dist_installer\MyBrowserSetup.exe`  
5. Publish release  

Share this link style:

```text
https://github.com/YOUR_USERNAME/My-Browser/releases/latest
```

---

## Option B — Anywhere else (Drive, Mega, MediaFire, itch.io)

Upload **only**:

```text
MyBrowserSetup.exe
```

From your Desktop (ready-made release folder also exists):

```text
Desktop\MyBrowser-Release\
  MyBrowserSetup.exe
  README.txt
  INSTALL.txt
```

### itch.io
1. https://itch.io/game/new  
2. Kind: **Tool** / Application  
3. Upload `MyBrowserSetup.exe`  
4. Platform: Windows  
5. Save & view page → share that URL  

### Google Drive
1. Upload `MyBrowserSetup.exe`  
2. Share → Anyone with the link → Viewer  
3. Copy link  

---

## Share text (copy/paste)

```text
My Browser for Windows
Download: [YOUR LINK]

Run MyBrowserSetup.exe → Install → open My Browser
Tip: https://cash.app/$joey6286
```

---

## After you update the app

1. Rebuild installer (`MyBrowserSetup.exe`)  
2. GitHub → new Release `v1.2.1` → attach new Setup  
3. Re-upload Setup to Drive/itch if you use those too  

---

## Notes

- Windows SmartScreen may say **Unknown publisher** (unsigned app). Normal for indie builds.  
- Analytics (if enabled) use the webhook in `dist_defaults/analytics_settings.json`.  
- Do **not** put passwords or private keys in the repo.
