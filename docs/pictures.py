#!/usr/bin/env python3
"""Draws the README's pictures into docs/images/: python3 docs/pictures.py   (needs Pillow, macOS and the fonts below)

The lines and the character positions are what claude/side.py and claude/statusline.py print for made-up sessions;
only the terminal is imitated. Run it again when the panel's or the status line's look changes. The app icons are
drawn as letters here: the real ones are read from the installed apps and are not this repository's to hand out.
"""
import base64, importlib.util, io, os, re, subprocess, sys, tempfile, time
from unittest.mock import patch
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
CLAUDE = os.path.join(HERE, "..", "claude")
OUT = os.path.join(HERE, "images")
CW, CH = 16, 35                                                # a cell of the author's Ghostty, in pixels
BACK, FORE = (40, 40, 40), (235, 219, 178)                     # Gruvbox Dark
FPS, SECONDS = 12, 4                                           # of sessions.gif

os.environ["TERM_PROGRAM"] = "ghostty"
spec = importlib.util.spec_from_file_location("side", os.path.join(CLAUDE, "side.py"))
side = importlib.util.module_from_spec(spec); spec.loader.exec_module(side)
sl, R = side.sl, side.R

FONTS = os.path.expanduser("~/Library/Fonts")
def font(name, size): return ImageFont.truetype(os.path.join(FONTS, name), size)
MONO = {b: font(f"CommitMonoNerdFontMono-{'Bold' if b else 'Regular'}.otf", 26) for b in (False, True)}
KOREAN = {b: font(f"D2KodingLigatureNerdFontMono-{'Bold' if b else 'Regular'}.ttf", 28) for b in (False, True)}
EMOJI = ImageFont.truetype("/System/Library/Fonts/Apple Color Emoji.ttc", 32)
CAPTION = ImageFont.truetype("/System/Library/Fonts/AppleSDGothicNeo.ttc", 24, index=6)    # bold


