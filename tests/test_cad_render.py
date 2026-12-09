# /// script
# requires-python = ">=3.10"
# ///
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLENDER = os.environ.get('CAD_RENDER_BLENDER', 'blender')


class RenderTest(unittest.TestCase):
    def test_stl_scene_png_and_video(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            skill = path / 'cad-render'
            shutil.copytree(ROOT / 'skills/cad-render', skill)
            scene_script = skill / 'scripts/scene.py'
            render_script = skill / 'scripts/render.py'
            stl = path / 'part.stl'
            stl.write_text('solid part\n facet normal 0 0 1\n outer loop\n vertex 0 0 0\n vertex 1 0 0\n vertex 0 1 0\n endloop\n endfacet\nendsolid part\n')
            second = path / 'second.stl'
            second.write_text(stl.read_text().replace('vertex 0 0 0', 'vertex 3 0 0').replace('vertex 1 0 0', 'vertex 4 0 0').replace('vertex 0 1 0', 'vertex 3 1 0'))
            blend = path / 'scene.blend'
            subprocess.run([BLENDER, '--factory-startup', '-b', '-t', '1', '--python-exit-code', '1', '--python', str(scene_script), '--', '--scale', '0.001', '--output', str(blend), str(stl), str(second)], check=True, stdout=subprocess.DEVNULL)
            setup = path / 'small.py'
            setup.write_text("import bpy\no = bpy.data.objects['part']\nassert abs(o.dimensions.x - 0.001) < 1e-7\nassert abs(bpy.data.objects['second'].matrix_world.translation.x) < 1e-7\nassert abs((bpy.data.objects['second'].matrix_world @ bpy.data.objects['second'].data.vertices[0].co).x - 0.003) < 1e-7\nbpy.ops.export_scene.gltf(filepath=str(__import__('pathlib').Path(bpy.data.filepath).with_suffix('.glb')), export_format='GLB')\ns = bpy.context.scene\ns.render.resolution_x = 128\ns.render.resolution_y = 96\ns.cycles.samples = 2\ns.render.film_transparent = True\ns.frame_step = 3\ns.render.use_file_extension = False\ns.render.image_settings.file_format = 'JPEG'\nbpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)\n")
            subprocess.run([BLENDER, '-b', str(blend), '-t', '1', '--python-exit-code', '1', '--python', str(setup)], check=True, stdout=subprocess.DEVNULL)
            example = (skill / 'SKILL.md').read_text().split('```text\n', 1)[1].split('\n```', 1)[0].replace("['part-a']", "['part']")
            animation = path / 'animate.py'
            animation.write_text(example)
            subprocess.run([BLENDER, '-b', str(blend), '-t', '1', '--python-exit-code', '1', '--python', str(animation)], cwd=path, check=True, stdout=subprocess.DEVNULL)
            self.assertTrue((path / 'animation.blend').is_file())
            glb_blend = path / 'glb.blend'
            subprocess.run([BLENDER, '--factory-startup', '-b', '-t', '1', '--python-exit-code', '1', '--python', str(scene_script), '--', '--scale', '1', '--output', str(glb_blend), str(path / 'scene.glb')], check=True, stdout=subprocess.DEVNULL)
            bin_dir = path / 'bin'
            bin_dir.mkdir()
            blender = shutil.which(BLENDER)
            self.assertIsNotNone(blender)
            (bin_dir / 'blender').symlink_to(Path(blender).resolve())
            env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'])
            for output, extra in [('image.png', ['--frame', '1']), ('video.mp4', ['--start', '2', '--end', '3'])]:
                subprocess.run(['uv', 'run', str(render_script), str(blend), str(path / output), '--threads', '1', *extra], env=env, check=True, stdout=subprocess.DEVNULL)
                self.assertGreater((path / output).stat().st_size, 100)
            inspect = path / 'inspect.py'
            inspect.write_text("import bpy, sys\nim = bpy.data.images.load(sys.argv[-1])\na = list(im.pixels)[0::4]\nassert max(a) > 0.05 and min(a) == 0, 'The small part is not visible'\n")
            subprocess.run([BLENDER, '-b', '-t', '1', '--python-exit-code', '1', '--python', str(inspect), '--', str(path / 'image.png')], check=True, stdout=subprocess.DEVNULL)
            subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path / 'video.mp4'), '-f', 'null', '-'], check=True)
            count = subprocess.check_output(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', str(path / 'video.mp4')], text=True).strip()
            self.assertEqual(count, '2')
            existing = (path / 'image.png').read_bytes()
            result = subprocess.run(['uv', 'run', str(render_script), str(blend), str(path / 'image.png')], env=env, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((path / 'image.png').read_bytes(), existing)


if __name__ == '__main__':
    unittest.main()
