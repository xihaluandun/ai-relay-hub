import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, PngImagePlugin


def test_screenshot_scan_rejects_metadata_and_corruption(tmp_path):
    root = Path(__file__).resolve().parents[2]
    scripts = tmp_path / 'scripts'
    screenshots = tmp_path / 'docs' / 'screenshots'
    scripts.mkdir()
    screenshots.mkdir(parents=True)
    shutil.copyfile(root / 'scripts' / 'check_privacy.py', scripts / 'check_privacy.py')
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True, capture_output=True)
    image = screenshots / 'fixture.png'
    Image.new('RGB', (2, 2)).save(image)

    def scan(encoding='utf-8'):
        env = {**os.environ, 'PYTHONIOENCODING': encoding}
        return subprocess.run([sys.executable, str(scripts / 'check_privacy.py')], cwd=tmp_path, env=env, capture_output=True)

    assert scan().returncode == 0
    assert scan('cp1252').returncode == 0
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text('comment', 'fixture')
    Image.new('RGB', (2, 2)).save(image, pnginfo=metadata)
    assert scan().returncode != 0
    image.write_bytes(b'not a PNG')
    assert scan().returncode != 0
