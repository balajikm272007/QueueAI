"""
QueueAI chatbot  (put this file in  ai/chatbot.py)

Hybrid design:
  1. Rule-based intents answer queue questions from the LIVE database
     (fast, free, works offline, can safely perform join/cancel actions).
  2. Anything it doesn't understand falls back to Claude (optional) which is
     given the live queue numbers as context, so it can't invent data.
"""
import os
import re
import time
from collections import defaultdict, deque
from datetime import datetime

from flask import jsonify, request, session, url_for

from ai.prediction import SERVICE_TIMES, predict_wait_time

SERVICE_ALIASES = {
    "General": ["general", "inquiry", "enquiry"],
    "Billing": ["billing", "bill", "payment", "payments", "invoice"],
    "Support": ["support", "technical", "tech"],
    "Consultation": ["consultation", "specialist", "consult", "appointment"],
}

MENU = [
    {"label": "My token", "message": "my token status"},
    {"label": "Join queue", "message": "join queue"},
    {"label": "Wait time", "message": "how long is the wait"},
    {"label": "Now serving", "message": "who is being served now"},
]


# ---------------------------------------------------------------- utilities
def R(text, buttons=None, link=None, refresh=False):
    """Standard reply object sent to the browser."""
    return {"reply": text, "buttons": buttons or [], "link": link, "refresh": refresh}


_hits = defaultdict(deque)


