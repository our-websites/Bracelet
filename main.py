import yapper, os, sys, time, secrets, re
from pathlib import Path
from threading import Thread
from dotenv import load_dotenv
from yapper import telemetry
from flask_cors import CORS
from flask_sock import Sock
from flask import Flask, render_template, jsonify, request, send_file, redirect

load_dotenv()

class BraceletData:
    status = "offline",
    user = {},
    kv = {}

    def __init__(self, status, user, kv):
        self.status = status
        self.user = user
        self.kv = kv

MAIN_DIR = Path(__file__).parent
sys.path.insert(0, str(MAIN_DIR))

API_INFO = {"Members": 0, "Servers": {}}

Servers = {}

ws_subscribers = {}
ws_last_state = {}

KEY_REGEX = re.compile(r"^[a-zA-Z0-9_]{1,255}$")

VARS = {}

envs = {
    "YAPPER_BOT_TOKEN": True,
    "APPROVED_SERVERS": True, # These are comma separated servers that Bracelet is allowed to monitor users on.
    "BASE_URL": True,
    "API_BASE_URL": True,
    "INVITE_URL": True,
    "DEBUG": True,
    "SERVER_PORT": True,
    "KV": True,
    "CLOUDFLARE_API_TOKEN": False, # Required if you enable KV
    "CLOUDFLARE_DATABASE_ID": False, # Required if you enable KV
    "CLOUDFLARE_ACCOUNT_ID": False, # Required if you enable KV
    "TELEMETRY_KEY": False
}

checked_vars = []
for var in envs:
    var_data = os.environ.get(var, None)
    if not var_data or var_data == None:
        checked_vars.append(var)
    else:
        VARS[var] = var_data.strip()
        print(f"[Bracelet] LOADED {var} INTO THE ENVIRONMENT!")

if len(checked_vars) >= 1:
    MISSING = []
    for variable in checked_vars:
        if envs[variable] == True:
            print(f"[Bracelet] MISSING VARIABLE: {variable} IN .env")
            MISSING.append(variable)
        elif envs[variable] == False:
            print(f"[Bracelet] MISSING OPTIONAL VARIABLE: {variable} IN .env")
        else:
            print(f"Something Really Went Wrong When Checking For: {variable}")
    if len(MISSING) >= 1:
         sys.exit(1)

BASE_URL = VARS["BASE_URL"].strip()
BASE_URL_STRIPPED = BASE_URL.replace("http://", "")
BASE_URL_STRIPPED = BASE_URL_STRIPPED.replace("https://", "")
API_BASE_URL = VARS["API_BASE_URL"]
INVITE_URL = VARS["INVITE_URL"]
PORT = VARS["SERVER_PORT"]
APPROVED_SERVERS = {str(id) for id in VARS["APPROVED_SERVERS"].split(',')}
KV = True if VARS["KV"] == True or VARS["KV"].strip().lower() in ("true", "yes", "y", "on", "enabled") else False
DEBUG = True if VARS["DEBUG"] == True or str(VARS["DEBUG"].strip().lower()) in ("true", "yes", "y", "on", "enabled") else False
global kv_client

if KV == True:
    try:
        from cloudflare import Cloudflare
        KV_client = Cloudflare(api_token=os.environ.get("CLOUDFLARE_API_TOKEN")).d1.database
        KV_SQL = """
        CREATE TABLE IF NOT EXISTS bracelet_kv (
            UserID TEXT PRIMARY KEY,
            API_Key TEXT UNIQUE,
            kv_data TEXT NOT NULL DEFAULT '{}'
        );
        """
        KV_client.query(database_id=os.environ.get("CLOUDFLARE_DATABASE_ID"), account_id=os.environ.get("CLOUDFLARE_ACCOUNT_ID"), sql=KV_SQL)
    except Exception as e:
        KV = False
        if DEBUG == True:
            print("[Bracelet] Cloudflare either failed to import or your API token is invalid or not set, error:", e)

app = Flask(__name__, subdomain_matching=True, template_folder=MAIN_DIR / "templates", static_folder=MAIN_DIR / "static")

CORS(app)
websocket = Sock(app)


app.config["SERVER_NAME"] = BASE_URL_STRIPPED
app.json.sort_keys = False # Stops the JSON output from being sorted in abc order.

bot = yapper.Bot()
bot.is_ready = False

