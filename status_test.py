import os, requests
from dotenv import load_dotenv
load_dotenv()

USER_ID = "44b82ed4-d03e-4dee-857c-14e03d3f688c"

server = {
    "id": "17c3e451-26ad-4443-9842-85b804e9519f"
}

URL = "https://api.yapper.website/rest/v1/rpc/who_online"

APIKEY = ""

HEADERS = {
    "accept": "*/*",
    "authorization": f"Bearer {str(os.environ.get("USER_API_KEY", APIKEY))}", # Needed to get status of users in your server with Bracelet.
    "content-profile": "public",
    "content-type": "application/json",
    "x-client-info": "supabase-js/2.117.3; runtime=web",
    "origin": "https://www.yapin.gg",
    "referer": "https://www.yapin.gg/",
}

def who_online(server_id, extra=None, since=None):
    """
    Calls who_online with only the public anon apikey, no user session.
    Tells you whether the RPC is reachable/readable without authentication.
    """
    body = {"sid": server_id, "extra": list(extra or []), "since": since}
    r = requests.post(URL, headers=HEADERS, json=body, timeout=15)
    print(r.status_code)
    r = r.json()
    print(f"Response: {r}")
    if extra:
        rows = r["rows"]
        print(f"Rows returned: {len(rows)}")
        if not rows:
            print("No rows returned, maybe the server_id, or the specific user ID is invalid.")
            return r
        for sub_rows in rows:
            print(f"Row: {sub_rows}")
            for row in sub_rows:
                print(f"Sub-row: {str(row)}", f"Extra: {str(extra[0])}")
                if str(row).strip() == str(extra[0]).strip():
                    print(f"Found matching row: {row}")
                    return sub_rows.index(row)
                else:
                    print(f"No match for row: {row}")
                    continue
        return rows
    return r

online_users = who_online(server['id'], extra=[str(USER_ID)])
print(online_users)  # This will print the current status of the user with USER_ID in the specified server.