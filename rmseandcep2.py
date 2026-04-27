import pandas as pd
import numpy as np
from datetime import timedelta
from pyproj import Geod
import matplotlib
import matplotlib.pyplot as plt

matplotlib.rcParams['font.sans-serif'] = ['SimHei']
matplotlib.rcParams['axes.unicode_minus'] = False

# 文件路径
gps_path = r"J:\西安\06houchongjidi\第三组\第三组GPS.xlsx"
vns_path = r"E:\MyVNS\20250602_001207_kalman_timecompressed.csv"

# 读取数据
gps_df = pd.read_excel(gps_path, header=None, names=["lat", "lon", "alt"])
vns_df = pd.read_csv(vns_path)
vns_df.columns = ["timestamp", "lon", "lat", "alt", "heading"]
vns_df["timestamp"] = pd.to_datetime(vns_df["timestamp"])

# 构造 GPS 时间戳（1Hz）
gps_start_time = vns_df["timestamp"].iloc[0]
gps_df["timestamp"] = [gps_start_time + timedelta(seconds=4 * i) for i in range(len(gps_df))]


# 对齐视觉数据
vns_downsampled = pd.merge_asof(
    gps_df[["timestamp"]],
    vns_df[["timestamp", "lat", "lon", "alt"]],
    on="timestamp",
    direction="nearest",
    tolerance=pd.Timedelta(seconds=0.5)
)

valid_mask = vns_downsampled["lat"].notna()
gps_df = gps_df[valid_mask].reset_index(drop=True)
vns_downsampled = vns_downsampled[valid_mask].reset_index(drop=True)

# 创建 Geod 对象
geod = Geod(ellps="WGS84")

# 初始化误差数组
h_errors = []
v_errors = []
lon_errors_m = []
lat_errors_m = []

for i in range(len(gps_df)):
    # 经纬度地面误差
    fwd_az, back_az, horiz_dist = geod.inv(
        gps_df.loc[i, "lon"], gps_df.loc[i, "lat"],
        vns_downsampled.loc[i, "lon"], vns_downsampled.loc[i, "lat"]
    )
    h_errors.append(horiz_dist)
    v_errors.append(gps_df.loc[i, "alt"] - vns_downsampled.loc[i, "alt"])

    # 单独算经度误差（单位转换为米）
    dlon = gps_df.loc[i, "lon"] - vns_downsampled.loc[i, "lon"]
    dlat = gps_df.loc[i, "lat"] - vns_downsampled.loc[i, "lat"]
    lat_m = dlat * 111320
    lon_m = dlon * 40075000 * np.cos(np.deg2rad((gps_df.loc[i, "lat"] + vns_downsampled.loc[i, "lat"]) / 2)) / 360
    lon_errors_m.append(lon_m)
    lat_errors_m.append(lat_m)

# 转换为数组
h_errors = np.array(h_errors)
v_errors = np.array(v_errors)
lon_errors_m = np.array(lon_errors_m)
lat_errors_m = np.array(lat_errors_m)

# === 计算 RMSE & CEP50 ===
rmse = lambda x: np.sqrt(np.mean(x**2))
cep50 = lambda x: np.percentile(np.abs(x), 50)

print("➡️ RMSE（单位：米）")
print(f"  纬度 RMSE:   {rmse(lat_errors_m):.3f}")
print(f"  经度 RMSE:   {rmse(lon_errors_m):.3f}")
print(f"  高度 RMSE:   {rmse(v_errors):.3f}")
print(f"  水平 RMSE:   {rmse(h_errors):.3f}\n")

print("➡️ CEP50（单位：米）")
print(f"  纬度 CEP50:  {cep50(lat_errors_m):.3f}")
print(f"  经度 CEP50:  {cep50(lon_errors_m):.3f}")
print(f"  高度 CEP50:  {cep50(v_errors):.3f}")
print(f"  水平 CEP50:  {cep50(h_errors):.3f}")

# === 绘图 ===
time_axis = gps_df["timestamp"]

plt.figure(figsize=(12, 8))

plt.subplot(2, 2, 1)
plt.plot(time_axis, lon_errors_m)
plt.title("经度误差（米）")
plt.xlabel("时间")
plt.ylabel("误差（米）")
plt.grid(True)

plt.subplot(2, 2, 2)
plt.plot(time_axis, lat_errors_m)
plt.title("纬度误差（米）")
plt.xlabel("时间")
plt.ylabel("误差（米）")
plt.grid(True)

plt.subplot(2, 2, 3)
plt.plot(time_axis, v_errors)
plt.title("高度误差（米）")
plt.xlabel("时间")
plt.ylabel("误差（米）")
plt.grid(True)

plt.subplot(2, 2, 4)
plt.plot(time_axis, h_errors)
plt.title("水平误差（米）")
plt.xlabel("时间")
plt.ylabel("误差（米）")
plt.grid(True)

plt.tight_layout()
plt.show()
