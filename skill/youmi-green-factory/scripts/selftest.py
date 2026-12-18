#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自检：确认本技能的脚本在这台电脑上能正常工作（不联网、不碰你的资料、不删除任何文件）。
用法：python selftest.py
检查：①指标计算 ②Word生成（插图、目录、流程图、附件版式、横版页）③图片处理方式 ④证明材料流水线（PDF页→裁白边/灰度/横版→图片库→附件4→Word→按编号PDF→查漏）⑤按模板填写Word ⑥政策检索脚本（离线解析测试，有此脚本时）
"""
import argparse
import contextlib
import importlib.util
import io
import json
import os
import struct
import sys
import tempfile
import zipfile
import zlib
import xml.etree.ElementTree as ET

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
results = []


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def ok(name, msg=''):
    results.append((True, name))
    print('✅ %s：通过%s' % (name, ('（%s）' % msg) if msg else ''))


def bad(name, msg):
    results.append((False, name))
    print('❌ %s：失败——%s' % (name, msg))


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn(*a, **k)
    return r, buf.getvalue()


def png_bytes(w, h, rgb=(200, 220, 240)):
    raw = b''.join(b'\x00' + bytes(rgb) * w for _ in range(h))

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


tmp = tempfile.mkdtemp(prefix='youmi_selftest_')
print('自检临时目录：%s' % tmp)

# ① 计算
try:
    c = load('calc_green_factory')
    v = c.compute(json.loads(c.SAMPLE_JSON))['total_score']
    assert abs(v - 34.74) < 0.01, v
    ok('指标计算', '示例结果%.2f' % v)
except Exception as ex:
    bad('指标计算', ex)

# ② Word生成
try:
    M = load('md2docx')
    with open(os.path.join(tmp, 't.png'), 'wb') as f:
        f.write(png_bytes(900, 600))
    md = ('<!-- 版式: 附件 -->\n# 自检报告\n申报单位：【企业全称】\n[目录]\n## 一、测试\n正文【待补充：数据】【待核实：口述】\n![图1 测试](t.png){半页}\n'
          '```流程\n下料 → 焊接 → 装配\n```\n| 项目 | 数值 |\n|---|---|\n| 甲 | 1 |\n<!-- 横版开始 -->\n### 横向页\n![](t.png){横版}\n<!-- 横版结束 -->\n## 二、结束\n结束。\n')
    st, _ = quiet(M.convert, md, os.path.join(tmp, 't.docx'), cover=True, base_dir=tmp)
    z = zipfile.ZipFile(os.path.join(tmp, 't.docx'))
    x = z.read('word/document.xml').decode('utf-8')
    ET.fromstring(x.encode('utf-8'))
    assert any(n.startswith('word/media/') for n in z.namelist()), '没有图片'
    assert 'w:orient="landscape"' in x, '横版页没有生成'
    assert st['verify'] == 1 and st['todo'] == 1, '待核实/待补充计数不对'
    ok('Word生成（插图、目录、流程图、附件版式、横版页）')
except Exception as ex:
    bad('Word生成', ex)

# ③ 图片处理方式
be = ev = None
try:
    ev = load('evidence')
    be = ev.get_backend()
    print('   图片处理方式：' + be.info())
    if be.can_pdf:
        ok('图片处理方式', be.name)
    else:
        bad('图片处理方式', '处理不了PDF：%s' % be.info())
except Exception as ex:
    bad('图片处理方式', ex)

# ④ 证明材料流水线
if be is not None and be.can_pdf and be.can_resize:
    try:
        if isinstance(be, ev.MuBackend):
            m = be.m

            def jpg(w, h, g, box=None):
                d = m.open()
                pg = d.new_page(width=w, height=h)
                if box:
                    c = (g / 255.0,) * 3
                    pg.draw_rect(m.Rect(*box), color=c, fill=c)
                return be.encode(pg.get_pixmap(matrix=m.Matrix(1, 1), alpha=False), 90)[0]
        else:
            from PIL import Image, ImageDraw

            def jpg(w, h, g, box=None):
                im = Image.new('RGB', (w, h), (255, 255, 255))
                if box:
                    ImageDraw.Draw(im).rectangle(box, fill=(g, g, g))
                b = io.BytesIO()
                im.save(b, 'JPEG', quality=90)
                return b.getvalue()
        src = os.path.join(tmp, '资料')
        os.makedirs(os.path.join(src, '照片'))
        ev.write_pdf([jpg(620, 877, 40, (150, 200, 470, 600)), jpg(877, 620, 60, (60, 60, 820, 560))], os.path.join(src, '测试文件.pdf'))
        with open(os.path.join(src, '照片', '竖拍.jpg'), 'wb') as f:
            f.write(ev.inject_exif(jpg(160, 100, 120, (10, 10, 150, 90)), 6))
        ws = os.path.join(src, '悠米工作区')
        os.makedirs(ws)
        with open(os.path.join(ws, '佐证清单.md'), 'w', encoding='utf-8') as f:
            f.write('| 编号 | 材料名称 | 对应要求或指标 | 来源文件 | 页码 | 排版 | 图注 | 旋转 |\n|---|---|---|---|---|---|---|---|\n'
                    '| A1 | 测试证书 | 测试 | 测试文件.pdf | 1 | | | |\n'
                    '| F2 | 横向图纸 | 测试 | 测试文件.pdf | 2 | | | |\n'
                    '| F4 | 现场照片 | 测试 | 照片/竖拍.jpg | | 半页 | 竖拍照片 | |\n'
                    '| B1 | 待补充项 | 测试 | 待补充 | | | | |\n')
        r, out = quiet(ev.main, ['scan', src])
        assert r == 0, out
        r, out = quiet(ev.main, ['build', os.path.join(ws, '佐证清单.md'), '--pdf'])
        assert r == 0, out
        lib = os.path.join(ws, '图片库')
        names = sorted(n for n in os.listdir(lib) if not n.startswith('.'))
        assert len(names) == 3, '图片数量不对：%s' % names
        _, w1, h1, _ = M.image_info(os.path.join(lib, 'A1_01.jpg'))
        assert w1 < 1654 * 0.8, '白边没有裁掉（%dx%d）' % (w1, h1)
        _, w3, h3, _ = M.image_info(os.path.join(lib, [n for n in names if n.startswith('F4_')][0]))
        assert w3 < h3, '竖拍照片没有自动转正（%dx%d）' % (w3, h3)
        md4 = open(os.path.join(ws, '输出', '附件4_证明材料.md'), encoding='utf-8').read()
        assert '{横版}' in md4, '横向页没有识别'
        with open(os.path.join(ws, '输出', '附件材料.md'), 'w', encoding='utf-8') as f:
            f.write('<!-- 版式: 附件 -->\n# 附件材料\n## 附件4 证明材料\n<!-- 插入: 附件4_证明材料.md -->\n')
        quiet(M.convert, open(os.path.join(ws, '输出', '附件材料.md'), encoding='utf-8').read(),
              os.path.join(ws, '输出', '附件材料.docx'), base_dir=os.path.join(ws, '输出'))
        z = zipfile.ZipFile(os.path.join(ws, '输出', '附件材料.docx'))
        assert len([n for n in z.namelist() if n.startswith('word/media/')]) == 3, '附件Word里的图片数量不对'
        pdfs = os.listdir(os.path.join(ws, '输出', '佐证PDF'))
        assert len(pdfs) == 3, pdfs
        r, out = quiet(ev.main, ['audit', ws])
        assert r == 0 and os.path.isfile(os.path.join(ws, '数据', '查漏报告.md')), out
        ok('证明材料流水线', '裁白边、横版、照片转正、附件Word插图、按编号PDF、查漏报告')
    except Exception as ex:
        bad('证明材料流水线', ex)
else:
    print('⚠️ 证明材料流水线：跳过（当前环境处理不了PDF或图片）')

# ⑤ 按模板填写
try:
    T = load('template_fill')
    tpl = os.path.join(ROOT, 'assets', '模板', '内置通用_绿色工厂评价报告模板.docx')
    spec = os.path.join(tmp, '填写稿.md')
    with open(os.path.join(tmp, 'x.png'), 'wb') as f:
        f.write(png_bytes(900, 600))
    with open(spec, 'w', encoding='utf-8') as f:
        f.write('## 简单填写\n| 位置 | 操作 | 内容 |\n|---|---|---|\n| 段12 | 填空 | 自检公司 |\n| 段13 | 勾选 | 省级 |\n'
                '| 表1-1-2 | 填写 | 自检公司 |\n| 表1-5-2 | 勾选 | 民营 |\n## 正文\n### 段31 替换为\n这是自检正文。\n![图1 自检](x.png)\n')
    r, out = quiet(T.cmd_fill, argparse.Namespace(template=tpl, spec=spec, output=os.path.join(tmp, '填好.docx'), replace=None))
    assert r == 0, out
    z = zipfile.ZipFile(os.path.join(tmp, '填好.docx'))
    x = z.read('word/document.xml').decode('utf-8')
    ET.fromstring(x.encode('utf-8'))
    assert '自检公司' in x and '☑' in x and '这是自检正文' in x, '填写内容没有出现在文件里'
    assert any(n.startswith('word/media/') for n in z.namelist()), '没有插入图片'
    ok('按模板填写Word', '填空、勾选、表格、替换正文、插图')
except Exception as ex:
    bad('按模板填写Word', ex)

# ⑥ 政策检索脚本（离线解析，不联网）
if os.path.isfile(os.path.join(HERE, 'policy_search.py')):
    try:
        P = load('policy_search')
        sample = ('<li class="b_algo"><h2><a href="https://gxt.example.gov.cn/art/2027/5/10/art_1.html">关于开展2027年省级绿色工厂申报工作的通知</a></h2>'
                  '<div class="b_caption"><p>2027年5月10日 发布……</p></div></li>')
        r = P.parse_bing(sample)
        assert r and P.is_gov(r[0]['url']) and P.find_date(r[0]['title'], r[0]['snippet'], r[0]['url']).startswith('2027-05'), r
        ok('政策检索脚本（离线解析）', '联网检索需在使用时实际运行')
    except Exception as ex:
        bad('政策检索脚本', ex)

fails = [n for good, n in results if not good]
print('')
if not fails:
    print('自检结论：全部通过，可以正常使用。')
else:
    print('自检结论：有%d项失败：%s。请把上面的报错原样发给悠米。' % (len(fails), '、'.join(fails)))
print('（自检产生的临时文件在上面的临时目录里，可以不管，也可以手动删除。）')
