"""Record scenes 1 and 2 (static HTML pages) with Playwright, duration matched to narration audio."""
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

DEMO_DIR = Path(__file__).parent
VIDEO_DIR = DEMO_DIR / "scenes" / "raw_video"
VIEWPORT = {"width": 1280, "height": 720}

SCENES = [
    ("scene6.html", "scene6.mp3"),
    ("scene7.html", "scene7.mp3"),
]


def audio_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def main() -> None:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for html_name, audio_name in SCENES:
            dur = audio_duration(DEMO_DIR / "audio" / audio_name)
            scene_num = html_name.replace("scene", "").replace(".html", "")
            scene_video_dir = VIDEO_DIR / f"scene{scene_num}"
            scene_video_dir.mkdir(exist_ok=True)

            context = browser.new_context(
                viewport=VIEWPORT,
                record_video_dir=str(scene_video_dir),
                record_video_size=VIEWPORT,
            )
            page = context.new_page()
            page.goto(f"file:///{(DEMO_DIR / 'scenes' / html_name).as_posix()}")
            time.sleep(dur + 0.5)
            context.close()
            print(f"recorded {html_name} for {dur:.1f}s -> {scene_video_dir}")
        browser.close()


if __name__ == "__main__":
    main()
