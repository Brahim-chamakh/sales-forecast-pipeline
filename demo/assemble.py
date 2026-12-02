"""Assemble the 7 scene videos + narration audio into demo/demo-video.mp4, plus narration.srt."""
import subprocess
from pathlib import Path

DEMO_DIR = Path(__file__).parent
SCENES_DIR = DEMO_DIR / "scenes" / "raw_video"
AUDIO_DIR = DEMO_DIR / "audio"
WORK_DIR = DEMO_DIR / "scenes" / "work"
OUT_PATH = DEMO_DIR / "demo-video.mp4"
SRT_PATH = DEMO_DIR / "narration.srt"


def audio_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def find_webm(scene_num: int) -> Path:
    scene_dir = SCENES_DIR / f"scene{scene_num}"
    webms = sorted(scene_dir.glob("*.webm"), key=lambda p: p.stat().st_mtime)
    if not webms:
        raise FileNotFoundError(f"no .webm found in {scene_dir}")
    return webms[-1]


def mux_scene(scene_num: int) -> Path:
    """Combine one scene's recorded video with its narration audio (video length wins)."""
    video_in = find_webm(scene_num)
    audio_in = AUDIO_DIR / f"scene{scene_num}.mp3"
    out = WORK_DIR / f"scene{scene_num}.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(video_in),
            "-i", str(audio_in),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-shortest",
            "-vf", "scale=1280:720",
            str(out),
        ],
        check=True, capture_output=True,
    )
    return out


def concat(scene_paths: list[Path]) -> None:
    list_file = WORK_DIR / "concat_list.txt"
    list_file.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in scene_paths), encoding="utf-8"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(list_file),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(OUT_PATH),
        ],
        check=True, capture_output=True,
    )


def format_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(scene_nums: list[int]) -> None:
    import re

    narration = (DEMO_DIR / "narration.md").read_text(encoding="utf-8")
    blocks = narration.split("## Scene ")[1:]
    texts = {}
    for block in blocks:
        header, _, rest = block.partition("\n")
        num = int(header.split("—")[0].strip())
        lines = [line.strip("> ").strip() for line in rest.splitlines() if line.strip().startswith(">")]
        texts[num] = " ".join(lines)

    cursor = 0.0
    entries = []
    idx = 1
    for num in scene_nums:
        dur = audio_duration(AUDIO_DIR / f"scene{num}.mp3")
        text = texts[num]
        sentences = re.split(r"(?<=[.!?])\s+", text)
        n = len(sentences)
        per = dur / n
        for i, sentence in enumerate(sentences):
            start = cursor + i * per
            end = cursor + (i + 1) * per
            entries.append((idx, start, end, sentence))
            idx += 1
        cursor += dur

    with SRT_PATH.open("w", encoding="utf-8") as f:
        for idx, start, end, text in entries:
            f.write(f"{idx}\n{format_srt_time(start)} --> {format_srt_time(end)}\n{text}\n\n")


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    scene_nums = list(range(1, 8))
    scene_paths = [mux_scene(n) for n in scene_nums]
    concat(scene_paths)
    write_srt(scene_nums)
    total = audio_duration(OUT_PATH)
    print(f"wrote {OUT_PATH} ({total:.1f}s) and {SRT_PATH}")


if __name__ == "__main__":
    main()
