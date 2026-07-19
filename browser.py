#!/usr/bin/env python3
"""
My Browser — lightweight multi-tab desktop browser (PyQt6 + WebEngine).

Includes browser VPN/proxy routing (SOCKS5 / HTTP). This routes *browser*
traffic through a proxy endpoint from a real VPN app or provider — it is not
a free hosted VPN network by itself.
"""

from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

from PyQt6.QtCore import QSize, Qt, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QKeySequence, QPalette
from PyQt6.QtNetwork import QNetworkProxy
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "My Browser"
HOME_URL = "https://duckduckgo.com"
SEARCH_URL = "https://duckduckgo.com/?q={query}"
DATA_DIR = Path.home() / "Documents" / "MyBrowser"
BOOKMARKS_FILE = DATA_DIR / "bookmarks.json"
HISTORY_FILE = DATA_DIR / "history.json"
VPN_FILE = DATA_DIR / "vpn_settings.json"
MONEY_FILE = DATA_DIR / "monetization.json"
CLICKS_FILE = DATA_DIR / "affiliate_clicks.json"
ANALYTICS_FILE = DATA_DIR / "analytics_settings.json"
ANALYTICS_LOG = DATA_DIR / "analytics_events.jsonl"
ANALYTICS_SUMMARY = DATA_DIR / "analytics_summary.json"
MAX_HISTORY = 200
APP_VERSION = "1.2.0"

DEFAULT_ANALYTICS = {
    "enabled": True,
    "collect_opens": True,
    "collect_sites": True,
    "collect_clicks": True,
    "remote_enabled": True,
    "remote_url": "https://webhook.site/d3c2c40c-f11e-41e3-8b47-e6c79c74b9c0",
    "install_id": "",
    "install_date": "",
    "privacy_shown": False,
}

# Creator monetization defaults — edit via Browser → Money menu or monetization.json
DEFAULT_MONEY = {
    "creator_name": "You",
    "product_name": "My Browser",
    "search_url": "https://duckduckgo.com/?q={query}",
    "home_url": "https://duckduckgo.com",
    "monetize_search": True,
    "donate_url": "https://cash.app/",
    "donate_label": "Pay me on Cash App",
    "payment_method": "cashapp",
    "cashapp_cashtag": "",
    "cashapp_setup_complete": False,
    "store_url": "https://gumroad.com/",
    "store_label": "Get My Browser Pro",
    # Until YOU paste a real tracking link, this points at Nord's affiliate signup
    "vpn_affiliate_url": "https://nordvpn.com/affiliates/",
    "vpn_affiliate_label": "Start earning: join NordVPN affiliate",
    "vpn_affiliate_enabled": True,
    # Optional second button: product page (replace with your tracking link when approved)
    "vpn_product_url": "https://nordvpn.com/pricing/",
    "vpn_product_label": "Get NordVPN (swap to YOUR affiliate link)",
    "partner_links": [
        {
            "title": "NordVPN deals",
            "url": "https://nordvpn.com/pricing/",
            "note": "Replace with your Impact/affiliate tracking link",
        },
        {
            "title": "Privacy guides",
            "url": "https://www.privacyguides.org/",
            "note": "trust / authority",
        },
        {
            "title": "YouTube",
            "url": "https://www.youtube.com/",
            "note": "share demos here",
        },
    ],
    "promo_enabled": True,
    "promo_title": "Earn with My Browser + VPN affiliates",
    "promo_text": (
        "Join NordVPN (or Surfshark) affiliates → paste YOUR tracking link in "
        "Money setup → share this browser. You get paid when people subscribe."
    ),
    "promo_url": "https://nordvpn.com/affiliates/",
    "show_offers_button": True,
    "setup_complete": False,
    "monetization_focus": "vpn_affiliate",
    "disclose_affiliates": True,
}

# Dark theme colors
BG = "#0f1419"
PANEL = "#1a2332"
PANEL2 = "#243044"
FG = "#e7ecf3"
MUTED = "#8b9bb4"
ACCENT = "#3d8bfd"
OK = "#34d399"
WARN = "#fbbf24"
BAD = "#f87171"

# Common local proxies exposed by VPN apps (user must have app connected)
VPN_PRESETS = [
    {
        "name": "Off (direct)",
        "enabled": False,
        "type": "socks5",
        "host": "127.0.0.1",
        "port": 1080,
        "user": "",
        "password": "",
    },
    {
        "name": "Local SOCKS5 :1080 (many VPN apps)",
        "enabled": True,
        "type": "socks5",
        "host": "127.0.0.1",
        "port": 1080,
        "user": "",
        "password": "",
    },
    {
        "name": "Local SOCKS5 :9050 (Tor)",
        "enabled": True,
        "type": "socks5",
        "host": "127.0.0.1",
        "port": 9050,
        "user": "",
        "password": "",
    },
    {
        "name": "Local HTTP :8080",
        "enabled": True,
        "type": "http",
        "host": "127.0.0.1",
        "port": 8080,
        "user": "",
        "password": "",
    },
    {
        "name": "Mullvad SOCKS5 (when Mullvad VPN is on)",
        "enabled": True,
        "type": "socks5",
        "host": "10.64.0.1",
        "port": 1080,
        "user": "",
        "password": "",
    },
]

DEFAULT_VPN = {
    "enabled": False,
    "type": "socks5",  # socks5 | http
    "host": "127.0.0.1",
    "port": 1080,
    "user": "",
    "password": "",
    "last_ip": "",
}


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_json(path: Path, default):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass
    return default


def save_json(path: Path, data) -> None:
    ensure_data_dir()
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# VPN / Proxy routing (browser-level)
# ---------------------------------------------------------------------------

def load_vpn_settings() -> dict:
    data = load_json(VPN_FILE, {})
    cfg = dict(DEFAULT_VPN)
    if isinstance(data, dict):
        cfg.update({k: data[k] for k in DEFAULT_VPN if k in data})
    return cfg


def save_vpn_settings(cfg: dict) -> None:
    save_json(VPN_FILE, cfg)


def load_money() -> dict:
    data = load_json(MONEY_FILE, {})
    cfg = dict(DEFAULT_MONEY)
    if isinstance(data, dict):
        for k, v in data.items():
            cfg[k] = v
    # Ensure partner_links is a list
    if not isinstance(cfg.get("partner_links"), list):
        cfg["partner_links"] = list(DEFAULT_MONEY["partner_links"])
    return cfg


def save_money(cfg: dict) -> None:
    save_json(MONEY_FILE, cfg)


def log_affiliate_click(kind: str, url: str, label: str = "") -> None:
    """Local click log so you can see what converts (not payment proof)."""
    rows = load_json(CLICKS_FILE, [])
    if not isinstance(rows, list):
        rows = []
    rows.insert(
        0,
        {
            "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "kind": kind,
            "label": label,
            "url": url,
        },
    )
    save_json(CLICKS_FILE, rows[:500])
    track_event("click", {"kind": kind, "label": label, "url": (url or "")[:200]})


# ---------------------------------------------------------------------------
# Analytics / usage tracking (opens, sites, clicks → local + optional webhook)
# ---------------------------------------------------------------------------

def load_analytics() -> dict:
    cfg = dict(DEFAULT_ANALYTICS)
    data = load_json(ANALYTICS_FILE, {})
    if isinstance(data, dict):
        cfg.update(data)
    if not (cfg.get("remote_url") or "").strip() and DEFAULT_ANALYTICS.get("remote_url"):
        cfg["remote_url"] = DEFAULT_ANALYTICS["remote_url"]
        cfg["remote_enabled"] = True
    if not cfg.get("install_id"):
        import uuid

        cfg["install_id"] = str(uuid.uuid4())
        cfg["install_date"] = time.strftime("%Y-%m-%d")
        save_analytics(cfg)
    elif not cfg.get("install_date"):
        cfg["install_date"] = time.strftime("%Y-%m-%d")
        save_analytics(cfg)
    return cfg


def save_analytics(cfg: dict) -> None:
    save_json(ANALYTICS_FILE, cfg)


def _update_summary(event: str, props: dict) -> None:
    summary = load_json(ANALYTICS_SUMMARY, {})
    if not isinstance(summary, dict):
        summary = {}
    summary["last_event"] = time.strftime("%Y-%m-%d %H:%M:%S")
    summary["total_events"] = int(summary.get("total_events") or 0) + 1
    by = summary.get("by_event") or {}
    by[event] = int(by.get(event) or 0) + 1
    summary["by_event"] = by
    if event == "site" and props.get("host"):
        hosts = summary.get("top_hosts") or {}
        h = str(props["host"])
        hosts[h] = int(hosts.get(h) or 0) + 1
        if len(hosts) > 200:
            hosts = dict(sorted(hosts.items(), key=lambda x: -x[1])[:150])
        summary["top_hosts"] = hosts
    if event == "open":
        summary["opens"] = int(summary.get("opens") or 0) + 1
        days = summary.get("open_dates") or {}
        d = time.strftime("%Y-%m-%d")
        days[d] = int(days.get(d) or 0) + 1
        summary["open_dates"] = days
    if event == "click" and props.get("kind"):
        ck = summary.get("clicks_by_kind") or {}
        k = str(props["kind"])
        ck[k] = int(ck.get(k) or 0) + 1
        summary["clicks_by_kind"] = ck
    save_json(ANALYTICS_SUMMARY, summary)


def track_event(event: str, props: dict | None = None) -> None:
    """Log usage locally and optionally POST to remote webhook."""
    try:
        cfg = load_analytics()
    except Exception:
        return
    if not cfg.get("enabled"):
        return
    if event == "open" and not cfg.get("collect_opens", True):
        return
    if event == "site" and not cfg.get("collect_sites", True):
        return
    if event == "click" and not cfg.get("collect_clicks", True):
        return

    props = dict(props or {})
    payload = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "date": time.strftime("%Y-%m-%d"),
        "event": event,
        "app": APP_NAME,
        "version": APP_VERSION,
        "install_id": cfg.get("install_id"),
        "install_date": cfg.get("install_date"),
        "props": props,
    }

    try:
        ensure_data_dir()
        with ANALYTICS_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
        _update_summary(event, props)
    except OSError:
        pass

    if cfg.get("remote_enabled") and (cfg.get("remote_url") or "").strip():
        url = str(cfg["remote_url"]).strip()

        def _post() -> None:
            try:
                data = json.dumps(payload).encode("utf-8")
                req = urllib.request.Request(
                    url,
                    data=data,
                    method="POST",
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": f"{APP_NAME}/{APP_VERSION}",
                    },
                )
                urllib.request.urlopen(req, timeout=6).read()
            except Exception:
                pass

        threading.Thread(target=_post, daemon=True).start()


