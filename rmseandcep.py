# import pandas as pd
# import numpy as np
# from datetime import datetime, timedelta
# from scipy.interpolate import interp1d
# from geopy.distance import geodesic
# import matplotlib.pyplot as plt
#
# # 设置中文字体，避免中文乱码
# plt.rcParams['font.sans-serif'] = ['SimHei']
# plt.rcParams['axes.unicode_minus'] = False
#
# # 文件路径
# gps_path = r"J:\西安\06houchongjidi\第三组GPS.xlsx"
# vns_path = r"E:\MyVNS\20250602_001207_kalman_timecompressed.csv"
#
# print("加载视觉定位数据...")
# # 读取视觉数据
# vns_df = pd.read_csv(vns_path)
# vns_df.columns = ['timestamp', 'lon', 'lat', 'alt', 'yaw']
# vns_df['timestamp'] = pd.to_datetime(vns_df['timestamp'])
#
# print("加载 GPS 数据...")
# # 读取 GPS 数据（假设 GPS 的第一行和视觉第一行同步）
# gps_df = pd.read_excel(gps_path, header=None)
# gps_df.columns = ['lat', 'lon', 'alt']
# gps_df = gps_df.iloc[:len(vns_df)//int(len(vns_df)/len(gps_df))]  # 保证 GPS 和视觉对齐
#
# # 构造 GPS 时间戳
# gps_start = vns_df['timestamp'].iloc[0]
# gps_timestamps = [gps_start + timedelta(seconds=i) for i in range(len(gps_df))]
# gps_df['timestamp'] = gps_timestamps
#
# print("构造插值函数...")
# # 插值构造函数
# def build_interp(df, column):
#     return interp1d(df['timestamp'].astype(np.int64), df[column], kind='linear', fill_value='extrapolate')
#
# lat_interp = build_interp(gps_df, 'lat')
# lon_interp = build_interp(gps_df, 'lon')
# alt_interp = build_interp(gps_df, 'alt')
#
# print("计算误差...")
# # 插值后的 Ground Truth
# vns_time_int = vns_df['timestamp'].astype(np.int64)
# vns_df['gt_lat'] = lat_interp(vns_time_int)
# vns_df['gt_lon'] = lon_interp(vns_time_int)
# vns_df['gt_alt'] = alt_interp(vns_time_int)
#
# # 误差（纬度、经度、高度）
# vns_df['lat_err'] = vns_df['lat'] - vns_df['gt_lat']
# vns_df['lon_err'] = vns_df['lon'] - vns_df['gt_lon']
# vns_df['alt_err'] = vns_df['alt'] - vns_df['gt_alt']
#
# # 水平误差（米）
# def compute_2d_distance(row):
#     return geodesic((row['lat'], row['lon']), (row['gt_lat'], row['gt_lon'])).meters
# vns_df['horizontal_error'] = vns_df.apply(compute_2d_distance, axis=1)
#
# # 统计指标函数
# def rmse(x): return np.sqrt(np.mean(np.square(x)))
# def cep50(x): return np.percentile(np.abs(x), 50)
#
# # 原始单位 RMSE/CEP
# lat_rmse = rmse(vns_df['lat_err'])
# lon_rmse = rmse(vns_df['lon_err'])
# alt_rmse = rmse(vns_df['alt_err'])
#
# lat_cep = cep50(vns_df['lat_err'])
# lon_cep = cep50(vns_df['lon_err'])
# alt_cep = cep50(vns_df['alt_err'])
#
# hor_rmse = rmse(vns_df['horizontal_error'])
# hor_cep = cep50(vns_df['horizontal_error'])
#
# # 经纬度单位换算
# mean_lat = vns_df['gt_lat'].mean()
# lat_factor = 111000  # 每度纬度 ≈ 111 km
# lon_factor = 111000 * np.cos(np.deg2rad(mean_lat))
#
# lat_rmse_m = lat_rmse * lat_factor
# lon_rmse_m = lon_rmse * lon_factor
# lat_cep_m = lat_cep * lat_factor
# lon_cep_m = lon_cep * lon_factor
#
# # 打印统计
# print("\n📊 误差统计：")
# print(f"✅ 纬度 RMSE:  {lat_rmse:.6f}° ≈ {lat_rmse_m:.2f} m  | CEP50: {lat_cep:.6f}° ≈ {lat_cep_m:.2f} m")
# print(f"✅ 经度 RMSE:  {lon_rmse:.6f}° ≈ {lon_rmse_m:.2f} m  | CEP50: {lon_cep:.6f}° ≈ {lon_cep_m:.2f} m")
# print(f"✅ 高度 RMSE:  {alt_rmse:.2f} m     | CEP50: {alt_cep:.2f} m")
# print(f"➡️ 水平 RMSE: {hor_rmse:.3f} meters | CEP50: {hor_cep:.3f} meters")
#
# # 绘制误差图
# fig, axs = plt.subplots(4, 1, figsize=(12, 12), sharex=True)
#
# # 纬度误差
# axs[0].plot(vns_df['timestamp'], vns_df['lat_err'], color='blue', label='纬度误差 (°)')
# axs[0].set_ylabel("纬度误差 (°)")
# axs[0].legend()
# axs[0].grid(True)
#
# # 经度误差
# axs[1].plot(vns_df['timestamp'], vns_df['lon_err'], color='green', label='经度误差 (°)')
# axs[1].set_ylabel("经度误差 (°)")
# axs[1].legend()
# axs[1].grid(True)
#
# # 高度误差
# axs[2].plot(vns_df['timestamp'], vns_df['alt_err'], color='orange', label='高度误差 (m)')
# axs[2].set_ylabel("高度误差 (m)")
# axs[2].legend()
# axs[2].grid(True)
#
# # 水平误差
# axs[3].plot(vns_df['timestamp'], vns_df['horizontal_error'], color='red', label='水平误差 (m)')
# axs[3].set_ylabel("水平误差 (m)")
# axs[3].legend()
# axs[3].grid(True)
#
# # 通用设置
# plt.xlabel("时间")
# plt.suptitle("视觉定位误差分维度随时间变化图", fontsize=14)
# plt.tight_layout(rect=[0, 0, 1, 0.96])
# plt.show()
import pandas as pd
import numpy as np
from datetime import timedelta
from scipy.interpolate import interp1d
from geopy.distance import geodesic
import matplotlib.pyplot as plt

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False

