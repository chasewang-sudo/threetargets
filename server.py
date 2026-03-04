import os
import json
import random
from http.server import SimpleHTTPRequestHandler, HTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LEVELS_FILE = os.path.join(BASE_DIR, 'levels.json')
BLOCKS_FILE = os.path.join(BASE_DIR, '块形.json')

class GameServer(SimpleHTTPRequestHandler):
    def do_GET(self):
        # 提供 levels.json（内置100个关卡）
        if self.path == '/api/levels':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            with open(LEVELS_FILE, 'r', encoding='utf-8') as f:
                self.wfile.write(f.read().encode('utf-8'))
            return

        # 提供块形字典
        elif self.path == '/api/blocks':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            with open(BLOCKS_FILE, 'r', encoding='utf-8') as f:
                self.wfile.write(f.read().encode('utf-8'))
            return

        # 静态文件托管（index.html、script.js、style.css 等）
        return super().do_GET()

    def log_message(self, fmt, *args):
        print(f'[{self.address_string()}] {fmt % args}')

if __name__ == '__main__':
    os.chdir(BASE_DIR)
    port = 8080
    httpd = HTTPServer(('', port), GameServer)
    print(f'🎮 游戏服务器已启动: http://localhost:{port}')
    print(f'   关卡数据: http://localhost:{port}/api/levels')
    httpd.serve_forever()
