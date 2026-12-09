# /// script
# requires-python = ">=3.10"
# ///
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path


BLENDER_RENDER = """
import json
from pathlib import Path

import bpy

config = json.loads(Path('render.json').read_text())
bpy.ops.wm.open_mainfile(filepath=config['source'], use_scripts=False)
scene = bpy.context.scene
if config['threads'] is not None:
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = config['threads']
scene.frame_step = 1
scene.render.use_file_extension = True
scene.render.image_settings.file_format = 'PNG'
if config['end'] is None:
    scene.frame_set(config['start'])
    scene.render.filepath = str(Path('image.png').resolve())
    bpy.ops.render.render(write_still=True)
else:
    scene.frame_start = config['start']
    scene.frame_end = config['end']
    scene.render.filepath = str(Path('frame_##########').resolve())
    bpy.ops.render.render(animation=True)
"""


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError('Use an integer greater than zero.')
    return number


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument('blend', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--frame', type=positive, default=1)
    parser.add_argument('--start', type=positive, default=1)
    parser.add_argument('--end', type=positive)
    parser.add_argument('--fps', type=positive, default=24)
    parser.add_argument('--threads', type=positive)
    args = parser.parse_args()
    source = args.blend.resolve(strict=True)
    output = args.output.resolve()
    if not source.is_file() or source.suffix.lower() != '.blend':
        parser.error('Use a Blend file for the input.')
    if output.suffix.lower() not in ('.png', '.mp4') or output.exists():
        parser.error('Use a new PNG or MP4 file for the output.')
    if output.suffix.lower() == '.mp4' and (args.end is None or args.end < args.start):
        parser.error('For MP4, set --end to a frame at or after --start.')
    return args, source, output


def encode_video(directory, start, end, fps):
    frames = sorted(directory.glob('frame_*.png'))
    if len(frames) != end - start + 1:
        raise RuntimeError('The frame count is incorrect. Examine the Blender messages.')
    for number, path in enumerate(frames, start=1):
        if path.name != f'frame_{start + number - 1:010d}.png' or path.stat().st_size == 0:
            raise RuntimeError(f'{path.name} is incorrect or empty. Examine the Blender messages.')
        os.link(path, directory / f'encode_{number:010d}.png')
    subprocess.run([
        'ffmpeg', '-v', 'error', '-xerror', '-framerate', str(int(fps)),
        '-start_number', '1', '-i', 'encode_%010d.png',
        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', 'video.mp4',
    ], cwd=directory, check=True)


def main():
    args, source, output = arguments()
    video = output.suffix.lower() == '.mp4'
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix='.cad-render-') as folder:
        directory = Path(folder)
        (directory / 'render.json').write_text(json.dumps({
            'source': str(source), 'start': args.start if video else args.frame,
            'end': args.end if video else None, 'threads': args.threads,
        }))
        (directory / 'render_scene.py').write_text(BLENDER_RENDER)
        subprocess.run([
            'blender', '--factory-startup', '--disable-autoexec', '-b',
            '--python-exit-code', '1', '--python', 'render_scene.py',
        ], cwd=directory, check=True)
        if video:
            encode_video(directory, args.start, args.end, args.fps)
        result = directory / ('video.mp4' if video else 'image.png')
        if not result.is_file() or result.stat().st_size == 0:
            raise RuntimeError('The output is empty. Examine the Blender and FFmpeg messages.')
        os.link(result, output)


if __name__ == '__main__':
    try:
        main()
    except (OSError, subprocess.CalledProcessError, RuntimeError) as error:
        raise SystemExit(f'Render failed. Examine the Blender or FFmpeg messages. {error}') from error