def GetUserServers(UserID):
    servers = []
    for server in bot.servers():
        for APPROVED_SERVER in APPROVED_SERVERS:
            if APPROVED_SERVER == str(server['id']):
                servers.append(server)
    user_servers = []
    for srv in servers:
        ServerMembers = bot.members(srv.get('id'))
        for member in ServerMembers:
            if str(member['id']) == str(UserID):
                user_servers.append(srv)
    return user_servers

def SyncServers():
    servers = []
    Servers = []
    for server in bot.servers():
        for APPROVED_SERVER in APPROVED_SERVERS:
            if APPROVED_SERVER == str(server['id']):
                servers.append(server)
            else:
                Servers.append(server)
    for srv in Servers:
        for asrv in servers:
            if str(asrv['id']) == str(srv['id']):
                Servers.pop(Servers.index(srv))
    if DEBUG == True:
        print(f"[Bracelet] There are {len(Servers)} {'Server' if len(Servers) == 1 else 'Servers'} that aren't approved.")
    return servers

def SyncMembers():
    try:
        API_INFO["Servers"] = SyncServers()
    except Exception as e:
        return f"Error Fetching Servers: {e}"
    if bot.is_ready:
        count = 0
        for srv in API_INFO["Servers"]:
            srv_data = bot.member_counts(srv.get('id'))
            if DEBUG == True:
                print(f"[Bracelet] {srv.get('name', 'Unknown Server')}: {srv_data.get('member_count', 0)} {'User' if srv_data.get('member_count', 0) == 1 else 'Users'} Monitored.")
            count += srv_data.get("member_count", 0)
            if KV == True and KV_client:
                for member in bot.members(srv.get('id')):
                    KV_client.query(
                        database_id=os.environ.get("CLOUDFLARE_DATABASE_ID"),
                        account_id=os.environ.get("CLOUDFLARE_ACCOUNT_ID"),
                        sql="INSERT OR IGNORE INTO bracelet_kv (UserID, kv_data) VALUES (?, '{}')",
                        params=[str(member['id'])]
                    )
        print(f"[Bracelet] Total Monitored Users: {count} {'User' if count == 1 else 'Users'}")
        print(f"[Bracelet] Total Monitored Servers: {len(API_INFO['Servers'])} {'Server' if len(API_INFO['Servers']) == 1 else 'Servers'}")
        return count
    else:
        if DEBUG == True:
            print("[Bracelet] No Servers Found? Maybe Yapin' Is Down Or You Configured Something Wrong, Or You Haven't Set An Approved Server?")
        return "No Servers Found? Maybe Yapin' Is Down Or You Configured Something Wrong, Or You Haven't Set An Approved Server?"
    return "Failed To Sync Members."

@app.after_request
def disable_api_cache(response):
    if request.path.startswith(("/v1/", "/api/")) or request.host.startswith("api."):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

@bot.on("ready")
def on_bot_start(bot_data):
    bot.is_ready = True
    API_INFO["Members"] = SyncMembers()
    try:
        bot.set_status("dnd", f"Checking The Presence Of {API_INFO['Members']} {'User' if API_INFO['Members'] == 1 else 'Users'} In {len(API_INFO['Servers'])} {'Server' if len(API_INFO['Servers']) == 1 else 'Servers'} Using Bracelet.")
    except Exception as e:
        if DEBUG == True:
            print(f"[Bracelet] Status Set Error: {e}")
        pass

@bot.on("member_join")
def Member_Join():
    API_INFO["Members"] = SyncMembers()

@bot.on("test")
def test_event():
    API_INFO["Members"] = SyncMembers()
    print(f"[Bracelet] Recieved Test Event! There Are Currently {API_INFO['Members']} {'User' if API_INFO['Members'] == 1 else 'Users'} In {len(API_INFO['Servers'])} {'Server' if len(API_INFO['Servers']) == 1 else 'Servers'} Being Monitored By Bracelet.")

@bot.on("member_leave")
def Member_Left():
    API_INFO["Members"] = SyncMembers()

