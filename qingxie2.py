import cv2
import numpy as np
import math
import time
import random
import os


# --- 辅助函数 ---
def deg2rad(x):
    """将角度（度）转换为弧度"""
    return x * math.pi / 180.0


# --- 图像处理类 ---
class ObliqueCorrector:
    def __init__(self, fx, fy):
        self.fx = fx
        self.fy = fy

    def get_rotation_matrix(self, pitch_deg, roll_deg, yaw_deg):
        """根据俯仰、翻滚、偏航角获取旋转矩阵"""
        pitch = deg2rad(pitch_deg)
        roll = deg2rad(roll_deg)
        yaw = deg2rad(yaw_deg)

        # 绕 X 轴旋转
        Rx = np.array([
            [1, 0, 0],
            [0, math.cos(roll), -math.sin(roll)],
            [0, math.sin(roll), math.cos(roll)]
        ], dtype=np.float64)

        # 绕 Y 轴旋转
        Ry = np.array([
            [math.cos(pitch), 0, math.sin(pitch)],
            [0, 1, 0],
            [-math.sin(pitch), 0, math.cos(pitch)]
        ], dtype=np.float64)

        # 绕 Z 轴旋转
        Rz = np.array([
            [math.cos(yaw), -math.sin(yaw), 0],
            [math.sin(yaw), math.cos(yaw), 0],
            [0, 0, 1]
        ], dtype=np.float64)

        return Rz @ Ry @ Rx

    def correct_view(self, oblique_image, original_width, original_height, pitch_deg, roll_deg, yaw_deg):
        """
        将斜视图校正回正视图。
        计时代表“图片校正（反透视变换）”的耗时。
        """
        start_time_correction = time.time()

        # 校正的目标尺寸通常是原始图像的尺寸
        corrected_height, corrected_width = original_height, original_width

        # 内参矩阵 K
        cx, cy = original_width / 2.0, original_height / 2.0
        K = np.array([
            [self.fx, 0, cx],
            [0, self.fy, cy],
            [0, 0, 1]
        ], dtype=np.float64)

        # 获取用于从正视图到斜视图的旋转矩阵 R
        R = self.get_rotation_matrix(pitch_deg, roll_deg, yaw_deg)

        # 计算反向单应性矩阵 H_inv，用于将斜视图校正为正视图
        # 如果 R 是正视图到斜视图的旋转，那么它的逆 R.T 是斜视图到正视图的旋转
        H_inv = K @ R.T @ np.linalg.inv(K)  # R.T 是 R 的转置，对于旋转矩阵 R.T == R_inv

        # 应用反向透视变换进行校正
        corrected_image = cv2.warpPerspective(oblique_image, H_inv, (corrected_width, corrected_height),
                                              flags=cv2.INTER_LINEAR,
                                              borderMode=cv2.BORDER_CONSTANT,
                                              borderValue=0)  # 填充黑色

        end_time_correction = time.time()
        print(f"[图片校正 (反透视变换)] 执行耗时: {end_time_correction - start_time_correction:.3f} 秒")
        return corrected_image


# --- 图像变换函数 ---
def generate_oblique_view_with_center(src, pitch_deg, roll_deg, yaw_deg, fx, fy):
    """
    生成图像的斜视图（透视变换），并计算原图中心点在变换后的位置。
    计时代表“图片旋转（透视变换）”的耗时。
    """
    start_time_rotation = time.time()

    height, width = src.shape[:2]
    cx = width / 2.0
    cy = height / 2.0

    K = np.array([
        [fx, 0, cx],
        [0, fy, cy],
        [0, 0, 1]
    ], dtype=np.float64)

    pitch = deg2rad(pitch_deg)
    roll = deg2rad(roll_deg)
    yaw = deg2rad(yaw_deg)

    Rx = np.array([
        [1, 0, 0],
        [0, math.cos(roll), -math.sin(roll)],
        [0, math.sin(roll), math.cos(roll)]
    ], dtype=np.float64)

    Ry = np.array([
        [math.cos(pitch), 0, math.sin(pitch)],
        [0, 1, 0],
        [-math.sin(pitch), 0, math.cos(pitch)]
    ], dtype=np.float64)

    Rz = np.array([
        [math.cos(yaw), -math.sin(yaw), 0],
        [math.sin(yaw), math.cos(yaw), 0],
        [0, 0, 1]
    ], dtype=np.float64)

    R = Rz @ Ry @ Rx  # 组合旋转矩阵
    H = K @ R @ np.linalg.inv(K)  # 透视变换单应性矩阵

    # 变换原图中心点
    center = np.array([cx, cy, 1.0], dtype=np.float64).reshape(3, 1)
    mapped_center = H @ center
    mapped_center /= mapped_center[2, 0]
    transformed_center = (mapped_center[0, 0], mapped_center[1, 0])

    dst = cv2.warpPerspective(src, H, (width, height), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))

    end_time_rotation = time.time()
    print(f"[图片旋转 (透视变换)] 执行耗时: {end_time_rotation - start_time_rotation:.3f} 秒")
    return dst, transformed_center


