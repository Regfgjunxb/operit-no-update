p = "/opt/racing-proxy/racing_proxy.py"
s = open(p).read()
o = (
    "                for line in content:\n"
    "                    if not line:\n"
    "                        break\n"
    "                    self.wfile.write(line)\n"
    "                    self.wfile.flush()\n"
)
n = (
    "                stream_ok = False\n"
    "                try:\n"
    "                    for line in content:\n"
    "                        if not line:\n"
    "                            break\n"
    "                        self.wfile.write(line)\n"
    "                        self.wfile.flush()\n"
    "                        if b\"[DONE]\" in line or b\"finishReason\" in line:\n"
    "                            stream_ok = True\n"
    "                except Exception as ex:\n"
    "                    log(\"STREAM_INTERRUPT model=%s tail4=%s err=%r\" % (model, ktail(key), ex))\n"
    "                    try:\n"
    "                        self.wfile.write(b'data: {\"error\":{\"code\":503,\"message\":\"upstream stream interrupted\"}}\n\n')\n"
    "                        self.wfile.flush()\n"
    "                    except Exception:\n"
    "                        pass\n"
    "                if not stream_ok:\n"
    "                    mark_quota(model, key, 60, \"stream_incomplete\")\n"
)
assert s.count(o) == 1, "OLD count=%d" % s.count(o)
open(p, "w").write(s.replace(o, n, 1))
compile(open(p).read(), p, "exec")
print("PATCH2_OK")