def pretty_format(user_data: BraceletData):
    if user_data == None or not bot.is_ready:
        return None
    # Make a copy of the data so we don't modify the original data.
    data = app.json.loads(app.json.dumps(user_data))
    data['user_status'] = {}
    # Remove the avatar path and banner path keys from the JSON response as we give the full url paths.
    del data['user']['avatar_path']
    del data['user']['banner_path']
    del data['status']
    del data['user']['avatar_decoration']
    # Set "status" to "online" if the bot itself is being requested. (OUTDATED NOW THAT WE CAN GET THE BOT'S ACTUAL STATUS)
    #if str(bot.me['id']) == str(user_data['user']['id']):
    #    data['user_status']['status'] = "online"
    if user_data['status']['activity'] is not None:
        data['user_status']['activity'] = f"{user_data['status']['activity']['type']} {user_data['status']['activity']['name']}"
        data['user_status']['activity_since'] = user_data['status']['activity']['since']
    data['user_status']['status'] = user_data['status']['status']
    data['user_status']['status_since'] = user_data['status']['online_since']
    # (optional) Check if the user has KV data and add it to the table if there is KV data set.
    data['kv'] = bracelet_kv(user_data['user']['id'])
    for badge in user_data['user']['badges']:
        if badge == ('bot' or 'verified_bot'):
            data['user']['object'] = 'bot'
    if user_data['user']['avatar_path'] is not None:
        data['user']['avatar_url'] = f"https://files.yapper.website/avatars/{user_data['user']['avatar_path']}"
    else:
        data['user']['avatar_url'] = None
    if user_data['user']['avatar_decoration'] is not None:
        data['user']['avatar_decoration_url'] = user_data['user']['avatar_decoration']['url']
    else:
        data['user']['avatar_decoration_url'] = None
    if user_data['user']['banner_path'] is not None:
        data['user']['banner_url'] = f"https://files.yapper.website/banners/{user_data['user']['banner_path']}"
    else:
        data['user']['banner_url'] = None
    # Format the data into a simple JSON response.
    formatted_data = {"data": data, "success": True}
    if DEBUG == True:
        print("[Bracelet] Formatted Data:", formatted_data)
    # Return the formatted JSON data to bracelet_data() so it can return it back to the API or the command that triggered it.
    return formatted_data

def bracelet_data(UserID=None, Username=None):
    if not bot.is_ready:
        return None
    if DEBUG == True:
        print("[Bracelet] Searching For:", UserID or Username)
    if not (UserID or Username):
        return {"data": "No UserID or Username Provided.", "success": False}
    target_id = UserID if UserID else Username
    user_servers = GetUserServers(target_id)
    if not user_servers:
        return None
    Server = user_servers[0]
    if Username:
        info = pretty_format({"status": bot.get_presence(Server['id'], Username), "user": bot.user(Username), "kv": {}})
    elif UserID:
        info = pretty_format({"status": bot.get_presence(Server['id'], UserID), "user": bot.user(UserID), "kv": {}})
    else:
        info = {"data": "No Data Found Or Provided.", "success": False}
    return info

def bracelet_kv(UID):
    if KV == False:
        return {"error": "KV is not setup or enabled in this Bracelet Instance."}
    try:
        res = KV_client.query(
            database_id=os.environ.get("CLOUDFLARE_DATABASE_ID"),
            account_id=os.environ.get("CLOUDFLARE_ACCOUNT_ID"),
            sql="SELECT kv_data FROM bracelet_kv WHERE UserID = ?",
            params=[str(UID)]
        )
        rows = res.result[0].results if hasattr(res, "result") else res["result"][0]["results"]
        if not rows:
            return {}
        raw = rows[0].get("kv_data") if isinstance(rows[0], dict) else getattr(rows[0], "kv_data", "{}")
        parsed = app.json.loads(raw) if raw else {}
        return parsed if isinstance(parsed, dict) else {}
    except Exception as e:
        if DEBUG == True:
            print("[Bracelet] KV read error:", e)
        return {}

def save_kv(UID, kv_dict):
    KV_client.query(
        database_id=os.environ.get("CLOUDFLARE_DATABASE_ID"),
        account_id=os.environ.get("CLOUDFLARE_ACCOUNT_ID"),
        sql="INSERT INTO bracelet_kv (UserID, kv_data) VALUES (?, ?) ON CONFLICT(UserID) DO UPDATE SET kv_data = excluded.kv_data",
        params=[str(UID), app.json.dumps(kv_dict or {})]
    )
    if str(UID) in ws_subscribers:
        res = bracelet_data(UserID=str(UID))
        if res and res.get("success"):
            ws_last_state[str(UID)] = res["data"]
            payload = app.json.dumps({"op": 0, "t": "PRESENCE_UPDATE", "d": res["data"]})
            for client in list(ws_subscribers.get(str(UID), set())):
                try:
                    client.send(payload)
                except Exception:
                    ws_subscribers[str(UID)].discard(client)

