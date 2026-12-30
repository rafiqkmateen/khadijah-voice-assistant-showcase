"""Draws the placement picture for The City hookup on a 1333 by 633 still of Home."""
import sys

from PIL import Image, ImageDraw, ImageFont

src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
d = ImageDraw.Draw(im, "RGBA")
f = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 13)
fs = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 11)
GOLD = (255, 205, 60, 255)
# edge glow: the whole screen edge
for i in range(10):
    d.rectangle([i, i, im.width - 1 - i, im.height - 1 - i], outline=(120, 200, 255, 120 - i * 11))
d.text((520, 8), "1  EDGE GLOW: the whole screen edge", font=f, fill=GOLD)
# lights inside the pill, top right
d.ellipse([1262, 34, 1272, 44], fill=(255, 196, 60, 255))
d.ellipse([1279, 34, 1289, 44], fill=(80, 220, 140, 255))
d.text((1040, 2), "2  TWO LIGHTS (gold flash, listening)", font=f, fill=GOLD)
d.line([(1267, 18), (1267, 33)], fill=GOLD, width=2)
# MIC OFF on the line under her state
d.rectangle([1080, 71, 1240, 91], fill=(22, 26, 36, 255))
d.rounded_rectangle([1082, 73, 1142, 89], 4, fill=(200, 30, 50, 230))
d.text((1088, 74), "MIC OFF", font=fs, fill=(255, 255, 255, 255))
d.text((1148, 74), "· Haiku", font=fs, fill=(230, 230, 230, 255))
d.text((900, 100), "3  STATE WORD + MIC OFF / VOICE NOT READY",
       font=f, fill=GOLD)
d.text((900, 115), "    on the line under it, inside the pill", font=fs, fill=GOLD)
# event line under the pill
d.rounded_rectangle([1005, 134, 1305, 206], 10, fill=(10, 14, 22, 170), outline=GOLD, width=2)
rows = ["1706  You: open calendar", "1706  Calendar opened", "1705  Mic on", "1704  Tasks updated"]
for k, s in enumerate(rows):
    d.text((1018, 139 + k * 16), s, font=fs, fill=(235, 235, 240, 255 - k * 45))
d.text((1005, 210), "4  EVENT LINE: newest 4, right column under the pill", font=f, fill=GOLD)
# stop and restart beside the message box
d.rounded_rectangle([1020, 553, 1124, 585], 16, fill=(30, 34, 44, 230), outline=GOLD, width=2)
d.text((1043, 561), "RESTART", font=f, fill=(255, 255, 255, 255))
d.rounded_rectangle([1132, 553, 1300, 585], 16, fill=(120, 20, 34, 230), outline=GOLD, width=2)
d.text((1160, 561), "STOP KHADIJAH", font=f, fill=(255, 255, 255, 255))
d.text((1020, 590), "5  STOP and RESTART, right of the message box,", font=f, fill=GOLD)
d.text((1020, 606), "    each with a confirm box", font=f, fill=GOLD)
# mic button stays where it is
d.ellipse([340, 555, 372, 587], outline=GOLD, width=2)
d.text((300, 600), "6  MIC button stays here: Mic on / Mic off, red off, meter", font=f, fill=GOLD)
im.save(out, quality=92)