def rgb(n):
    if n >= 232: return (8 + 10 * (n - 232),) * 3
    if n < 16: return [BACK, (204, 36, 29), (152, 151, 26), (215, 153, 33), (69, 133, 136), (177, 98, 134), (104, 157, 106), FORE][n % 8]
    return tuple(0 if v == 0 else 55 + 40 * v for v in ((n - 16) // 36, (n - 16) // 6 % 6, (n - 16) % 6))


def text(lines, width, height=None):
    """The terminal's picture of `lines`, `width` columns wide."""
    im = Image.new("RGBA", (width * CW, (height or len(lines)) * CH), BACK + (255,))
    d = ImageDraw.Draw(im)
    for y, line in enumerate(lines):
        x, look = 0, dict(fg=FORE, bg=None, bold=False, under=False)
        top = y * CH
        line = re.sub(r"\033\]8;;[^\007]*\007", "", line)      # links
        for token in re.findall(r"\033\[[\d;]*m|.", line):
            if token[0] == "\033":
                p = [int(v or 0) for v in token[2:-1].split(";")]
                if p[0] == 0: look = dict(fg=FORE, bg=None, bold=False, under=False)
                elif p[0] in (38, 48): look["fg" if p[0] == 38 else "bg"] = rgb(p[2]) if p[1] == 5 else tuple(p[2:5])
                elif p[0] in (39, 49): look["fg" if p[0] == 39 else "bg"] = FORE if p[0] == 39 else None
                elif p[0] in (1, 22): look["bold"] = p[0] == 1
                elif p[0] in (4, 24): look["under"] = p[0] == 4
                continue
            wide, left = side.vlen(token), x * CW
            if look["bg"]: d.rectangle((left, top, left + wide * CW - 1, top + CH - 1), fill=look["bg"])
            if token in "":                        # a pill's round ends
                box = (left, top, left + 2 * CW, top + CH - 1) if token == "" else (left - CW, top, left + CW - 1, top + CH - 1)
                d.pieslice(box, *((90, 270) if token == "" else (270, 450)), fill=look["fg"])
            elif token == side.BAR: d.rectangle((left, top, left + 3, top + CH - 1), fill=look["fg"])
            elif token in "─━": d.rectangle((left, top + 16, left + CW - 1, top + (16 if token == "─" else 19)), fill=look["fg"])
            elif ord(token) >= 0x1F000 or token == side.WAIT_SIGN:
                glyph = Image.new("RGBA", (44, 44)); ImageDraw.Draw(glyph).text((2, 2), token, font=EMOJI, embedded_color=True)
                im.alpha_composite(glyph.resize((34, 34), Image.LANCZOS), (left, top + 1))
            elif token.strip():
                face = (KOREAN if wide == 2 else MONO)[look["bold"]]
                d.text((left + wide * CW / 2, top + 26), token, font=face, fill=look["fg"], anchor="ms")
            if look["under"]: d.line((left, top + 31, left + wide * CW - 1, top + 31), fill=look["fg"], width=2)
            x += wide
    return im


def letters(name):
    """In place of an app's icon: a rounded square with the tool's letters, with the margin side.py crops."""
    im = Image.new("RGBA", (512, 512)); d = ImageDraw.Draw(im)
    color, mark = ((204, 110, 78), "Cl") if name == "claude" else ((82, 96, 220), "Cx")
    d.rounded_rectangle((40, 44, 471, 475), 100, fill=color)
    d.text((256, 262), mark, font=font("CommitMonoNerdFontMono-Bold.otf", 300), fill="white", anchor="mm")
    out = io.BytesIO(); im.resize((side.APP_ICON_SIZE,) * 2, Image.LANCZOS).save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode("ascii")


@side.functools.cache
def picture(data): return Image.open(io.BytesIO(base64.b64decode(data))).convert("RGBA")


def characters(im, portraits, tick=0):
    """`im` with the pictures side.py places, as portrait_layer would at `tick`."""
    im = im.copy()
    for line, column, name, *size in sorted(portraits, key=lambda p: p[2] in side.APP_ICONS):
        cols, lines = size[:2] or (2, 1)
        if len(size) == 3:
            _, data, w, h, count, columns = side.motion_sheet(name, size[2])
            row, col = divmod(tick % count, columns)
            x, y = col * w, row * h
        elif name in side.APP_ICONS: data, (x, y, w, h) = side.icon_image(name), side.APP_ICON_CROP
        else: data, (x, y, w, h) = side.character_image(name), side.CHARACTER_CROPS.get(name) or (0, 0, *side.picture_size(name))
        box = (cols * CW, lines * CH if lines else round(cols * CW * h / w))
        im.alpha_composite(picture(data).crop((x, y, x + w, y + h)).resize(box, Image.LANCZOS), ((column - 1) * CW, line * CH))
    return im


def session(title, repo, state="done", codex=False, here=False):
    return dict(id=title, window="W", tab=title, title=title, dir=f"/demo/{repo}", repo=f"/demo/{repo}", is_codex=codex, is_here=here,
                mark=side.IDLE_MARK if state in ("done", "ask", "pick") else "⠿", is_waiting=state in ("ask", "pick"), is_choosing=state == "pick")


def ready(*sessions):
    """The sessions with their characters and motions, as side.py's main loop leaves them."""
    with tempfile.TemporaryDirectory() as folder, patch.object(side, "FEED_DIR", folder): side.give_critters(list(sessions))
    for s in sessions: s["motion"] = side.motion_state(s)
    return list(sessions)


def padded(im, by=24):
    out = Image.new("RGBA", (im.width + 2 * by, im.height + 2 * by), BACK + (255,)); out.alpha_composite(im, (by, by))
    return out


def captions(im, words, left, cell):
    """`im` under a band that says over each cell, from column `left`, what its session is doing."""
    out = Image.new("RGB", (im.width, im.height + 54), (29, 32, 33)); out.paste(im.convert("RGB"), (0, 54))
    d, face = ImageDraw.Draw(out), CAPTION
    for i, (word, color) in enumerate(words):
        d.text((24 + (left + (i + 0.5) * cell) * CW, 28), word, font=face, fill=rgb(color), anchor="mm")
    return out


def sessions_gif():
    """The grid alone, its characters moving: one session for each state, of both tools."""
    portraits, width = [], 64
    words = [("일하는 중", 172), ("허락 기다림", 167), ("선택 기다림", side.CHOICE_COLOR), ("일하는 중", 172), ("끝남", 245), ("끝남", 245)]
    rows = ready(session("결제 오류", "my-shop", "work", here=True), session("환불 화면", "my-shop", "ask"), session("배송 조회", "my-shop", "pick"),
                 session("주문 API", "my-shop", "work", codex=True), session("쿠폰 정리", "my-shop"), session("검색 속도", "my-shop", codex=True))
    still = text(side.grid(rows, width, 12, {}, 0, "환불 화면", portraits), width)
    frames = [captions(padded(characters(still, portraits, round(i * side.MOTION_FPS / FPS))), words, 3, (width - 3) // 6)
              for i in range(FPS * SECONDS)]
    few = frames[::FPS]                                        # one palette for all, from a frame of each second:
    sheet = Image.new("RGB", (few[0].width, few[0].height * len(few)))
    for i, frame in enumerate(few): sheet.paste(frame, (0, i * frame.height))
    flat = [c for _, c in sorted(sheet.getcolors(1 << 24), reverse=True)[:64]]               # the commonest colors as they are,
    rest = sheet.quantize(192, dither=Image.Dither.NONE).getpalette()[:192 * 3]              # the others rounded
    palette = Image.new("P", (1, 1)); palette.putpalette([v for c in flat for v in c] + rest)
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    frames[0].save(os.path.join(OUT, "sessions.gif"), save_all=True, append_images=frames[1:], duration=1000 // FPS, loop=0, optimize=True)


PRS = {"https://github.com/demo/my-shop/pull/128": dict(state="OPEN", ci="pass"),
       "https://github.com/demo/my-shop/pull/131": dict(state="OPEN", ci="pending"),
       "https://github.com/demo/my-shop/pull/125": dict(state="MERGED")}


def panel_png():
    """The whole panel beside Claude Code, and the one beside Codex."""
    now, width, height = time.time(), 34, 60
    here = dict(branch="fix/payment-error", ahead=0, behind=0, staged=0, mod=2, untr=0, conf=0, repo="my-shop", top="/demo/my-shop", rel=".")
    limits = dict(five_hour=dict(used_percentage=23, resets_at=now + 9300), seven_day=dict(used_percentage=61, resets_at=now + 190000))
    prs = [[url, int(url.rsplit("/", 1)[1])] for url in reversed(PRS)]
    claude = dict(model=dict(display_name="Opus 5.5"), effort=dict(level="high"), cwd="/demo/my-shop", rate_limits=limits,
                  context_window=dict(used_percentage=38), cost=dict(total_cost_usd=4.2, total_duration_ms=2_460_000, total_lines_added=214, total_lines_removed=87))
    codex = dict(model=dict(display_name="GPT-6.3-Astra"), effort=dict(level="high"), cwd="/demo/my-shop", in_out=(1_840_000, 21_000),
                 context_window=dict(used_percentage=22), cost=dict(total_duration_ms=1_120_000), rate_limits=dict(seven_day=limits["seven_day"] | dict(used_percentage=9)))
    made = ([[url, n] for url, n in prs], [["https://claude.ai/artifact/demo", "결제 흐름 정리"]], [["code-review", 2], ["done-check", 1]])
    agents = [dict(type="Explore", label="결제 호출 찾기", status="running"), dict(type="Plan", label="고칠 순서", status="completed")]
    feeds = (dict(sessionId="4f1c9a20-demo", title="결제 오류 고치기", at=now * 1000, agents=agents, tasks=[dict(label="npm test -- --watch", isRunning=True)]),
             dict(sessionId="01b7d3e8-demo", title="주문 API 속도 개선", at=now * 1000, app="codex", status=codex, prs=prs[1:2], skills=[["plan", 1]],
                  agents=[dict(type="review", label="gpt-5.5", status="running")]))
    shots = []
    for feed in feeds:
        ours = feed.get("app") == "codex"
        a = session("결제 오류", "my-shop", "work", here=not ours); b = session("주문 API", "my-shop", "work", codex=True, here=ours)
        rest = [session("환불 화면", "my-shop", "ask"), session("글 다듬기", "my-blog"), session("배포 점검", "my-blog", codex=True)]
        rows = ready(a, b, *rest)
        rows = ([b, a] if ours else [a, b]) + rest
        portraits = []
        with (patch.object(side, "account_email", return_value="me@example.com"), patch.object(side, "read_status", return_value=(claude, now)),
              patch.object(sl, "git_info", return_value=here), patch.object(sl, "session_outputs", return_value=made),
              patch.object(sl, "pr_status", side_effect=PRS.get), patch.object(sl, "usage_windows", return_value={
                  "model:fable": dict(label="Fable", used_percentage=84, resets_at=now + 190000)})):
            lines = side.frame(feed, width, height, rows, {}, None, portraits)
        shots.append((lines, portraits))
    tall = max(len(lines) for lines, _ in shots)
    shots = [padded(characters(text(lines, width, tall), portraits, 5)) for lines, portraits in shots]
    out = Image.new("RGBA", (sum(s.width for s in shots) + 60, shots[0].height))      # the gap is the page's own color
    for i, shot in enumerate(shots): out.paste(shot, (i * (shot.width + 60), 0))
    out.save(os.path.join(OUT, "panel.png"), optimize=True)


def statusline_png():
    """The three lines under the prompt, by statusline.py itself."""
    now = time.time()
    data = dict(session_id="4f1c9a20-demo", cwd="/demo/my-shop", model=dict(display_name="Opus 5.5"), effort=dict(level="high"),
                context_window=dict(used_percentage=38), cost=dict(total_cost_usd=4.2, total_duration_ms=2_460_000),
                rate_limits=dict(five_hour=dict(used_percentage=23, resets_at=now + 9300), seven_day=dict(used_percentage=61, resets_at=now + 190000)))
    git = dict(branch="fix/payment-error", ahead=0, behind=0, staged=0, mod=2, untr=0, conf=0, repo="my-shop", top="/demo/my-shop", rel=".")
    printed = io.StringIO()
    width = 108
    with (patch.object(sl, "git_info", return_value=git), patch.object(sl, "session_title", return_value="결제 오류 고치기"), patch.object(sl, "save_status"),
          patch.object(sl, "session_outputs", return_value=([[u, int(u.rsplit("/", 1)[1])] for u in reversed(PRS)], [["https://claude.ai/artifact/demo", "결제 흐름 정리"]], [])),
          patch.object(sl, "pr_status", side_effect=PRS.get), patch.object(sl, "term_width", return_value=width), patch.dict(os.environ, ORCA_PANE_KEY=""),
          patch.object(sl, "usage_windows", return_value={"model:fable": dict(label="Fable", used_percentage=84, resets_at=now + 190000)}),
          patch.object(sys, "stdin", io.StringIO(sl.json.dumps(data))), patch.object(sys, "stdout", printed)):
        sl.main()
    lines = [line for line in printed.getvalue().split("\n") if sl.ANSI.sub("", line).strip("⠀ ")]
    padded(text(lines, width)).convert("RGB").save(os.path.join(OUT, "statusline.png"), optimize=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    side.cell_pixels, side.icon_image = (lambda: (CW, CH)), side.functools.cache(letters)
    for make in (sessions_gif, panel_png, statusline_png): make()
    print(subprocess.run(["ls", "-l", OUT], capture_output=True, text=True).stdout)