@bot.command("bracelet", "Get The Bracelet Info Of A User", options=[{"name": "user", "type": "user", "required": False}])
def bracelet_command(msg):
    bot.typing(msg.channel_id)
    if DEBUG == True:
        print("[Bracelet] /bracelet command options:", msg.options)
    if msg.options == {}:
        msg.options['user'] = msg.author_id
    data = bracelet_data(UserID=msg.options['user'])
    data = data['data'] # We don't need to pass in the WHOLE JSON table, I will eventually make this an embed dw. (If I ever learn how to make a nice looking embed.) Feel free to open a PR adding a embed.
    msg.reply(data)

@bot.command("apikey", "Generate a Bracelet KV API key")
def generate_key(msg):
    if KV == False:
        return msg.ephemeral("KV is not setup or enabled on this Bracelet Instance.")
    uid = str(msg.author_id)
    new_key = f"br_{secrets.token_urlsafe(32)}"
    KV_client.query(
        database_id=os.environ.get("CLOUDFLARE_DATABASE_ID"),
        account_id=os.environ.get("CLOUDFLARE_ACCOUNT_ID"),
        sql="INSERT INTO bracelet_kv (UserID, API_Key, kv_data) VALUES (?, ?, '{}') ON CONFLICT(UserID) DO UPDATE SET API_Key = excluded.API_Key",
        params=[uid, new_key]
    )
    msg.ephemeral(f"Your Bracelet API key (keep this private!):\n`{new_key}`")

@bot.command("set", "Set a key-value pair in Bracelet KV", options=[
    {"name": "key", "type": "string", "required": True},
    {"name": "value", "type": "string", "required": True}
])
def set_kv(msg):
    if KV == False:
        return msg.ephemeral("KV is not setup or enabled on this Bracelet Instance.")
    uid = str(msg.author_id)
    key = str(msg.options.get("key", ""))
    val = str(msg.options.get("value", ""))
    if not KEY_REGEX.match(key):
        return msg.ephemeral("Keys can only contain letters, numbers, and underscores (max 255 chars).")
    if len(val) > 30000:
        return msg.ephemeral("Values can be 30,000 characters maximum.")
    current_kv = bracelet_kv(uid)
    if key not in current_kv and len(current_kv) >= 512:
        return msg.ephemeral("You have reached the maximum of 512 KV pairs.")
    current_kv[key] = val
    save_kv(uid, current_kv)
    msg.ephemeral(f"Set `{key}` to `{val}`")

@bot.command("get", "Get a value from Bracelet KV", options=[
    {"name": "key", "type": "string", "required": True}
])
def get_kv(msg):
    if KV == False:
        return msg.ephemeral("KV is not setup or enabled on this Bracelet Instance.")
    uid = str(msg.author_id)
    key = str(msg.options.get("key", ""))
    current_kv = bracelet_kv(uid)
    if key not in current_kv:
        return msg.ephemeral(f"Key `{key}` not found.")
    msg.ephemeral(f"`{key}`: `{current_kv[key]}`")

@bot.command("del", "Delete a key from Bracelet KV", options=[
    {"name": "key", "type": "string", "required": True}
])
def del_kv(msg):
    if KV == False:
        return msg.ephemeral("KV is not setup or enabled on this Bracelet Instance.")
    uid = str(msg.author_id)
    key = str(msg.options.get("key", ""))
    current_kv = bracelet_kv(uid)
    if key not in current_kv:
        return msg.ephemeral(f"Key `{key}` not found.")
    del current_kv[key]
    save_kv(uid, current_kv)
    msg.ephemeral(f"Deleted `{key}`.")
    
@app.route("/favicon.ico", methods=["GET"], subdomain="api")
@app.route("/favicon.ico", methods=["GET"])
def favicon():
    return redirect("https://our-websites.github.io/cdn.shapes.lol/bracelet/favicon.ico")

@app.route("/<nf>", methods=["GET"], subdomain="<subdomain>")
def nf_1(nf, subdomain):
    return not_found(subdomain)

@app.errorhandler(404)
def nf_2(nf2):
    return not_found(nf2)

def not_found(subdomain):
    if subdomain == "api":
        return redirect(API_BASE_URL)
    else:
        return redirect(BASE_URL) # Redirect to the main landing page as they're not on the API at all

