# MyVNS_V5 视觉导航匹配程序

`MyVNS_V5` 是一套基于 OpenCV、GDAL 和 PyQt5 的视觉导航/场景匹配实验程序。主程序通过 GUI 输入相机参数、GPS 初值、参考影像路径和视频路径，然后启动视觉匹配线程，从无人机/相机视频中估计当前位置，并输出原始视觉定位结果和 Kalman 滤波后的定位结果。

## 主要功能

- 基于参考地图影像和视频帧进行 SIFT 特征匹配。
- 根据 GPS 初值、飞行高度和航向角，从 GeoTIFF 参考图中裁剪候选匹配区域。
- 使用仿射变换/单应变换估计当前帧到参考图的几何关系。
- 将图像像素坐标和经纬度坐标互相转换。
- 使用 8 维 Kalman 滤波器平滑经度、纬度、高度、航向及其速度项。
- 提供 PyQt5 图形界面，用于配置参数、启动/停止匹配、查看运行日志和系统资源占用。
- 附带相机标定、视频抽帧、倾斜视角模拟、误差统计和轨迹绘图等辅助脚本。

## 目录结构

| 文件 | 作用 |
| --- | --- |
| `main.py` | GUI 程序入口，启动 `VOGUI` 主窗口。 |
| `gui.py` | PyQt5 图形界面，负责参数输入、启动/停止 VO、显示日志、写出 CSV。 |
| `visual_odometry.py` | 核心视觉导航逻辑，包含视频读取、GPS 辅助定位、帧间匹配、重定位和 Kalman 输出。 |
| `coordinate_converter.py` | 基于 GDAL/OSR 的 GeoTIFF 坐标转换，支持像素坐标、投影坐标、经纬度之间的转换。 |
| `geometric_transform.py` | 估计仿射变换和单应矩阵，并检查变换矩阵是否合理。 |
| `kalman_filter.py` | 8 维 Kalman 滤波器，用于定位结果平滑和状态备份/恢复。 |
| `utils.py` | 图像裁剪、矩形规整、旋转校正和变换矩阵生成等工具函数。 |
| `settings.py` | 默认配置，包括相机内参、原始/处理分辨率、GPS 初值和线程锁。 |
| `gpusift.py` | 打印 OpenCV 编译信息，用于检查当前 OpenCV 是否带 CUDA/GPU 支持。 |
| `ziplocalization.py` | 相机标定 GUI，支持棋盘格图像导入、标定结果显示和误差绘图。 |
| `qingxie.py`, `qingxie2.py` | 倾斜视角/透视变换模拟与校正实验脚本。 |
| `rmseandcep.py`, `rmseandcep2.py`, `rmseandcep3.py` | 视觉定位结果与 GPS 真值的误差评估脚本，计算 RMSE、CEP50 并绘图。 |
| `sanzhangduibitu.py`, `huitu.py` | 轨迹对比和流程示意图绘制脚本。 |
| `qiequshipin.py` | 视频抽帧脚本。 |
| `extractbenchmark.py` | 从文本数据中提取经纬度、高度和图像 ID。 |
| `data1.txt`, `filtered_data.txt` | 实验数据文件。 |

## 环境依赖

建议使用 Anaconda/Miniconda 创建独立环境。代码中用到了以下主要库：

```bash
pip install numpy opencv-python PyQt5 psutil pandas matplotlib scipy geopy pyproj pillow
```

GDAL/OSR 建议通过 conda 安装，Windows 下直接 pip 安装 GDAL 经常会遇到编译或版本问题：

```bash
conda install -c conda-forge gdal
```

如果需要检查 OpenCV 是否启用了 CUDA/GPU 支持，可以运行：

```bash
python gpusift.py
```

查看输出中的 `CUDA`、`NVIDIA CUDA`、`cuDNN` 等编译信息。

## 输入数据要求

主程序需要两个路径：

1. 参考影像文件夹

   文件夹中至少需要包含：

   - 一个 `.jpg` 或 `.JPG` 参考图像。
   - 一个 `.tif` 或 `.TIF` GeoTIFF 文件，用于提供地理坐标和投影信息。

   `visual_odometry.py` 会自动取文件夹中的第一个 JPG 和第一个 TIF 作为参考数据。

2. 视频文件

   GUI 中选择待匹配的视频文件，程序会用 `cv2.VideoCapture` 读取，并将每帧缩放到处理分辨率。

另外需要在 GUI 中设置：

