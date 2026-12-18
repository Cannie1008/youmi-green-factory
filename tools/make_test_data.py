#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成虚构测试资料（需要 Pillow、reportlab）：python make_test_data.py 输出文件夹"""
import io, os, sys
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, A3, landscape
from reportlab.lib.utils import ImageReader

out = sys.argv[1] if len(sys.argv) > 1 else '测试资料'
os.makedirs(os.path.join(out, '现场照片'), exist_ok=True)
FONT = None
for f in ('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', 'C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf'):
    if os.path.exists(f):
        FONT = f
        break


def font(s):
    return ImageFont.truetype(FONT, s) if FONT else ImageFont.load_default()


def doc(title, lines, w=2480, h=3508, margin=380, border=None, seal=False):
    im = Image.new('RGB', (w, h), (253, 252, 248))
    d = ImageDraw.Draw(im)
    if border:
        d.rectangle([margin, margin, w - margin, h - margin], outline=border, width=18)
    d.text((w // 2 - len(title) * 48, margin + 260), title, font=font(96), fill=(150, 20, 20) if border else (20, 20, 20))
    for i, l in enumerate(lines):
        d.text((margin + 200, margin + 600 + i * 170), l, font=font(62), fill=(30, 30, 30))
    if seal:
        d.ellipse([w - margin - 700, h - margin - 900, w - margin - 250, h - margin - 450], outline=(210, 0, 0), width=16)
        d.text((w - margin - 590, h - margin - 720), '公 章', font=font(80), fill=(210, 0, 0))
    return im


c = canvas.Canvas(os.path.join(out, '企业资质与制度汇编（扫描件）.pdf'), pagesize=A4)
for im in [doc('营 业 执 照', ['名称：某某电气有限公司（示例）', '统一社会信用代码：9100000000000000XX', '成立日期：2015年06月01日'], border=(150, 20, 20), seal=True),
           doc('质量管理体系认证证书', ['认证标准：GB/T 19001-2016/ISO 9001:2015', '有效期至：2028年06月30日'], border=(150, 20, 20), seal=True),
           doc('关于成立绿色工厂创建工作领导小组的通知', ['各部门：', '为推进绿色工厂创建，经研究，成立领导小组……'], seal=True),
           doc('能源管理制度', ['第一章 总则', '第二章 职责', '第三章 能源计量与统计'], margin=520)]:
    b = io.BytesIO(); im.save(b, 'JPEG', quality=85); b.seek(0)
    c.drawImage(ImageReader(b), 0, 0, *A4); c.showPage()
plan = Image.new('RGB', (4961, 3508), (255, 255, 255)); d = ImageDraw.Draw(plan)
d.rectangle([150, 150, 4811, 3358], outline=(0, 0, 0), width=10); d.text((250, 220), '附图 项目平面布置图（示例）', font=font(110), fill=(0, 0, 0))
for x in range(600, 4400, 700):
    d.rectangle([x, 900, x + 520, 2600], outline=(40, 40, 40), width=8)
b = io.BytesIO(); plan.save(b, 'JPEG', quality=85); b.seek(0)
c.setPageSize(landscape(A3)); c.drawImage(ImageReader(b), 0, 0, *landscape(A3)); c.showPage(); c.save()
ph = Image.new('RGB', (4000, 3000), (110, 150, 200)); d = ImageDraw.Draw(ph)
d.rectangle([0, 2000, 4000, 3000], fill=(80, 110, 70)); d.text((1300, 2300), '厂区大门（示例）', font=font(220), fill=(255, 255, 255))
ph.save(os.path.join(out, '现场照片', '厂区大门.jpg'), quality=88)
sc = Image.new('RGB', (720, 560), (245, 245, 245)); d = ImageDraw.Draw(sc)
d.text((40, 140), '2025年用电量：98.53万kWh（示例）', font=font(36), fill=(0, 80, 160)); sc.save(os.path.join(out, '用电量截图.png'))
print('测试资料已生成：%s' % out)
