import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Check, CheckCheck, Paperclip, Send, Smile } from "lucide-react";
import type { Chat, Message } from "./types";
import { getMessages, sendMessage as apiSendMessage, uploadFile } from "./api/messages";
import Sidebar from "./Sidebar";
import "./chat.css";

const chats: Chat[] = [
    { id: 1, name: "Saved Messages", preview: "Your private space", time: "", color: "#8a6ff5" },
    { id: 2, name: "Links", preview: "Save links to read later", time: "", color: "#5bbfa8" },
    { id: 3, name: "Files", preview: "Documents and images", time: "", color: "#f0a06e" },
];

// true if the message is just emoji(s), no text
function isEmojiOnly(text: string) {
    const trimmed = text.trim();
    return trimmed.length > 0 && trimmed.length <= 6 && /^[\p{Extended_Pictographic}\u200d\ufe0f\s]+$/u.test(trimmed);
}

// backend gives createdAt as an ISO date; we show a short clock time
function formatTime(iso: string) {
    return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export default function ChatPage() {
    const [activeChat, setActiveChat] = useState(1);
    const [messages, setMessages] = useState<Message[]>([]); // the real stream from the API
    const [text, setText] = useState("");
    const [showEmoji, setShowEmoji] = useState(false);
    const [mobileChatOpen, setMobileChatOpen] = useState(false);
    const [profilePic, setProfilePic] = useState<string | null>(() => localStorage.getItem("profilePic"));

    const bottomRef = useRef<HTMLDivElement>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const emojis = ["😀", "😂", "😍", "👍", "🔥", "🎉", "😭", "🙏"];

    // one message stream; each sidebar chat is a filtered VIEW of it.
    // saved = everything, links = texts containing a url, files = has attachment
    const links = messages.filter((m) => /https?:\/\//.test(m.text));
    const files = messages.filter((m) => m.attachment);
    const listFor = (chatId: number) => (chatId === 1 ? messages : chatId === 2 ? links : files);

    const view = listFor(activeChat);
    const activeChatData = chats.find((c) => c.id === activeChat);

    // sidebar preview + time show the latest message of each chat
    const sidebarChats = chats.map((c) => {
        const lastMsg = listFor(c.id).slice(-1)[0];
        return {
            ...c,
            preview: lastMsg
                ? lastMsg.attachment
                    ? "📎 " + lastMsg.attachment.fileName
                    : lastMsg.text
                : c.preview,
            time: lastMsg ? formatTime(lastMsg.createdAt) : c.time,
        };
    });

    // load your real messages once when the page opens
    useEffect(() => {
        getMessages()
            .then(setMessages)
            .catch((err) => console.error("could not load messages", err));
    }, []);

    // scroll to bottom whenever a new message is added
    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [view]);

    function updateStatus(messageId: number, status: Message["status"]) {
        setMessages((prev) => prev.map((m) => (m.id === messageId ? { ...m, status } : m)));
    }

    // whatsapp-style tick simulation until we have real delivery state
    function simulateTicks(messageId: number) {
        setTimeout(() => updateStatus(messageId, "delivered"), 700);
        setTimeout(() => updateStatus(messageId, "seen"), 1600);
    }

    async function sendMessage() {
        if (text.trim() === "") return;
        try {
            const msg = await apiSendMessage(text); // POST /messages -> saved in the db
            setMessages((prev) => [...prev, msg]);
            simulateTicks(msg.id);
            setText("");
            setShowEmoji(false);
        } catch (err) {
            console.error("send failed", err);
        }
    }

    function handleKeyDown(e: React.KeyboardEvent) {
        if (e.key === "Enter") {
            sendMessage();
        }
    }

    async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
        const file = e.target.files?.[0];
        if (!file) return;
        try {
            const msg = await uploadFile(file); // POST /messages/attachments -> saved in the db
            setMessages((prev) => [...prev, msg]);
            simulateTicks(msg.id);
        } catch (err) {
            console.error("upload failed", err);
        }
        e.target.value = ""; // reset so picking the same file twice still works
    }

    function handlePicSelect(file: File) {
        const reader = new FileReader();
        reader.onload = () => {
            const pic = reader.result as string;
            setProfilePic(pic);
            localStorage.setItem("profilePic", pic);
        };
        reader.readAsDataURL(file);
    }

    return (
        <div className={`page ${mobileChatOpen ? "chat-open" : ""}`}>
            <Sidebar
                chats={sidebarChats}
                activeId={activeChat}
                onSelect={(id) => {
                    setActiveChat(id);
                    setMobileChatOpen(true);
                }}
                profilePic={profilePic}
                onPicSelect={handlePicSelect}
            />

            <div className="chat-window">
                {/* header */}
                <div className="chat-header">
                    <button className="icon-btn back-btn" onClick={() => setMobileChatOpen(false)}>
                        <ArrowLeft size={20} />
                    </button>
                    <div className="avatar">
                        {profilePic ? <img src={profilePic} alt="profile" /> : activeChatData?.name[0]}
                    </div>
                    <div>
                        <div className="header-name">{activeChatData?.name}</div>
                        <div className="header-status">Only visible to you</div>
                    </div>
                </div>

                {/* messages */}
                <div className="messages">
                    <div className="date-divider"><span>Today</span></div>

                    {view.length === 0 && (
                        <div className="empty-chat">No messages yet. Say hi to yourself!</div>
                    )}

                    {view.map((msg) => (
                        <div key={msg.id} className={`msg-row ${msg.isMine ? "mine" : ""}`}>
                            <div className={`bubble ${msg.text && isEmojiOnly(msg.text) ? "big-emoji" : ""}`}>
                                {msg.attachment ? (
                                    msg.attachment.fileType.startsWith("image/") ? (
                                        <a href={msg.attachment.fileUrl} target="_blank" rel="noreferrer">
                                            <img
                                                className="msg-image"
                                                src={msg.attachment.fileUrl}
                                                alt={msg.attachment.fileName}
                                            />
                                        </a>
                                    ) : (
                                        <a
                                            className="attachment"
                                            href={msg.attachment.fileUrl}
                                            download={msg.attachment.fileName}
                                        >
                                            📎 {msg.attachment.fileName}
                                        </a>
                                    )
                                ) : (
                                    msg.text
                                )}
                                <div className="msg-time">
                                    {formatTime(msg.createdAt)}
                                    {msg.isMine &&
                                        (msg.status === "sent" ? (
                                            <Check size={13} className="tick" />
                                        ) : (
                                            <CheckCheck
                                                size={13}
                                                className={`tick ${msg.status === "seen" ? "seen" : ""}`}
                                            />
                                        ))}
                                </div>
                            </div>
                        </div>
                    ))}

                    <div ref={bottomRef} />
                </div>

                {/* composer */}
                <div className="composer">
                    <button className="icon-btn" onClick={() => setShowEmoji(!showEmoji)}>
                        <Smile size={20} />
                    </button>

                    {showEmoji && (
                        <div className="emoji-pop">
                            {emojis.map((e) => (
                                <button key={e} onClick={() => setText(text + e)}>
                                    {e}
                                </button>
                            ))}
                        </div>
                    )}

                    <button className="icon-btn" onClick={() => fileInputRef.current?.click()}>
                        <Paperclip size={20} />
                    </button>
                    <input
                        type="file"
                        ref={fileInputRef}
                        style={{ display: "none" }}
                        onChange={handleFileChange}
                    />
                    <input
                        className="composer-input"
                        placeholder="Type a message..."
                        value={text}
                        onChange={(e) => setText(e.target.value)}
                        onKeyDown={handleKeyDown}
                    />
                    <button className="send-btn" onClick={sendMessage}>
                        <Send size={18} />
                    </button>
                </div>
            </div>
        </div>
    );
}