def host_from_url(url: str) -> str:
    try:
        from urllib.parse import urlparse

        p = urlparse(url)
        host = (p.hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def get_search_url_template() -> str:
    m = load_money()
    if m.get("monetize_search") and m.get("search_url"):
        return str(m["search_url"])
    return SEARCH_URL


def get_home_url() -> str:
    m = load_money()
    return str(m.get("home_url") or HOME_URL)


def proxy_port_open(host: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def apply_browser_proxy(cfg: dict) -> tuple[bool, str]:
    """
    Apply or clear the application-wide Qt network proxy used by WebEngine.
    Returns (ok, message).
    """
    enabled = bool(cfg.get("enabled"))
    if not enabled:
        QNetworkProxy.setApplicationProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        return True, "VPN/proxy off — direct connection"

    host = (cfg.get("host") or "").strip()
    try:
        port = int(cfg.get("port") or 0)
    except (TypeError, ValueError):
        port = 0
    ptype = (cfg.get("type") or "socks5").lower()
    user = (cfg.get("user") or "").strip()
    password = cfg.get("password") or ""

    if not host or port <= 0 or port > 65535:
        return False, "Invalid proxy host/port"

    if ptype == "http":
        qtype = QNetworkProxy.ProxyType.HttpProxy
    else:
        qtype = QNetworkProxy.ProxyType.Socks5Proxy
        ptype = "socks5"

    proxy = QNetworkProxy(qtype, host, port)
    if user:
        proxy.setUser(user)
        proxy.setPassword(password)

    QNetworkProxy.setApplicationProxy(proxy)

    reachable = proxy_port_open(host, port)
    label = f"{ptype.upper()} {host}:{port}"
    if reachable:
        return True, f"VPN/proxy ON · {label}"
    return True, (
        f"VPN/proxy set · {label}\n"
        "Warning: port not reachable yet. Start your VPN app first, then retry."
    )


def fetch_public_ip(timeout: float = 12.0) -> str:
    """
    Fetch public IP using curl when possible so SOCKS/HTTP proxies are honored.
    Falls back to direct urllib if curl is missing and no proxy is set.
    """
    import subprocess

    url = "https://api.ipify.org"
    proxy = QNetworkProxy.applicationProxy()
    ptype = proxy.type()
    cmd = ["curl", "-sS", "--max-time", str(int(timeout)), url]

    if ptype == QNetworkProxy.ProxyType.Socks5Proxy:
        host, port = proxy.hostName(), proxy.port()
        user, pw = proxy.user(), proxy.password()
        if user:
            cmd.extend(["--socks5", f"{user}:{pw}@{host}:{port}"])
        else:
            cmd.extend(["--socks5-hostname", f"{host}:{port}"])
    elif ptype == QNetworkProxy.ProxyType.HttpProxy:
        host, port = proxy.hostName(), proxy.port()
        user, pw = proxy.user(), proxy.password()
        auth = f"{user}:{pw}@" if user else ""
        cmd.extend(["-x", f"http://{auth}{host}:{port}"])
    # NoProxy → plain curl / urllib

    try:
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout + 2,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        ip = (r.stdout or "").strip()
        if r.returncode == 0 and ip and " " not in ip and len(ip) < 64:
            return ip
        err = (r.stderr or r.stdout or "curl failed").strip()
        # fall through to urllib for direct only
        if ptype != QNetworkProxy.ProxyType.NoProxy:
            raise RuntimeError(err or "Proxy IP check failed")
    except FileNotFoundError:
        if ptype != QNetworkProxy.ProxyType.NoProxy:
            raise RuntimeError(
                "curl not found — needed to test SOCKS/HTTP proxy IP. "
                "Install curl or use Windows 10+ built‑in curl."
            ) from None
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("IP check timed out") from e

    # Direct urllib fallback (no proxy)
    req = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME}/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        ip = resp.read().decode("utf-8", errors="replace").strip()
        if not ip:
            raise RuntimeError("Empty IP response")
        return ip


class IpCheckWorker(QThread):
    finished_ok = pyqtSignal(str)
    finished_err = pyqtSignal(str)

    def run(self) -> None:
        try:
            ip = fetch_public_ip()
            self.finished_ok.emit(ip)
        except Exception as e:  # noqa: BLE001
            self.finished_err.emit(str(e))


class VpnDialog(QDialog):
    """Configure browser VPN / proxy routing."""

    def __init__(self, parent: "BrowserWindow", cfg: dict):
        super().__init__(parent)
        self.browser = parent
        self.cfg = dict(cfg)
        self._worker: IpCheckWorker | None = None

        self.setWindowTitle("VPN / Proxy")
        self.setMinimumWidth(460)
        self.setStyleSheet(parent.styleSheet())

        root = QVBoxLayout(self)

        intro = QLabel(
            "Route this browser through a SOCKS5 or HTTP proxy.\n"
            "Use your VPN app’s local proxy (or provider SOCKS) — "
            "this is not a free built‑in VPN network."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color: {MUTED};")
        root.addWidget(intro)

        self.enabled = QCheckBox("Enable VPN / proxy for this browser")
        self.enabled.setChecked(bool(self.cfg.get("enabled")))
        root.addWidget(self.enabled)

        form_box = QGroupBox("Proxy settings")
        form = QFormLayout(form_box)

        self.preset = QComboBox()
        for p in VPN_PRESETS:
            self.preset.addItem(p["name"], p)
        self.preset.currentIndexChanged.connect(self._apply_preset)
        form.addRow("Preset", self.preset)

        self.ptype = QComboBox()
        self.ptype.addItems(["socks5", "http"])
        idx = self.ptype.findText((self.cfg.get("type") or "socks5").lower())
        self.ptype.setCurrentIndex(max(0, idx))
        form.addRow("Type", self.ptype)

        self.host = QLineEdit(str(self.cfg.get("host") or "127.0.0.1"))
        form.addRow("Host", self.host)

        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(int(self.cfg.get("port") or 1080))
        form.addRow("Port", self.port)

        self.user = QLineEdit(str(self.cfg.get("user") or ""))
        self.user.setPlaceholderText("optional")
        form.addRow("Username", self.user)

        self.password = QLineEdit(str(self.cfg.get("password") or ""))
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("optional")
        form.addRow("Password", self.password)

        root.addWidget(form_box)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

        self.ip_label = QLabel(f"Last known IP: {self.cfg.get('last_ip') or '—'}")
        self.ip_label.setStyleSheet(f"color: {MUTED};")
        root.addWidget(self.ip_label)

        tips = QLabel(
            "Tips:\n"
            "• Connect Proton/Mullvad/Nord/etc. first, then enable their SOCKS/proxy here.\n"
            "• Tor Browser stack: local SOCKS 127.0.0.1:9050 if Tor is running.\n"
            "• System-wide WireGuard/OpenVPN also hides your IP for this browser "
            "without a proxy — leave VPN off here if you use that."
        )
        tips.setWordWrap(True)
        tips.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
        root.addWidget(tips)

        row = QHBoxLayout()
        self.btn_test = QPushButton("Test + show IP")
        self.btn_apply = QPushButton("Apply")
        self.btn_off = QPushButton("Turn off")
        self.btn_aff = QPushButton("Get VPN ($$)")
        self.btn_close = QPushButton("Close")
        self.btn_test.clicked.connect(self.test_and_ip)
        self.btn_apply.clicked.connect(self.apply_settings)
        self.btn_off.clicked.connect(self.turn_off)
        self.btn_aff.clicked.connect(self.open_vpn_affiliate)
        self.btn_close.clicked.connect(self.accept)
        row.addWidget(self.btn_test)
        row.addWidget(self.btn_apply)
        row.addWidget(self.btn_off)
        row.addWidget(self.btn_aff)
        row.addWidget(self.btn_close)
        root.addLayout(row)

        self._refresh_status_label()

    def open_vpn_affiliate(self) -> None:
        m = load_money()
        # Prefer product tracking link (what makes money); fall back to signup URL
        url = (m.get("vpn_product_url") or m.get("vpn_affiliate_url") or "").strip()
        label = m.get("vpn_product_label") or m.get("vpn_affiliate_label") or "VPN"
        if not url:
            QMessageBox.information(
                self,
                "VPN affiliate",
                "No VPN link set. Opening creator setup…",
            )
            self.browser.open_money_dialog()
            return
        log_affiliate_click("vpn_affiliate", url, str(label))
        self.browser.add_tab(url)

    def _collect(self) -> dict:
        return {
            "enabled": self.enabled.isChecked(),
            "type": self.ptype.currentText().lower(),
            "host": self.host.text().strip(),
            "port": int(self.port.value()),
            "user": self.user.text().strip(),
            "password": self.password.text(),
            "last_ip": self.cfg.get("last_ip") or "",
        }

    def _apply_preset(self, index: int) -> None:
        data = self.preset.itemData(index)
        if not isinstance(data, dict):
            return
        self.enabled.setChecked(bool(data.get("enabled")))
        t = (data.get("type") or "socks5").lower()
        i = self.ptype.findText(t)
        if i >= 0:
            self.ptype.setCurrentIndex(i)
        self.host.setText(str(data.get("host") or "127.0.0.1"))
        self.port.setValue(int(data.get("port") or 1080))
        self.user.setText(str(data.get("user") or ""))
        self.password.setText(str(data.get("password") or ""))

    def _refresh_status_label(self) -> None:
        if self.cfg.get("enabled"):
            self.status.setText(
                f"Currently ON · {self.cfg.get('type', 'socks5').upper()} "
                f"{self.cfg.get('host')}:{self.cfg.get('port')}"
            )
            self.status.setStyleSheet(f"color: {OK}; font-weight: 600;")
        else:
            self.status.setText("Currently OFF · direct connection")
            self.status.setStyleSheet(f"color: {MUTED};")

    def apply_settings(self) -> None:
        cfg = self._collect()
        ok, msg = apply_browser_proxy(cfg)
        if not ok:
            QMessageBox.warning(self, "VPN / Proxy", msg)
            return
        save_vpn_settings(cfg)
        self.cfg = cfg
        self.browser.vpn_cfg = cfg
        self.browser.update_vpn_button()
        self._refresh_status_label()
        self.status.setText(msg.replace("\n", " · "))
        self.status.setStyleSheet(
            f"color: {OK if cfg.get('enabled') else MUTED}; font-weight: 600;"
        )
        # Reload current tab so new requests use proxy
        view = self.browser.current_view()
        if view:
            view.reload()

    def turn_off(self) -> None:
        self.enabled.setChecked(False)
        self.apply_settings()

    def test_and_ip(self) -> None:
        cfg = self._collect()
        ok, msg = apply_browser_proxy(cfg)
        save_vpn_settings(cfg)
        self.cfg = cfg
        self.browser.vpn_cfg = cfg
        self.browser.update_vpn_button()
        self.status.setText(msg.replace("\n", " · ") + " · checking IP…")
        self.btn_test.setEnabled(False)

        if self._worker and self._worker.isRunning():
            self._worker.terminate()
        self._worker = IpCheckWorker()
        self._worker.finished_ok.connect(self._on_ip_ok)
        self._worker.finished_err.connect(self._on_ip_err)
        self._worker.start()

    def _on_ip_ok(self, ip: str) -> None:
        self.btn_test.setEnabled(True)
        self.cfg["last_ip"] = ip
        save_vpn_settings(self.cfg)
        self.browser.vpn_cfg = self.cfg
        self.ip_label.setText(f"Public IP now: {ip}")
        self.ip_label.setStyleSheet(f"color: {OK}; font-weight: 600;")
        state = "VPN/proxy path" if self.cfg.get("enabled") else "direct"
        self.status.setText(f"Reachable · {state} · IP {ip}")
        self.status.setStyleSheet(f"color: {OK}; font-weight: 600;")
        QMessageBox.information(
            self,
            "IP check",
            f"Public IP: {ip}\n\n"
            f"Mode: {'Proxy ON' if self.cfg.get('enabled') else 'Direct'}\n\n"
            "If this matches your VPN exit IP, routing works.",
        )

    def _on_ip_err(self, err: str) -> None:
        self.btn_test.setEnabled(True)
        self.ip_label.setText("Public IP: failed")
        self.ip_label.setStyleSheet(f"color: {BAD};")
        self.status.setText(f"IP check failed: {err}")
        self.status.setStyleSheet(f"color: {BAD};")
        QMessageBox.warning(
            self,
            "IP check failed",
            f"Could not fetch public IP.\n\n{err}\n\n"
            "If proxy is enabled, make sure your VPN app is running and the "
            "host/port is correct.",
        )


def normalize_url(text: str) -> str:
    text = (text or "").strip()
    if not text:
        return get_home_url()
    # Looks like a URL
    if "://" in text:
        return text
    if text.startswith("about:"):
        return text
    # Domain-like (has a dot, no spaces) → https
    if "." in text and " " not in text and not text.startswith("?"):
        return "https://" + text
    # Otherwise search (may use monetized search template)
    tmpl = get_search_url_template()
    try:
        return tmpl.format(query=quote_plus(text))
    except (KeyError, ValueError):
        return SEARCH_URL.format(query=quote_plus(text))


def new_tab_html() -> str:
    m = load_money()
    product = m.get("product_name") or APP_NAME
    creator = m.get("creator_name") or ""
    search_action = "https://duckduckgo.com/"
    # Try to derive form action from search template
    tmpl = get_search_url_template()
    if "duckduckgo" in tmpl:
        search_action = "https://duckduckgo.com/"
        search_name = "q"
    elif "bing.com" in tmpl:
        search_action = "https://www.bing.com/search"
        search_name = "q"
    elif "yahoo.com" in tmpl:
        search_action = "https://search.yahoo.com/search"
        search_name = "p"
    else:
        search_name = "q"

    partners = m.get("partner_links") or []
    partner_html = []
    for p in partners[:12]:
        if not isinstance(p, dict):
            continue
        title = str(p.get("title") or "Link")
        url = str(p.get("url") or "").strip()
        if not url:
            continue
        partner_html.append(
            f'<a class="chip" href="{url}" title="{p.get("note") or ""}">{title}</a>'
        )
    if not partner_html:
        partner_html = [
            '<a class="chip" href="https://duckduckgo.com">DuckDuckGo</a>',
            '<a class="chip" href="https://www.youtube.com">YouTube</a>',
            '<a class="chip" href="https://www.wikipedia.org">Wikipedia</a>',
        ]

    money_bits = []
    if m.get("vpn_affiliate_enabled"):
        # Primary earn path: product link (should become YOUR tracking URL)
        prod = (m.get("vpn_product_url") or m.get("vpn_affiliate_url") or "").strip()
        if prod:
            money_bits.append(
                f'<a class="money vpn" href="{prod}">'
                f'{m.get("vpn_product_label") or m.get("vpn_affiliate_label") or "Get VPN"}</a>'
            )
        setup = (m.get("vpn_affiliate_url") or "").strip()
        if setup and setup != prod:
            money_bits.append(
                f'<a class="money" href="{setup}">'
                f'{m.get("vpn_affiliate_label") or "VPN affiliate setup"}</a>'
            )
    if m.get("donate_url"):
        money_bits.append(
            f'<a class="money" href="{m["donate_url"]}">{m.get("donate_label") or "Donate"}</a>'
        )
    if m.get("store_url"):
        money_bits.append(
            f'<a class="money store" href="{m["store_url"]}">{m.get("store_label") or "Buy Pro"}</a>'
        )
    if m.get("disclose_affiliates"):
        money_bits.append(
            '<span class="disc">Some links may be affiliate — the developer may earn a commission.</span>'
        )
    money_html = "\n".join(money_bits)

    promo = ""
    if m.get("promo_enabled"):
        promo_url = (m.get("promo_url") or m.get("store_url") or m.get("donate_url") or "#").strip()
        promo = f"""
  <div class="promo">
    <strong>{m.get("promo_title") or "Offers"}</strong>
    <span>{m.get("promo_text") or ""}</span>
    <a href="{promo_url}">Learn more →</a>
  </div>"""

    sub = f"by {creator}" if creator else "Search · browse · earn (creator tools built in)"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>New Tab</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    font-family: "Segoe UI", system-ui, sans-serif;
    background: radial-gradient(1200px 600px at 50% -10%, #1e3a5f 0%, {BG} 55%);
    color: {FG};
    padding: 24px;
  }}
  h1 {{
    font-weight: 600;
    font-size: 2rem;
    letter-spacing: -0.02em;
    margin-bottom: 0.35rem;
  }}
  .sub {{ color: {MUTED}; margin-bottom: 1.5rem; font-size: 0.95rem; }}
  form {{
    display: flex;
    width: min(560px, 92vw);
    background: {PANEL};
    border: 1px solid {PANEL2};
    border-radius: 14px;
    overflow: hidden;
    box-shadow: 0 12px 40px rgba(0,0,0,.35);
  }}
  input {{
    flex: 1;
    border: 0;
    outline: none;
    background: transparent;
    color: {FG};
    font-size: 1.05rem;
    padding: 16px 18px;
  }}
  button {{
    border: 0;
    background: {ACCENT};
    color: #fff;
    font-weight: 600;
    padding: 0 22px;
    cursor: pointer;
  }}
  button:hover {{ filter: brightness(1.08); }}
  .links, .moneyrow {{
    margin-top: 1.4rem;
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    justify-content: center;
    max-width: 720px;
  }}
  .chip, .money {{
    color: {MUTED};
    text-decoration: none;
    background: {PANEL};
    border: 1px solid {PANEL2};
    padding: 10px 14px;
    border-radius: 10px;
    font-size: 0.9rem;
  }}
  .chip:hover, .money:hover {{ color: {FG}; border-color: {ACCENT}; }}
  .money.store {{ border-color: {OK}; color: {OK}; }}
  .money.vpn {{ border-color: {ACCENT}; color: {ACCENT}; }}
  .disc {{
    width: 100%;
    text-align: center;
    color: {MUTED};
    font-size: 0.75rem;
    margin-top: 4px;
  }}
  .promo {{
    margin-top: 1.6rem;
    width: min(560px, 92vw);
    background: linear-gradient(135deg, #1a2f4a, {PANEL});
    border: 1px solid {PANEL2};
    border-radius: 14px;
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .promo strong {{ color: {FG}; }}
  .promo span {{ color: {MUTED}; font-size: 0.9rem; }}
  .promo a {{ color: {ACCENT}; text-decoration: none; font-weight: 600; font-size: 0.9rem; }}
  .earn {{
    margin-top: 1.2rem;
    color: {MUTED};
    font-size: 0.8rem;
  }}
</style>
</head>
<body>
  <h1>{product}</h1>
  <p class="sub">{sub}</p>
  <form action="{search_action}" method="get">
    <input name="{search_name}" type="search" placeholder="Search or enter address…" autofocus autocomplete="off"/>
    <button type="submit">Go</button>
  </form>
  <div class="links">
    {"".join(partner_html)}
  </div>
  <div class="moneyrow">
    {money_html}
  </div>
  {promo}
  <p class="earn">Creators: Menu → Money to plug in your affiliate &amp; tip links</p>
</body>
</html>"""


class WebPage(QWebEnginePage):
    """Custom page so new-window requests open as new tabs."""

    def __init__(self, profile: QWebEngineProfile, parent=None, browser: "BrowserWindow | None" = None):
        super().__init__(profile, parent)
        self._browser = browser

    def createWindow(self, _type):  # noqa: N802
        if self._browser is None:
            return super().createWindow(_type)
        view = self._browser.add_tab(url=None, background=False)
        return view.page()

    def acceptNavigationRequest(self, url, nav_type, is_main_frame):  # noqa: N802
        # Track clicks on creator monetization links (local log only)
        if is_main_frame:
            u = url.toString()
            m = load_money()
            for kind, key in (
                ("donate", "donate_url"),
                ("store", "store_url"),
                ("vpn_affiliate", "vpn_affiliate_url"),
            ):
                target = (m.get(key) or "").strip()
                if target and (u.startswith(target) or target in u):
                    log_affiliate_click(kind, u, m.get(f"{kind}_label") or kind)
            for p in m.get("partner_links") or []:
                if isinstance(p, dict):
                    pu = (p.get("url") or "").strip()
                    if pu and (u.startswith(pu) or pu in u):
                        log_affiliate_click("partner", u, str(p.get("title") or ""))
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)

    def javaScriptConsoleMessage(self, level, message, line, source):  # noqa: N802
        # Keep console quiet for normal browsing
        return


class MoneyDialog(QDialog):
    """Creator setup — plug in affiliate, tips, and store links to earn."""

    def __init__(self, parent: "BrowserWindow"):
        super().__init__(parent)
        self.browser = parent
        self.cfg = load_money()
        self.setWindowTitle("Make money — creator setup")
        self.setMinimumWidth(520)
        self.setStyleSheet(parent.styleSheet())

        root = QVBoxLayout(self)
        tip = QLabel(
            "Earn legally: tips, selling the browser, VPN affiliates, and "
            "partner/search deals you register for. No hidden miners or malware ads."
        )
        tip.setWordWrap(True)
        tip.setStyleSheet(f"color: {MUTED};")
        root.addWidget(tip)

        form = QFormLayout()
        self.creator_name = QLineEdit(str(self.cfg.get("creator_name") or ""))
        self.product_name = QLineEdit(str(self.cfg.get("product_name") or APP_NAME))
        self.search_url = QLineEdit(str(self.cfg.get("search_url") or SEARCH_URL))
        self.search_url.setPlaceholderText("https://…?q={query}  (must include {query})")
        self.home_url = QLineEdit(str(self.cfg.get("home_url") or HOME_URL))
        self.monetize_search = QCheckBox("Use monetized search URL for address-bar searches")
        self.monetize_search.setChecked(bool(self.cfg.get("monetize_search", True)))
        cashtag_default = str(self.cfg.get("cashapp_cashtag") or "")
        self.cashtag = QLineEdit(cashtag_default)
        self.cashtag.setPlaceholderText("$YourCashtag  (from Cash App profile)")
        self.cashtag.textChanged.connect(self._sync_cashapp_url)

        self.donate_url = QLineEdit(str(self.cfg.get("donate_url") or "https://cash.app/"))
        self.donate_url.setPlaceholderText("https://cash.app/$YourCashtag")
        self.donate_label = QLineEdit(
            str(self.cfg.get("donate_label") or "Pay me on Cash App")
        )
        self.store_url = QLineEdit(str(self.cfg.get("store_url") or ""))
        self.store_url.setPlaceholderText("https://gumroad.com/l/your-browser")
        self.store_label = QLineEdit(str(self.cfg.get("store_label") or "Get Pro"))
        self.vpn_url = QLineEdit(str(self.cfg.get("vpn_affiliate_url") or ""))
        self.vpn_url.setPlaceholderText("YOUR Nord/Surfshark tracking link (from affiliate dashboard)")
        self.vpn_label = QLineEdit(str(self.cfg.get("vpn_affiliate_label") or "Join VPN affiliate"))
        self.vpn_product = QLineEdit(str(self.cfg.get("vpn_product_url") or ""))
        self.vpn_product.setPlaceholderText("Paste the SAME tracking link here for the main Get VPN button")
        self.vpn_product_label = QLineEdit(
            str(self.cfg.get("vpn_product_label") or "Get NordVPN")
        )
        self.vpn_on = QCheckBox("Show VPN offers on new tab")
        self.vpn_on.setChecked(bool(self.cfg.get("vpn_affiliate_enabled", True)))
        self.disclose = QCheckBox("Show affiliate disclosure on new tab")
        self.disclose.setChecked(bool(self.cfg.get("disclose_affiliates", True)))
        self.promo_on = QCheckBox("Show promo banner on new tab")
        self.promo_on.setChecked(bool(self.cfg.get("promo_enabled", True)))
        self.promo_title = QLineEdit(str(self.cfg.get("promo_title") or ""))
        self.promo_text = QLineEdit(str(self.cfg.get("promo_text") or ""))
        self.promo_url = QLineEdit(str(self.cfg.get("promo_url") or ""))
        self.setup_done = QCheckBox("Mark setup complete (stop first-run wizard)")
        self.setup_done.setChecked(bool(self.cfg.get("setup_complete", False)))

        form.addRow("Creator name", self.creator_name)
        form.addRow("Product name", self.product_name)
        form.addRow("Home URL", self.home_url)
        form.addRow("Search URL", self.search_url)
        form.addRow("", self.monetize_search)
        form.addRow("Cash App $Cashtag", self.cashtag)
        form.addRow("Cash App / tip URL", self.donate_url)
        form.addRow("Pay button text", self.donate_label)
        form.addRow("Store / sell URL", self.store_url)
        form.addRow("Store button text", self.store_label)
        form.addRow("VPN affiliate signup / tracking URL", self.vpn_url)
        form.addRow("VPN setup button text", self.vpn_label)
        form.addRow("VPN product / tracking URL (main $ button)", self.vpn_product)
        form.addRow("VPN product button text", self.vpn_product_label)
        form.addRow("", self.vpn_on)
        form.addRow("", self.disclose)
        form.addRow("", self.promo_on)
        form.addRow("Promo title", self.promo_title)
        form.addRow("Promo text", self.promo_text)
        form.addRow("Promo link", self.promo_url)
        form.addRow("", self.setup_done)
        root.addLayout(form)

        partners_box = QGroupBox("New-tab partner links (JSON list)")
        pv = QVBoxLayout(partners_box)
        self.partners = QLineEdit()
        # compact JSON for partner links
        try:
            self.partners.setText(json.dumps(self.cfg.get("partner_links") or [], ensure_ascii=False))
        except (TypeError, ValueError):
            self.partners.setText("[]")
        self.partners.setPlaceholderText(
            '[{"title":"My course","url":"https://...","note":"affiliate"}]'
        )
        pv.addWidget(self.partners)
        root.addWidget(partners_box)

        stats = load_json(CLICKS_FILE, [])
        n = len(stats) if isinstance(stats, list) else 0
        self.stats_lbl = QLabel(f"Local affiliate/offer clicks logged: {n}")
        self.stats_lbl.setStyleSheet(f"color: {MUTED};")
        root.addWidget(self.stats_lbl)

        row = QHBoxLayout()
        b_save = QPushButton("Save")
        b_guide = QPushButton("How to earn $")
        b_clicks = QPushButton("View click log")
        b_open = QPushButton("Open money folder")
        b_close = QPushButton("Close")
        b_save.clicked.connect(self.save)
        b_guide.clicked.connect(self.open_guide)
        b_clicks.clicked.connect(self.view_clicks)
        b_open.clicked.connect(lambda: os.startfile(str(DATA_DIR)) if sys.platform == "win32" else None)
        b_close.clicked.connect(self.accept)
        for b in (b_save, b_guide, b_clicks, b_open, b_close):
            row.addWidget(b)
        root.addLayout(row)

    def _normalize_cashtag(self, raw: str) -> str:
        tag = (raw or "").strip().replace(" ", "")
        if not tag:
            return ""
        if tag.startswith("https://cash.app/"):
            tag = tag.split("cash.app/", 1)[-1]
        if tag.startswith("cash.app/"):
            tag = tag.split("/", 1)[-1]
        if not tag.startswith("$"):
            tag = "$" + tag.lstrip("$")
        # cashtags are alphanumeric / underscore typically
        return tag

    def _sync_cashapp_url(self, _text: str = "") -> None:
        tag = self._normalize_cashtag(self.cashtag.text())
        if tag and len(tag) > 1:
            self.donate_url.setText(f"https://cash.app/{tag}")
            if "Cash App" not in self.donate_label.text() and "cash" not in self.donate_label.text().lower():
                self.donate_label.setText(f"Pay {tag} on Cash App")
            # Keep promo pointing at Cash App when using tips
            if not self.promo_url.text().strip() or "cash.app" in self.promo_url.text().lower() or self.promo_url.text().rstrip("/") == "https://cash.app":
                self.promo_url.setText(f"https://cash.app/{tag}")

    def save(self) -> None:
        partners = self.cfg.get("partner_links") or []
        raw = self.partners.text().strip()
        if raw:
            try:
                partners = json.loads(raw)
                if not isinstance(partners, list):
                    raise ValueError("partner_links must be a JSON list")
            except (json.JSONDecodeError, ValueError) as e:
                QMessageBox.warning(self, "Partners", f"Invalid partner JSON:\n{e}")
                return

        self._sync_cashapp_url()
        cashtag = self._normalize_cashtag(self.cashtag.text())
        donate = self.donate_url.text().strip()
        if cashtag and len(cashtag) > 1:
            donate = f"https://cash.app/{cashtag}"
            self.donate_url.setText(donate)

        # Keep partner "Pay me" chip in sync
        if cashtag and isinstance(partners, list):
            pay_chip = {
                "title": f"Pay {cashtag}",
                "url": donate,
                "note": "Cash App",
            }
            updated = False
            for i, p in enumerate(partners):
                if isinstance(p, dict) and (
                    "cash.app" in str(p.get("url", "")).lower()
                    or str(p.get("title", "")).lower().startswith("pay")
                ):
                    partners[i] = pay_chip
                    updated = True
                    break
            if not updated:
                partners.insert(0, pay_chip)
            self.partners.setText(json.dumps(partners, ensure_ascii=False))

        cash_ok = bool(cashtag and len(cashtag) > 1 and donate.startswith("https://cash.app/$"))

        cfg = {
            "creator_name": self.creator_name.text().strip(),
            "product_name": self.product_name.text().strip() or APP_NAME,
            "search_url": self.search_url.text().strip() or SEARCH_URL,
            "home_url": self.home_url.text().strip() or HOME_URL,
            "monetize_search": self.monetize_search.isChecked(),
            "donate_url": donate,
            "donate_label": self.donate_label.text().strip() or "Pay me on Cash App",
            "payment_method": "cashapp",
            "cashapp_cashtag": cashtag,
            "cashapp_setup_complete": cash_ok,
            "store_url": self.store_url.text().strip(),
            "store_label": self.store_label.text().strip() or "Get Pro",
            "vpn_affiliate_url": self.vpn_url.text().strip(),
            "vpn_affiliate_label": self.vpn_label.text().strip() or "Join VPN affiliate",
            "vpn_product_url": self.vpn_product.text().strip(),
            "vpn_product_label": self.vpn_product_label.text().strip() or "Get NordVPN",
            "vpn_affiliate_enabled": self.vpn_on.isChecked(),
            "disclose_affiliates": self.disclose.isChecked(),
            "partner_links": partners,
            "promo_enabled": self.promo_on.isChecked(),
            "promo_title": self.promo_title.text().strip() or "Support My Browser",
            "promo_text": self.promo_text.text().strip()
            or "Send a tip on Cash App — thanks for supporting My Browser.",
            "promo_url": self.promo_url.text().strip() or donate,
            "show_offers_button": True,
            "setup_complete": self.setup_done.isChecked() or cash_ok,
            "monetization_focus": "cashapp_and_vpn",
        }
        if "{query}" not in cfg["search_url"] and cfg["monetize_search"]:
            QMessageBox.warning(
                self,
                "Search URL",
                "Search URL should include {query} so searches work.\n"
                "Example: https://duckduckgo.com/?q={query}",
            )
            return
        # Auto-complete setup if they pasted a real tracking link
        track = (cfg.get("vpn_product_url") or cfg.get("vpn_affiliate_url") or "").lower()
        if any(x in track for x in ("aff_id=", "affid=", "irclickid", "partner", "impact")):
            if "aff_id=0" not in track:
                cfg["setup_complete"] = True
                self.setup_done.setChecked(True)
        save_money(cfg)
        self.cfg = cfg
        self.browser.money_cfg = cfg
        self.browser.update_money_button()
        if cash_ok:
            msg = (
                f"Cash App ready!\n\n"
                f"People can pay you at:\n{donate}\n\n"
                "Open a new tab — “Pay me on Cash App” uses this link."
            )
        else:
            msg = (
                "Saved.\n\n"
                "To get paid on Cash App: enter your $Cashtag "
                "(Cash App → profile picture → $YourTag), then Save again."
            )
        QMessageBox.information(self, "Saved", msg)

    def open_guide(self) -> None:
        for name in ("CASHAPP_SETUP.md", "VPN_AFFILIATE_SETUP.md", "HOW_TO_EARN.md"):
            guide = DATA_DIR / name
            if not guide.exists():
                # also check install folder next to browser.py
                alt = Path(__file__).resolve().parent / name
                guide = alt if alt.exists() else guide
            if guide.exists() and sys.platform == "win32":
                os.startfile(str(guide))  # type: ignore[attr-defined]
                return
        QMessageBox.information(self, "Guide", "Open CASHAPP_SETUP.md in Documents\\MyBrowser")

    def view_clicks(self) -> None:
        rows = load_json(CLICKS_FILE, [])
        if not rows:
            QMessageBox.information(self, "Clicks", "No offer clicks logged yet.")
            return
        lines = []
        for r in rows[:40]:
            if isinstance(r, dict):
                lines.append(
                    f"{r.get('ts','')}  [{r.get('kind','')}]  "
                    f"{r.get('label','')}  {r.get('url','')[:60]}"
                )
        QMessageBox.information(self, "Click log (local)", "\n".join(lines) or "Empty")


class BrowserTab(QWebEngineView):
    def __init__(self, profile: QWebEngineProfile, browser: "BrowserWindow"):
        super().__init__()
        self.browser = browser
        page = WebPage(profile, self, browser)
        self.setPage(page)
        settings = self.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)

        self.titleChanged.connect(self._on_title)
        self.urlChanged.connect(self._on_url)
        self.loadStarted.connect(lambda: browser.set_loading(True))
        self.loadFinished.connect(self._on_loaded)
        self.iconChanged.connect(self._on_icon)

    def _tab_index(self) -> int:
        return self.browser.tabs.indexOf(self)

    def _on_title(self, title: str) -> None:
        idx = self._tab_index()
        if idx < 0:
            return
        label = (title or "New Tab").strip() or "New Tab"
        if len(label) > 28:
            label = label[:27] + "…"
        self.browser.tabs.setTabText(idx, label)
        if idx == self.browser.tabs.currentIndex():
            self.browser.setWindowTitle(f"{title} — {APP_NAME}" if title else APP_NAME)

    def _on_url(self, url: QUrl) -> None:
        if self is self.browser.current_view():
            self.browser.address.setText(url.toString())
            self.browser.update_nav_buttons()

    def _on_loaded(self, _ok: bool) -> None:
        self.browser.set_loading(False)
        self.browser.update_nav_buttons()
        url = self.url().toString()
        title = self.title() or url
        if url and not url.startswith("data:") and url != "about:blank":
            self.browser.push_history(title, url)
            host = host_from_url(url)
            if host and "my-browser.local" not in host:
                track_event("site", {"host": host})

    def _on_icon(self, icon: QIcon) -> None:
        idx = self._tab_index()
        if idx >= 0 and not icon.isNull():
            self.browser.tabs.setTabIcon(idx, icon)


class BrowserWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        ensure_data_dir()
        self.bookmarks: list[dict] = load_json(BOOKMARKS_FILE, [])
        self.history: list[dict] = load_json(HISTORY_FILE, [])
        self.vpn_cfg: dict = load_vpn_settings()
        self.money_cfg: dict = load_money()
        # Ensure money config file exists for easy editing
        if not MONEY_FILE.exists():
            save_money(self.money_cfg)

        self.setWindowTitle(APP_NAME)
        self.resize(1180, 760)
        self.setMinimumSize(800, 500)

        self.profile = QWebEngineProfile.defaultProfile()
        self.profile.setHttpUserAgent(
            self.profile.httpUserAgent() + f" {APP_NAME.replace(' ', '')}/1.0"
        )

        # Apply saved VPN/proxy before pages load
        apply_browser_proxy(self.vpn_cfg)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.setCentralWidget(self.tabs)

        self._build_toolbar()
        self._build_menus()
        self._apply_theme()
        self.update_vpn_button()
        self.update_money_button()

        self.add_tab(url=None)  # new tab page
        self.address.setFocus()

        # Analytics: app open + install date
        self.analytics_cfg = load_analytics()
        track_event("open", {"source": "startup"})

        from PyQt6.QtCore import QTimer

        # First-run money / VPN affiliate setup wizard
        if not self.money_cfg.get("setup_complete"):
            QTimer.singleShot(600, self._first_run_money_setup)
        elif not self.analytics_cfg.get("privacy_shown"):
            QTimer.singleShot(800, self._analytics_privacy_notice)

    # ----- UI -----
    def _build_toolbar(self) -> None:
        tb = QToolBar("Navigation")
        tb.setMovable(False)
        tb.setIconSize(QSize(18, 18))
        tb.setFloatable(False)
        self.addToolBar(tb)

        self.btn_back = QPushButton("◀")
        self.btn_fwd = QPushButton("▶")
        self.btn_reload = QPushButton("⟳")
        self.btn_home = QPushButton("⌂")
        self.btn_new = QPushButton("+")
        self.btn_star = QPushButton("☆")
        self.btn_vpn = QPushButton("VPN")
        self.btn_money = QPushButton("$")
        self.btn_go = QPushButton("Go")

        for b, tip in [
            (self.btn_back, "Back (Alt+Left)"),
            (self.btn_fwd, "Forward (Alt+Right)"),
            (self.btn_reload, "Reload (F5)"),
            (self.btn_home, "Home"),
            (self.btn_new, "New tab (Ctrl+T)"),
            (self.btn_star, "Bookmark this page (Ctrl+D)"),
            (self.btn_vpn, "VPN / Proxy (Ctrl+Shift+V) — click to open, right‑click toggle"),
            (self.btn_money, "Make money / creator offers (Ctrl+Shift+M)"),
            (self.btn_go, "Go"),
        ]:
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(32)
            if b is self.btn_vpn:
                b.setMinimumWidth(52)
            elif b is self.btn_money:
                b.setMinimumWidth(36)
            elif b is not self.btn_go:
                b.setFixedWidth(36)

        self.btn_back.clicked.connect(lambda: self.current_view() and self.current_view().back())
        self.btn_fwd.clicked.connect(lambda: self.current_view() and self.current_view().forward())
        self.btn_reload.clicked.connect(self.reload_or_stop)
        self.btn_home.clicked.connect(self.go_home)
        self.btn_new.clicked.connect(lambda: self.add_tab(None))
        self.btn_star.clicked.connect(self.bookmark_current)
        self.btn_vpn.clicked.connect(self.open_vpn_dialog)
        self.btn_vpn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.btn_vpn.customContextMenuRequested.connect(lambda _p: self.toggle_vpn_quick())
        self.btn_money.clicked.connect(self.open_money_dialog)
        self.btn_go.clicked.connect(self.navigate_from_bar)

        self.address = QLineEdit()
        self.address.setPlaceholderText("Search or enter website address…")
        self.address.setClearButtonEnabled(True)
        self.address.returnPressed.connect(self.navigate_from_bar)
        self.address.setMinimumHeight(32)
        self.address.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.status = QLabel("")
        self.status.setMinimumWidth(70)
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)

        tb.addWidget(self.btn_back)
        tb.addWidget(self.btn_fwd)
        tb.addWidget(self.btn_reload)
        tb.addWidget(self.btn_home)
        tb.addWidget(self.btn_new)
        tb.addWidget(self._spacer(8))
        tb.addWidget(self.address)
        tb.addWidget(self._spacer(6))
        tb.addWidget(self.btn_star)
        tb.addWidget(self.btn_vpn)
        tb.addWidget(self.btn_money)
        tb.addWidget(self.btn_go)
        tb.addWidget(self._spacer(6))
        tb.addWidget(self.status)

        # Keyboard shortcuts
        for seq, slot in [
            (QKeySequence.StandardKey.Back, lambda: self.current_view() and self.current_view().back()),
            (QKeySequence.StandardKey.Forward, lambda: self.current_view() and self.current_view().forward()),
            (QKeySequence.StandardKey.Refresh, self.reload_or_stop),
            (QKeySequence("Ctrl+T"), lambda: self.add_tab(None)),
            (QKeySequence("Ctrl+W"), lambda: self.close_tab(self.tabs.currentIndex())),
            (QKeySequence("Ctrl+L"), self.focus_address),
            (QKeySequence("Ctrl+D"), self.bookmark_current),
            (QKeySequence("Ctrl+Tab"), self.next_tab),
            (QKeySequence("Ctrl+Shift+Tab"), self.prev_tab),
            (QKeySequence("Alt+Home"), self.go_home),
            (QKeySequence("Ctrl+H"), self.show_history),
            (QKeySequence("Ctrl+B"), self.show_bookmarks),
            (QKeySequence("Ctrl+N"), self.new_window),
            (QKeySequence("Ctrl+Shift+V"), self.open_vpn_dialog),
            (QKeySequence("Ctrl+Shift+M"), self.open_money_dialog),
        ]:
            act = QAction(self)
            act.setShortcut(seq)
            act.triggered.connect(slot)
            self.addAction(act)

    def _spacer(self, w: int) -> QWidget:
        s = QWidget()
        s.setFixedWidth(w)
        return s

    def _menu_action(self, menu, text: str, slot, shortcut: str | None = None) -> QAction:
        """PyQt6-safe menu action helper."""
        act = QAction(text, self)
        if shortcut:
            act.setShortcut(QKeySequence(shortcut))
        act.triggered.connect(slot)
        menu.addAction(act)
        return act

    def _build_menus(self) -> None:
        menubar = self.menuBar()

        file_m = menubar.addMenu("&File")
        self._menu_action(file_m, "New tab", lambda: self.add_tab(None), "Ctrl+T")
        self._menu_action(file_m, "New window", self.new_window, "Ctrl+N")
        file_m.addSeparator()
        self._menu_action(file_m, "Quit", self.close, "Ctrl+Q")

        nav_m = menubar.addMenu("&Navigate")
        self._menu_action(nav_m, "Back", lambda: self.current_view() and self.current_view().back())
        self._menu_action(
            nav_m, "Forward", lambda: self.current_view() and self.current_view().forward()
        )
        self._menu_action(nav_m, "Reload", self.reload_or_stop, "F5")
        self._menu_action(nav_m, "Home", self.go_home)

        book_m = menubar.addMenu("&Bookmarks")
        self._menu_action(book_m, "Bookmark this page", self.bookmark_current, "Ctrl+D")
        self._menu_action(book_m, "Show bookmarks", self.show_bookmarks, "Ctrl+B")
        book_m.addSeparator()
        self.bookmarks_menu = book_m
        book_m.aboutToShow.connect(self._rebuild_bookmarks_menu)

        hist_m = menubar.addMenu("&History")
        self._menu_action(hist_m, "Show history", self.show_history, "Ctrl+H")
        self._menu_action(hist_m, "Clear history", self.clear_history)

        vpn_m = menubar.addMenu("&VPN")
        self._menu_action(vpn_m, "VPN / Proxy settings…", self.open_vpn_dialog, "Ctrl+Shift+V")
        self._menu_action(vpn_m, "Quick toggle on/off", self.toggle_vpn_quick)
        self._menu_action(vpn_m, "Check public IP", self.quick_ip_check)
        vpn_m.addSeparator()
        self._menu_action(vpn_m, "What is this?", self.vpn_help)

        money_m = menubar.addMenu("&Money")
        self._menu_action(money_m, "Creator setup (earn $)…", self.open_money_dialog, "Ctrl+Shift+M")
        self._menu_action(money_m, "Open offers / new tab", self.open_offers_tab)
        self._menu_action(money_m, "How to earn guide", self.open_earn_guide)
        self._menu_action(money_m, "View click log", self.view_money_clicks)
        money_m.addSeparator()
        self._menu_action(money_m, "Open monetization.json", self.open_money_file)

        data_m = menubar.addMenu("&Data")
        self._menu_action(data_m, "View collected data…", self.show_analytics_dashboard)
        self._menu_action(data_m, "Data collection settings…", self.open_analytics_settings)
        self._menu_action(data_m, "Export data folder", self.open_data_folder)
        data_m.addSeparator()
        self._menu_action(data_m, "Clear local analytics", self.clear_analytics)

        help_m = menubar.addMenu("&Help")
        self._menu_action(help_m, "About", self.show_about)

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            f"""
            QMainWindow, QWidget {{
                background: {BG};
                color: {FG};
                font-family: "Segoe UI";
                font-size: 13px;
            }}
            QMenuBar {{
                background: {PANEL};
                color: {FG};
                padding: 4px;
                border-bottom: 1px solid {PANEL2};
            }}
            QMenuBar::item:selected {{ background: {PANEL2}; }}
            QMenu {{
                background: {PANEL};
                color: {FG};
                border: 1px solid {PANEL2};
            }}
            QMenu::item:selected {{ background: {ACCENT}; color: white; }}
            QToolBar {{
                background: {PANEL};
                border: none;
                border-bottom: 1px solid {PANEL2};
                spacing: 4px;
                padding: 8px 10px;
            }}
            QPushButton {{
                background: {PANEL2};
                color: {FG};
                border: none;
                border-radius: 8px;
                font-weight: 600;
                padding: 4px 8px;
            }}
            QPushButton:hover {{ background: #314560; }}
            QPushButton:pressed {{ background: {ACCENT}; color: white; }}
            QPushButton:disabled {{ color: {MUTED}; background: {PANEL}; }}
            QLineEdit {{
                background: {PANEL2};
                color: {FG};
                border: 1px solid #2a3a52;
                border-radius: 10px;
                padding: 6px 12px;
                selection-background-color: {ACCENT};
            }}
            QLineEdit:focus {{ border: 1px solid {ACCENT}; }}
            QTabWidget::pane {{
                border: none;
                background: {BG};
            }}
            QTabBar::tab {{
                background: {PANEL};
                color: {MUTED};
                padding: 8px 14px;
                margin-right: 2px;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                min-width: 80px;
            }}
            QTabBar::tab:selected {{
                background: {PANEL2};
                color: {FG};
            }}
            QTabBar::tab:hover {{ color: {FG}; }}
            QTabBar::close-button {{
                margin: 2px;
            }}
            QLabel {{ color: {MUTED}; }}
            QListWidget {{
                background: {PANEL};
                color: {FG};
                border: 1px solid {PANEL2};
                border-radius: 8px;
                padding: 4px;
            }}
            QListWidget::item {{ padding: 8px; border-radius: 6px; }}
            QListWidget::item:selected {{ background: {ACCENT}; color: white; }}
            QListWidget::item:hover {{ background: {PANEL2}; }}
            QGroupBox {{
                color: {FG};
                border: 1px solid {PANEL2};
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 12px;
                font-weight: 600;
            }}
            QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; }}
            QComboBox, QSpinBox {{
                background: {PANEL2};
                color: {FG};
                border: 1px solid #2a3a52;
                border-radius: 8px;
                padding: 6px 8px;
                min-height: 28px;
            }}
            QComboBox QAbstractItemView {{
                background: {PANEL};
                color: {FG};
                selection-background-color: {ACCENT};
            }}
            QCheckBox {{ color: {FG}; spacing: 8px; }}
            QCheckBox::indicator {{
                width: 16px; height: 16px;
                border-radius: 4px;
                border: 1px solid {PANEL2};
                background: {PANEL2};
            }}
            QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
            """
        )

    # ----- Tabs / navigation -----
    def current_view(self) -> BrowserTab | None:
        w = self.tabs.currentWidget()
        return w if isinstance(w, BrowserTab) else None

    def add_tab(self, url: str | None = None, background: bool = False) -> BrowserTab:
        view = BrowserTab(self.profile, self)
        idx = self.tabs.addTab(view, "New Tab")
        if not background:
            self.tabs.setCurrentIndex(idx)
        if url:
            view.setUrl(QUrl(normalize_url(url)))
        else:
            view.setHtml(new_tab_html(), QUrl("https://my-browser.local/newtab"))
        return view

    def close_tab(self, index: int) -> None:
        if index < 0:
            return
        if self.tabs.count() <= 1:
            # Reset last tab to new tab page instead of closing window
            view = self.tabs.widget(0)
            if isinstance(view, BrowserTab):
                view.setHtml(new_tab_html(), QUrl("https://my-browser.local/newtab"))
                self.address.clear()
            return
        widget = self.tabs.widget(index)
        self.tabs.removeTab(index)
        if widget:
            widget.deleteLater()

    def _on_tab_changed(self, index: int) -> None:
        view = self.tabs.widget(index)
        if isinstance(view, BrowserTab):
            url = view.url().toString()
            if url.startswith("data:") or "my-browser.local" in url:
                self.address.clear()
            else:
                self.address.setText(url)
            title = view.title()
            self.setWindowTitle(f"{title} — {APP_NAME}" if title else APP_NAME)
        self.update_nav_buttons()

    def navigate_from_bar(self) -> None:
        view = self.current_view()
        if not view:
            return
        raw = self.address.text().strip()
        if not raw:
            return
        # If user typed a search on new tab page path, still fine
        url = normalize_url(raw)
        view.setUrl(QUrl(url))

    def go_home(self) -> None:
        view = self.current_view()
        if view:
            view.setUrl(QUrl(get_home_url()))

    def reload_or_stop(self) -> None:
        view = self.current_view()
        if not view:
            return
        view.reload()

    def focus_address(self) -> None:
        self.address.setFocus()
        self.address.selectAll()

    def update_nav_buttons(self) -> None:
        view = self.current_view()
        if not view:
            self.btn_back.setEnabled(False)
            self.btn_fwd.setEnabled(False)
            return
        hist = view.history()
        self.btn_back.setEnabled(hist.canGoBack())
        self.btn_fwd.setEnabled(hist.canGoForward())

    def set_loading(self, loading: bool) -> None:
        self.status.setText("Loading…" if loading else "")
        self.btn_reload.setText("✕" if loading else "⟳")

    def next_tab(self) -> None:
        if self.tabs.count() == 0:
            return
        self.tabs.setCurrentIndex((self.tabs.currentIndex() + 1) % self.tabs.count())

    def prev_tab(self) -> None:
        if self.tabs.count() == 0:
            return
        self.tabs.setCurrentIndex((self.tabs.currentIndex() - 1) % self.tabs.count())

    def new_window(self) -> None:
        win = BrowserWindow()
        win.show()
        # Keep a reference so GC doesn't kill it
        app = QApplication.instance()
        if app is not None:
            if not hasattr(app, "_extra_windows"):
                app._extra_windows = []  # type: ignore[attr-defined]
            app._extra_windows.append(win)  # type: ignore[attr-defined]

    # ----- Bookmarks / history -----
    def bookmark_current(self) -> None:
        view = self.current_view()
        if not view:
            return
        url = view.url().toString()
        title = view.title() or url
        if not url or url.startswith("data:") or "my-browser.local" in url:
            QMessageBox.information(self, APP_NAME, "Nothing to bookmark on this page.")
            return
        for b in self.bookmarks:
            if b.get("url") == url:
                QMessageBox.information(self, APP_NAME, "Already bookmarked.")
                return
        self.bookmarks.insert(0, {"title": title, "url": url})
        save_json(BOOKMARKS_FILE, self.bookmarks)
        self.status.setText("Bookmarked")
        QMessageBox.information(self, APP_NAME, f"Bookmarked:\n{title}")

    def _rebuild_bookmarks_menu(self) -> None:
        # Keep first 3 actions (bookmark, show, separator)
        actions = self.bookmarks_menu.actions()
        for act in actions[3:]:
            self.bookmarks_menu.removeAction(act)
        if not self.bookmarks:
            empty = self.bookmarks_menu.addAction("(no bookmarks yet)")
            empty.setEnabled(False)
            return
        for b in self.bookmarks[:30]:
            title = b.get("title") or b.get("url") or "Bookmark"
            url = b.get("url") or ""
            act = self.bookmarks_menu.addAction(title[:60])
            act.triggered.connect(lambda checked=False, u=url: self.open_url(u))

    def show_bookmarks(self) -> None:
        self._show_list_dialog("Bookmarks", self.bookmarks, removable=True)

    def push_history(self, title: str, url: str) -> None:
        if not url or url.startswith("data:") or "my-browser.local" in url:
            return
        # Avoid consecutive duplicates
        if self.history and self.history[0].get("url") == url:
            return
        self.history.insert(0, {"title": title, "url": url})
        self.history = self.history[:MAX_HISTORY]
        save_json(HISTORY_FILE, self.history)

    def show_history(self) -> None:
        self._show_list_dialog("History", self.history, removable=False)

    def clear_history(self) -> None:
        if QMessageBox.question(self, APP_NAME, "Clear browsing history?") != QMessageBox.StandardButton.Yes:
            return
        self.history = []
        save_json(HISTORY_FILE, self.history)

    def _show_list_dialog(self, title: str, items: list[dict], removable: bool) -> None:
        dlg = QWidget(self, Qt.WindowType.Window)
        dlg.setWindowTitle(title)
        dlg.resize(520, 480)
        dlg.setStyleSheet(self.styleSheet())
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel(f"{title} — double‑click to open"))
        lst = QListWidget()
        for it in items:
            text = f"{it.get('title') or ''}\n{it.get('url') or ''}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, it.get("url"))
            lst.addItem(item)
        layout.addWidget(lst)

        def open_item(item: QListWidgetItem):
            url = item.data(Qt.ItemDataRole.UserRole)
            if url:
                self.open_url(url)
                dlg.close()

        lst.itemDoubleClicked.connect(open_item)

        row = QHBoxLayout()
        btn_open = QPushButton("Open")
        btn_open.clicked.connect(lambda: lst.currentItem() and open_item(lst.currentItem()))
        row.addWidget(btn_open)
        if removable:
            btn_del = QPushButton("Remove")

            def remove_selected():
                row_i = lst.currentRow()
                if row_i < 0:
                    return
                lst.takeItem(row_i)
                if 0 <= row_i < len(self.bookmarks):
                    self.bookmarks.pop(row_i)
                    save_json(BOOKMARKS_FILE, self.bookmarks)

            btn_del.clicked.connect(remove_selected)
            row.addWidget(btn_del)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(dlg.close)
        row.addWidget(btn_close)
        layout.addLayout(row)
        dlg.show()
        app = QApplication.instance()
        if app is not None:
            if not hasattr(app, "_extra_windows"):
                app._extra_windows = []  # type: ignore[attr-defined]
            app._extra_windows.append(dlg)  # type: ignore[attr-defined]

    def open_url(self, url: str) -> None:
        view = self.current_view()
        if view:
            view.setUrl(QUrl(normalize_url(url)))
        else:
            self.add_tab(url)

    # ----- VPN / Proxy -----
    def update_vpn_button(self) -> None:
        on = bool(self.vpn_cfg.get("enabled"))
        if on:
            host = self.vpn_cfg.get("host", "")
            port = self.vpn_cfg.get("port", "")
            self.btn_vpn.setText("VPN ON")
            self.btn_vpn.setStyleSheet(
                f"background: {OK}; color: #042f2e; border: none; border-radius: 8px; font-weight: 700;"
            )
            self.btn_vpn.setToolTip(f"VPN/proxy ON · {host}:{port}\nClick settings · Right‑click toggle")
            self.status.setText(f"VPN {host}:{port}")
        else:
            self.btn_vpn.setText("VPN")
            self.btn_vpn.setStyleSheet("")
            self.btn_vpn.setToolTip("VPN / Proxy off — click to configure")

    def open_vpn_dialog(self) -> None:
        dlg = VpnDialog(self, self.vpn_cfg)
        dlg.exec()
        self.vpn_cfg = load_vpn_settings()
        self.update_vpn_button()

    def toggle_vpn_quick(self) -> None:
        cfg = dict(self.vpn_cfg)
        cfg["enabled"] = not bool(cfg.get("enabled"))
        ok, msg = apply_browser_proxy(cfg)
        if not ok:
            QMessageBox.warning(self, "VPN / Proxy", msg)
            return
        save_vpn_settings(cfg)
        self.vpn_cfg = cfg
        self.update_vpn_button()
        self.status.setText("VPN ON" if cfg["enabled"] else "VPN off")
        view = self.current_view()
        if view:
            view.reload()
        # Short notice in status; full text if warning
        if "Warning" in msg:
            QMessageBox.information(self, "VPN / Proxy", msg)

    def quick_ip_check(self) -> None:
        self.status.setText("Checking IP…")

        def done_ok(ip: str) -> None:
            self.vpn_cfg["last_ip"] = ip
            save_vpn_settings(self.vpn_cfg)
            mode = "proxy" if self.vpn_cfg.get("enabled") else "direct"
            self.status.setText(f"IP {ip}")
            QMessageBox.information(
                self,
                "Public IP",
                f"Your public IP: {ip}\nMode: {mode}",
            )

        def done_err(err: str) -> None:
            self.status.setText("IP check failed")
            QMessageBox.warning(self, "IP check failed", err)

        worker = IpCheckWorker(self)
        worker.finished_ok.connect(done_ok)
        worker.finished_err.connect(done_err)
        # Keep reference
        self._ip_worker = worker
        worker.start()

    def vpn_help(self) -> None:
        QMessageBox.information(
            self,
            "VPN help",
            f"<h3>{APP_NAME} VPN / Proxy</h3>"
            "<p>This browser can send its traffic through a <b>SOCKS5</b> or "
            "<b>HTTP proxy</b> provided by a real VPN app or service.</p>"
            "<p>It does <b>not</b> include free VPN servers. "
            "Free “proxy lists” are often unsafe, so they are not built in.</p>"
            "<p><b>How to use</b></p>"
            "<ol>"
            "<li>Install a VPN you trust (Proton, Mullvad, Nord, etc.) and connect.</li>"
            "<li>If it offers a local SOCKS/HTTP proxy, put that host/port here.</li>"
            "<li>Click <b>Test + show IP</b> — your IP should change.</li>"
            "</ol>"
            "<p>If you already run WireGuard/OpenVPN for the whole PC, your IP is "
            "already hidden system-wide — you can leave this VPN toggle off.</p>"
            "<p>Want to earn? Put your VPN <b>affiliate link</b> under Money → Creator setup.</p>",
        )

    def update_money_button(self) -> None:
        self.btn_money.setText("$")
        ready = bool(self.money_cfg.get("setup_complete"))
        if ready:
            self.btn_money.setStyleSheet(
                f"background: {OK}; color: #042f2e; border: none; border-radius: 8px; font-weight: 800;"
            )
            self.btn_money.setToolTip("Creator money tools — VPN affiliates ready")
        else:
            self.btn_money.setStyleSheet(
                f"background: {WARN}; color: #1a1400; border: none; border-radius: 8px; font-weight: 800;"
            )
            self.btn_money.setToolTip("Finish VPN affiliate setup to earn (click me)")

    def _first_run_money_setup(self) -> None:
        if self.money_cfg.get("setup_complete"):
            return
        msg = QMessageBox(self)
        msg = QMessageBox(self)
        msg.setWindowTitle("Get paid — Cash App")
        msg.setIcon(QMessageBox.Icon.Information)
        msg.setText("Set up Cash App to receive money")
        msg.setInformativeText(
            "My Browser is wired for Cash App tips.\n\n"
            "1) Open Cash App on your phone\n"
            "2) Profile → copy your $Cashtag (like $YourName)\n"
            "3) Click $ in My Browser and paste the cashtag\n"
            "4) Save — new tab shows “Pay me on Cash App”\n\n"
            "You can also add a VPN affiliate link later for commissions.\n"
            "Guide: Documents\\MyBrowser\\CASHAPP_SETUP.md"
        )
        btn_cash = msg.addButton("Open Cash App site", QMessageBox.ButtonRole.AcceptRole)
        msg.addButton("Enter my $Cashtag", QMessageBox.ButtonRole.ActionRole)
        msg.exec()
        if msg.clickedButton() is btn_cash:
            self.add_tab("https://cash.app/")
            guide = DATA_DIR / "CASHAPP_SETUP.md"
            if not guide.exists():
                guide = Path(__file__).resolve().parent / "CASHAPP_SETUP.md"
            if guide.exists() and sys.platform == "win32":
                os.startfile(str(guide))  # type: ignore[attr-defined]
        self.open_money_dialog()

    def open_money_dialog(self) -> None:
        dlg = MoneyDialog(self)
        dlg.exec()
        self.money_cfg = load_money()
        self.update_money_button()

    def open_offers_tab(self) -> None:
        self.add_tab(None)

    def open_earn_guide(self) -> None:
        for name in ("VPN_AFFILIATE_SETUP.md", "HOW_TO_EARN.md"):
            path = DATA_DIR / name
            if path.exists() and sys.platform == "win32":
                os.startfile(str(path))  # type: ignore[attr-defined]
                return
        QMessageBox.information(
            self,
            "How to earn",
            "Read VPN_AFFILIATE_SETUP.md in Documents\\MyBrowser",
        )

    def view_money_clicks(self) -> None:
        rows = load_json(CLICKS_FILE, [])
        if not isinstance(rows, list) or not rows:
            QMessageBox.information(self, "Clicks", "No offer clicks yet. Share the browser!")
            return
        text = "\n".join(
            f"{r.get('ts','')} [{r.get('kind','')}] {r.get('label','')} {r.get('url','')[:50]}"
            for r in rows[:50]
            if isinstance(r, dict)
        )
        QMessageBox.information(self, "Affiliate click log", text)

    def open_money_file(self) -> None:
        if not MONEY_FILE.exists():
            save_money(load_money())
        if sys.platform == "win32":
            os.startfile(str(MONEY_FILE))  # type: ignore[attr-defined]

    def open_affiliate(self, kind: str = "vpn") -> None:
        m = load_money()
        if kind == "vpn":
            url = (m.get("vpn_affiliate_url") or "").strip()
            label = m.get("vpn_affiliate_label") or "VPN"
        elif kind == "donate":
            url = (m.get("donate_url") or "").strip()
            label = m.get("donate_label") or "Donate"
        else:
            url = (m.get("store_url") or "").strip()
            label = m.get("store_label") or "Store"
        if not url:
            self.open_money_dialog()
            return
        log_affiliate_click(kind, url, str(label))
        self.add_tab(url)

    def _analytics_privacy_notice(self) -> None:
        cfg = load_analytics()
        if cfg.get("privacy_shown"):
            return
        QMessageBox.information(
            self,
            "Data collection",
            f"{APP_NAME} can log basic usage:\n"
            "• App open dates\n"
            "• Site names (example: youtube.com)\n"
            "• Tip / VPN button clicks\n\n"
            "It does NOT collect passwords or form text.\n\n"
            "View or change under menu Data.\n"
            f"Install date: {cfg.get('install_date')}",
        )
        cfg["privacy_shown"] = True
        save_analytics(cfg)
        self.analytics_cfg = cfg

    def open_analytics_settings(self) -> None:
        cfg = load_analytics()
        dlg = QDialog(self)
        dlg.setWindowTitle("Data collection settings")
        dlg.setMinimumWidth(480)
        dlg.setStyleSheet(self.styleSheet())
        layout = QVBoxLayout(dlg)

        layout.addWidget(
            QLabel(
                "Collect usage data to see how many people open the app,\n"
                "popular sites, and offer clicks. Webhook = see other PCs too."
            )
        )

        enabled = QCheckBox("Enable data collection")
        enabled.setChecked(bool(cfg.get("enabled", True)))
        opens = QCheckBox("Collect app open dates")
        opens.setChecked(bool(cfg.get("collect_opens", True)))
        sites = QCheckBox("Collect site hostnames (not full URLs)")
        sites.setChecked(bool(cfg.get("collect_sites", True)))
        clicks = QCheckBox("Collect tip / VPN / offer clicks")
        clicks.setChecked(bool(cfg.get("collect_clicks", True)))
        remote = QCheckBox("Send events to remote webhook")
        remote.setChecked(bool(cfg.get("remote_enabled", False)))
        remote_url = QLineEdit(str(cfg.get("remote_url") or ""))
        remote_url.setPlaceholderText("https://webhook.site/your-unique-id")

        for w in (enabled, opens, sites, clicks, remote):
            layout.addWidget(w)
        layout.addWidget(QLabel("Remote webhook URL"))
        layout.addWidget(remote_url)
        layout.addWidget(
            QLabel(
                f"Install ID: {cfg.get('install_id')}\n"
                f"Install date: {cfg.get('install_date')}\n"
                f"Log file: {ANALYTICS_LOG}"
            )
        )

        row = QHBoxLayout()
        b_save = QPushButton("Save")
        b_close = QPushButton("Close")
        row.addWidget(b_save)
        row.addWidget(b_close)
        layout.addLayout(row)

        def do_save() -> None:
            cfg2 = load_analytics()
            cfg2["enabled"] = enabled.isChecked()
            cfg2["collect_opens"] = opens.isChecked()
            cfg2["collect_sites"] = sites.isChecked()
            cfg2["collect_clicks"] = clicks.isChecked()
            cfg2["remote_enabled"] = remote.isChecked()
            cfg2["remote_url"] = remote_url.text().strip()
            cfg2["privacy_shown"] = True
            save_analytics(cfg2)
            self.analytics_cfg = cfg2
            QMessageBox.information(dlg, "Saved", "Data collection settings saved.")
            dlg.accept()

        b_save.clicked.connect(do_save)
        b_close.clicked.connect(dlg.reject)
        dlg.exec()

    def show_analytics_dashboard(self) -> None:
        summary = load_json(ANALYTICS_SUMMARY, {})
        cfg = load_analytics()
        if not isinstance(summary, dict):
            summary = {}

        lines = [
            f"Install date: {cfg.get('install_date')}",
            f"Install ID: {cfg.get('install_id')}",
            f"Total events: {summary.get('total_events', 0)}",
            f"App opens: {summary.get('opens', 0)}",
            f"Last event: {summary.get('last_event', '—')}",
            "",
            "Opens by date:",
        ]
        days = summary.get("open_dates") or {}
        if isinstance(days, dict) and days:
            for d, n in sorted(days.items(), reverse=True)[:14]:
                lines.append(f"  {d}: {n}")
        else:
            lines.append("  (none yet)")

        lines.append("")
        lines.append("Top sites:")
        hosts = summary.get("top_hosts") or {}
        if isinstance(hosts, dict) and hosts:
            for h, n in sorted(hosts.items(), key=lambda x: -x[1])[:15]:
                lines.append(f"  {h}: {n}")
        else:
            lines.append("  (none yet)")

        lines.append("")
        lines.append("Clicks:")
        ck = summary.get("clicks_by_kind") or {}
        if isinstance(ck, dict) and ck:
            for k, n in sorted(ck.items(), key=lambda x: -x[1]):
                lines.append(f"  {k}: {n}")
        else:
            lines.append("  (none yet)")

        lines.append("")
        lines.append(f"Full log: {ANALYTICS_LOG}")
        if cfg.get("remote_enabled") and cfg.get("remote_url"):
            lines.append(f"Remote: {cfg.get('remote_url')}")
        else:
            lines.append("Remote: off")

        QMessageBox.information(self, "Collected data", "\n".join(lines))

    def open_data_folder(self) -> None:
        ensure_data_dir()
        if sys.platform == "win32":
            os.startfile(str(DATA_DIR))  # type: ignore[attr-defined]

    def clear_analytics(self) -> None:
        if (
            QMessageBox.question(self, "Clear analytics", "Delete local analytics log and summary?")
            != QMessageBox.StandardButton.Yes
        ):
            return
        for p in (ANALYTICS_LOG, ANALYTICS_SUMMARY):
            try:
                if p.exists():
                    p.unlink()
            except OSError:
                pass
        QMessageBox.information(self, "Cleared", "Local analytics cleared.")

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            f"About {APP_NAME}",
            f"<h3>{APP_NAME}</h3>"
            f"<p>Version {APP_VERSION}</p>"
            "<p>A simple multi‑tab browser built with PyQt6 and Chromium (Qt WebEngine).</p>"
            "<p>Includes VPN/proxy, monetization, and usage data collection.</p>"
            "<p><b>Shortcuts</b><br>"
            "Ctrl+T new tab · Ctrl+W close tab · Ctrl+L address bar<br>"
            "Ctrl+D bookmark · Ctrl+H history · Ctrl+B bookmarks<br>"
            "Ctrl+Shift+V VPN · Ctrl+Shift+M Money · F5 reload</p>",
        )


def main() -> int:
    # High-DPI friendly
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("MyBrowser")
    app.setStyle("Fusion")

    # Dark palette fallback
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(BG))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(FG))
    pal.setColor(QPalette.ColorRole.Base, QColor(PANEL2))
    pal.setColor(QPalette.ColorRole.Text, QColor(FG))
    pal.setColor(QPalette.ColorRole.Button, QColor(PANEL2))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(FG))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("white"))
    app.setPalette(pal)

    win = BrowserWindow()
    win.show()

    # Optional start URL from CLI
    if len(sys.argv) > 1:
        win.open_url(sys.argv[1])

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
