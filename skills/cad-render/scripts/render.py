# /// script
# requires-python = ">=3.10"
# ///
import argparse
import os
import subprocess
import tempfile
from pathlib import Path


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError('Use an integer greater than zero.')
    return number


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('blend', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--blender', default='blender')
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--frame', type=positive, default=1)
    parser.add_argument('--start', type=positive, default=1)
    parser.add_argument('--end', type=positive)
    parser.add_argument('--fps', type=positive, default=24)
    parser.add_argument('--threads', type=positive)
    args = parser.parse_args()
    source = args.blend.resolve(strict=True)
    output = args.output.resolve()
    if source.suffix.lower() != '.blend' or output.suffix.lower() not in ('.png', '.mp4'):
        parser.error('Use a Blend file and a PNG or MP4 output.')
    if output.exists():
        parser.error('Use a new output file.')
    if output.suffix.lower() == '.mp4' and (args.end is None or args.end < args.start):
        parser.error('For MP4, set --end to a frame at or after --start.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix='.cad-render-') as directory:
        tmp = Path(directory)
        base = [args.blender, '-b', str(source), '--python-exit-code', '1']
        if args.threads:
            base += ['-t', str(args.threads)]
        base += ['--python-expr', "import bpy; bpy.context.scene.frame_step = 1; bpy.context.scene.render.use_file_extension = True; bpy.context.scene.render.image_settings.file_format = 'PNG'"]
        if output.suffix.lower() == '.png':
            subprocess.run(base + ['-o', str(tmp / 'frame'), '-F', 'PNG', '-f', str(args.frame)], check=True)
            result = tmp / f'frame{args.frame:04d}.png'
        else:
            subprocess.run(base + ['-o', str(tmp / 'frame_'), '-F', 'PNG', '-s', str(args.start), '-e', str(args.end), '-a'], check=True)
            for frame in range(args.start, args.end + 1):
                image = tmp / f'frame_{frame:04d}.png'
                if not image.is_file() or image.stat().st_size == 0:
                    raise RuntimeError(f'Frame {frame} is absent or empty. Examine the Blender messages.')
            result = tmp / 'video.mp4'
            subprocess.run([
                args.ffmpeg, '-v', 'error', '-xerror',
                '-framerate', str(args.fps), '-start_number', str(args.start),
                '-i', str(tmp / 'frame_%04d.png'),
                '-frames:v', str(args.end - args.start + 1),
                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(result),
            ], check=True)
        if not result.is_file() or result.stat().st_size == 0:
            raise RuntimeError('The output is empty. Examine the Blender and FFmpeg messages.')
        os.link(result, output)


if __name__ == '__main__':
    try:
        main()
    except (OSError, subprocess.CalledProcessError, RuntimeError) as error:
        raise SystemExit(f'Render failed: {error}. Examine the Blender or FFmpeg messages.') from error
