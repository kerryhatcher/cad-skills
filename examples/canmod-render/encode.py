# /// script
# requires-python = ">=3.11"
# ///
import os
import subprocess
import tempfile
from pathlib import Path

OUTPUT_NAME = 'canmod.mp4'

frames = Path('frames')
if frames.is_symlink():
    raise ValueError('Use a directory for the frames.')
for frame in range(1, 66):
    path = frames / f'frame_{frame:04}.png'
    if path.is_symlink() or not path.is_file() or path.stat().st_size < 100:
        raise ValueError(f'The frame is missing or invalid: {path}. Render the frame again.')
    with path.open('rb') as image:
        signature = image.read(8)
    if signature != b'\x89PNG\r\n\x1a\n':
        raise ValueError(f'The frame is missing or invalid: {path}. Render the frame again.')
with tempfile.TemporaryDirectory(dir='.', prefix='.encode-') as folder:
    directory = Path(folder)
    source_frames = [*range(1, 66), *([65] * 40), *range(64, 0, -1)]
    for number, frame in enumerate(source_frames, start=1):
        os.link(frames / f'frame_{frame:04}.png', directory / f'frame_{number:04}.png')
    subprocess.run([
        'ffmpeg', '-v', 'error', '-xerror', '-framerate', '24',
        '-i', 'frame_%04d.png', '-frames:v', '169', '-c:v', 'libx264',
        '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUTPUT_NAME,
    ], cwd=directory, check=True)
    (directory / OUTPUT_NAME).replace(OUTPUT_NAME)
