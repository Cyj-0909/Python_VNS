import cv2
import numpy as np
import math
import time
import random
import os  # 导入 os 模块以检查文件路径


def deg2rad(x):
    """将角度（度）转换为弧度"""
    return x * math.pi / 180.0


def generate_oblique_view_with_center(src, pitch_deg, roll_deg, yaw_deg, fx, fy):
    """
    生成图像的斜视图（透视变换），并计算原图中心点在变换后的位置。
    计时代表“图片旋转（透视变换）”的耗时。
    """
    start_time_rotation = time.time()

    height, width = src.shape[:2]
    cx = width / 2
    cy = height / 2

    # 相机内参矩阵 K
    K = np.array([
        [fx, 0, cx],
        [0, fy, cy],
        [0, 0, 1]
    ], dtype=np.float64)

    # 将角度转换为弧度
    pitch = deg2rad(pitch_deg)
    roll = deg2rad(roll_deg)
    yaw = deg2rad(yaw_deg)

    # 绕 X, Y, Z 轴的旋转矩阵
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

    # 组合旋转矩阵 R
    R = Rz @ Ry @ Rx
    # 透视变换的单应性矩阵 H
    H = K @ R @ np.linalg.inv(K)

    # 变换原图中心点
    center = np.array([cx, cy, 1.0], dtype=np.float64).reshape(3, 1)
    mapped_center = H @ center
    mapped_center /= mapped_center[2, 0]  # 归一化为 2D 坐标
    transformed_center = (mapped_center[0, 0], mapped_center[1, 0])

    # 应用透视变换
    dst = cv2.warpPerspective(src, H, (width, height), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))

    end_time_rotation = time.time()
    print(f"[图片旋转 (透视变换)] 执行耗时: {end_time_rotation - start_time_rotation:.3f} 秒")
    return dst, transformed_center


def crop_image_by_center_ratio(image, original_src_shape, visualize=True):
    """
    从图像中心裁剪指定比例的区域。
    计时代表“图片裁剪”的耗时。
    """
    start_time_crop = time.time()

    h_img, w_img = image.shape[:2]  # 当前图像（斜视图）的尺寸
    h_src, w_src = original_src_shape[:2]  # 原始源图像的尺寸

    # 计算目标裁剪尺寸：原始源图像宽度和高度的二分之一
    target_w = w_src // 2
    target_h = h_src // 2

    # 计算当前图像的中心点
    center_x = w_img // 2
    center_y = h_img // 2

    # 计算裁剪矩形的左上角和右下角坐标
    x1 = int(center_x - target_w / 2)
    y1 = int(center_y - target_h / 2)
    x2 = int(center_x + target_w / 2)
    y2 = int(center_y + target_h / 2)

    # 确保裁剪坐标在图像边界内
    x1 = max(0, x1)
    y1 = max(0, y1)
    x2 = min(w_img, x2)
    y2 = min(h_img, y2)

    # 重新计算裁剪后的实际宽度和高度
    w_cropped = x2 - x1
    h_cropped = y2 - y1

    # 执行裁剪
    cropped = image[y1:y2, x1:x2]
    rect_info = (x1, y1, w_cropped, h_cropped)

    end_time_crop = time.time()
    print(f"[图片裁剪] 执行耗时: {end_time_crop - start_time_crop:.3f} 秒")

    # 如果需要可视化，返回带有矩形标记的图像副本
    if visualize:
        vis = image.copy()
        cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 0), 2)  # 用绿色矩形标记
        return cropped, rect_info, vis
    else:
        return cropped, rect_info, None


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

    # 创建所有窗口
    cv2.namedWindow("原始图像", cv2.WINDOW_NORMAL)
    cv2.namedWindow("斜视图", cv2.WINDOW_NORMAL)
    cv2.namedWindow("带裁剪框的斜视图", cv2.WINDOW_NORMAL)
    cv2.namedWindow("裁剪后的斜视图", cv2.WINDOW_NORMAL)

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

            # 确保帧不为空
            if frame is None:
                continue

            # 复制帧用于绘制，避免修改原始帧数据
            src_display = frame.copy()
            # 绘制原始帧中心点
            center_original = (original_src_width // 2, original_src_height // 2)
            cv2.circle(src_display, center_original, 5, (0, 0, 255), -1)

            # 生成斜视图（图片旋转/透视变换）
            oblique, drone_center = generate_oblique_view_with_center(frame, pitch, roll, yaw, fx, fy)
            drone_center_int = (int(drone_center[0]), int(drone_center[1]))
            cv2.circle(oblique, drone_center_int, 5, (0, 0, 255), -1)  # 在斜视图上绘制变换后的中心点

            print(f"原图中心坐标: {center_original}")
            print(f"变换后中心坐标: {drone_center}")

            # 图片裁剪
            cropped_oblique, rect_info, vis_oblique_with_rect = \
                crop_image_by_center_ratio(oblique, (original_src_height, original_src_width), visualize=True)
            x, y, w, h = rect_info
            print(f"中心裁剪矩形左上角: ({x}, {y}), 宽: {w}, 高: {h}")

            # --- 图片显示计时 ---
            start_time_display = time.time()

            cv2.imshow("origin", src_display)
            cv2.imshow("oblique", oblique)

            # 显示带裁剪框的斜视图（如果生成了）
            if vis_oblique_with_rect is not None:
                cv2.imshow("oblique_crop1", vis_oblique_with_rect)

            cv2.imshow("oblique_crop2", cropped_oblique)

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