#!/usr/bin/env python3
"""Build main.pdf with XeLaTeX or Tectonic; does not run the network lab."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parent
os.chdir(str(root))
tectonic = os.environ.get('TECTONIC')
if tectonic:
    command = [tectonic, '--keep-logs', 'main.tex']
elif shutil.which('xelatex'):
    command = ['xelatex', '-interaction=nonstopmode', '-halt-on-error', 'main.tex']
elif shutil.which('tectonic'):
    command = ['tectonic', '--keep-logs', 'main.tex']
else:
    sys.exit('Install XeLaTeX or Tectonic, or set TECTONIC=/path/to/tectonic. '
             'You can also compile main.tex with XeLaTeX on Overleaf.')
for _ in range(3 if Path(command[0]).name == 'xelatex' else 1):
    subprocess.run(command, check=True)
print('PDF:', root / 'main.pdf')
