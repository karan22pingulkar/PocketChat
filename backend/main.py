from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
import hashlib
import secrets
import os

from database import engine, get_db
from models import Base, User, Token, Message, Attachment

# creates the tables if they don't exist yet (runs once at startup)
Base.metadata.create_all(bind=engine)

app = FastAPI()

# CORS: browsers block cross-origin requests — allow our frontend origins.
# FRONTEND_URL env var gets set in deployment so the live site can call us too.
origins = ["http://localhost:5173", "http://localhost:5174"]
if os.environ.get("FRONTEND_URL"):
    origins.append(os.environ["FRONTEND_URL"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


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


def current_user(db: Session, authorization: str | None) -> User:
    # every protected route calls this: bearer token in -> the User row out
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not logged in")
    token = authorization.removeprefix("Bearer ")
    token_row = db.query(Token).filter(Token.token == token).first()
    if token_row is None:
        raise HTTPException(status_code=401, detail="Invalid token")
    return db.query(User).filter(User.id == token_row.user_id).first()


def make_token(db: Session, user: User) -> dict:
    # a new token row per login = each device keeps its own session
    t = Token(token=secrets.token_hex(16), user_id=user.id)
    db.add(t)
    db.commit()
    return {"access_token": t.token}


def message_json(m: Message, base_url: str) -> dict:
    # converts a Message row into exactly the shape our React app expects
    data = {
        "id": m.id,
        "text": m.text,
        "createdAt": m.created_at.isoformat(),
        "isMine": True,
        "status": "sent",
    }
    if m.attachment:
        a = m.attachment
        data["attachment"] = {
            "id": a.id,
            "fileName": a.file_name,
            "fileUrl": f"{base_url}files/{a.url_token}",
            "fileType": a.file_type,
        }
    return data


# ---- routes ----
@app.api_route("/", methods=["GET", "HEAD"])  # uptime monitors ping with HEAD, browsers use GET
def home():
    return {"message": "PocketChat backend is running"}


@app.post("/auth/register")
def register(body: AuthBody, db: Session = Depends(get_db)):
    # Depends(get_db) = FastAPI runs get_db() first and injects the session here
    exists = db.query(User).filter(User.email == body.email).first()
    if exists:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return make_token(db, user)


@app.post("/auth/login")
def login(body: AuthBody, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if user is None or user.password_hash != hash_password(body.password):
        # same error for "no such user" and "wrong password" — don't reveal which
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return make_token(db, user)


@app.get("/auth/me")
def me(authorization: str = Header(default=None), db: Session = Depends(get_db)):
    return {"email": current_user(db, authorization).email}


@app.post("/auth/logout")
def logout(authorization: str = Header(default=None), db: Session = Depends(get_db)):
    # deletes ONLY this device's token row — other sessions stay logged in
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ")
        db.query(Token).filter(Token.token == token).delete()
        db.commit()
    return {"message": "Logged out"}


@app.get("/messages")
def get_messages(request: Request, authorization: str = Header(default=None), db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    rows = db.query(Message).filter(Message.user_id == user.id).all()  # privacy: yours only
    return [message_json(m, str(request.base_url)) for m in rows]


@app.post("/messages")
def send_message(body: MessageBody, request: Request, authorization: str = Header(default=None), db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    m = Message(user_id=user.id, text=body.text)
    db.add(m)
    db.commit()
    db.refresh(m)   # reload so m.id / created_at get filled in by the DB
    return message_json(m, str(request.base_url))


@app.post("/messages/attachments")
async def upload_file(request: Request, file: UploadFile = File(...), authorization: str = Header(default=None), db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    m = Message(user_id=user.id, text="")
    db.add(m)
    db.commit()
    db.refresh(m)

    # file bytes go into the attachments table — survives restarts, unlike a folder
    a = Attachment(
        message_id=m.id,
        file_name=file.filename,
        file_type=file.content_type or "application/octet-stream",
        file_data=await file.read(),
        url_token=secrets.token_urlsafe(16),  # unguessable link for downloading
    )
    db.add(a)
    db.commit()
    db.refresh(m)
    return message_json(m, str(request.base_url))


@app.get("/files/{url_token}")
def serve_file(url_token: str, db: Session = Depends(get_db)):
    # anyone with this unguessable link can fetch the file (like a Drive "share link").
    # later, real S3/R2 signed urls replace this — the endpoint stays the same idea.
    a = db.query(Attachment).filter(Attachment.url_token == url_token).first()
    if a is None:
        raise HTTPException(status_code=404, detail="File not found")
    return Response(
        content=a.file_data,
        media_type=a.file_type,
        headers={"Content-Disposition": f'inline; filename="{a.file_name}"'},
    )