- 相机内参：`Fx`、`Fy`
- 原始分辨率：`raw_width`、`raw_height`
- 处理分辨率：`process_width`、`process_height`
- 初始 GPS：经度、纬度、高度、航向角

## 运行方式

进入本目录后运行：

```bash
cd Heuristic/MyVNS_V5
python main.py
```

在界面中依次完成：

1. 设置相机参数和分辨率。
2. 填写或选择参考影像文件夹。
3. 选择待处理视频。
4. 填写 GPS 初值和航向角。
5. 点击 `Update Settings`。
6. 点击 `Start Matching` 开始匹配。
7. 需要停止时点击 `Stop Matching`。

程序运行后会在界面日志区显示视觉定位和 Kalman 滤波结果。

## 输出结果

当前 GUI 默认把结果写到：

```text
E:\MyVNS
```

输出文件包括：

- `YYYYMMDD_HHMMSS.csv`：原始视觉定位结果。
- `YYYYMMDD_HHMMSS_kalman.csv`：Kalman 滤波后的定位结果。

CSV 字段主要包括：

- 时间戳
- 经度
- 纬度
- 高度
- 航向角

如果要修改输出目录，可以在 `gui.py` 的 `start_scene_matching()` 中修改 `output_folder`。

## 核心流程

1. `main.py` 创建 Qt 应用并显示 `VOGUI`。
2. `gui.py` 收集参数，构造 `voconfig`，创建 `VO` 实例。
3. `visual_odometry.py` 启动多个线程：
   - `load_video`：读取视频帧并缓存当前 GPS 信息。
   - `optimizeGPS`：根据 GPS 初值裁剪参考地图区域并匹配。
   - `track`：进行连续帧跟踪和定位结果输出。
   - `optimizeF2F`：执行帧间优化。
4. `coordinate_converter.py` 根据 GeoTIFF 信息完成像素坐标和经纬度转换。
5. `geometric_transform.py` 估计当前帧和参考图之间的变换矩阵。
6. `kalman_filter.py` 对定位结果进行滤波。
7. `gui.py` 从队列中读取结果，显示到日志窗口并写入 CSV。

## 辅助脚本

### 相机标定

```bash
python ziplocalization.py
```

打开标定 GUI 后选择棋盘格图片文件夹，设置棋盘格行列数和单元格尺寸，点击开始标定。

### 视频抽帧

```bash
python qiequshipin.py
```

该脚本中视频路径和输出路径是硬编码的，运行前需要先修改：

- `video_path`
- `output_folder`

### 误差评估

```bash
python rmseandcep.py
python rmseandcep2.py
python rmseandcep3.py
```

这些脚本用于将视觉定位结果与 GPS 数据对齐，计算经度、纬度、高度、水平误差的 RMSE 和 CEP50。脚本中的数据路径是硬编码的，运行前需要改成自己的 GPS 文件和 VNS/Kalman CSV 文件。

### 倾斜视角模拟和校正

```bash
python qingxie.py
python qingxie2.py
```

用于生成倾斜视角图像、裁剪中心区域，并测试透视校正效果。

## 注意事项

- `coordinate_converter.py` 中写死了 `PROJ_LIB` 路径：`E:\Anaconda\envs\DL\Library\share\proj`。如果你的 conda 环境不同，需要修改为本机实际路径，或者在系统环境变量中配置 `PROJ_LIB`。
- 多个实验脚本里存在硬编码数据路径，例如 `J:\...`、`E:\MyVNS\...`、`C:/Users/Admin/Desktop/...`。换机器运行前需要统一修改。
- 部分源码注释和界面文字出现乱码，这是文件编码或历史保存格式导致的显示问题，不代表算法逻辑一定错误。建议后续统一转成 UTF-8。
- `visual_odometry.py` 中使用了 `cv2.SIFT_create()`。较新的 OpenCV 已内置 SIFT；如果报错，需要升级 OpenCV。
- GUI 输出 CSV 的表头目前也存在乱码，后续如果要做稳定实验，建议先清理编码和字段名。

## 后续建议

- 把所有硬编码路径改成配置文件或 GUI 可选项。
- 增加 `requirements.txt` 或 `environment.yml`，便于复现实验环境。
- 清理源码编码，统一保存为 UTF-8。
- 将实验脚本中的路径参数化，避免误操作覆盖旧数据。
- 为坐标转换、Kalman 滤波和误差评估补充小规模测试数据。
