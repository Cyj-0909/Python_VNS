import cv2
import os

video_path = r"J:\西安\06houchongjidi\anguang.mp4"
output_folder = r"J:\anguangpicture"

# 创建输出文件夹（如果不存在）
os.makedirs(output_folder, exist_ok=True)

# 打开视频
cap = cv2.VideoCapture(video_path)

# 获取帧率（每秒多少帧）
fps = cap.get(cv2.CAP_PROP_FPS)

# 当前帧编号
frame_id = 0
saved_count = 0

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    # 每秒一帧：例如 fps=30 时，保存第0帧、第30帧、第60帧……
    if frame_id % int(fps) == 0:
        filename = os.path.join(output_folder, f"frame_{saved_count:05d}.jpg")
        cv2.imwrite(filename, frame)
        saved_count += 1

    frame_id += 1

cap.release()
print(f"保存完成，总共保存 {saved_count} 帧。")
