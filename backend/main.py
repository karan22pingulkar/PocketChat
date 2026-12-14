from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from datetime import datetime, timezone
import hashlib
import secrets
import os

app = FastAPI()

# CORS: browsers block requests from a different origin by default.
# our React app runs on :5173 and calls :8000 -> that's cross-origin,
# so we must explicitly allow it or every frontend call fails.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# serve uploaded files at /uploads/<filename> so the frontend can preview/download them
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# fake in-memory "database" for learning — resets every restart.
# next step: these become real PostgreSQL tables.
users = []      # [{"email": ..., "password_hash": ...}]
tokens = {}     # {token_string: email}
messages = []   # [{"id", "email", "text", "createdAt", "status", "attachment"}]


# ---- pydantic models: the shape of incoming JSON (auto-validated) ----
class AuthBody(BaseModel):
    email: str
    password: str


class MessageBody(BaseModel):
    text: str


# ---- helpers ----
def hash_password(password: str) -> str:
    # one-way scramble — we never store the real password
    return hashlib.sha256(password.encode()).hexdigest()


def current_user(authorization: str | None) -> str:
    # every protected route calls this: token in header -> email out
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not logged in")
    token = authorization.removeprefix("Bearer ")
    if token not in tokens:
        raise HTTPException(status_code=401, detail="Invalid token")
    return tokens[token]


def make_token(email: str) -> dict:
    token = secrets.token_hex(16)
    tokens[token] = email
    return {"access_token": token}


# ---- routes ----
@app.get("/")
def home():
    return {"message": "PocketChat backend is running"}


@app.post("/auth/register")
def register(body: AuthBody):
    for user in users:
        if user["email"] == body.email:
            raise HTTPException(status_code=400, detail="Email already registered")
    users.append({"email": body.email, "password_hash": hash_password(body.password)})
    return make_token(body.email)


@app.post("/auth/login")
def login(body: AuthBody):
    for user in users:
        if user["email"] == body.email and user["password_hash"] == hash_password(body.password):
            return make_token(body.email)
    # same error for "no such user" and "wrong password" — don't reveal which
    raise HTTPException(status_code=401, detail="Invalid email or password")


@app.get("/auth/me")
def me(authorization: str = Header(default=None)):
    return {"email": current_user(authorization)}


@app.post("/auth/logout")
def logout(authorization: str = Header(default=None)):
    if authorization and authorization.startswith("Bearer "):
        tokens.pop(authorization.removeprefix("Bearer "), None)
    return {"message": "Logged out"}


@app.get("/messages")
def get_messages(authorization: str = Header(default=None)):
    email = current_user(authorization)
    # privacy rule #1: only ever return THIS user's messages
    return [strip_email(m) for m in messages if m["email"] == email]


@app.post("/messages")
def send_message(body: MessageBody, authorization: str = Header(default=None)):
    email = current_user(authorization)
    message = {
        "id": len(messages) + 1,
        "email": email,
        "text": body.text,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "isMine": True,
        "status": "sent",
    }
    messages.append(message)
    return strip_email(message)


@app.post("/messages/attachments")
async def upload_file(request: Request, file: UploadFile = File(...), authorization: str = Header(default=None)):
    email = current_user(authorization)
    # random prefix so two users uploading "photo.png" don't collide
    safe_name = f"{secrets.token_hex(8)}_{file.filename}"
    path = os.path.join(UPLOAD_DIR, safe_name)
    with open(path, "wb") as f:
        f.write(await file.read())
    message = {
        "id": len(messages) + 1,
        "email": email,
        "text": "",
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "isMine": True,
        "status": "sent",
        "attachment": {
            "id": len(messages) + 1,
            "fileName": file.filename,
            "fileUrl": f"{request.base_url}uploads/{safe_name}",
            "fileType": file.content_type or "",
        },
    }
    messages.append(message)
    return strip_email(message)


def strip_email(message: dict) -> dict:
    # messages store the owner email internally; never send it to the client
    return {k: v for k, v in message.items() if k != "email"}
