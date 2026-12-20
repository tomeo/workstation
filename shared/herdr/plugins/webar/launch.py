"""Launch one owned provider with installed user commands available to Herdr."""
import os
from pathlib import Path
import runpy
import sys

root = Path(__file__).resolve().parent
script = Path(sys.argv[1])
if script.name != str(script) or script.suffix != '.py' or not (root / script).is_file():
    raise SystemExit('Unknown webar provider')
os.environ['PATH'] = os.pathsep.join([str(Path.home() / 'bin'), '/opt/homebrew/bin', '/usr/local/bin', os.environ.get('PATH', '')])
sys.path.insert(0, str(root))
sys.argv = [str(root / script), *sys.argv[2:]]
runpy.run_path(str(root / script), run_name='__main__')
