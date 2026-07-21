"""
Smart email triage for Jarvis — filters noise, surfaces what matters to Master.
"""
import os
import re
import ssl
import imaplib
import email as email_module
from email.header import decode_header
from dotenv import load_dotenv

# Promotional / newsletter noise
NOISE_SENDER_PATTERNS = [
    r"noreply", r"no-reply", r"donotreply", r"newsletter", r"marketing",
    r"notifications@", r"notify@", r"promo@", r"deals@", r"offers@",
    r"mailer-daemon", r"bounce@", r"unsubscribe",
]
NOISE_SUBJECT_KEYWORDS = [
    "unsubscribe", "newsletter", "promotion", "promo", "sale", "discount",
    "offers", "deal of the day", "flash sale", "limited time", "verify your email",
    "confirm your subscription", "weekly digest", "daily digest", "your order has shipped",
]
IMPORTANT_SUBJECT_KEYWORDS = [
    "urgent", "important", "asap", "deadline", "payment", "invoice", "bill",
    "interview", "offer letter", "password reset", "security alert", "action required",
    "meeting", "calendar", "re:", "fwd:", "reply", "approval", "contract",
]
IMPORTANT_SENDER_HINTS = [
    "hr@", "careers@", "jobs@", "recruit", "university", "college", "bank",
    "paypal", "stripe", "github", "google", "microsoft", "linkedin",
]


def _decode_str(s):
    if not s:
        return ""
    if isinstance(s, bytes):
        return s.decode("utf-8", errors="ignore")
    parts = decode_header(s)
    result = []
    for part, enc in parts:
        if isinstance(part, bytes):
            result.append(part.decode(enc or "utf-8", errors="ignore"))
        else:
            result.append(str(part))
    return " ".join(result)


def _extract_body_preview(msg, limit=200):
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(
                part.get("Content-Disposition", "")
            ):
                payload = part.get_payload(decode=True)
                if payload:
                    body = payload.decode("utf-8", errors="ignore").strip()[:limit]
                    break
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            body = payload.decode("utf-8", errors="ignore").strip()[:limit]
    return body


def score_email(subject: str, sender: str, body: str = "", user_facts: dict = None) -> tuple:
    """
    Returns (score, tier, reason) where tier is 'important', 'normal', or 'noise'.
    Higher score = more important.
    """
    user_facts = user_facts or {}
    subj = (subject or "").lower()
    send = (sender or "").lower()
    body_l = (body or "").lower()
    combined = f"{subj} {send} {body_l}"

    score = 50  # baseline

    for pat in NOISE_SENDER_PATTERNS:
        if re.search(pat, send, re.I):
            score -= 35
            break

    for kw in NOISE_SUBJECT_KEYWORDS:
        if kw in subj:
            score -= 25
            break

    for kw in IMPORTANT_SUBJECT_KEYWORDS:
        if kw in subj or kw in body_l[:80]:
            score += 30
            break

    for hint in IMPORTANT_SENDER_HINTS:
        if hint in send:
            score += 20
            break

    # Boost if sender name matches user facts (work, project contacts)
    for key, val in user_facts.items():
        if val and isinstance(val, str) and len(val) > 2:
            if val.lower() in send or val.lower() in subj:
                score += 25

    # Personal reply threads
    if subj.startswith("re:") or subj.startswith("fwd:"):
        score += 15

    if score >= 70:
        tier, reason = "important", "priority message"
    elif score <= 25:
        tier, reason = "noise", "promotional or automated"
    else:
        tier, reason = "normal", "regular mail"

    return score, tier, reason