# 文件路径
gps_path = r"J:\西安\06houchongjidi\第一组\第一组GPS.xlsx"
vns_path = r"J:\西安\06houchongjidi\第一组\20250602_184858_kalman_timecompressed.csv"

print("加载视觉定位数据...")
# 读取视觉数据
vns_df = pd.read_csv(vns_path)
vns_df.columns = ['timestamp', 'lon', 'lat', 'alt', 'yaw']
vns_df['timestamp'] = pd.to_datetime(vns_df['timestamp'])

print("加载 GPS 数据...")
# 读取 GPS 数据
gps_df = pd.read_excel(gps_path, header=None)
gps_df.columns = ['lat', 'lon', 'alt']

# GPS 为 4Hz，每 0.25 秒一帧
gps_start = vns_df['timestamp'].iloc[0]
gps_interval_sec = 1 / 4  # 0.25秒
gps_timestamps = [
    gps_start + timedelta(seconds=i * gps_interval_sec) for i in range(len(gps_df))
]
gps_df['timestamp'] = gps_timestamps

print("构造插值函数...")
# 构造插值函数
def build_interp(df, column):
    return interp1d(df['timestamp'].astype(np.int64), df[column],
                    kind='linear', fill_value='extrapolate')

lat_interp = build_interp(gps_df, 'lat')
lon_interp = build_interp(gps_df, 'lon')
alt_interp = build_interp(gps_df, 'alt')