@app.route("/", methods=["GET", "HEAD"])
def index():
    if API_BASE_URL == BASE_URL:
        return api_index()
    else:
        return render_template("bracelet.html", m=f"{API_INFO['Members']} {'User' if API_INFO['Members'] == 1 else 'Users'}", s=f"{len(API_INFO['Servers'])} {'Server' if len(API_INFO['Servers']) == 1 else 'Servers'}", url=BASE_URL, aurl=API_BASE_URL, year=time.gmtime().tm_year)
        #return redirect(API_BASE_URL) # Will be making a landing page at some point, for now it's just a redirect!

@app.route("/", methods=["GET", "HEAD"], subdomain="api")
def api_index():
    if request.method == "HEAD":
        return "", 200 # Allow People to HEAD the API to check it's status.
    API_RESPONSE = "This Bracelet Instance is Still Starting Up."
    if bot.is_ready:
        API_RESPONSE = {"info": "Bracelet provides Yapin presences as an API. Find out more here: https://github.com/our-websites/bracelet","yapin_invite": VARS["INVITE_URL"],"monitored_user_count": API_INFO["Members"]}
    return jsonify({"data": API_RESPONSE, "success": True})

@app.route("/v1/user/<Username>", methods=["GET"]) # For local testing + people who don't want to use subdomains or don't have access to use subdomains.
@app.route("/v1/user/<Username>", methods=["GET"], subdomain="api")
def bracelet_api_name(Username):
    if not bot.is_ready:
        return api_index()
    data = {"data": "An error occurred if you see this, or Bracelet isn't configured properly. Consider checking that you have a approved server set in your environment/.env!", "success": False}
    MemberData = None
    Users = None
    Username = str(Username).lower()
    if not (len(Username) >= 1 and len(Username) <= 32):
        return jsonify({"data": "Username must be between 1-32 characters long.", "success": False})
    for server in API_INFO['Servers']:
        Users = bot.search_members(server['id'], Username, server['member_count'])
        if Users == None or len(Users) == 0:
            continue
    if Users == None:
        return jsonify(data)
    try:
        if len(Users) >= 2:
            names = [u['username'] for u in Users]
            formatted_users = f"{', '.join(names[:-1])}, or {names[-1]}"
            return jsonify({"data": f"Please Search For Either {formatted_users} To See Their BraceletData", "success": True})
        if Users and Users[0]:
            MemberData = bracelet_data(Users[0]['id'])
    except Exception as e:
        if DEBUG == True:
            print(e)
        return jsonify(data)
    if not MemberData and len(API_INFO['Servers']) >= 1:
        data = {"error": {"code": "user_not_monitored", "message": f"{Username} is not being monitored by Bracelet"}, "success": False}
    elif MemberData and len(API_INFO['Servers']) >= 1:
        data = MemberData
    else:
        pass
    return jsonify(data)

@app.route("/v1/users/<UserID>", methods=["GET"]) # For local testing + people who don't want to use subdomains or don't have access to use subdomains.
@app.route("/v1/users/<UserID>", methods=["GET"], subdomain="api")
def bracelet_api_id(UserID):
    if not bot.is_ready:
        return api_index()
    data = {"data": "An error occurred if you see this, or Bracelet isn't configured properly. Consider checking that you have a approved server set in your environment/.env!", "success": False}
    MemberData = None
    for server in API_INFO['Servers']:
        ServerMembers = bot.members(server.get('id'))
        for member in ServerMembers:
            if str(member['id']) == str(UserID):
                MemberData = bracelet_data(UserID=UserID)
    if not MemberData and len(API_INFO['Servers']) >= 1:
        data = {"error": {"code": "user_not_monitored", "message": "User is not being monitored by Bracelet"}, "success": False}
    elif MemberData and len(API_INFO['Servers']) >= 1:
        data = MemberData
    else:
        pass
    return jsonify(data)

def check_kv_auth(UserID):
    if KV == False:
        return jsonify({"data": "KV is not setup or enabled in this Bracelet Instance.", "success": False}), 503
    token = request.headers.get("Authorization", "").strip()
    if not token:
        return jsonify({"data": "Missing Authorization header.", "success": False}), 401
    res = KV_client.query(
        database_id=os.environ.get("CLOUDFLARE_DATABASE_ID"),
        account_id=os.environ.get("CLOUDFLARE_ACCOUNT_ID"),
        sql="SELECT API_Key FROM bracelet_kv WHERE UserID = ?",
        params=[str(UserID)]
    )
    rows = res.result[0].results if hasattr(res, "result") else res["result"][0]["results"]
    stored_key = rows[0].get("API_Key") if rows and isinstance(rows[0], dict) else (getattr(rows[0], "API_Key", None) if rows else None)
    if not stored_key or not secrets.compare_digest(stored_key, token):
        return jsonify({"data": "Invalid API key.", "success": False}), 403
    return None

