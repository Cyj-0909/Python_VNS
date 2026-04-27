import pandas as pd
import matplotlib.pyplot as plt

# 加载数据（注意编码）
gps_df = pd.read_excel(r"J:\西安\06houchongjidi\第三组\第三组GPS.xlsx")
vns_df = pd.read_csv(r"E:\MyVNS\20250602_184858.csv", encoding="gbk")
kalman_df = pd.read_csv(r"E:\MyVNS\20250602_184858_kalman.csv", encoding="gbk")

# 确保列名无空格
vns_df.columns = vns_df.columns.str.strip()
kalman_df.columns = kalman_df.columns.str.strip()

# 取出纬度为X， 经度为Y
gps_x = gps_df["纬度"]
gps_y = gps_df["经度"]

vns_x = vns_df["纬度"]
vns_y = vns_df["经度"]

kalman_x = kalman_df["滤波后纬度"]
kalman_y = kalman_df["滤波后经度"]

# 绘图
plt.figure(figsize=(10, 8))
plt.plot(gps_x, gps_y, label="GPS 原始轨迹", linestyle='--', marker='o', markersize=3)
plt.plot(vns_x, vns_y, label="VNS 估计轨迹", linestyle='-', marker='x', markersize=3)
plt.plot(kalman_x, kalman_y, label="卡尔曼滤波轨迹", linestyle='-', marker='s', markersize=3)

# 标注坐标轴（纬度为 X，经度为 Y）
plt.xlabel("纬度 (Latitude)")
plt.ylabel("经度 (Longitude)")
plt.title("三种轨迹对比图（纬度为X，经度为Y）")
plt.legend()
plt.grid()
plt.tight_layout()
plt.show()
