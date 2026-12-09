# /// script
# requires-python = ">=3.11"
# ///
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1])
frames = root / 'frames'
for frame in range(1, 66):
    path = frames / f'frame_{frame:04}.png'
    if not path.is_file() or path.stat().st_size < 100:
        raise ValueError(f'The frame is missing or invalid: {path}. Render the frame again.')
    with path.open('rb') as image:
        signature = image.read(8)
    if signature != b'\x89PNG\r\n\x1a\n':
        raise ValueError(f'The frame is missing or invalid: {path}. Render the frame again.')
for frame in range(66, 106):
    shutil.copyfile(frames / 'frame_0065.png', frames / f'frame_{frame:04}.png')
for frame in range(106, 170):
    shutil.copyfile(frames / f'frame_{170-frame:04}.png', frames / f'frame_{frame:04}.png')
with tempfile.TemporaryDirectory(dir=root, prefix='.encode-') as folder:
    output = Path(folder) / 'canmod.mp4'
    subprocess.run(['ffmpeg', '-y', '-xerror', '-framerate', '24', '-i', str(frames / 'frame_%04d.png'), '-frames:v', '169', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(output)], check=True)
    output.replace(root / 'canmod.mp4')
