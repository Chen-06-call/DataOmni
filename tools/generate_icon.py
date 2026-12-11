"""生成可重复的 DataOmni 几何图标；使用项目现有 Pillow，无新增依赖。"""
from pathlib import Path
from PIL import Image, ImageDraw


def generate(root):
    scale = 4
    image = Image.new("RGBA", (256*scale, 256*scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)
    def rect(box, color):
        d.rectangle(tuple(int(v*scale) for v in box), fill=color)
    d.rounded_rectangle((0, 0, 1023, 1023), radius=48*scale, fill="#0f62fe")
    # 三组升高的数据柱与一条轴线，小尺寸下仍能识别。
    rect((48, 140, 84, 198), "#ffffff")
    rect((110, 102, 146, 198), "#ffffff")
    rect((172, 54, 208, 198), "#ffffff")
    rect((48, 216, 208, 225), "#a6c8ff")
    image = image.resize((256, 256), Image.Resampling.LANCZOS)
    assets = root / "assets"
    assets.mkdir(exist_ok=True)
    image.save(assets / "DataOmni.ico", sizes=[(n, n) for n in (16, 20, 24, 32, 48, 64, 128, 256)])
    image.save(assets / "DataOmni.png")


if __name__ == "__main__":
    generate(Path(__file__).resolve().parents[1])
