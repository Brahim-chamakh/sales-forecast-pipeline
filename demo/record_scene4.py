"""Record scene 4 (dashboard after the valid upload)."""
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

DEMO_DIR = Path(__file__).parent
VIDEO_DIR = DEMO_DIR / "scenes" / "raw_video" / "scene4"
VIEWPORT = {"width": 1280, "height": 720}
DASHBOARD_URL = "https://stsalesbcpipe.z1.web.core.windows.net/"


def audio_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def main() -> None:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    dur = audio_duration(DEMO_DIR / "audio" / "scene4.mp3")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            viewport=VIEWPORT,
            record_video_dir=str(VIDEO_DIR),
            record_video_size=VIEWPORT,
        )
        page = context.new_page()
        page.goto(DASHBOARD_URL)
        page.wait_for_timeout(2000)
        time.sleep(dur - 1.5)
        context.close()
        browser.close()
    print(f"recorded scene4 ({dur:.1f}s) -> {VIDEO_DIR}")


if __name__ == "__main__":
    main()
