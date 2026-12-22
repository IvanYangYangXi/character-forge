"""Install this checkout into the current user's Codex skills. Never replace a skill."""
from pathlib import Path
import shutil,os
src=Path(__file__).resolve().parent/'skills'/'character-forge'
dst=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'skills'/src.name
if dst.exists():raise SystemExit(f'Already present: {dst}. Back up or compare the existing skill before updating.')
if any(p.is_symlink() for p in src.rglob('*')):raise SystemExit('Unexpected symlink')
shutil.copytree(src,dst,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
print('Installed',dst)
