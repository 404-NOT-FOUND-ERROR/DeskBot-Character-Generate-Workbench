"""Serve only the local trial viewer for testing, with no write operations."""
import os,sys
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
root=Path(__file__).resolve().parents[1]
flag=root/'.cache'/'end-preview'
os.chdir(root)
class Local(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        super().end_headers()
    def send_head(self):
        p=Path(self.translate_path(self.path)).resolve()
        if self.headers.get('host') not in [f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}']:
            self.send_error(403);return
        if p==root:p=root/'index.html'
        if p.is_relative_to(root) and p.is_file():
            name=p.relative_to(root).as_posix()
            if name in ('audit/rain-motion.json','audit/coat-replay.json','audit/rain-web-geometry.json','audit/rain-web-plates.json','audit/closet.json','audit/closet-window.json','audit/plate-counts.json'):
                return super().send_head()
            if name in ('index.html','audit/responsive.html','audit/offline-tests.json','audit/reslice.json','audit/repeatability.json','audit/identity-test.json','audit/motion.json','audit/rebuild.json','audit/desktop.json','docs/本机引擎.md','audit/rain-order.json','audit/recall.json','audit/section.json','audit/rebuild-rain.json','audit/second-mobile.html') or (name.startswith(('web/','runs/dawn-','runs/rain-01-fit/','jobs/rain-01/','guides/','release/','build/gauge/')) and p.suffix.lower() in ['.png','.html','.js','.svg','.css','.txt','.json','.3mf','.blend','.glb','.zip','.md','.mp4']):
                return super().send_head()
        self.send_error(404)
    def log_message(self,*args):pass
if __name__=='__main__':
    flag.unlink(missing_ok=True)
    with ThreadingHTTPServer(('127.0.0.1',0),Local) as http:
        http.timeout=.5
        print('http://127.0.0.1:'+str(http.server_port)+'/',flush=True)
        while not flag.is_file():http.handle_request()
