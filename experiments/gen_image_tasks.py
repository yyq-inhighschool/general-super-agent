#!/usr/bin/env python3
"""生成图片场景的小任务集 + 确定性小图（与 1000 轮主任务集分开，不动 tasks.jsonl）。

用法:
  python3 gen_image_tasks.py --out data
产物:
  data/images/img1.png / img2.png / img3.png   三张 480x160 的示意图（内容与 caption 对应）
  data/image_tasks.jsonl            9 轮单图场景：2 次传图（含 1 次同图重复上传）+ 2 次原图细读 + 文本轮
  data/image_set_tasks.jsonl        5 轮图片集场景：1 轮一次传 3 张（合成 set-1）+ 2 次原图细读 + 文本轮

任务字段约定（v1.3）:
  attachments: [{id, path, caption?, mime?, name?}]   只有 mock 用 caption（summary_source=fixture）；真实模式调视觉模型
  image_probe:  {kind: "image_probe", image_id, text, image_detail?}  image_detail 仅 mock 当细读结果（测试用）
"""
import argparse, json, os, struct, zlib

IMG1_LINES = ["ALERT PANEL", "row1: 3 alerts", "row2: id ALT-77", "row3: [rollback] 48h"]
IMG2_LINES = ["RELEASE ORDER", "version v2.3.1", "state: pending", "window: 11-30"]
IMG3_LINES = ["ON-CALL ROTA", "primary: ops-7", "backup: ops-9", "window: 11-30"]

TASKS = [
    {"turn": 1, "kind": "image", "text": "第一张截图传上来了（监控面板），先登记要点。",
     "attachments": [{"id": "img-1", "path": "images/img1.png",
                      "caption": "监控面板截图：3 条告警，编号 ALT-77，回滚窗口 48h",
                      "mime": "image/png"}]},
    {"turn": 2, "kind": "text", "text": "核对一下：告警编号 ALT-77 已入台账。"},
    {"turn": 3, "kind": "text", "text": "继续记录：值班联系人 ops-7 不变。"},
    {"turn": 4, "kind": "image_probe", "image_id": "img-1",
     "text": "细看第一张原图：第三行按钮上写的是什么？",
     "image_detail": "第三行按钮文字：rollback（回滚）"},
    {"turn": 5, "kind": "image", "text": "第二张截图（发布单）也登记一下。",
     "attachments": [{"id": "img-2", "path": "images/img2.png",
                      "caption": "发布单截图：版本 v2.3.1，状态 待审批，窗口 11-30",
                      "mime": "image/png"}]},
    {"turn": 6, "kind": "text", "text": "发布单版本 v2.3.1 已登记。"},
    {"turn": 7, "kind": "image_probe", "image_id": "img-2",
     "text": "第二张原图里的状态是什么？",
     "image_detail": "状态：pending（待审批）"},
    {"turn": 8, "kind": "image", "text": "把第一张再传一次（同图，用来验证去重）。",
     "attachments": [{"id": "img-1b", "path": "images/img1.png",
                      "caption": "（重复上传，不应再次摘要）", "mime": "image/png"}]},
    {"turn": 9, "kind": "text", "text": "好，先到这里。"},
]

# v1.4 图片集：一轮多张图 → 合并成一个有界文字块 set-1
SET_TASKS = [
    {"turn": 1, "kind": "image", "text": "三张截图一起传上来（监控面板、发布单、值班表），登记成一个图片集。",
     "attachments": [
         {"id": "img-1", "path": "images/img1.png",
          "caption": "监控面板截图：3 条告警，编号 ALT-77，回滚窗口 48h", "mime": "image/png"},
         {"id": "img-2", "path": "images/img2.png",
          "caption": "发布单截图：版本 v2.3.1，状态 待审批，窗口 11-30", "mime": "image/png"},
         {"id": "img-3", "path": "images/img3.png",
          "caption": "值班表截图：主值班 ops-7，备份 ops-9，窗口 11-30", "mime": "image/png"},
     ]},
    {"turn": 2, "kind": "text", "text": "核对：图片集里的 ALT-77、v2.3.1 和 ops-7 已入台账。"},
    {"turn": 3, "kind": "image_probe", "image_id": "img-2",
     "text": "细看图片集里第二张原图：状态是什么？", "image_detail": "状态：pending（待审批）"},
    {"turn": 4, "kind": "image_probe", "image_id": "img-3",
     "text": "值班表原图里 backup 是谁？", "image_detail": "backup：ops-9（备份）"},
    {"turn": 5, "kind": "text", "text": "好，先到这里。"},
]


def _png_no_pil(path, lines):
    """无 PIL 时的兜底：纯色 PNG（不含文字，仅供管道/哈希用）。"""
    w, h = 480, 160
    raw = b"".join(b"\x00" + bytes([40, 60, 90] * w) for _ in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def make_png(path, lines, bg):
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (480, 160), bg)
        d = ImageDraw.Draw(img)
        for i, line in enumerate(lines):
            d.text((16, 14 + i * 34), line, fill=(15, 15, 15))
        img.save(path)
    except Exception:
        _png_no_pil(path, lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    img_dir = os.path.join(a.out, "images")
    os.makedirs(img_dir, exist_ok=True)
    make_png(os.path.join(img_dir, "img1.png"), IMG1_LINES, (250, 236, 214))
    make_png(os.path.join(img_dir, "img2.png"), IMG2_LINES, (214, 236, 250))
    make_png(os.path.join(img_dir, "img3.png"), IMG3_LINES, (222, 250, 214))
    p = os.path.join(a.out, "image_tasks.jsonl")
    with open(p, "w", encoding="utf-8") as f:
        for t in TASKS:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    p2 = os.path.join(a.out, "image_set_tasks.jsonl")
    with open(p2, "w", encoding="utf-8") as f:
        for t in SET_TASKS:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print("wrote %s (%d turns) + %s (%d turns) + 3 images -> %s" % (
        p, len(TASKS), p2, len(SET_TASKS), img_dir))


if __name__ == "__main__":
    main()
