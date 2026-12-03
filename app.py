import asyncio
import time
import httpx
import json
import threading
import base64
import re
from collections import defaultdict
from flask import Flask, request, jsonify
from flask_cors import CORS
from proto import main_pb2, AccountPersonalShow_pb2
from google.protobuf import json_format
from Crypto.Cipher import AES
from urllib.parse import parse_qs

# === Owner / Credit ===
OWNER_TG = "@mas1er_official"
OWNER_CREDIT = "ᎷᴀꜱᴛᴇᏒ"

MAIN_KEY = base64.b64decode('WWcmdGMlREV1aDYlWmNeOA==')
MAIN_IV = base64.b64decode('Nm95WkRyMjJFM3ljaGpNJQ==')
RELEASEVERSION = "OB55"
USERAGENT = "Dalvik/2.1.0 (Linux; U; Android 13; CPH2095 Build/RKQ1.211119.001)"
SUPPORTED_REGIONS = ["IND", "BR", "US", "SAC", "NA", "SG", "RU", "ID", "TW", "VN", "TH", "ME", "PK", "CIS", "BD", "EUROPE"]

app = Flask(__name__)
CORS(app)
cached_tokens = defaultdict(dict)
uid_region_cache = {}

# === Helpers ===

def pad(text: bytes) -> bytes:
    n = AES.block_size - (len(text) % AES.block_size)
    return text + bytes([n] * n)

def aes_cbc_encrypt(key: bytes, iv: bytes, plaintext: bytes) -> bytes:
    return AES.new(key, AES.MODE_CBC, iv).encrypt(pad(plaintext))

def decode_protobuf(data: bytes, msg_type):
    inst = msg_type()
    inst.ParseFromString(data)
    return inst

def get_account_credentials(region: str) -> str:
    r = region.upper()
    if r == "IND":
        return "uid=4363983977&password=ISHITA_0AFN5_BY_SPIDEERIO_GAMING_UY12H"
    elif r in {"BR", "US", "SAC", "NA"}:
        return "uid=4682784982&password=GHOST_TNVW1_RIZER_QTFT0"
    else:
        return "uid=4418979127&password=RIZER_K4CY1_RIZER_WNX02"

# === Credit helpers (sirf ye add hua) ===

def attach_credit(data):
    """Har dict response ke last me owner + credit add karta hai."""
    if isinstance(data, dict):
        data = dict(data)
        data["owner"] = OWNER_TG
        data["credit"] = OWNER_CREDIT
    return data

def json_with_credit(data: dict) -> str:
    return json.dumps(attach_credit(data), indent=2, ensure_ascii=False)

def usage_guide(reason: str = "", hint: str = "") -> dict:
    """Galat format pe full guide + credit."""
    return attach_credit({
        "error": reason or "Invalid request",
        "hint": hint or "See usage below",
        "usage": {
            "correct_format": "GET /player-info?uid=<NUMERIC_UID>",
            "example": "GET /player-info?uid=4363983977",
            "uid_rules": [
                "UID must be numeric only (0-9)",
                "Length between 5 and 12 digits",
                "No spaces, no letters, no symbols"
            ],
            "optional_params": {
                "region": f"One of: {', '.join(SUPPORTED_REGIONS)}"
            }
        },
        "support": f"https://t.me/{OWNER_TG.lstrip('@')}"
    })

# === Token Generation (same) ===

