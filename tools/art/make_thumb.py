import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

SP = sys.argv[1]
SHOT = sys.argv[2]          # full 1920x1080 screenshot
OUT = sys.argv[3]
F = SP + "/fonts/ui/resources/fonts/"
W, H = 1920, 1080

shot = Image.open(SHOT).convert("RGB").resize((W, H))

# Background: the same match, blurred and darkened, with a dark fade on the left for the text.
bg = shot.filter(ImageFilter.GaussianBlur(14))
bg = ImageEnhance.Brightness(bg).enhance(0.45)
fade = Image.new("L", (W, 1))
for x in range(W):
    fade.putpixel((x, 0), int(235 * max(0.0, 1 - x / (W * 0.62))))
fade = fade.resize((W, H))
bg = Image.composite(Image.new("RGB", (W, H), (12, 16, 24)), bg, fade)

# Panel from the screenshot (top right), scaled up.
s = W / 1920
PANEL_BOTTOM = int(sys.argv[4]) if len(sys.argv) > 4 else 500   # panel bottom edge in the screenshot
panel = shot.crop((int(1508 * s), int(72 * s), int(1908 * s), int(PANEL_BOTTOM * s)))
scale = min(1.85, 940 / panel.height)   # keep tall panels inside the image
panel = panel.resize((int(panel.width * scale), int(panel.height * scale)), Image.LANCZOS)
px, py = W - panel.width - 90, (H - panel.height) // 2

shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(shadow).rectangle((px + 18, py + 24, px + panel.width + 18, py + panel.height + 24), fill=(0, 0, 0, 190))
shadow = shadow.filter(ImageFilter.GaussianBlur(22))
canvas = bg.convert("RGBA")
canvas.alpha_composite(shadow)
canvas.paste(panel, (px, py))
d = ImageDraw.Draw(canvas)
d.rectangle((px - 3, py - 3, px + panel.width + 2, py + panel.height + 2), outline=(201, 162, 83), width=3)

# Text in the game's own fonts (Maiola for titles, Syntax Next for UI text).
title = ImageFont.truetype(F + "maiolaallcapsbold.otf", 100)
sub = ImageFont.truetype(F + "syntaxnextltpro-regular.otf", 40)
small = ImageFont.truetype(F + "syntaxnextltpro-bold.otf", 30)
gold, gold_dark, light = (232, 196, 108), (170, 128, 52), (226, 230, 238)


def gold_text(xy, text, font):
    # vertical gold gradient like the HUD titles
    bbox = d.textbbox(xy, text, font=font)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).text(xy, text, font=font, fill=255)
    grad = Image.new("RGB", (1, bbox[3] - bbox[1] + 1))
    for y in range(grad.height):
        t = y / max(1, grad.height - 1)
        grad.putpixel((0, y), tuple(int(gold[i] * (1 - t) + gold_dark[i] * t) for i in range(3)))
    grad = grad.resize((bbox[2] - bbox[0] + 1, grad.height))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.paste(grad, (bbox[0], bbox[1]))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((xy[0] + 4, xy[1] + 5), text, font=font, fill=(0, 0, 0, 200))
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4)))
    canvas.paste(layer, (0, 0), mask)


x0 = 120
gold_text((x0, 270), "BUILD ORDER", title)
gold_text((x0, 385), "TRAINER", title)
d.line((x0, 530, x0 + 540, 530), fill=gold_dark, width=3)
lines = ["Practice build orders in real games.",
         "Step by step, with live targets",
         "and your own times."]
for i, t in enumerate(lines):
    d.text((x0, 575 + i * 54), t, font=sub, fill=light)
d.text((x0, 790), "BUILDS FROM AOE4GUIDES.COM  ·  EVERY CIVILIZATION", font=small, fill=gold)

canvas.convert("RGB").save(OUT)
print("saved", OUT, canvas.size)
