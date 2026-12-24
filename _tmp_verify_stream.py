# -*- coding: utf-8 -*-
from pathlib import Path

p = Path('/opt/racing-proxy/racing_proxy.py.bak_pre_stream_20261224_1026')
s = p.read_text(encoding='utf-8')

def rep(old, new, tag):
    global s
    c = s.count(old)
    assert c == 1, f'{tag} count={c}'
    s = s.replace(old, new, 1)
    print('PATCHED', tag)

rep(
    '        if re.search("[?&]key=", path):\n'
    '            path = re.sub("([?&])key=[^&]*&?", "\\\\1", path).rstrip("?&")\n',
    '        if re.search("[?&]key=", path):\n'
    '            path = re.sub("([?&])key=[^&]*&?", "\\\\1", path).rstrip("?&")\n'
    '        is_stream = "streamGenerateContent" in path\n'
    '        if is_stream and "alt=sse" not in path:\n'
    '            path = path + ("&alt=sse" if "?" in path else "?alt=sse")\n',
    'auto alt=sse',
)
rep(
    '                return (key, resp.status, resp.headers, resp.read())\n',
    '                return (key, resp.status, resp.headers, resp if is_stream else resp.read())\n',
    'attempt stream resp',
)
rep(
    '            res = attempt(key)\n'
    '            res_q.put((idx, res))\n',
    '            res = attempt(key)\n'
    '            if done_evt.is_set() and is_stream and hasattr(res[3], "close"):\n'
    '                try:\n'
    '                    res[3].close()\n'
    '                except Exception:\n'
    '                    pass\n'
    '                return\n'
    '            res_q.put((idx, res))\n',
    'worker close loser resp',
)
rep(
    '        try:\n'
    '            self.send_response(status)\n'
    '            if hdrs:\n'
    '                for k, v in hdrs.items():\n'
    '                    if k.lower() not in ("transfer-encoding", "content-length"):\n'
    '                        self.send_header(k, v)\n'
    '            self.send_header("Content-Length", str(len(content)))\n'
    '            self.end_headers()\n'
    '            self.wfile.write(content)\n'
    '        except (BrokenPipeError, ConnectionResetError):\n'
    '            pass\n',
    '        try:\n'
    '            self.send_response(status)\n'
    '            if hdrs:\n'
    '                for k, v in hdrs.items():\n'
    '                    if k.lower() not in ("transfer-encoding", "content-length"):\n'
    '                        self.send_header(k, v)\n'
    '            if is_stream and hasattr(content, "readline"):\n'
    '                self.send_header("Cache-Control", "no-cache")\n'
    '                self.send_header("X-Accel-Buffering", "no")\n'
    '                self.end_headers()\n'
    '                for line in content:\n'
    '                    if not line:\n'
    '                        break\n'
    '                    self.wfile.write(line)\n'
    '                    self.wfile.flush()\n'
    '                try:\n'
    '                    content.close()\n'
    '                except Exception:\n'
    '                    pass\n'
    '            else:\n'
    '                self.send_header("Content-Length", str(len(content)))\n'
    '                self.end_headers()\n'
    '                self.wfile.write(content)\n'
    '        except (BrokenPipeError, ConnectionResetError):\n'
    '            pass\n',
    'winner stream relay',
)

compile(s, 'racing_proxy.py', 'exec')
Path('/opt/racing-proxy/racing_proxy.py.stream_new').write_text(s, encoding='utf-8')
print('SIMULATION OK', len(s))