print("计算误差...")
vns_time_int = vns_df['timestamp'].astype(np.int64)
vns_df['gt_lat'] = lat_interp(vns_time_int)
vns_df['gt_lon'] = lon_interp(vns_time_int)
vns_df['gt_alt'] = alt_interp(vns_time_int)

# 误差计算
vns_df['lat_err'] = vns_df['lat'] - vns_df['gt_lat']
vns_df['lon_err'] = vns_df['lon'] - vns_df['gt_lon']
vns_df['alt_err'] = vns_df['alt'] - vns_df['gt_alt']

def compute_2d_distance(row):
    return geodesic((row['lat'], row['lon']), (row['gt_lat'], row['gt_lon'])).meters
vns_df['horizontal_error'] = vns_df.apply(compute_2d_distance, axis=1)

# 统计指标函数
def rmse(x): return np.sqrt(np.mean(np.square(x)))
def cep50(x): return np.percentile(np.abs(x), 50)

# 角度单位误差
lat_rmse = rmse(vns_df['lat_err'])
lon_rmse = rmse(vns_df['lon_err'])
alt_rmse = rmse(vns_df['alt_err'])

lat_cep = cep50(vns_df['lat_err'])
lon_cep = cep50(vns_df['lon_err'])
alt_cep = cep50(vns_df['alt_err'])

hor_rmse = rmse(vns_df['horizontal_error'])
hor_cep = cep50(vns_df['horizontal_error'])

# 经纬度单位换算成米
mean_lat = vns_df['gt_lat'].mean()
lat_factor = 111000
lon_factor = 111000 * np.cos(np.deg2rad(mean_lat))

lat_rmse_m = lat_rmse * lat_factor
lon_rmse_m = lon_rmse * lon_factor
lat_cep_m = lat_cep * lat_factor
lon_cep_m = lon_cep * lon_factor

# 打印统计
print("\n📈 误差评估（单位：米）：")
print(f"✅ 纬度 RMSE  : {lat_rmse_m:.3f} m")
print(f"✅ 经度 RMSE  : {lon_rmse_m:.3f} m")
print(f"✅ 高度 RMSE  : {alt_rmse:.3f} m")
print(f"✅ 水平 RMSE  : {hor_rmse:.3f} m")
print(f"✅ 纬度 CEP50 : {lat_cep_m:.3f} m")
print(f"✅ 经度 CEP50 : {lon_cep_m:.3f} m")
print(f"✅ 高度 CEP50 : {alt_cep:.3f} m")
print(f"✅ 水平 CEP50 : {hor_cep:.3f} m")

# 将角度误差转换为米
vns_df['lat_err_m'] = vns_df['lat_err'] * lat_factor
vns_df['lon_err_m'] = vns_df['lon_err'] * lon_factor

# 绘图
fig, axs = plt.subplots(4, 1, figsize=(12, 12), sharex=True)

axs[0].plot(vns_df['timestamp'], vns_df['lat_err_m'], color='blue', label='纬度误差 (m)')
axs[0].set_ylabel("纬度误差 (m)")
axs[0].legend()
axs[0].grid(True)

axs[1].plot(vns_df['timestamp'], vns_df['lon_err_m'], color='green', label='经度误差 (m)')
axs[1].set_ylabel("经度误差 (m)")
axs[1].legend()
axs[1].grid(True)

axs[2].plot(vns_df['timestamp'], vns_df['alt_err'], color='orange', label='高度误差 (m)')
axs[2].set_ylabel("高度误差 (m)")
axs[2].legend()
axs[2].grid(True)

axs[3].plot(vns_df['timestamp'], vns_df['horizontal_error'], color='red', label='水平误差 (m)')
axs[3].set_ylabel("水平误差 (m)")
axs[3].legend()
axs[3].grid(True)

plt.xlabel("时间")
plt.suptitle("视觉定位误差分维度随时间变化图", fontsize=14)
plt.tight_layout(rect=[0, 0, 1, 0.96])
plt.show()