def crop_image_by_center_ratio(image, original_src_shape, visualize=False, crop_ratio=2):  # visualize 默认为 False
    """
    从图像中心裁剪指定比例的区域。
    计时代表“图片裁剪”的耗时。
    """
    start_time_crop = time.time()

    h_img, w_img = image.shape[:2]  # 当前图像的尺寸
    h_src, w_src = original_src_shape[:2]  # 原始源图像的尺寸

    # 计算目标裁剪尺寸：原始源图像宽度和高度的 (1/crop_ratio)
    target_w = w_src // crop_ratio
    target_h = h_src // crop_ratio

    # 计算当前图像的中心点
    center_x = w_img // 2
    center_y = h_img // 2

    # 计算裁剪矩形的左上角和右下角坐标
    x1 = int(center_x - target_w / 2)
    y1 = int(center_y - target_h / 2)
    x2 = int(center_x + target_w / 2)
    y2 = int(center_y + target_h / 2)

    # 确保裁剪坐标在图像边界内，并调整尺寸以匹配目标
    x1 = max(0, x1)
    y1 = max(0, y1)
    x2 = min(w_img, x1 + target_w)  # 确保宽度是 target_w
    y2 = min(h_img, y1 + target_h)  # 确保高度是 target_h

    # 如果因为边界限制导致裁剪尺寸不足，则稍微调整 x1/y1
    # 再次计算实际裁剪尺寸
    w_cropped = x2 - x1
    h_cropped = y2 - y1

    if w_cropped < target_w:  # 如果实际宽度不足，尝试向左调整 x1
        x1 = max(0, x2 - target_w)
        w_cropped = x2 - x1
    if h_cropped < target_h:  # 如果实际高度不足，尝试向上调整 y1
        y1 = max(0, y2 - target_h)
        h_cropped = y2 - y1

    cropped = image[y1:y2, x1:x2]
    rect_info = (x1, y1, w_cropped, h_cropped)

    end_time_crop = time.time()
    print(f"[图片裁剪] 执行耗时: {end_time_crop - start_time_crop:.3f} 秒")

    # visualize 默认为 False，此处只返回 cropped 和 rect_info
    # 如果未来需要带框的图，可以将 visualize 设为 True
    if visualize:
        vis = image.copy()
        cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 0), 2)
        return cropped, rect_info, vis
    else:
        return cropped, rect_info, None  # 不返回可视化图像