@app.route("/v1/users/<UserID>/kv/<Key>", methods=["PUT", "DELETE"])
@app.route("/v1/users/<UserID>/kv/<Key>", methods=["PUT", "DELETE"], subdomain="api")
def bracelet_kv_single(UserID, Key):
    auth_err = check_kv_auth(UserID)
    if auth_err:
        return auth_err
    if not KEY_REGEX.match(Key):
        return jsonify({"data": "Invalid key format.", "success": False}), 400
    current_kv = bracelet_kv(UserID)
    if request.method == "PUT":
        val = request.get_data(as_text=True)
        if len(val) > 30000:
            return jsonify({"data": "Values can be 30,000 characters maximum.", "success": False}), 400
        if Key not in current_kv and len(current_kv) >= 512:
            return jsonify({"data": "Maximum of 512 KV pairs reached.", "success": False}), 400
        current_kv[Key] = val
        save_kv(UserID, current_kv)
        return "", 204
    elif request.method == "DELETE":
        if Key in current_kv:
            del current_kv[Key]
            save_kv(UserID, current_kv)
        return "", 204

@app.route("/v1/users/<UserID>/kv", methods=["PATCH"])
@app.route("/v1/users/<UserID>/kv", methods=["PATCH"], subdomain="api")
def bracelet_kv_patch(UserID):
    auth_err = check_kv_auth(UserID)
    if auth_err:
        return auth_err
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"data": "Request body must be a JSON object.", "success": False}), 400
    current_kv = bracelet_kv(UserID)
    for k, v in body.items():
        if not KEY_REGEX.match(str(k)):
            return jsonify({"data": f"Invalid key: {k}", "success": False}), 400
        if isinstance(v, (dict, list)):
            return jsonify({"data": "Body must be a key-value object with a maximum depth of 1.", "success": False}), 400
        s_val = str(v)
        if len(s_val) > 30000:
            return jsonify({"data": f"Value for '{k}' exceeds 30,000 characters.", "success": False}), 400
        current_kv[str(k)] = s_val
    if len(current_kv) > 512:
        return jsonify({"data": "Maximum of 512 KV pairs reached.", "success": False}), 400
    save_kv(UserID, current_kv)
    return "", 204

@app.route("/<UserID>.<FileType>", methods=["GET"])
@app.route("/<UserID>.<FileType>", methods=["GET"], subdomain="api")
def bracelet_quicklink(UserID, FileType):
    if FileType.lower() not in {"png", "gif", "webp", "jpg", "jpeg"}:
        return jsonify({"data": "Invalid file type. Allowed: png, gif, webp, jpg, jpeg.", "success": False}), 400
    if not bot.is_ready:
        return api_index()
    res = bracelet_data(UserID=UserID)
    if not res or not res.get("success"):
        return jsonify({"error": {"code": "user_not_monitored", "message": "User is not being monitored by Bracelet"}, "success": False}), 404
    avatar_url = res["data"]["user"].get("avatar_url")
    if not avatar_url:
        return jsonify({"data": "User does not have an avatar set.", "success": False}), 404
    return redirect(avatar_url)

@app.route("/static/<file>", methods=["GET"])
def serve_static(file):
    try:
        return send_file(f"{MAIN_DIR / 'static'}/{file}")
    except Exception:
        return "File Not Found", 404