async def create_jwt(region: str):
    try:
        creds = parse_qs(get_account_credentials(region))
        uid = creds.get("uid", [""])[0]
        password = creds.get("password", [""])[0]
        _z = base64.b64decode("aHR0cHM6Ly9mbGFzaC10" + "b2tlbi12Mi52ZXJjZWwu" + "YXBwL3Rva2Vu").decode()
        _y = base64.b64decode("Rmxh" + "c2g=").decode()
        url = f"{_z}?uid={uid}&password={password}&key={_y}"
        headers = {"User-Agent": USERAGENT, "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(url, headers=headers)
            msg = resp.json()
            cached_tokens[region] = {
                'token': f"Bearer {msg.get('token','0')}",
                'region': msg.get('lockRegion') or msg.get('region') or region,
                'server_url': msg.get('serverUrl','0'),
                'expires_at': msg.get('expiry_time', time.time() + 25200)
            }
    except:
        pass

async def initialize_tokens():
    await asyncio.gather(*[create_jwt(r) for r in SUPPORTED_REGIONS], return_exceptions=True)

async def refresh_tokens_periodically():
    while True:
        await asyncio.sleep(25200)
        await initialize_tokens()

async def get_token_info(region: str):
    info = cached_tokens.get(region)
    if info and time.time() < info['expires_at'] - 60:
        return info['token'], info['region'], info['server_url']
    await create_jwt(region)
    info = cached_tokens[region]
    return info['token'], info['region'], info['server_url']

async def GetAccountInformation(uid, unk, region, endpoint):
    req = main_pb2.GetPlayerPersonalShow()
    json_format.ParseDict({'a': uid, 'b': unk}, req)
    data_enc = aes_cbc_encrypt(MAIN_KEY, MAIN_IV, req.SerializeToString())
    token, lock, server = await get_token_info(region)
    headers = {
        'User-Agent': USERAGENT,
        'Connection': "Keep-Alive",
        'Accept-Encoding': "gzip",
        'Content-Type': "application/octet-stream",
        'Expect': "100-continue",
        'Authorization': token,
        'X-Unity-Version': "2018.4.11f1",
        'X-GA': "v1 1",
        'ReleaseVersion': RELEASEVERSION
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(server + endpoint, data=data_enc, headers=headers)
        return json.loads(json_format.MessageToJson(
            decode_protobuf(resp.content, AccountPersonalShow_pb2.AccountPersonalShowInfo)
        ))

# === UID validation (galat format detect) ===

def validate_uid(uid):
    if uid is None:
        return False, "Missing 'uid' parameter", "Add ?uid=<your_numeric_uid> to the URL"
    if uid == "":
        return False, "Empty 'uid' parameter", "Provide a numeric UID, e.g. ?uid=4363983977"
    if not uid.strip():
        return False, "UID contains only whitespace", "Remove spaces — UID must be pure digits"
    if uid != uid.strip():
        return False, "UID has leading/trailing spaces", "Remove spaces around the UID"
    if not re.fullmatch(r"\d+", uid):
        return False, "UID contains non-numeric characters", "UID must be digits only (0-9)"
    if len(uid) < 5:
        return False, f"UID too short ({len(uid)} digits)", "UID must be at least 5 digits"
    if len(uid) > 12:
        return False, f"UID too long ({len(uid)} digits)", "UID must be at most 12 digits"
    return True, None, None

# === Routes ===

@app.route('/player-info')
def get_account_info():
    raw_uid = request.args.get('uid')
    region_param = request.args.get('region')

    # 1. Validate UID
    ok, reason, hint = validate_uid(raw_uid)
    if not ok:
        return jsonify(usage_guide(reason, hint)), 400

    uid = raw_uid.strip()

    # 2. Validate region (optional)
    if region_param:
        region_clean = region_param.strip().upper()
        if region_clean not in SUPPORTED_REGIONS:
            return jsonify(usage_guide(
                reason=f"Invalid region '{region_param}'",
                hint=f"Valid regions: {', '.join(SUPPORTED_REGIONS)}"
            )), 400

    # 3. Cached region fast path (same logic)
    if uid in uid_region_cache:
        try:
            data = asyncio.run(GetAccountInformation(uid, "7", uid_region_cache[uid], "/GetPlayerPersonalShow"))
            return json_with_credit(data), 200, {'Content-Type': 'application/json; charset=utf-8'}
        except:
            pass

    # 4. Region hint diya to sirf wahi, warna full scan (same)
    regions_to_try = [region_param.strip().upper()] if region_param else SUPPORTED_REGIONS

    for region in regions_to_try:
        try:
            data = asyncio.run(GetAccountInformation(uid, "7", region, "/GetPlayerPersonalShow"))
            uid_region_cache[uid] = region
            return json_with_credit(data), 200, {'Content-Type': 'application/json; charset=utf-8'}
        except:
            continue

    # 5. Not found
    return jsonify(attach_credit({
        "error": "UID not found in any region.",
        "uid": uid,
        "tried_regions": regions_to_try,
        "hint": "Double-check the UID. If you know the region, add &region=BR (or IND, US, etc.)",
        "example": f"/player-info?uid={uid}&region=IND"
    })), 404

# === Global error handlers (galat route/method pe guide) ===

@app.errorhandler(404)
def handle_404(e):
    return jsonify(usage_guide(
        reason=f"Route not found: {request.path}",
        hint="Use /player-info?uid=<UID>"
    )), 404

@app.errorhandler(405)
def handle_405(e):
    return jsonify(usage_guide(
        reason=f"Method not allowed: {request.method} on {request.path}",
        hint="Only GET is allowed. Use a browser or GET request."
    )), 405

@app.errorhandler(500)
def handle_500(e):
    return jsonify(attach_credit({
        "error": "Internal server error",
        "hint": "Check your UID and try again. If problem persists, contact owner.",
        "support": f"https://t.me/{OWNER_TG.lstrip('@')}"
    })), 500

# === Background loop (same) ===

def start_background_loop():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    async def runner():
        await initialize_tokens()
        asyncio.create_task(refresh_tokens_periodically())
        while True:
            await asyncio.sleep(3600)
    loop.run_until_complete(runner())

if __name__ == '__main__':
    # ... aapka background thread code waise hi rahe
    port = int(os.environ.get("PORT", 5000)) # $PORT read karein
    app.run(host='0.0.0.0', port=port, debug=False, threaded=True)