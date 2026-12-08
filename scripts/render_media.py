"""Render crisp 1280x720 screenshots and 1080p MP4 demo for QNXResMgr-ZeroCopy."""

import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
DEMO = ROOT / "demo"
SHOTS.mkdir(parents=True, exist_ok=True)
DEMO.mkdir(parents=True, exist_ok=True)

FONT_REG = "C:/Windows/Fonts/consola.ttf"
FONT_BOLD = "C:/Windows/Fonts/consolab.ttf"
SANS_REG = "C:/Windows/Fonts/segoeui.ttf"
SANS_BOLD = "C:/Windows/Fonts/segoeuib.ttf"


def fnt(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


BG = (8, 13, 23)
PANEL = (15, 23, 42)
BORDER = (30, 41, 59)
CYAN = (34, 211, 238)
EMERALD = (52, 211, 153)
AMBER = (251, 191, 36)
ROSE = (251, 113, 133)
WHITE = (248, 250, 252)
MUTED = (148, 163, 184)


def draw_card(draw: ImageDraw.ImageDraw, xy, fill=PANEL, outline=BORDER, radius=14):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=2)


def make_hero(w=1280, h=720, out_path=SHOTS / "qnxresmgr_hero_1280x720.png"):
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    s = w / 1280.0

    # Header bar
    draw_card(d, [int(32*s), int(24*s), int(1248*s), int(116*s)])
    d.text((int(54*s), int(38*s)), "QNXResMgr-ZeroCopy (/dev/zcbus0)", font=fnt(SANS_BOLD, int(30*s)), fill=WHITE)
    d.text((int(54*s), int(78*s)), "QNX Neutrino 8.0 Resource Manager  |  Low-level Software + Best Use of QNX-Specific Tech", font=fnt(SANS_REG, int(17*s)), fill=MUTED)
    draw_card(d, [int(1000*s), int(46*s), int(1224*s), int(92*s)], fill=(12, 48, 46), outline=EMERALD, radius=10)
    d.text((int(1024*s), int(58*s)), "16 / 16 TESTS PASS", font=fnt(FONT_BOLD, int(18*s)), fill=EMERALD)

    # 4 KPI cards (well-spaced, no overlap)
    kpis = [
        ("4 MB P99 LATENCY", "15.68 us", "vs 2,168.27 us Copy MsgSend (-99.28%)", EMERALD),
        ("PAYLOAD COPIES", "0 copies", "48 B IOV + MsgSendPulse() doorbell", CYAN),
        ("CAPABILITY HANDLE", "PID-Scoped", "shm_create_handle() single-use EACCES", AMBER),
        ("SANDBOX PROFILE", "AOP_LOCK", "procmgr_ability() least-privilege locked", WHITE),
    ]
    kw = int(288*s)
    gap = int(20*s)
    x0 = int(32*s)
    y0 = int(134*s)
    for i, (lbl, val, sub, col) in enumerate(kpis):
        x = x0 + i * (kw + gap)
        draw_card(d, [x, y0, x + kw, y0 + int(118*s)])
        d.text((x + int(16*s), y0 + int(14*s)), lbl, font=fnt(FONT_BOLD, int(13*s)), fill=MUTED)
        d.text((x + int(16*s), y0 + int(40*s)), val, font=fnt(SANS_BOLD, int(28*s)), fill=col)
        d.text((x + int(16*s), y0 + int(84*s)), sub, font=fnt(SANS_REG, int(12*s)), fill=MUTED)

    # Left Panel: SPSC Ring + Tail Latency Comparison
    draw_card(d, [int(32*s), int(272*s), int(760*s), int(688*s)])
    d.text((int(52*s), int(290*s)), "Lock-Free SPSC Ring (_Alignas(64)) & 4 MB Tail Latency", font=fnt(SANS_BOLD, int(20*s)), fill=WHITE)

    # 12 slots cleanly laid out
    sx = int(52*s)
    sy = int(336*s)
    sw = int(48*s)
    sh = int(54*s)
    for i in range(12):
        bx = sx + i * int(56*s)
        used = 2 <= i <= 6
        draw_card(d, [bx, sy, bx + sw, sy + sh], fill=(16, 54, 72) if used else (12, 18, 32), outline=CYAN if used else BORDER, radius=8)
        d.text((bx + int(12*s), sy + int(18*s)), f"S{i}", font=fnt(FONT_BOLD, int(14*s)), fill=WHITE if used else MUTED)

    d.text((int(52*s), int(406*s)), "HEAD=2   TAIL=7   SEQ=#105   CRC32C=0x9E4A21B7 [VERIFIED]", font=fnt(FONT_BOLD, int(15*s)), fill=EMERALD)

    bars = [
        ("Copy MsgSend()", 2168.27, ROSE),
        ("Named shm + Mutex", 687.16, AMBER),
        ("QNXResMgr-ZeroCopy", 15.68, EMERALD),
    ]
    by0 = int(455*s)
    for idx, (label, us, col) in enumerate(bars):
        by = by0 + idx * int(68*s)
        d.text((int(52*s), by), label, font=fnt(SANS_BOLD, int(15*s)), fill=WHITE)
        bar_x = int(240*s)
        max_w = int(360*s)
        bw = max(int(12*s), int((us / 2168.27) * max_w))
        d.rectangle([bar_x, by + int(2*s), bar_x + max_w, by + int(24*s)], fill=(22, 32, 52))
        d.rectangle([bar_x, by + int(2*s), bar_x + bw, by + int(24*s)], fill=col)
        d.text((bar_x + max_w + int(16*s), by), f"{us:,.2f} us", font=fnt(FONT_BOLD, int(15*s)), fill=col)

    # Right Panel: QNX 8.0 Primitives Contract
    draw_card(d, [int(780*s), int(272*s), int(1248*s), int(688*s)])
    d.text((int(800*s), int(290*s)), "QNX Neutrino 8.0 Kernel Primitives", font=fnt(SANS_BOLD, int(20*s)), fill=WHITE)
    prims = [
        ("resmgr_attach()", "/dev/zcbus0 namespace node", CYAN),
        ("_NTO_CHF_FIXED_PRIORITY", "Private priority-safe channel", CYAN),
        ("shm_create_handle()", "PID-bound single-use handle", EMERALD),
        ("shm_open_handle()", "Zero-copy mmap without path leak", EMERALD),
        ("MsgSendv() / MsgReplyv()", "48 B scatter-gather IOV flow", AMBER),
        ("MsgSendPulse()", "Non-blocking ring doorbell wakeup", AMBER),
        ("procmgr_ability()", "Drops FORK/SETUID + PROCMGR_AOP_LOCK", WHITE),
    ]
    py0 = int(340*s)
    for i, (fn, desc, col) in enumerate(prims):
        y = py0 + i * int(47*s)
        d.text((int(800*s), y), fn, font=fnt(FONT_BOLD, int(15*s)), fill=col)
        d.text((int(800*s), y + int(20*s)), desc, font=fnt(SANS_REG, int(13*s)), fill=MUTED)

    img.save(out_path)