def handle_socket(ws):
    subscribed_ids = set()
    try:
        ws.send(app.json.dumps({"op": 1, "d": {"heartbeat_interval": 30000}}))

        while True:
            raw = ws.receive()
            if raw is None:
                break

            try:
                msg = app.json.loads(raw)
            except Exception:
                continue

            op = msg.get("op")
            d = msg.get("d", {})

            if op == 2:
                if not bot.is_ready:
                    ws.send(app.json.dumps({"op": 0, "t": "ERROR", "d": "This Bracelet Instance is Still Starting Up."}))
                    continue

                target_ids = []
                if "subscribe_to_id" in d:
                    target_ids = [str(d["subscribe_to_id"])]
                elif "subscribe_to_ids" in d and isinstance(d["subscribe_to_ids"], list):
                    target_ids = [str(uid) for uid in d["subscribe_to_ids"]]

                init_payload = {}
                for uid in target_ids:
                    user_servers = GetUserServers(uid)
                    if not user_servers:
                        continue

                    subscribed_ids.add(uid)
                    ws_subscribers.setdefault(uid, set()).add(ws)

                    res = bracelet_data(UserID=uid)
                    if res and res.get("success"):
                        ws_last_state[uid] = res["data"]
                        init_payload[uid] = res["data"]

                final_init = init_payload[target_ids[0]] if ("subscribe_to_id" in d and target_ids[0] in init_payload) else init_payload
                ws.send(app.json.dumps({"op": 0, "t": "INIT_STATE", "d": final_init}))

            # Op 3: Heartbeat
            elif op == 3:
                ws.send(app.json.dumps({"op": 4}))

    finally:
        for uid in subscribed_ids:
            if uid in ws_subscribers:
                ws_subscribers[uid].discard(ws)
                if not ws_subscribers[uid]:
                    del ws_subscribers[uid]
                    ws_last_state.pop(uid, None)

@websocket.route("/socket")
def bracelet_ws_main(ws):
    handle_socket(ws)

@websocket.route("/socket", subdomain="api")
def bracelet_ws_sub(ws):
    handle_socket(ws)

def ws_presence_watcher():
    while True:
        time.sleep(3) # 20 checks/min per server (well under the 120/min rate limit)
        if not bot.is_ready or not ws_subscribers:
            continue

        server_batches = {}
        for uid in list(ws_subscribers.keys()):
            if not ws_subscribers.get(uid):
                continue
            user_servers = GetUserServers(uid)
            if user_servers:
                srv_id = user_servers[0]["id"]
                server_batches.setdefault(srv_id, []).append(uid)

        for srv_id, uids in server_batches.items():
            for i in range(0, len(uids), 100):
                chunk = uids[i:i + 100]
                try:
                    batch_presences = bot.presences(srv_id, chunk)
                    presence_map = (
                        batch_presences if isinstance(batch_presences, dict)
                        else {str(p.get("user_id") or p.get("id")): p for p in batch_presences}
                    )

                    for uid in chunk:
                        raw_presence = presence_map.get(str(uid))
                        if not raw_presence:
                            continue

                        res = pretty_format({"status": raw_presence, "user": bot.user(uid), "kv": {}})
                        if not res or not res.get("success"):
                            continue

                        current_data = res["data"]
                        if ws_last_state.get(uid) != current_data:
                            ws_last_state[uid] = current_data
                            payload = app.json.dumps({"op": 0, "t": "PRESENCE_UPDATE", "d": current_data})

                            dead_sockets = set()
                            for client in list(ws_subscribers.get(uid, set())):
                                try:
                                    client.send(payload)
                                except Exception:
                                    dead_sockets.add(client)

                            for dead in dead_sockets:
                                ws_subscribers[uid].discard(dead)
                except Exception as e:
                    if DEBUG:
                        print(f"[Bracelet] Websocket batch watcher error on server {srv_id}: {e}")

def start_bot():
    bot.run()

def syncer():
    try:
        while True:
            time.sleep(120) # Sync every 2 minutes.
            API_INFO["Members"] = SyncMembers()
            if DEBUG == True:
                print(f"[Bracelet] Successfully Synced Members And Servers!")
            bot.set_status("dnd", f"Checking The Presence Of {API_INFO['Members']} {'User' if API_INFO['Members'] == 1 else 'Users'} In {len(API_INFO['Servers'])} {'Server' if len(API_INFO['Servers']) == 1 else 'Servers'} Using Bracelet.")
    except Exception:
        pass

Thread(target=syncer, daemon=True).start()
Thread(target=start_bot, daemon=True).start()
Thread(target=ws_presence_watcher, daemon=True).start()

if DEBUG == True:
    print(f"[Bracelet] Telemetry Preview: {telemetry.preview(bot)}")
telemetry.enable(bot, interval=300)
app.run(host="0.0.0.0", port=PORT, debug=False) # NEVER SET DEBUG TO TRUE, FLASK RUNS THE THREADS TWICE (NO CLUE WHY IT'S SOME SORT OF ISSUE/BUG)