def fetch_and_triage_emails(count=20, important_only=True, unread_only=False, user_facts=None):
    """
    Fetches emails via IMAP, triages them, returns a friend-style summary string.
    """
    load_dotenv()
    email_addr = os.getenv("GMAIL_EMAIL", "").strip()
    app_pass = os.getenv("GMAIL_APP_PASSWORD", "").strip()

    if not email_addr or not app_pass:
        return None

    if user_facts is None:
        try:
            from memory.manager import load_long_term_memory
            user_facts = load_long_term_memory().get("user_facts", {})
        except Exception:
            user_facts = {}

    try:
        ctx = ssl.create_default_context()
        mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, ssl_context=ctx)
        mail.login(email_addr, app_pass)
        mail.select("INBOX")
        search_crit = "UNSEEN" if unread_only else "ALL"
        status, messages = mail.search(None, search_crit)
        if status != "OK":
            mail.logout()
            return "Master, inbox search mein kuch error aayi."

        email_ids = messages[0].split()
        if not email_ids:
            mail.logout()
            if unread_only:
                return "Master, inbox mein koi naya ya unread email nahi mila."
            return "Master, inbox bilkul khaali hai aaj."

        scan_count = min(len(email_ids), max(count, 25))
        latest_ids = email_ids[-scan_count:][::-1]

        parsed = []
        if latest_ids:
            try:
                id_bytes = b",".join(latest_ids)
                status, msg_data = mail.fetch(id_bytes, "(RFC822.HEADER)")
                if status == "OK" and msg_data:
                    # Parse the bulk response
                    header_map = {}
                    for part in msg_data:
                        if isinstance(part, tuple) and len(part) >= 2:
                            # part[0] contains the msg ID, e.g. b"2057 (RFC822.HEADER {1234})"
                            id_match = re.search(r'\b\d+\b', part[0].decode('utf-8', errors='ignore'))
                            if id_match:
                                m_id = id_match.group(0).encode('utf-8')
                                header_map[m_id] = part[1]
                    
                    # Process in the original order
                    for eid in latest_ids:
                        if eid in header_map:
                            try:
                                msg = email_module.message_from_bytes(header_map[eid])
                                subject = _decode_str(msg.get("Subject", "(No Subject)"))
                                sender = _decode_str(msg.get("From", "Unknown"))
                                date = _decode_str(msg.get("Date", ""))[:22]
                                
                                # Perform preliminary triage using subject and sender
                                sc, tier, reason = score_email(subject, sender, "", user_facts)
                                parsed.append({
                                    "id": eid,
                                    "subject": subject,
                                    "sender": sender,
                                    "date": date,
                                    "score": sc,
                                    "tier": tier,
                                    "reason": reason,
                                    "body": ""
                                })
                            except Exception:
                                continue
            except Exception as bulk_err:
                print(f"[EMAIL BULK FETCH ERROR] {bulk_err}, falling back to sequential.")
                # Fallback to sequential if bulk fetch fails
                for eid in latest_ids:
                    try:
                        status, msg_data = mail.fetch(eid, "(RFC822.HEADER)")
                        if status != "OK" or not msg_data or not msg_data[0]:
                            continue
                        msg = email_module.message_from_bytes(msg_data[0][1])
                        subject = _decode_str(msg.get("Subject", "(No Subject)"))
                        sender = _decode_str(msg.get("From", "Unknown"))
                        date = _decode_str(msg.get("Date", ""))[:22]
                        
                        sc, tier, reason = score_email(subject, sender, "", user_facts)
                        parsed.append({
                            "id": eid,
                            "subject": subject,
                            "sender": sender,
                            "date": date,
                            "score": sc,
                            "tier": tier,
                            "reason": reason,
                            "body": ""
                        })
                    except Exception:
                        continue

        important = [e for e in parsed if e["tier"] == "important"]
        normal = [e for e in parsed if e["tier"] == "normal"]
        noise = [e for e in parsed if e["tier"] == "noise"]
        noise_count = len(noise)

        if important_only:
            show = important[:5]
            if not show and normal:
                show = sorted(normal, key=lambda x: -x["score"])[:3]
        else:
            show = sorted(parsed, key=lambda x: -x["score"])[:count]

        # Fetch plain text body preview ONLY for the emails we will actually display
        for e in show:
            try:
                status, msg_data = mail.fetch(e["id"], "(BODY.PEEK[1])")
                if status == "OK" and msg_data and msg_data[0] and msg_data[0][1]:
                    # Quick clean decode
                    body_bytes = msg_data[0][1]
                    body_text = body_bytes.decode("utf-8", errors="ignore").strip()
                    # Strip headers or html if nested in plain part
                    body_clean = re.sub(r'\s+', ' ', body_text)[:120]
                    e["body"] = body_clean
                else:
                    e["body"] = ""
            except Exception:
                e["body"] = ""

        mail.logout()

        if not parsed:
            return "Master, koi email parse nahi ho paayi."

        if not show:
            return (
                f"Master, maine aapke latest {len(parsed)} mails scan kiye. "
                f"Koi urgent ya important mail nahi mili — sab mostly promotional ya automated lag rahe hain. "
                f"Chill karo, inbox safe hai!"
            )

        lines = []
        if important_only and important:
            lines.append(
                f"Suno Master, maine aapke inbox se {len(parsed)} recent mails scan kiye. "
                f"Important wale filter karke bata raha hoon — baaki {noise_count} promotional mails skip kar di."
            )
        elif important_only:
            lines.append(
                f"Master, {len(parsed)} mails dekhi. Koi super urgent nahi, par yeh normal wale worth knowing hain:"
            )
        else:
            lines.append(f"Master, yeh hain aapke latest {len(show)} emails:")

        for i, e in enumerate(show, 1):
            tier_tag = ""
            if e["tier"] == "important":
                tier_tag = " [Important]"
            sender_short = e["sender"].split("<")[0].strip() or e["sender"]
            preview = e["body"][:90].replace("\n", " ") if e["body"] else ""
            lines.append(
                f"\n{i}. {e['subject']}{tier_tag}\n"
                f"   {sender_short} se, {e['date']}\n"
                f"   {preview}..."
            )

        if important_only and noise_count > 0:
            lines.append(
                f"\nBaaki {noise_count} mails newsletter ya promo type ki hain — unhe skip kar diya taaki aapka time bache."
            )

        return "\n".join(lines)

    except Exception as e:
        print(f"[EMAIL BRAIN ERROR] {e}")
        return None
