"""Draw small game-native leaf sprites independently of the title GIF."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

ROOT = Path(__file__).resolve().parent.parent
WIDTH, HEIGHT, PADDING = 64, 48, 4


def curve(a, b, c, d):
    points = []
    for i in range(33):
        t = i / 32
        points.append(tuple((1-t)**3*a[j] + 3*(1-t)**2*t*b[j] +
                            3*(1-t)*t*t*c[j] + t**3*d[j] for j in range(2)))
    return points


def leaf(color, variant):
    scale = 4
    image = Image.new('RGBA', (WIDTH*scale, HEIGHT*scale))
    draw = ImageDraw.Draw(image)
    tip = (59, 10 + variant*2)
    top = curve((12, 32), (16, 9-variant), (42, 4+variant), tip)
    bottom = curve(tip, (54, 35+variant), (26, 43-variant), (12, 32))
    outline = tuple(max(0, value-38) for value in color)
    points = lambda values: [(round(x*scale), round(y*scale)) for x, y in values]
    draw.polygon(points(top+bottom), fill=(*color, 255))
    draw.line(points(top+bottom), fill=(*outline, 245), width=scale)
    vein = tuple(min(255, value+33) for value in color)
    draw.line(points(curve((8, 36), (26, 27), (42, 19), tip)), fill=(*vein, 245), width=scale)
    for start, end in (((24, 28), (22, 17)), ((34, 23), (35, 11)),
                       ((44, 18), (48, 9)), ((25, 28), (34, 36)), ((36, 22), (46, 28))):
        draw.line(points((start, end)), fill=(*vein, 175), width=scale)
    return image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def main():
    folder = ROOT / 'image/effects'
    folder.mkdir(exist_ok=True)
    palette = ((132, 164, 65), (164, 177, 79), (188, 178, 80), (102, 144, 69))
    sheet = Image.new('RGBA', ((WIDTH+PADDING*2)*len(palette), HEIGHT+PADDING*2))
    for i, color in enumerate(palette):
        sheet.paste(leaf(color, i), (i*(WIDTH+PADDING*2)+PADDING, PADDING))
    sheet.save(folder / 'gameplay_leaves.png')
    background = ImageEnhance.Color(sheet).enhance(.6)
    background.putalpha(sheet.getchannel('A'))
    background.save(folder / 'gameplay_leaves_back.png')
    gray = ImageOps.grayscale(sheet).convert('RGBA')
    gray.putalpha(sheet.getchannel('A'))
    gray.save(folder / 'gameplay_leaves_gray.png')


if __name__ == '__main__':
    main()
