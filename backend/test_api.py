"""Quick manual test of the API — run with the server up:  python test_api.py"""
import json
import time
import urllib.request

BASE = "http://localhost:8000"


def call(method, path, body=None, token=None):
    req = urllib.request.Request(BASE + path, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data) as res:
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


email = f"test{int(time.time())}@pocket.chat"   # fresh user each run
print("root:", call("GET", "/"))

s, r = call("POST", "/auth/register", {"email": email, "password": "secret123"})
print("register:", s, r)

s, r = call("POST", "/auth/login", {"email": email, "password": "secret123"})
print("login:", s, r)
token = r["access_token"]

print("login bad pw:", call("POST", "/auth/login", {"email": email, "password": "nope"}))

print("me:", call("GET", "/auth/me", token=token))
print("me no token:", call("GET", "/auth/me"))

print("send:", call("POST", "/messages", {"text": "hello backend"}, token=token))
print("get:", call("GET", "/messages", token=token))

print("logout:", call("POST", "/auth/logout", token=token))
print("me after logout:", call("GET", "/auth/me", token=token))
