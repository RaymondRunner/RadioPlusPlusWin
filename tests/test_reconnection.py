"""Integration check for mpv end/error events and extractor routing."""
import os
from pathlib import Path
import sys
import tempfile
import time
import wave
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
from PySide6.QtCore import QCoreApplication, QTimer


def test_extractor_hosts():
    for url in ("https://www.youtube.com/watch?v=test",
                "https://m.youtube.com/live/test",
                "https://youtu.be/test",
                "https://www.youtube-nocookie.com/embed/test",
                "https://youtube.googleapis.com/v/test"):
        assert app.needs_extractor({"Url": url}), url
    assert not app.needs_extractor({"Url": "https://example.com/live.mp3"})


def test_mpv_events():
    original = app.asset_path
    dll = (Path(os.environ["LOCALAPPDATA"]) / "Temp" / "opencode" /
           "RadioPlusPlus-mpv-0.41.0" / "build" / "x64" / "libmpv-2.dll")
    app.asset_path = lambda name: dll if name == "libmpv-2.dll" else original(name)
    try:
        with tempfile.TemporaryDirectory() as folder:
            filename = Path(folder) / "short.wav"
            with wave.open(str(filename), "wb") as sound:
                sound.setnchannels(1)
                sound.setsampwidth(2)
                sound.setframerate(8000)
                sound.writeframes(b"\0\0" * 4000)
            audio = app.Audio(0)
            try:
                audio.play(str(filename))
                events = []
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline and not any(e == "ended" for e, _ in events):
                    events.extend(audio.poll_events())
                    time.sleep(0.05)
                assert [event for event, _ in events] == ["loaded", "ended"], events
                audio.play(str(filename.with_name("does-not-exist.wav")))
                errors = []
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline and not errors:
                    errors.extend(event for event in audio.poll_events() if event[0] == "ended")
                    time.sleep(0.05)
                assert errors and errors[0][1] < 0, errors
            finally:
                audio.close()
    finally:
        app.asset_path = original


def test_retry_and_cancel():
    qt = QCoreApplication.instance() or QCoreApplication([])
    player = app.RadioApp.__new__(app.RadioApp)
    player.current = {"Name": "Station", "Url": "https://example.com/live"}
    player.playback_version = 1
    player.connection_retries = 0
    player.reconnect_timer = QTimer(singleShot=True)
    labels = []
    player.popup = SimpleNamespace(now=SimpleNamespace(setText=labels.append), refresh=lambda: None)
    player.audio = SimpleNamespace(stop=lambda: None, playing=False)
    notifications = []
    player.tray = SimpleNamespace(showMessage=lambda *args: notifications.append(args))
    player.tr = lambda key, **values: key.format(**values) if values else key
    player.apply_style = lambda: None
    player.connection_failed("no Internet")
    assert player.reconnect_timer.isActive() and player.connection_retries == 1
    assert notifications and labels[-1] == "connection_error"
    player.restore_station_name(1)
    assert labels[-1] == "Station"
    player.stop()
    assert not player.reconnect_timer.isActive() and player.current is None
    assert player.playback_version == 2
    assert qt is not None


if __name__ == "__main__":
    test_extractor_hosts()
    test_mpv_events()
    test_retry_and_cancel()
    print("YouTube routing and mpv end events OK")
