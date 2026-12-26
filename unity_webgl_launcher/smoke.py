"""CI-only entry point to exercise the packaged UI and server."""
import gzip
from contextlib import closing
import http.client
import json
from pathlib import Path
import tempfile
import tkinter as tk
import traceback
from unittest.mock import patch
from urllib.parse import urlsplit

from .app import Launcher


def run(report_path: str) -> int:
    window = None
    app = None
    result = {"ok": False}
    try:
        window = tk.Tk()
        window.withdraw()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            settings = root / "settings.json"
            app = Launcher(window, settings=settings)
            (root / "index.html").write_text("<html>Launcher smoke test</html>", encoding="utf-8")
            (root / "test.wasm.gz").write_bytes(gzip.compress(b"\x00asm\x01\x00\x00\x00"))
            app.path.set(folder)
            with patch("unity_webgl_launcher.app.webbrowser.open", return_value=True) as browser:
                assert not app.auto_open.get()
                app.toggle()
                window.update()
                assert app.preview.running
                browser.assert_not_called()
                app.browser_button.invoke()
                browser.assert_called_once_with(app.preview.local_url)
                browser.reset_mock()
                port = urlsplit(app.preview.local_url).port
                with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5)) as connection:
                    connection.request("GET", "/test.wasm.gz")
                    response = connection.getresponse()
                    assert response.status == 200
                    assert response.getheader("Content-Encoding") == "gzip"
                    assert response.getheader("Content-Type") == "application/wasm"
                    assert gzip.decompress(response.read()) == b"\x00asm\x01\x00\x00\x00"
                with patch.object(window, "clipboard_clear"), patch.object(window, "clipboard_append") as copied:
                    app.copy_button.invoke()
                    copied.assert_called_once_with(app.preview.local_url)
                app.toggle()
                assert not app.preview.running
                app.radios[1].invoke()
                with patch("unity_webgl_launcher.server.lan_addresses", return_value=["192.168.1.2", "10.0.0.2"]):
                    app.toggle()
                browser.assert_not_called()
                assert app.address.get().startswith("http://192.168.1.2:")
                assert app.preview.server.server_address[0] == "0.0.0.0"
                assert "Все ссылки открывают один билд" in app.note.get()
                first_qr = app.qr_photo
                app.address_box.current(1)
                app.address_box.event_generate("<<ComboboxSelected>>")
                with patch.object(window, "clipboard_clear"), patch.object(window, "clipboard_append") as copied:
                    app.copy_button.invoke()
                    copied.assert_called_once_with(app.preview.phone_urls[1])
                window.update()
                assert app.qr_photo is not None
                assert app.qr_photo is not first_qr
                assert app.qr_photo.width() >= app.theme.px(160)
                assert str(app.qr_photo) in tuple(map(str, window.tk.splitlist(app.qr_image_label.cget("image"))))
                assert str(app.qr_photo) in window.tk.call("image", "names")
                app.auto_check.invoke()
                browser.assert_not_called()
                app.toggle()
                assert not app.preview.running
                assert app.qr_photo is None
                app.close()
                window = tk.Tk()
                window.withdraw()
                app = Launcher(window, settings=settings)
                assert app.auto_open.get()
                app.path.set(str(root / "index.html"))
                app.toggle_button.invoke()
                browser.assert_called_once_with(app.preview.local_url)
                app.auto_check.invoke()
                app.toggle_button.invoke()
                app.toggle_button.invoke()
                assert app.preview.running
                browser.assert_called_once()
                app.toggle_button.invoke()
            result = {"ok": True, "checks": [
                "Tk window", "manual browser", "opt-in after restart", "disable auto-open",
                "gzip WASM", "copy address", "stop", "LAN restart", "QR address switch",
            ]}
    except Exception:
        result["error"] = traceback.format_exc()
    finally:
        if app:
            app.preview.stop()
        if window:
            window.destroy()
        Path(report_path).write_text(json.dumps(result, indent=2), encoding="utf-8")
    return 0 if result["ok"] else 1