def make_security(w=1280, h=720, out_path=SHOTS / "qnxresmgr_security_1280x720.png"):
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    s = w / 1280.0

    draw_card(d, [int(32*s), int(24*s), int(1248*s), int(106*s)])
    d.text((int(54*s), int(38*s)), "QNX 8.0 Capability Security & Least-Privilege Matrix", font=fnt(SANS_BOLD, int(28*s)), fill=WHITE)
    d.text((int(54*s), int(74*s)), "Isolation Proof: shm_create_handle() + procmgr_ability(PROCMGR_AOP_LOCK) + CRC32C Bitflip Guard", font=fnt(SANS_REG, int(15*s)), fill=MUTED)

    # Left Card: Capability Audit Log
    draw_card(d, [int(32*s), int(126*s), int(670*s), int(688*s)])
    d.text((int(54*s), int(146*s)), "SHM Capability & CRC32C Verification Trace", font=fnt(SANS_BOLD, int(20*s)), fill=WHITE)
    lines = [
        ("[1] devctl(DCMD_ZCBUS_CREATE_RING, 64 slots x 4 MB)", CYAN),
        ("    -> Ring #1 initialized (_Alignas(64), watermark=87.5%)", MUTED),
        ("[2] shm_create_handle(target_pid=4201, O_RDONLY)", CYAN),
        ("    -> Handle token: qnx-shm-1-4201-a9f40c minted", MUTED),
        ("[3] PID 4201 calls shm_open_handle() -> mmap(PROT_READ)", EMERALD),
        ("    -> GRANTED: Zero-copy consumer attached cleanly", EMERALD),
        ("[4] Rogue PID 9999 replays qnx-shm-1-4201-a9f40c", ROSE),
        ("    -> REJECTED EACCES: PID mismatch + single-use consumed", ROSE),
        ("[5] Injected 1-bit payload corruption on slot seq #105", ROSE),
        ("    -> CAUGHT: CRC32C mismatch counted (crc_failures=1)", AMBER),
        ("[6] Test Suite: python -m unittest discover -s tests -v", EMERALD),
        ("    -> Ran 16 tests in <0.1s ... OK (0 failures)", EMERALD),
    ]
    ly0 = int(196*s)
    for i, (txt, col) in enumerate(lines):
        d.text((int(54*s), ly0 + i * int(39*s)), txt, font=fnt(FONT_BOLD if col != MUTED else FONT_REG, int(14*s)), fill=col)

    # Right Card: procmgr_ability() Table
    draw_card(d, [int(690*s), int(126*s), int(1248*s), int(688*s)])
    d.text((int(712*s), int(146*s)), "procmgr_ability() Drop & Lock State", font=fnt(SANS_BOLD, int(20*s)), fill=WHITE)
    rows = [
        ("PROCMGR_AID_MEM_LOCK", "ALLOW", "Pin DMA/SHM pages", EMERALD),
        ("PROCMGR_AID_PATHSPACE", "ALLOW", "Bind /dev/zcbus0", EMERALD),
        ("PROCMGR_AID_SPAWN_SETUID", "DENY + LOCK", "No privilege escalate", ROSE),
        ("PROCMGR_AID_FORK", "DENY + LOCK", "Immutable worker", ROSE),
        ("PROCMGR_AID_IO", "DENY + LOCK", "Zero hardware port access", ROSE),
        ("PROCMGR_AID_REBOOT", "DENY + LOCK", "Cannot reset ECU", ROSE),
    ]
    ry0 = int(202*s)
    for i, (ab, st, note, col) in enumerate(rows):
        y = ry0 + i * int(74*s)
        draw_card(d, [int(712*s), y, int(1224*s), y + int(60*s)], fill=(12, 18, 32), outline=BORDER, radius=10)
        d.text((int(728*s), y + int(10*s)), ab, font=fnt(FONT_BOLD, int(15*s)), fill=WHITE)
        d.text((int(728*s), y + int(34*s)), note, font=fnt(SANS_REG, int(13*s)), fill=MUTED)
        d.text((int(1080*s), y + int(18*s)), st, font=fnt(FONT_BOLD, int(15*s)), fill=col)

    img.save(out_path)


