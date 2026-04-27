# -*- coding: utf-8 -*-
# pip install pillow
from PIL import Image, ImageDraw, ImageFont

# ========= 基本参数 =========
W, H = 1792, 1024                 # 画布尺寸（横板长图）
BG = (255, 255, 255)              # 背景色
COLOR_YAML = (20, 60, 160)        # YAML 左侧大框字体色（深蓝，用于文字）
BOX_YAML = (235, 245, 255)        # YAML 左侧大框底色（浅蓝）
BOX_LOADER = (255, 217, 102)      # 加载器框底色（黄色）
BOX_KEY = (199, 229, 255)         # 生成密钥框底色（淡蓝）
BOX_GET = (39, 134, 255)          # getVOConfig 框底色（蓝）
BOX_GET_TEXT = (255, 255, 255)    # getVOConfig 文字色（白）
BAR_BOTTOM = (0, 97, 204)         # 底部条底色
BAR_TEXT = (255, 255, 255)        # 底部条文字色
STROKE = (18, 75, 140)            # 边框色（深蓝）
ARROW = (18, 75, 140)             # 箭头色

# TODO: 修改为你的中文字体路径（必须支持简体中文）
FONT_PATH = "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"  # 例如 Ubuntu
# FONT_PATH = "C:/Windows/Fonts/simhei.ttf"                           # 例如 Windows

# ========= 文案（与我们确认过的一致） =========
yaml_title = "YAML配置\nconfig.yaml"
yaml_list = [
    "• fx, fy",
    "• 原始分辨率 raw",
    "• 处理分辨率 process",
    "• 发送IP、接收IP、port",
    "• 基准图路径 base_path",
    "• 启动方式（地面仿真 UDP / 实飞 CAN）",
    "• 密钥",
]
loader_text = "加载器\nConfigs\n读取YAML"
key_text = "生成密钥"
get_title = "getVOConfig()\n返回智能指针"
bottom_text = "下游模块使用：相机内参 / 分辨率 / VO处理 / 可视化 等"

# ========= 帮助函数 =========
def rounded(draw, xy, r, fill, outline=None, width=2):
    """画圆角矩形"""
    draw.rounded_rectangle(xy, radius=r, fill=fill, outline=outline, width=width)

def arrow(draw, p1, p2, color=ARROW, width=6, head=18):
    """画带箭头的直线 p1->p2"""
    x1, y1 = p1; x2, y2 = p2
    draw.line([p1, p2], fill=color, width=width)
    # 箭头三角
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    left = (x2 - head*math.cos(ang) + head*0.6*math.sin(ang),
            y2 - head*math.sin(ang) - head*0.6*math.cos(ang))
    right = (x2 - head*math.cos(ang) - head*0.6*math.sin(ang),
             y2 - head*math.sin(ang) + head*0.6*math.cos(ang))
    draw.polygon([p2, left, right], fill=color)

# ========= 创建画布 =========
img = Image.new("RGB", (W, H), BG)
draw = ImageDraw.Draw(img)

# 字体（不同字号）
F_TITLE = ImageFont.truetype(FONT_PATH, 46)
F_BODY  = ImageFont.truetype(FONT_PATH, 36)
F_BOX   = ImageFont.truetype(FONT_PATH, 44)
F_GET   = ImageFont.truetype(FONT_PATH, 44)
F_BAR   = ImageFont.truetype(FONT_PATH, 42)

# ========= 布局坐标（可按需要微调） =========
# 左侧 YAML 区
yaml_box = (80, 130, 580, 770)       # 左上/右下
rounded(draw, yaml_box, r=22, fill=BOX_YAML, outline=STROKE)

# 中间 加载器
loader_box = (660, 140, 1020, 300)
rounded(draw, loader_box, r=22, fill=BOX_LOADER, outline=STROKE)

# 中下 生成密钥
key_box = (680, 330, 1000, 450)
rounded(draw, key_box, r=22, fill=BOX_KEY, outline=STROKE)

# 右侧 getVOConfig
get_box = (1060, 320, 1660, 470)
rounded(draw, get_box, r=26, fill=BOX_GET, outline=STROKE)

# 底部条
bar_box = (80, 850, W-80, 950)
rounded(draw, bar_box, r=20, fill=BAR_BOTTOM, outline=None)

# ========= 绘制文字 =========
# YAML 标题
draw.multiline_text((yaml_box[0]+24, yaml_box[1]+20),
                    yaml_title, font=F_TITLE, fill=COLOR_YAML, spacing=8)

# YAML 列表
y_cursor = yaml_box[1] + 120
for item in yaml_list:
    draw.text((yaml_box[0]+24, y_cursor), item, font=F_BODY, fill=COLOR_YAML)
    y_cursor += 54

# 加载器
w, h = draw.multiline_textbbox((0,0), loader_text, font=F_BOX, spacing=6)[2:]
# 居中到 loader_box
cx = (loader_box[0]+loader_box[2])//2
cy = (loader_box[1]+loader_box[3])//2
draw.multiline_text((cx - w//2, cy - h//2), loader_text, font=F_BOX,
                    fill=(35,35,35), align="center", spacing=6)

# 生成密钥
w, h = draw.textbbox((0,0), key_text, font=F_BOX)[2:]
cx = (key_box[0]+key_box[2])//2
cy = (key_box[1]+key_box[3])//2
draw.text((cx - w//2, cy - h//2), key_text, font=F_BOX, fill=(35,35,35))

# getVOConfig()
w, h = draw.multiline_textbbox((0,0), get_title, font=F_GET, spacing=8)[2:]
cx = (get_box[0]+get_box[2])//2
cy = (get_box[1]+get_box[3])//2
draw.multiline_text((cx - w//2, cy - h//2), get_title, font=F_GET,
                    fill=BOX_GET_TEXT, align="center", spacing=8)

# 底部条
w, h = draw.textbbox((0,0), bottom_text, font=F_BAR)[2:]
cx = (bar_box[0]+bar_box[2])//2
cy = (bar_box[1]+bar_box[3])//2
draw.text((cx - w//2, cy - h//2), bottom_text, font=F_BAR, fill=BAR_TEXT)

# ========= 连线与箭头 =========
# YAML -> 加载器
arrow(draw, (yaml_box[2]+10, (yaml_box[1]+yaml_box[3])//2 - 280),
             (loader_box[0]-20, (loader_box[1]+loader_box[3])//2))

# 加载器 -> 生成密钥（竖向）
arrow(draw, ((loader_box[0]+loader_box[2])//2, loader_box[3]+8),
             ((key_box[0]+key_box[2])//2, key_box[1]-8))

# 生成密钥 -> getVOConfig
arrow(draw, (key_box[2]+8, (key_box[1]+key_box[3])//2),
             (get_box[0]-12, (get_box[1]+get_box[3])//2))

# ========= 导出 =========
out_path = "vo_config_flow.png"
img.save(out_path)
print("Saved:", out_path)
