from pathlib import Path

# 输入文件路径
input_path = Path("C:/Users/Admin/Desktop/data.txt")
output_path = input_path.with_name("filter_data.txt")

with input_path.open("r", encoding="utf-8") as infile, output_path.open("w", encoding="utf-8") as outfile:
    outfile.write("纬度,经度,高度,图像ID\n")  # 写入表头
    for line in infile:
        parts = line.strip().split()  # 自动适配多个空格
        if len(parts) >= 19:
            # 正确索引提取字段（确保顺序）
            lat = parts[12]
            lon = parts[13]
            alt = parts[14]
            image_id = parts[18]
            outfile.write(f"{lat},{lon},{alt},{image_id}\n")

print(f"✅ 成功提取字段并保存至：{output_path}")
