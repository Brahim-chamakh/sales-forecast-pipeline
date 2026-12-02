"""Record scene 3 (CI/CD): CI run green, deploy run approved, then /version showing 1.0.2."""
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

DEMO_DIR = Path(__file__).parent
VIDEO_DIR = DEMO_DIR / "scenes" / "raw_video" / "scene3"
VIEWPORT = {"width": 1280, "height": 720}

CI_URL = "https://github.com/Brahim-chamakh/sales-forecast-pipeline/actions/runs/46873546922"
DEPLOY_URL = "https://github.com/Brahim-chamakh/sales-forecast-pipeline/actions/runs/46873785587"
VERSION_URL = "https://api-salesbc.blackwave-d05c95dd.switzerlandnorth.azurecontainerapps.io/version"


def audio_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def main() -> None:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    total = audio_duration(DEMO_DIR / "audio" / "scene3.mp3")
    # Split: CI page, Deploy page, version endpoint
    t_ci, t_deploy, t_version = total * 0.4, total * 0.4, total * 0.2

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            viewport=VIEWPORT,
            record_video_dir=str(VIDEO_DIR),
            record_video_size=VIEWPORT,
        )
        page = context.new_page()

        page.goto(CI_URL)
        page.wait_for_timeout(1500)
        time.sleep(t_ci)

        page.goto(DEPLOY_URL)
        page.wait_for_timeout(1500)
        time.sleep(t_deploy)

        page.goto(VERSION_URL)
        page.wait_for_timeout(1000)
        time.sleep(t_version)

        context.close()
        browser.close()
    print(f"recorded scene3 ({total:.1f}s) -> {VIDEO_DIR}")


if __name__ == "__main__":
    main()