def rate_limited(key, limit=20, window=60):
    """Tiny in-memory limiter: 20 messages / minute / user (protects API cost)."""
    now = time.time()
    q = _hits[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


def find_service(text):
    for name, words in SERVICE_ALIASES.items():
        if any(re.search(rf"\b{re.escape(w)}\b", text) for w in words):
            return name
    return None


def mins(n):
    return "no wait" if n == 0 else f"≈{n} min"


def login_prompt():
    return R(
        "Please log in first so I can see your token.",
        link={"label": "Log in", "url": url_for("login")},
    )


# ------------------------------------------------------------ DB look-ups
def snapshot(conn):
    waiting = conn.execute("SELECT COUNT(*) FROM queue WHERE status='waiting'").fetchone()[0]
    row = conn.execute(
        "SELECT token_number FROM queue WHERE status='serving' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return waiting, (row["token_number"] if row else None)


def active_token(conn, uid):
    return conn.execute(
        "SELECT * FROM queue WHERE user_id=? AND status IN ('waiting','serving') "
        "ORDER BY id DESC LIMIT 1",
        (uid,),
    ).fetchone()


def people_ahead(conn, token):
    return conn.execute(
        "SELECT COUNT(*) FROM queue WHERE status='waiting' AND id < ?", (token["id"],)
    ).fetchone()[0]


# ---------------------------------------------------------------- actions
def do_join(conn, uid, service):
    if service not in SERVICE_TIMES:
        service = "General"
    if active_token(conn, uid):
        return R("You already have an active token. Say “my token” to see it.", MENU[:1])
    ahead, _ = snapshot(conn)
    last = conn.execute("SELECT MAX(token_number) FROM queue").fetchone()[0]
    nxt = (last or 100) + 1
    conn.execute(
        "INSERT INTO queue (user_id, token_number, service_type, status) VALUES (?,?,?, 'waiting')",
        (uid, nxt, service),
    )
    conn.commit()
    wait = predict_wait_time(ahead, service)
    return R(
        f"Done! Your {service} token is #{nxt}. There are {ahead} people ahead of you "
        f"({mins(wait)}).",
        MENU[:1], refresh=True,
    )


def do_cancel(conn, uid):
    tok = active_token(conn, uid)
    if not tok or tok["status"] != "waiting":
        return R("You have no waiting token to cancel.", MENU)
    conn.execute(
        "DELETE FROM queue WHERE id=? AND user_id=? AND status='waiting'", (tok["id"], uid)
    )
    conn.commit()
    return R(f"Token #{tok['token_number']} has been cancelled.", MENU[1:2], refresh=True)


# --------------------------------------------------------------- intents
def my_status(conn, uid):
    if not uid:
        return login_prompt()
    tok = active_token(conn, uid)
    if not tok:
        return R("You don't have an active token yet. Want to join the queue?",
                 [{"label": "Join queue", "message": "join queue"}])
    if tok["status"] == "serving":
        return R(f"Token #{tok['token_number']} is being served NOW. Please go to the counter.")
    ahead = people_ahead(conn, tok)
    wait = predict_wait_time(ahead, tok["service_type"])
    return R(
        f"Token #{tok['token_number']} ({tok['service_type']}): {ahead} people ahead, "
        f"estimated wait ≈ {wait} min.",
        [{"label": "Cancel my token", "message": "cancel my token"}],
    )


def join_intent(conn, uid, text):
    if not uid:
        return login_prompt()
    if active_token(conn, uid):
        return R("You already have an active token.", MENU[:1])
    svc = find_service(text)
    if svc:
        ahead, _ = snapshot(conn)
        return R(
            f"Join the {svc} queue? About {ahead} waiting now "
            f"({mins(predict_wait_time(ahead, svc))} for you).",
            [{"label": f"Yes, join {svc}", "message": f"__join:{svc}"},
             {"label": "No", "message": "no thanks"}],
        )
    return R("Which service do you need?",
             [{"label": f"{s} (~{m} min)", "message": f"join {s}"} for s, m in SERVICE_TIMES.items()])


def cancel_intent(conn, uid):
    if not uid:
        return login_prompt()
    tok = active_token(conn, uid)
    if not tok or tok["status"] != "waiting":
        return R("You have no waiting token to cancel.")
    return R(f"Cancel token #{tok['token_number']}? You will lose your place.",
             [{"label": "Yes, cancel it", "message": "__cancel"},
              {"label": "Keep it", "message": "no thanks"}])


def wait_intent(conn, uid, text):
    waiting, _ = snapshot(conn)
    tok = active_token(conn, uid) if uid else None
    if tok and tok["status"] == "waiting":
        return my_status(conn, uid)
    svc = find_service(text)
    if svc:
        return R(f"If you joined {svc} now: ≈ {predict_wait_time(waiting, svc)} min "
                 f"({waiting} waiting).")
    lines = [f"• {s}: ≈ {predict_wait_time(waiting, s)} min" for s in SERVICE_TIMES]
    return R(f"{waiting} people are waiting. If you joined now:\n" + "\n".join(lines))


def serving_intent(conn):
    waiting, serving = snapshot(conn)
    now = f"Now serving token #{serving}." if serving else "Nobody is being served right now."
    return R(f"{now} {waiting} waiting in line.")


def services_intent():
    lines = [f"• {s}: ~{m} min per person" for s, m in SERVICE_TIMES.items()]
    return R("Our services:\n" + "\n".join(lines))


def peak_intent():
    h = datetime.now().hour
    peak = (10 <= h <= 14) or (17 <= h <= 19)
    return R("Busiest times are 10 AM–2 PM and 5–7 PM (waits are ~25% longer). "
             + ("It's peak time now." if peak else "It's off-peak now, a good time to come."))


def llm_fallback(conn, uid, text, history):
    """Optional Claude fallback. Returns None if no key / package / any error."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        import anthropic
        waiting, serving = snapshot(conn)
        ctx = [f"People waiting: {waiting}",
               f"Now serving: {('#' + str(serving)) if serving else 'nobody'}",
               "Minutes per person: " + ", ".join(f"{s}={m}" for s, m in SERVICE_TIMES.items()),
               f"Current time: {datetime.now():%H:%M}; peak 10-14 and 17-19 (x1.25)"]
        tok = active_token(conn, uid) if uid else None
        if tok:
            ctx.append(f"User's token: #{tok['token_number']} ({tok['service_type']}, {tok['status']})")
        system = (
            "You are the QueueAI assistant inside a queue/token web app. Answer briefly "
            "(max 3 sentences), friendly, only about queues, tokens, services and waiting "
            "times. Use ONLY the facts below; never invent numbers. You cannot join or "
            "cancel tokens yourself: tell the user to say 'join queue' or 'cancel my token'.\n"
            "LIVE DATA:\n" + "\n".join(ctx)
        )
        client = anthropic.Anthropic(api_key=key)
        resp = client.messages.create(
            model=os.environ.get("QUEUEAI_MODEL", "claude-haiku-5-5"),
            max_tokens=300,
            system=system,
            messages=history + [{"role": "user", "content": text}],
        )
        return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip() or None
    except Exception as exc:  # never break the chat because of the AI service
        print("chatbot LLM error:", exc)
        return None


def handle(text, conn, uid, history):
    t = text.lower().strip()

    # confirmed actions (sent by buttons)
    if t.startswith("__join:"):
        return do_join(conn, uid, text.split(":", 1)[1]) if uid else login_prompt()
    if t == "__cancel":
        return do_cancel(conn, uid) if uid else login_prompt()

    if re.search(r"\b(cancel|leave|quit|remove)\b", t):
        return cancel_intent(conn, uid)
    if re.search(r"\b(my token|my position|my status|my turn|my number|where am i|my place)\b", t):
        return my_status(conn, uid)
    if re.search(r"\b(join|book|reserve|generate|new token|get a token)\b", t):
        return join_intent(conn, uid, t)
    if re.search(r"\b(now serving|being served|current token|who is next|serving)\b", t):
        return serving_intent(conn)
    if re.search(r"\b(wait|how long|estimate|eta|minutes)\b", t):
        return wait_intent(conn, uid, t)
    if re.search(r"\b(how many|queue length|crowd|busy|people waiting)\b", t):
        return serving_intent(conn)
    if re.search(r"\b(services?|categories|desks?|what can you)\b", t):
        return services_intent()
    if re.search(r"\b(peak|rush|busiest|best time|when should)\b", t):
        return peak_intent()
    if re.search(r"^(hi|hello|hey|good (morning|afternoon|evening))\b", t):
        name = session.get("user_name")
        return R(f"Hi{' ' + name if name else ''}! I'm the QueueAI assistant. How can I help?", MENU)
    if re.search(r"\b(thanks|thank you|thx)\b", t):
        return R("You're welcome! 😊")
    if re.search(r"^(no|no thanks|nope)$", t):
        return R("Okay! Anything else I can help with?", MENU)

    ai_text = llm_fallback(conn, uid, text, history)
    if ai_text:
        return R(ai_text, MENU)
    return R("I can help with your token, joining/cancelling, wait times and services. "
             "Try one of these:", MENU)


def clean_history(raw):
    """Accept only the last 8 well-formed user/assistant turns from the browser."""
    out = []
    for m in (raw or [])[-8:]:
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str):
            out.append({"role": m["role"], "content": m["content"][:500]})
    while out and out[0]["role"] != "user":   # Claude API needs the first turn to be 'user'
        out.pop(0)
    return out


# ------------------------------------------------------------ registration
def register_chatbot(app, get_db):
    @app.route("/api/chat", methods=["POST"])
    def api_chat():
        data = request.get_json(silent=True) or {}
        message = str(data.get("message", "")).strip()[:500]
        if not message:
            return jsonify(R("Please type a message.")), 400
        uid = session.get("user_id")
        if rate_limited(str(uid or request.remote_addr)):
            return jsonify(R("You're sending messages too fast. Try again in a minute.")), 429
        with get_db() as conn:
            return jsonify(handle(message, conn, uid, clean_history(data.get("history"))))