# --- 主程序 ---
def main():
    start_time_total = time.time()  # 记录程序总运行时间

    fx = 560.0
    fy = 560.0

    # 指定视频文件路径
    video_path = r"J:\西安\06houchongjidi\8word.mp4"  # 使用原始字符串，避免反斜杠问题

    # 检查视频文件是否存在
    if not os.path.exists(video_path):
        print(f"错误：视频文件 '{video_path}' 不存在。请检查路径是否正确。")
        return

    # 初始化视频捕获
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"错误：无法打开视频文件 '{video_path}'。")
        return

    # 读取第一帧以获取原始视频的尺寸
    ret, frame = cap.read()
    if not ret:
        print("错误：无法从视频中读取第一帧。视频可能为空或已损坏。")
        return

    # 获取原始视频帧的尺寸，用于裁剪比例计算
    original_src_height, original_src_width = frame.shape[:2]

    # 每隔 0.2 秒处理一次帧，每隔 0.5 秒随机化一次角度
    process_interval = 0.2
    randomize_interval = 0.5

    last_randomize_time = time.time()
    last_process_time = time.time()

    # 初始随机角度
    pitch = random.uniform(-5.0, 5.0)
    roll = random.uniform(-5.0, 5.0)
    yaw = random.uniform(-110.0, -90.0)

    # 初始化 ObliqueCorrector
    corrector = ObliqueCorrector(fx, fy)

    # 创建只需要的两个显示窗口
    cv2.namedWindow("旋转后裁剪图", cv2.WINDOW_NORMAL)
    cv2.namedWindow("校正后裁剪图", cv2.WINDOW_NORMAL)

    # 调整窗口大小，使其更适合显示小图
    cv2.resizeWindow("旋转后裁剪图", original_src_width // 2, original_src_height // 2)
    cv2.resizeWindow("校正后裁剪图", original_src_width // 2, original_src_height // 2)

    while True:
        current_time = time.time()

        # 每 0.5 秒随机化一次角度
        if current_time - last_randomize_time >= randomize_interval:
            pitch = random.uniform(-5.0, 5.0)
            roll = random.uniform(-5.0, 5.0)
            yaw = random.uniform(-110.0, -90.0)
            last_randomize_time = current_time
            print(f"\n随机角度更新：俯仰角={pitch:.2f}, 翻滚角={roll:.2f}, 偏航角={yaw:.2f}")

        # 每 0.2 秒处理一帧
        if current_time - last_process_time >= process_interval:
            ret, frame = cap.read()
            if not ret:
                print("视频流结束或读取失败。")
                break  # 如果无法读取帧，则退出循环

            if frame is None:
                continue

            # --- 生成斜视图 ---
            oblique, _ = generate_oblique_view_with_center(frame, pitch, roll, yaw, fx, fy)
            # 无需绘制中心点到斜视图上，因为不显示完整斜视图了

            # --- 对斜视图进行裁剪 ---
            # 裁剪比例为原始尺寸的 1/2
            cropped_oblique, rect_info_oblique, _ = \
                crop_image_by_center_ratio(oblique, (original_src_height, original_src_width), visualize=False,
                                           crop_ratio=2)
            x_o, y_o, w_o, h_o = rect_info_oblique
            print(f"斜视图裁剪矩形左上角: ({x_o}, {y_o}), 宽: {w_o}, 高: {h_o}")

            # --- 校正斜视图为正视图 ---
            # 使用 ObliqueCorrector 对 oblique_image 进行校正
            corrected_full_view = corrector.correct_view(oblique, original_src_width, original_src_height, pitch, roll,
                                                         yaw)

            # --- 对校正后的正视图进行裁剪 ---
            # 裁剪比例同样为原始尺寸的 1/2
            cropped_corrected_view, rect_info_corrected, _ = \
                crop_image_by_center_ratio(corrected_full_view, (original_src_height, original_src_width),
                                           visualize=False, crop_ratio=2)
            x_c, y_c, w_c, h_c = rect_info_corrected
            print(f"校正后视图裁剪矩形左上角: ({x_c}, {y_c}), 宽: {w_c}, 高: {h_c}")

            # --- 图片显示计时 ---
            start_time_display = time.time()

            # 只显示两个裁剪后的结果图
            cv2.imshow("oblique_img", cropped_oblique)
            cv2.imshow("vertical_img", cropped_corrected_view)

            end_time_display = time.time()
            print(f"[图片显示] 执行耗时: {end_time_display - start_time_display:.3f} 秒")
            # --- 图片显示计时结束 ---

            last_process_time = current_time  # 更新上次处理时间

        # 检查是否按下 'q' 键，如果是则退出循环
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    # 释放视频捕获对象并销毁所有 OpenCV 窗口
    cap.release()
    cv2.destroyAllWindows()

    end_time_total = time.time()
    print(f"\n程序总运行时间: {end_time_total - start_time_total:.3f} 秒")


if __name__ == "__main__":
    main()