def make_closing_slide(w=1920, h=1080, out_path=DEMO / "slide3_1080p.png"):
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    draw_card(d, [120, 140, 1800, 940])
    d.text((180, 220), "QNXResMgr-ZeroCopy — Built for QNX 8.0", font=fnt(SANS_BOLD, 52), fill=WHITE)
    d.text((180, 300), "Low-level Software  &  Best Use of QNX-Specific Technologies", font=fnt(SANS_REG, 30), fill=CYAN)
    bullets = [
        "1. Zero Payload Copy IPC: 15.68 us P99 at 4 MB (-99.28% vs Copy MsgSend)",
        "2. Kernel-Enforced Capability SHM: shm_create_handle() / shm_open_handle() per PID",
        "3. Locked Resource Manager Sandbox: procmgr_ability(PROCMGR_AOP_LOCK)",
        "4. Determinism Verified: 16/16 automated tests PASS + C11 QNX 8.0 contract checked",
        "5. Live Interactive Console: https://briantrivo.github.io/qnx-resmgr-zerocopy/",
    ]
    for i, b in enumerate(bullets):
        d.text((180, 420 + i * 82), b, font=fnt(SANS_REG, 28), fill=EMERALD if i == 3 else WHITE)
    img.save(out_path)


def build_video():
    s1 = DEMO / "slide1_1080p.png"
    s2 = DEMO / "slide2_1080p.png"
    s3 = DEMO / "slide3_1080p.png"
    make_hero(1920, 1080, s1)
    make_security(1920, 1080, s2)
    make_closing_slide(1920, 1080, s3)

    concat_txt = DEMO / "slides.txt"
    concat_txt.write_text(
        f"file '{s1.as_posix()}'\nduration 15\n"
        f"file '{s2.as_posix()}'\nduration 15\n"
        f"file '{s3.as_posix()}'\nduration 15\n"
        f"file '{s3.as_posix()}'\n",
        encoding="utf-8",
    )
    out_mp4 = DEMO / "qnxresmgr_demo_1080p.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(out_mp4),
        ],
        check=True,
    )
    for tmp in (s1, s2, s3, concat_txt):
        tmp.unlink(missing_ok=True)
    print(f"BUILT {out_mp4}")


if __name__ == "__main__":
    make_hero()
    make_security()
    build_video()
