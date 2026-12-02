"""Generate one narration MP3 per scene from demo/narration.md using edge-tts."""
import asyncio
import re
from pathlib import Path

import edge_tts

NARRATION_PATH = Path(__file__).parent / "narration.md"
AUDIO_DIR = Path(__file__).parent / "audio"
VOICE = "en-US-GuyNeural"


def parse_scenes(text: str) -> list[tuple[int, str]]:
    scenes = []
    for block in text.split("## Scene ")[1:]:
        header, _, rest = block.partition("\n")
        num = int(header.split("—")[0].strip())
        lines = [
            line.strip("> ").strip()
            for line in rest.splitlines()
            if line.strip().startswith(">")
        ]
        scenes.append((num, " ".join(lines)))
    return scenes


async def synth(num: int, text: str) -> None:
    out = AUDIO_DIR / f"scene{num}.mp3"
    communicate = edge_tts.Communicate(text, VOICE)
    await communicate.save(str(out))
    print(f"wrote {out}")


async def main() -> None:
    AUDIO_DIR.mkdir(exist_ok=True)
    text = NARRATION_PATH.read_text(encoding="utf-8")
    for num, scene_text in parse_scenes(text):
        await synth(num, scene_text)


if __name__ == "__main__":
    asyncio.run(main())
