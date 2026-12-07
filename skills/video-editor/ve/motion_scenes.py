"""Scene data for the camera-free promo: turns one plan scene into the fields its HTML template needs."""
import html
from pathlib import Path
import re
import struct

STAGGER = 0.27            # seconds between notification banners (a new beat every quarter second)
TEXT_STOP = set("a an the and or of to in on at is it its for you your we our with be by this that are was as so".split())


def _rich(text: str) -> str:
    """Escape, then turn **word** into an accent-coloured <b>."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text))


def asset(base: Path, rel: str) -> str:
    """File URL of an image that sits next to the plan. A missing file is an error, not a blank picture."""
    path = (Path(base) / rel).resolve()
    if not path.is_file():
        raise ValueError(f"Missing image: {path}")
    return path.as_uri()


def content_words(text: str) -> set[str]:
    words = re.findall(r"[\w']+", (text or "").replace("*", " ").casefold())
    return {w for w in words if w not in TEXT_STOP and len(w) > 1}


def headline_text(scene: dict) -> str:
    return " ".join(str(scene.get(k, "")) for k in ("title", "sub"))


def text_layer_conflict(scene: dict) -> set[str]:
    """Words that the headline and the captions of one scene both show. Empty when the scene is fine."""
    if not scene.get("say") or not (scene.get("title") or scene.get("sub")):
        return set()
    return content_words(headline_text(scene)) & content_words(scene["say"])


def logo_size(path: Path, width: float = 200.0) -> tuple[float, float]:
    """Width and height of the logo once its width is set to `width` pixels."""
    try:
        if path.suffix.lower() == ".svg":
            box = re.search(r'viewBox="\s*[-\d.]+[ ,]+[-\d.]+[ ,]+([\d.]+)[ ,]+([\d.]+)', path.read_text(encoding="utf-8"))
            if box:
                return width, width * float(box[2]) / float(box[1])
        elif path.suffix.lower() == ".png":
            w, h = struct.unpack(">II", path.read_bytes()[16:24])
            return width, width * h / w
    except (OSError, ValueError):
        pass
    return width, width


def _clock_swap(start: str, seconds: float, every: float = 1.1, minutes: int = 6) -> str:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", start)
    if not m:
        return f"0:{start}"
    h, mi = int(m[1]), int(m[2])
    out, t, n = [], 0.0, 0
    while t < seconds:
        total = h * 60 + mi + n * minutes
        out.append(f"{t:g}:{(total // 60 - 1) % 12 + 1}:{total % 60:02d}")
        t = round(t + every, 2); n += 1
    return "|".join(out)


def _thumb(base: Path, item: dict, fallback: str = "") -> str:
    if item.get("img"):
        return f'<img src="{asset(base, item["img"])}" alt="">'
    return fallback


def _banner(message: dict, at: float, i: int) -> str:
    who = message.get("from", "?")
    sfx = ' data-sfx="buzz"' if i % 2 == 0 else ' data-sfx="pop"'
    shake = ' data-shake="4"' if i % 3 == 0 else ""
    return (f'<div class="banner" data-in="stack" data-at="{at}"{sfx}{shake}><i>{html.escape(who[:1])}</i>'
            f'<div><b>{html.escape(who)}</b>{html.escape(message.get("text", ""))}</div><em>now</em></div>')


def hook_context(scene: dict, dur: float, group: tuple[float, float]) -> dict:
    ctx = {"kb0": group[0], "kb1": group[1], "clock": scene.get("clock", "12:00"),
           "clock_swap": _clock_swap(scene.get("clock", "12:00"), dur)}
    count = int(scene.get("count", 47))
    ctx.update(count=count, count_from=max(0, int(count * 0.3)), count_dur=round(dur * 0.9, 2),
               unread_label=scene.get("unread_label", "unread messages"), title_at=1.2)
    if scene.get("variant") == "question":
        return ctx
    messages = scene.get("messages") or [{"from": "Customer", "text": "Hello?"}]
    rate = float(scene.get("rate", STAGGER))
    n = max(len(messages), int((dur + 0.5) / rate))
    ctx["banners"] = "".join(_banner(messages[i % len(messages)], round(-0.7 + i * rate, 2), i) for i in range(n))
    return ctx


def problem_context(scene: dict, dur: float, group: tuple[float, float]) -> dict:
    ctx = {"kb0": group[0], "kb1": group[1]}
    chips = scene.get("clocks") or []
    step = max(0.8, (dur - 0.4) / max(1, len(chips)))
    parts = []
    for i, label in enumerate(chips):
        at = round(0.2 + i * step, 2)
        out = f' data-out="{round(at + step - 0.02, 2)}"' if i < len(chips) - 1 else ""
        parts.append(f'<div class="row" data-in="pop" data-at="{at}"{out} data-sfx="pop" style="top:120px">'
                     f'<span class="chipclock">🌙 {html.escape(label)}</span></div>')
    ctx["chips"] = "".join(parts)
    lines = scene.get("lines") or []
    ctx["bubbles"] = "".join(
        f'<div class="bubble them" data-in="slide-l" data-at="{round(0.3 + i * 0.6, 2)}" data-sfx="pop" data-shake="3" '
        f'style="left:24px;top:{210 + i * 100}px;font-size:26px">{html.escape(line)}</div>' for i, line in enumerate(lines))
    ctx["title_at"] = round(0.3 + len(lines) * 0.6 + 0.1, 2)
    ctx["title_y"] = min(560, 210 + len(lines) * 100 + 20)
    return ctx


def chat_html(base: Path, chat: list[dict], dur: float, prefill: int = 2) -> str:
    """Chat messages. The first ones are already there when the phone appears, the rest arrive one by one."""
    rest = max(1, len(chat) - prefill)
    step = min(1.1, max(0.6, (dur - 1.5) / rest))
    out = []
    for i, m in enumerate(chat):
        who = "us" if m.get("from") == "us" else "them"
        card = m.get("card")
        pre = i < prefill
        at = 0 if pre else round(0.9 + (i - prefill) * step, 2)
        typing = 0.5 if (who == "us" and not pre) else 0
        if card:
            body = (f'<img src="{asset(base, card["img"])}" alt=""><div><b>{html.escape(card.get("name", ""))}</b>'
                    f'<small>{html.escape(card.get("price", ""))}</small></div>')
            cls = f"msg {who} pcard"
        else:
            dots = '<span class="dots"><i></i><i></i><i></i></span>' if typing else ""
            body = f'{dots}<span class="txt">{html.escape(m.get("text", ""))}</span>'
            cls = f"msg {who}"
        kind = "cut" if pre else "pop"
        sfx = "" if pre else f' data-sfx="{"tick" if typing else "pop"}"'
        out.append(f'<div class="{cls}" data-in="{kind}" data-at="{at}" data-dur="0.3"'
                   f'{f" data-typing={typing}" if typing else ""}{sfx}>{body}</div>')
        if typing:   # the message lands with a pop after the typing dots
            out.append(f'<div data-in="cut" data-at="{round(at + typing, 2)}" data-sfx="pop" style="position:absolute;width:0;height:0"></div>')
    return "".join(out)


def phone_context(scene: dict, brand: dict, base: Path, dur: float) -> dict:
    contact = scene.get("contact") or brand.get("name", "")
    chips = []
    spots = [("left:6px;top:250px", "left", 1.7), ("right:6px;top:430px", "right", 2.8)]
    for i, chip in enumerate(scene.get("chips", [])[:2]):
        pos, kind, at = spots[i]
        chips.append(f'<div class="fc glass" data-in="{kind}" data-at="{at}" data-dur="0.4" data-sfx="pop" data-float="{i * 2}" style="{pos}">'
                     f'<i>{html.escape(chip.get("icon", "✨"))}</i><div><b>{html.escape(chip.get("name", ""))}</b>'
                     f'<small>{html.escape(chip.get("text", ""))}</small></div></div>')
    return {"contact": contact, "initial": html.escape(contact[:1]), "tilt": "-16,5,1.2,3",
            "chat": chat_html(base, scene.get("chat", []), dur, int(scene.get("prefill", 2))), "chips": "".join(chips)}


def cards_context(scene: dict, base: Path, dur: float) -> dict:
    cards = scene.get("cards", [])[:4]
    step = min(0.9, max(0.5, (dur - 1.0) / max(1, len(cards))))
    out = []
    for i, c in enumerate(cards):
        kind = "slide-l" if i % 2 == 0 else "slide-r"
        tile = _thumb(base, c, html.escape(c.get("icon", "✨")))
        out.append(f'<div class="wcard glass" data-in="{kind}" data-at="{round(0.35 + i * step, 2)}" data-dur="0.5" data-sfx="pop" '
                   f'data-float="{i * 1.7}" style="top:{190 + i * 150}px"><div class="tile">{tile}</div>'
                   f'<div><b>{html.escape(c.get("name", ""))}</b><span>{html.escape(c.get("text", ""))}</span></div></div>')
    return {"cards": "".join(out)}


def pay_context(scene: dict, base: Path, dur: float) -> dict:
    p = scene.get("product", {})
    amount = float(p.get("amount", 0))
    thumb = _thumb(base, p, '<span style="width:72px;height:72px;border-radius:18px;background:#dde6f5;display:inline-block"></span>')
    return {"thumb": thumb, "name": p.get("name", ""), "amount": amount, "amount_fmt": f"{amount:.2f}",
            "currency": p.get("currency", ""), "waiting": scene.get("waiting", "Waiting"), "paid": scene.get("paid", "Paid"),
            "link_text": scene.get("link_text", "Pay securely here"), "note": scene.get("note", "Receipt sent"),
            "flip_at": 1.4, "check_at": 1.7, "note_at": min(2.2, dur - 0.6)}


def confirm_context(scene: dict, base: Path, dur: float) -> dict:
    slots = scene.get("slots", [])
    pick = int(scene.get("pick", 1))
    out = []
    for i, s in enumerate(slots[:6]):
        out.append(f'<span class="slot" data-in="pop" data-at="{round(0.12 + i * 0.12, 2)}" data-dur="0.3" data-sfx="tick" '
                   f'{f"""data-pick="0.95" """ if i == pick else ""}style="position:static;opacity:0">{html.escape(s)}</span>')
    thumb = _thumb(base, scene.get("product", {}))
    return {"slots": "".join(out), "thumb": thumb, "heading": scene.get("heading", "Confirmed!"),
            "detail": scene.get("detail", ""), "note": scene.get("note", "Reminder sent"),
            "ok_at": 1.3, "check_at": 1.5, "note_at": min(2.2, dur - 0.5)}
