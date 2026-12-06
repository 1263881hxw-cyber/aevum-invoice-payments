#!/usr/bin/env python3
"""Render demo.mp4 (<=3 min, 1920x1080) from an evidence JSON.

Usage: python3 script/render_video.py [fork|aevum]
Cards are drawn with PIL (no browser, no real people, no account secrets);
ffmpeg assembles them with fades and a silent audio track.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1920, 1080
BG = (11, 16, 32)
PANEL = (18, 26, 51)
ACCENT = (59, 111, 224)
GREEN = (94, 234, 160)
TEXT = (232, 236, 246)
MUTED = (159, 176, 208)
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
F_TITLE = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 76)
F_SUB = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans.ttf", 36)
F_H = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 44)
F_BODY = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans.ttf", 34)
F_MONO = ImageFont.truetype(f"{FONT_DIR}/DejaVuSansMono.ttf", 27)
F_MONO_S = ImageFont.truetype(f"{FONT_DIR}/DejaVuSansMono.ttf", 23)
F_FOOT = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans.ttf", 24)


def card(idx):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ACCENT)
    d.text((90, H - 70), "Invoice Payments on Aevum · Aevum Builder Challenge #1", font=F_FOOT, fill=MUTED)
    d.text((W - 200, H - 70), f"{idx}", font=F_FOOT, fill=MUTED)
    return img, d


def wrap(d, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = f"{cur} {w}".strip()
        if d.textlength(t, font=font) <= max_w:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def bullets(d, items, x, y, font=F_BODY, lh=52, max_w=W - 260, color=TEXT, bullet="•  "):
    for it in items:
        for i, line in enumerate(wrap(d, it, font, max_w - 40)):
            d.text((x + (0 if i == 0 else 40), y), (bullet if i == 0 else "") + line, font=font, fill=color)
            y += lh
        y += 14
    return y


def mono_block(d, lines, x, y, lh=40, font=F_MONO_S):
    d.rounded_rectangle([x - 24, y - 18, W - 90, y + lh * len(lines) + 18], radius=14, fill=PANEL)
    for line in lines:
        d.text((x, y), line, font=font, fill=TEXT)
        y += lh
    return y


def short(h, n=18):
    return h[:n] + "…" + h[-8:] if len(h) > n + 9 else h


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "fork"
    ev = json.load(open(os.path.join(ROOT, f"evidence-{mode}.json")))
    steps = {s["step"]: s for s in ev["steps"]}
    chain_label = "Aevum testnet fork rehearsal (chain 440050)" if mode == "fork" else "Aevum testnet (chain 44005)"
    outdir = os.path.join(ROOT, "video-frames")
    os.makedirs(outdir, exist_ok=True)
    cards = []  # (path, seconds)

    def save(img, name, secs):
        p = os.path.join(outdir, name)
        img.save(p)
        cards.append((p, secs))

    # 1 title
    img, d = card(1)
    d.text((90, 300), "Invoice Payments", font=F_TITLE, fill=TEXT)
    d.text((90, 395), "on Aevum", font=F_TITLE, fill=ACCENT)
    d.text((90, 520), "tUSD8 settlement with on-chain receipts", font=F_SUB, fill=MUTED)
    d.text((90, 600), "A merchant issues an invoice. The customer pays the exact amount.", font=F_BODY, fill=TEXT)
    d.text((90, 650), "The PaymentReceipt event is the proof both sides verify.", font=F_BODY, fill=TEXT)
    if mode == "fork":
        d.text((90, 730), "Run shown: local fork rehearsal of Aevum testnet (chain 440050).", font=F_BODY, fill=MUTED)
        d.text((90, 780), "Live deployment pending faucet refill — see evidence.md.", font=F_BODY, fill=MUTED)
    save(img, "01-title.png", 7)

    # 2 problem
    img, d = card(2)
    d.text((90, 120), "The problem", font=F_H, fill=TEXT)
    bullets(d, [
        "Stablecoin invoices are reconciled by hand: transfers arrive with no reference, a cent short, or paid twice in two threads.",
        "Off-chain invoicing tools keep proof of payment in their own database — neither side holds a neutral receipt.",
        "Merchants need settlement that is exact, single-use, and verifiable by both parties from one source of truth.",
    ], 90, 240)
    save(img, "02-problem.png", 10)

    # 3 how it works
    img, d = card(3)
    d.text((90, 120), "How it works", font=F_H, fill=TEXT)
    bullets(d, [
        "1 · Merchant: createInvoice(payee, amount, referenceHash, dueAt) — reference stored as a hash, invoice is OPEN.",
        "2 · Customer: approve tUSD8, then payInvoice(id) — the exact amount moves straight to the payee.",
        "3 · Both: PaymentReceipt event + getReceipt(id) — payer, amount, reference, timestamp. One shared truth.",
        "Partial payment is impossible. Double payment and late payment revert. The contract never custodies funds.",
    ], 90, 240)
    save(img, "03-how.png", 13)

    # 4 run header
    img, d = card(4)
    d.text((90, 120), "Fork rehearsal run" if mode == "fork" else "Live testnet run", font=F_H, fill=TEXT)
    d.text((90, 200), chain_label, font=F_SUB, fill=MUTED)
    mono_block(d, [
        f"contract  {ev['contract']}",
        f"merchant  {ev['merchant']}",
        f"payer     {ev['payer']}",
        f"token     tUSD8 {ev['token']}",
        f"invoice   #1 · 2.5 tUSD8 · ref {ev['reference']}",
    ], 120, 300)
    save(img, "04-run.png", 8)

    # 5-8 steps
    step_cards = [
        ("deploy", "Step 1 · Deploy InvoicePayments", [
            f"tx     {steps['deploy']['tx']}",
            f"block  {steps['deploy']['block']}",
            f"bound to tUSD8 (6 decimals) on chain {ev['chain_id']}",
        ]),
        ("createInvoice", "Step 2 · Merchant issues invoice #1", [
            f"tx       {steps['createInvoice']['tx']}",
            f"amount   2.5 tUSD8 · payee = merchant",
            f"ref hash {ev['reference_hash']}",
            f"due      {datetime.fromtimestamp(ev['due_at'], timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        ]),
        ("approve", "Step 3 · Customer approves tUSD8", [
            f"tx     {steps['approve']['tx']}",
            "approve(InvoicePayments, 2.5 tUSD8) — exact-amount allowance",
        ]),
        ("payInvoice", "Step 4 · Customer pays in full", [
            f"tx     {steps['payInvoice']['tx']}",
            f"block  {steps['payInvoice']['block']}",
            "transferFrom payer → merchant · PaymentReceipt emitted",
        ]),
    ]
    for i, (key, title, lines) in enumerate(step_cards):
        img, d = card(5 + i)
        d.text((90, 120), title, font=F_H, fill=TEXT)
        mono_block(d, lines, 120, 260)
        save(img, f"0{5+i}-{key}.png", 8)

    # 9 receipt
    img, d = card(9)
    d.text((90, 120), "The receipt both sides read", font=F_H, fill=TEXT)
    d.rounded_rectangle([90, 210, 470, 290], radius=40, fill=(18, 63, 42))
    d.text((140, 228), "PAID", font=F_H, fill=GREEN)
    mono_block(d, [
        "getReceipt(1) →",
        f"  paid       true",
        f"  payer      {ev['payer']}",
        f"  payee      {ev['merchant']}",
        f"  amount     2.5 tUSD8",
        f"  ref hash   {ev['reference_hash']}",
        "balances   merchant 2.5 tUSD8 · payer 7.5 tUSD8 (of 10 fork-minted)" if mode == "fork"
        else "balances   merchant 2.5 tUSD8 · payer 7.5 tUSD8 (of 10)",
    ], 120, 350)
    save(img, "09-receipt.png", 12)

    # 10 safety
    img, d = card(10)
    d.text((90, 120), "Safety, tested", font=F_H, fill=TEXT)
    bullets(d, [
        "18 Foundry tests pass (incl. 256-run fuzz): lifecycle, events, exact-amount settlement.",
        "Reverts proven: double payment, expired invoice, insufficient allowance, insufficient balance, unknown id.",
        "Checks-effects-interactions: state written before the token pull — Paid can never precede payment.",
        "Shanghai-safe bytecode (no Cancun opcodes), legacy transactions, zero custody.",
    ], 90, 240)
    save(img, "10-safety.png", 12)

    # 11 close
    img, d = card(11)
    d.text((90, 300), "Invoice Payments on Aevum", font=F_TITLE, fill=TEXT)
    d.text((90, 420), "Exact tUSD8 settlement. One on-chain receipt. Both sides verify.", font=F_SUB, fill=MUTED)
    mono_block(d, [
        f"contract  {ev['contract']}" + ("  (fork rehearsal, chain 440050)" if mode == "fork" else ""),
        "status    live deployment pending faucet refill — see evidence.md" if mode == "fork"
        else "explorer  explorer-test.qday.info",
        "demo      web/index.html — read or pay any invoice",
    ], 120, 540)
    save(img, "11-close.png", 8)

    # assemble
    segs = []
    for i, (p, secs) in enumerate(cards):
        seg = os.path.join(outdir, f"seg{i:02d}.mp4")
        fade_out_start = max(secs - 0.5, 0)
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", p, "-t", str(secs), "-r", "30",
            "-vf", f"fade=t=in:st=0:d=0.4,fade=t=out:st={fade_out_start}:d=0.5,format=yuv420p",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", seg,
        ], check=True, capture_output=True)
        segs.append(seg)
    listf = os.path.join(outdir, "concat.txt")
    open(listf, "w").write("\n".join(f"file '{s}'" for s in segs))
    total = sum(s for _, s in cards)
    out = os.path.join(ROOT, "demo.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listf,
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-t", str(total), "-c:v", "copy", "-c:a", "aac", "-shortest", out,
    ], check=True, capture_output=True)
    print(f"demo.mp4 written: {total}s, {len(cards)} cards, mode={mode}")


if __name__ == "__main__":
    main()
