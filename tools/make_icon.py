from PIL import Image, ImageDraw, ImageFont
S = 256
im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
d.rounded_rectangle((8, 8, S - 8, S - 8), radius=56, fill=(208, 0, 0))
d.rounded_rectangle((78, 40, 178, 216), radius=22, outline="white", width=12)
d.rectangle((108, 52, 148, 60), fill="white")
d.polygon([(96, 150), (128, 110), (160, 150)], fill="white")
d.rectangle((118, 150, 138, 190), fill="white")
im.save("icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
