"""Compatibility entry for the earlier trial. New imports use studio.web_geometry."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
if __name__=='__main__':
    import runpy
    runpy.run_module('studio.web_geometry',run_name='__main__')
else:
    from studio.web_geometry import weld
