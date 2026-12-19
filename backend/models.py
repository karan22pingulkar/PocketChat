# models.py — each class here is a TABLE; each property is a COLUMN.
from sqlalchemy import Column, Integer, String, LargeBinary, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, index=True)  # index = fast lookup by email
    password_hash = Column(String)                   # never the real password


class Token(Base):
    __tablename__ = "tokens"
    # one row per login. phone + pc logged in = 2 rows -> multi-device works naturally.
    token = Column(String, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))  # this token belongs to this user


class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)  # privacy: who owns it
    text = Column(String, default="")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # relationship = "join made easy": message.attachment gives you its attachment (or None)
    attachment = relationship("Attachment", uselist=False, back_populates="message")


class Attachment(Base):
    __tablename__ = "attachments"
    id = Column(Integer, primary_key=True)
    message_id = Column(Integer, ForeignKey("messages.id"))
    file_name = Column(String)
    file_type = Column(String)          # e.g. "image/png" — needed so browser renders it right
    file_data = Column(LargeBinary)     # the actual file bytes stored IN the database
    url_token = Column(String, unique=True, index=True)  # unguessable id used in download url
    message = relationship("Message", back_populates="attachment")
