import pandas as pd
import numpy as np
from datetime import timedelta
from geopy.distance import geodesic
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False
import matplotlib.font_manager as fm
emoji_font = fm.FontProperties(fname="C:/Windows/Fonts/seguiemj.ttf")  # Windows 下的 emoji 字体

# 📁 文件路径
gps_path = r"J:\西安\06houchongjidi\第三组GPS.xlsx"
vns_path = r"E:\MyVNS\20250602_001207_kalman_timecompressed.csv"

# 📥 加载数据
gps_df = pd.read_excel(gps_path, header=None, names=['lat', 'lon', 'alt'])
vns_df = pd.read_csv(vns_path, names=['timestamp', 'lon', 'lat', 'alt', 'yaw'], skiprows=1)
vns_df['timestamp'] = pd.to_datetime(vns_df['timestamp'])

# ⚙️ 构造 GPS 时间戳（从视觉起点开始，每秒加一）
gps_start_time = vns_df['timestamp'].iloc[0]
gps_df['timestamp'] = [gps_start_time + timedelta(seconds=i) for i in range(len(gps_df))]

# 📐 开始窗口平滑匹配
lat_errors_m, lon_errors_m, alt_errors_m, horizontal_errors_m = [], [], [], []

for _, gps_row in gps_df.iterrows():
    gps_time = gps_row['timestamp']
    window_mask = (vns_df['timestamp'] >= gps_time - timedelta(seconds=0.1)) & \
                  (vns_df['timestamp'] <= gps_time + timedelta(seconds=0.1))
    window = vns_df[window_mask]

    if window.empty:
        continue  # 无匹配项

    # 取窗口中视觉定位均值
    mean_lat = window['lat'].mean()
    mean_lon = window['lon'].mean()
    mean_alt = window['alt'].mean()

    # 计算误差（纬度、经度转为米）
    gps_pos = (gps_row['lat'], gps_row['lon'])
    vns_pos = (mean_lat, mean_lon)

    horiz_err = geodesic(gps_pos, vns_pos).meters
    lat_err_m = geodesic((gps_row['lat'], gps_row['lon']), (mean_lat, gps_row['lon'])).meters
    lon_err_m = geodesic((gps_row['lat'], gps_row['lon']), (gps_row['lat'], mean_lon)).meters
    if mean_lat < gps_row['lat']:
        lat_err_m *= -1
    if mean_lon < gps_row['lon']:
        lon_err_m *= -1
    alt_err_m = mean_alt - gps_row['alt']

    # 收集误差
    lat_errors_m.append(lat_err_m)
    lon_errors_m.append(lon_err_m)
    alt_errors_m.append(alt_err_m)
    horizontal_errors_m.append(horiz_err)


# 📊 误差指标
def rmse(x): return np.sqrt(np.mean(np.square(x)))


def cep50(x): return np.percentile(np.abs(x), 50)


print("\n📈 误差评估（单位：米）：")
print(f"✅ 纬度 RMSE  : {rmse(lat_errors_m):.3f} m")
print(f"✅ 经度 RMSE  : {rmse(lon_errors_m):.3f} m")
print(f"✅ 高度 RMSE  : {rmse(alt_errors_m):.3f} m")
print(f"✅ 水平 RMSE  : {rmse(horizontal_errors_m):.3f} m")

print(f"✅ 纬度 CEP50 : {cep50(lat_errors_m):.3f} m")
print(f"✅ 经度 CEP50 : {cep50(lon_errors_m):.3f} m")
print(f"✅ 高度 CEP50 : {cep50(alt_errors_m):.3f} m")
print(f"✅ 水平 CEP50 : {cep50(horizontal_errors_m):.3f} m")

# 🖼️ 绘图
timestamps = gps_df['timestamp'][:len(lat_errors_m)]  # 截断到有效匹配数目

fig, axs = plt.subplots(4, 1, figsize=(12, 12), sharex=True)

axs[0].plot(timestamps, lat_errors_m, label='纬度误差 (m)', color='blue')
axs[0].set_ylabel("纬度误差 (m)")
axs[0].legend()
axs[0].grid(True)

axs[1].plot(timestamps, lon_errors_m, label='经度误差 (m)', color='green')
axs[1].set_ylabel("经度误差 (m)")
axs[1].legend()
axs[1].grid(True)

axs[2].plot(timestamps, alt_errors_m, label='高度误差 (m)', color='orange')
axs[2].set_ylabel("高度误差 (m)")
axs[2].legend()
axs[2].grid(True)

axs[3].plot(timestamps, horizontal_errors_m, label='水平误差 (m)', color='red')
axs[3].set_ylabel("水平误差 (m)")
axs[3].legend()
axs[3].grid(True)

plt.xlabel("时间")
plt.suptitle("方法三：窗口平滑匹配下的定位误差", fontsize=14)
plt.tight_layout(rect=[0, 0, 1, 0.96])
plt.show()
