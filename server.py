import os
import random
from http.server import SimpleHTTPRequestHandler, HTTPServer

SEED_DIR = '/Users/chase.wang/Documents/New project 13/ExportSeeds'
BLOCKS_FILE = '/Users/chase.wang/Documents/threetargets/块形.json'

class GameServer(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/api/seed':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            
            # 随机选择一个种子文件
            files = os.listdir(SEED_DIR)
            jsonl_files = [f for f in files if f.endswith('.jsonl')]
            if jsonl_files:
                random_file = random.choice(jsonl_files)
                with open(os.path.join(SEED_DIR, random_file), 'r', encoding='utf-8') as f:
                    lines = [line.strip() for line in f if line.strip()]
                    if lines:
                        self.wfile.write(lines[0].encode('utf-8'))
                        return
            self.wfile.write(b'{}')
            return
            
        elif self.path == '/api/blocks':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            with open(BLOCKS_FILE, 'r', encoding='utf-8') as f:
                self.wfile.write(f.read().encode('utf-8'))
            return
            
        return super().do_GET()

if __name__ == '__main__':
    port = 8080
    server_address = ('', port)
    httpd = HTTPServer(server_address, GameServer)
    print(f'Starting game server on port {port}')
    httpd.serve_forever()
