#!/usr/bin/env python3
import asyncio, json
from pathlib import Path
from aiohttp import ClientSession, ClientTimeout, WSMsgType

URL = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
PROXY = "http://127.0.0.1:40000"
KEY_FILE = Path("/opt/racing-proxy/keys.txt")
MODEL = "models/gemini-4-live"

def keys():
    out = []
    for line in KEY_FILE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            out.append(s)
    return out[:2]

def brief(obj):
    if isinstance(obj, dict):
        return {k: brief(v) for k, v in obj.items() if k not in ("data", "apiKey", "key")}
    if isinstance(obj, list):
        return [brief(x) for x in obj[:3]]
    if isinstance(obj, str):
        return obj[:120]
    return obj

def decode(msg):
    raw = msg.data if msg.type == WSMsgType.TEXT else msg.data.decode("utf-8")
    return json.loads(raw)

def base_generation(modalities):
    return {
        "responseModalities": modalities,
        "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}}
    }

def tool_camel():
    return [{"functionDeclarations": [{
        "name": "echo_tool",
        "description": "Echo the provided text back.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"text": {"type": "STRING", "description": "Text to echo"}},
            "required": ["text"]
        }
    }]}]

def tool_snake():
    return [{"function_declarations": [{
        "name": "echo_tool",
        "description": "Echo the provided text back.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"text": {"type": "STRING", "description": "Text to echo"}},
            "required": ["text"]
        }
    }]}]

SYS = {"parts": [{"text": "When the user asks you to echo, call echo_tool."}]}

VARIANTS = [
    ("baseline_audio", {"setup": {"model": MODEL, "generationConfig": base_generation(["AUDIO"])}}),
    ("tools_camel_audio", {"setup": {"model": MODEL, "generationConfig": base_generation(["AUDIO"]), "systemInstruction": SYS, "tools": tool_camel()}}),
    ("tools_snake_audio", {"setup": {"model": MODEL, "generationConfig": base_generation(["AUDIO"]), "systemInstruction": SYS, "tools": tool_snake()}}),
    ("tools_camel_audio_text", {"setup": {"model": MODEL, "generationConfig": base_generation(["AUDIO", "TEXT"]), "systemInstruction": SYS, "tools": tool_camel()}}),
]

def prompt():
    return {"clientContent": {
        "turns": [{"role": "user", "parts": [{"text": "Please call echo_tool with text ping now."}]}],
        "turnComplete": True
    }}

def extract_calls(obj):
    calls = []
    tc = obj.get("toolCall")
    if isinstance(tc, dict):
        calls.extend(tc.get("functionCalls") or [])
    fc = obj.get("functionCall")
    if isinstance(fc, dict):
        calls.append(fc)
    sc = obj.get("serverContent") or {}
    parts = ((sc.get("modelTurn") or {}).get("parts") or [])
    for part in parts:
        if isinstance(part, dict) and "functionCall" in part:
            calls.append(part["functionCall"])
    return calls

async def test_setup(api_key, key_idx, name, payload):
    timeout = ClientTimeout(total=60, connect=12, sock_connect=12)
    try:
        async with ClientSession(timeout=timeout) as session:
            async with session.ws_connect(
                URL, params={"key": api_key}, proxy=PROXY, heartbeat=30,
                receive_timeout=None, max_msg_size=2 * 1024 * 1024, compress=False
            ) as ws:
                await ws.send_str(json.dumps(payload, separators=(",", ":")))
                print("TRY", key_idx, name, "SETUP_SENT", flush=True)
                for i in range(6):
                    msg = await ws.receive(timeout=10)
                    if msg.type in (WSMsgType.TEXT, WSMsgType.BINARY):
                        obj = decode(msg)
                        print("FRAME", key_idx, name, i, "keys=", sorted(obj.keys()), brief(obj), flush=True)
                        if "setupComplete" in obj:
                            return ws, True
                    else:
                        print("MSG", key_idx, name, i, msg.type.name, str(getattr(msg, "data", ""))[:160], flush=True)
                        if msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR):
                            return None, False
                return None, False
    except Exception as exc:
        print("ERR", key_idx, name, type(exc).__name__, str(exc)[:160], flush=True)
        return None, False

async def test_tool_roundtrip(api_key, key_idx, name, payload):
    ws, ok = await test_setup(api_key, key_idx, name, payload)
    if not ok:
        return False
    try:
        await ws.send_str(json.dumps(prompt(), separators=(",", ":")))
        print("PROMPT_SENT", name, flush=True)
        for i in range(10):
            msg = await ws.receive(timeout=12)
            if msg.type in (WSMsgType.TEXT, WSMsgType.BINARY):
                obj = decode(msg)
                print("PROMPT_FRAME", name, i, "keys=", sorted(obj.keys()), brief(obj), flush=True)
                calls = extract_calls(obj)
                if calls:
                    responses = []
                    for call in calls:
                        responses.append({
                            "id": call.get("id"),
                            "name": call.get("name"),
                            "response": {"result": "echo:ping"}
                        })
                    resp = {"toolResponse": {"functionResponses": responses}}
                    await ws.send_str(json.dumps(resp, separators=(",", ":")))
                    print("TOOL_RESPONSE_SENT", name, brief(resp), flush=True)
                    for j in range(5):
                        m2 = await ws.receive(timeout=10)
                        if m2.type in (WSMsgType.TEXT, WSMsgType.BINARY):
                            o2 = decode(m2)
                            print("FINAL", name, j, "keys=", sorted(o2.keys()), brief(o2), flush=True)
                    return True
            else:
                print("PROMPT_MSG", name, i, msg.type.name, str(getattr(msg, "data", ""))[:160], flush=True)
                if msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR):
                    return False
        return False
    except Exception as exc:
        print("ROUNDTRIP_ERR", name, type(exc).__name__, str(exc)[:160], flush=True)
        return False
    finally:
        await ws.close()

async def main():
    candidates = keys()
    print("KEY_COUNT", len(candidates), flush=True)
    base_ok = False
    for idx, api_key in enumerate(candidates, 1):
        _, ok = await test_setup(api_key, idx, VARIANTS[0][0], VARIANTS[0][1])
        if ok:
            base_ok = True
            break
    print("BASELINE_OK", base_ok, flush=True)
    if not base_ok:
        print("PROBE_FAILED_BASELINE", flush=True)
        return
    for idx, api_key in enumerate(candidates, 1):
        for name, payload in VARIANTS[1:]:
            ws, ok = await test_setup(api_key, idx, name, payload)
            if ws is not None:
                await ws.close()
            if ok:
                print("SETUP_VARIANT_OK", name, flush=True)
                roundtrip_ok = await test_tool_roundtrip(api_key, idx, name, payload)
                print("ROUNDTRIP_OK", name, roundtrip_ok, flush=True)
                if roundtrip_ok:
                    print("PROBE_OK", name, flush=True)
                    return
    print("PROBE_FAILED_TOOLS", flush=True)

asyncio.run(main())
