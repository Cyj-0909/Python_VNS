import threading
import queue
import time
import cv2
import math
import numpy as np
from coordinate_converter import CoordinateConverter
from geometric_transform import GeometricTransformEstimator
from kalman_filter import KalmanFilter8D
from utils import crop, rotate, generateTransformMatrix, rect
import os

class FixedQueue(queue.Queue):
    def __init__(self, maxsize):
        super().__init__(maxsize)

    def safe_put(self, item):
        if self.full():
            try:
                self.get_nowait()
            except queue.Empty:
                pass
        self.put_nowait(item)

class VO:
    def __init__(self, voconfig, settings, video_path, output_queue):
        self.last_time = None  # 记录上一次时间戳
        self.is_updating = True  # 新增标志位
        self.is_running = True  # 新增标志位
        self.WIDTH = voconfig['process_width']
        self.HEIGHT = voconfig['process_height']

        base_folder = voconfig['base_path']

        # 检查文件夹是否存在
        if not os.path.isdir(base_folder):
            raise RuntimeError(f"基准图文件夹不存在: {base_folder}")

        # 在文件夹中查找 .tif 和 .jpg 文件
        # 返回一个数组
        tif_files = [f for f in os.listdir(base_folder) if f.lower().endswith('.tif') or f.lower().endswith('.TIF')]
        jpg_files = [f for f in os.listdir(base_folder) if f.lower().endswith('.jpg') or f.lower().endswith('.JPG')]

        if not tif_files:
            raise RuntimeError(f"基准地理信息文件（.tif）在文件夹 {base_folder} 中不存在")
        if not jpg_files:
            raise RuntimeError(f"基准图像文件（.jpg）在文件夹 {base_folder} 中不存在")

        # 使用找到的文件名
        tif_path = os.path.join(base_folder, tif_files[0])
        jpg_path = os.path.join(base_folder, jpg_files[0])

        # 加载基准图像
        self.baseImage = cv2.imread(jpg_path)
        if self.baseImage is None:
            raise RuntimeError(f"无法打开基准图像 (JPG): {jpg_path}")

        # 加载地理信息
        self.gdal = CoordinateConverter(tif_path, voconfig)

        self.mutex = threading.Lock()
        self.is_initialized = threading.Event()
        self.is_stopped = threading.Event()
        self.to_optimize = threading.Event()

        self.preDes = None
        self.preKpts = []

        self.G = None
        self.keyDes = None
        self.keyKpts = []

        # self.queGPSFrame = queue.Queue(300)
        # self.queImage = queue.Queue(300)
        # self.queKeyFrame = queue.Queue(300)
        # self.queFrame = queue.Queue(300)
        self.queGPSFrame = FixedQueue(300)
        self.queImage = FixedQueue(300)
        self.queKeyFrame = FixedQueue(300)
        self.queFrame = FixedQueue(300)

        self.settings = settings

        self.video_path = video_path
        self.output_queue = output_queue

        # 初始化线程
        self.init_threads()
        #Kalman filter8D
        self.kf = KalmanFilter8D()
        #self.last_obs = None  # 建议也初始化
        self.kalman_csv_path = ""
        self.failure_count = 0  # 连续失败计数
        self.gps_failure_count = 0
        self.preKpts_img = None
        self.velocitydt = None

    def init_threads(self):
        # 启动线程
        self.gps_thread = threading.Thread(target=self.optimizeGPS)
        self.track_thread = threading.Thread(target=self.track)
        self.optimize_thread = threading.Thread(target=self.optimizeF2F)
        self.load_video_thread = threading.Thread(target=self.load_video)

        self.gps_thread.start()
        self.track_thread.start()
        self.optimize_thread.start()
        self.load_video_thread.start()

    def load_video(self):
        try:
            cap = cv2.VideoCapture(self.video_path)
            if not cap.isOpened():
                raise FileNotFoundError(f"无法打开视频文件: {self.video_path}")
        except Exception as e:
            print(e)
            self.is_stopped.set()
            return

        while not self.is_stopped.is_set():
            ret, frame = cap.read()
            if not ret:
                break  # 视频结束
            frame_resized = cv2.resize(frame, (self.WIDTH, self.HEIGHT))
            # 获取最新的 GPS 数据
            with self.settings.mutex:
                gps_data = self.settings.gps_data.copy()
            yaw_in_radians = gps_data['heading']  # 假设航向角已经是弧度制
            gps_frame = {
                'img': frame_resized,
                'lon': gps_data['longitude'],
                'lat': gps_data['latitude'],
                'height': gps_data['altitude'],
                'yaw': yaw_in_radians,
                'time_stamp': time.time()
            }
            with self.mutex:
                self.queGPSFrame.safe_put(gps_frame)
                self.queImage.safe_put({'img': frame_resized, 'time_stamp': time.time()})
            time.sleep(0.1)  # 控制读取速度，约30帧每秒

        cap.release()

    # GPS 优化线程的处理函数
    def optimizeGPS(self):
        mak = 1.0
        scale = 0.4
        var = [(1.0 / mak) * (1 - scale), (1.0 / mak) * (1 + scale)]

        sift = cv2.SIFT_create()

        while not self.is_stopped.is_set():
            print("---optimizeGPS---")

            try:
                gpsFrame = self.queGPSFrame.get(timeout=1)
                #在从队列中取数据时，最多等待 1 秒钟。
            except queue.Empty:
                continue

            cenLonLat = [gpsFrame['lon'], gpsFrame['lat']]
            ratio = self.WIDTH / self.HEIGHT
            try:
                pt = self.gdal.centerLonLat2Rec(cenLonLat, gpsFrame['height'], gpsFrame['yaw'], ratio)
            except Exception as e:
                print(f"Error in centerLonLat2Rec: {e}")
                continue

            img = gpsFrame['img'].copy()

            G = None
            rotateMat = None
            base = None
            begin = None
            beRot = None
            bCrop = None

            quad = [None] * 4
            #拉伸
            rect(pt, quad)
            image, begin = crop(self.baseImage, quad)
            #cv2.imshow("imageorigin",image)
            if image is None:
                print("optimizeGPS crop image empty")
                continue

            base, rotateMat, beRot = rotate(image, quad, begin)
            if base is None:
                print("optimizeGPS rotate base empty")
                continue

            bCrop = base.shape[:2]
            print(f"bCrop (height, width): {bCrop[0]}, {bCrop[1]}")
            base = cv2.resize(base, (self.WIDTH, self.HEIGHT))
            #cv2.imshow("baseorigin", base)
            base_gray = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)
            img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            #cv2.imshow("current", img_gray)
            #cv2.imshow("GPSinitial", base_gray)

            cropKeyPoint, cropDes = sift.detectAndCompute(base_gray, None)
            curKeyPoint, curDes = sift.detectAndCompute(img_gray, None)

            bf = cv2.BFMatcher()
            matches_knn = bf.knnMatch(curDes, cropDes, k=2)
            matches = []
            thresh = 0.7
            for m, n in matches_knn:
                if m.distance < thresh * n.distance:
                    matches.append(m)

            print("optimizeGPS match size :", len(matches))
            ret, G = GeometricTransformEstimator.comAffine(curKeyPoint, cropKeyPoint, matches)
            print(" G :", G)
            if not ret:
                print("optimizeGPS None")
                self.gps_failure_count += 1
                if self.gps_failure_count >= 5:
                    print("连续失败达到阈值，触发扰动式重定位")
                    self.perturb_and_relocalize()
                    self.gps_failure_count = 0
                continue
            if not GeometricTransformEstimator.isRightG(G, var):
                print("optimizeGPS G failed")
                self.gps_failure_count += 1
                if self.gps_failure_count >= 5:
                    print("G阵不符合要求！连续失败达到阈值，触发扰动式重定位")
                    self.perturb_and_relocalize()
                    self.gps_failure_count = 0
                continue
            else:
                TMatrix = generateTransformMatrix(bCrop, beRot, self.WIDTH, self.HEIGHT, begin, rotateMat)
                G = TMatrix @ G

                if not self.is_initialized.is_set():
                    print("system initialize successfully***")
                    self.preKpts = curKeyPoint
                    self.preDes = curDes.copy()

                    self.keyKpts = curKeyPoint
                    self.keyDes = curDes.copy()
                    self.G = G.copy()

                    self.is_initialized.set()
                else:
                    #系统运行过程中使用
                    print("system optimizeGPS successfully")
                    keyFrame = {'keyPoint': curKeyPoint, 'descriptor': curDes, 'G': G}
                    with self.mutex:
                        self.queKeyFrame.safe_put(keyFrame)

    def force_relocalize(self, fallback_state):
        print("正在执行视觉重捕捉...")

        # 清除状态
        self.is_initialized.clear()
        self.to_optimize.set()
        self.last_obs = None

        # 获取当前滤波状态构造局部图像
        cenLonLat = [fallback_state[0], fallback_state[1]]
        height = fallback_state[2]
        yaw = fallback_state[3]
        ratio = self.WIDTH / self.HEIGHT

        try:
            pt = self.gdal.centerLonLat2Rec(cenLonLat, height, yaw, ratio)
        except Exception as e:
            print(f"centerLonLat2Rec 错误: {e}")
            return

        if self.preKpts_img is None:
            print("无法重定位：self.preKpts_img 为 None")
            return

        img = self.preKpts_img.copy()
        sift = cv2.SIFT_create()

        quad = [None] * 4
        rect(pt, quad)
        image, begin = crop(self.baseImage, quad)
        if image is None:
            print("crop 失败，跳过重定位")
            return

        base, rotateMat, beRot = rotate(image, quad, begin)
        if base is None:
            print("rotate 失败，跳过重定位")
            return

        bCrop = base.shape[:2]
        base = cv2.resize(base, (self.WIDTH, self.HEIGHT))

        base_gray = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)
        img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        cropKeyPoint, cropDes = sift.detectAndCompute(base_gray, None)
        curKeyPoint, curDes = sift.detectAndCompute(img_gray, None)

        bf = cv2.BFMatcher()
        matches_knn = bf.knnMatch(curDes, cropDes, k=2)
        matches = []
        thresh = 0.7
        for m, n in matches_knn:
            if m.distance < thresh * n.distance:
                matches.append(m)

        print("重定位匹配数目:", len(matches))
        mak = 1.0
        scale = 0.4
        var = [(1.0 / mak) * (1 - scale), (1.0 / mak) * (1 + scale)]

        ret, G = GeometricTransformEstimator.comAffine(curKeyPoint, cropKeyPoint, matches)
        if not ret:
            print("重定位匹配失败，G不存在")
            return
        if not GeometricTransformEstimator.isRightG(G, var):
            print("重定位匹配失败，G不合法")
            return

        TMatrix = generateTransformMatrix(bCrop, beRot, self.WIDTH, self.HEIGHT, begin, rotateMat)
        G = TMatrix @ G

        # 更新当前关键帧
        self.preKpts = curKeyPoint
        self.preDes = curDes.copy()
        self.keyKpts = curKeyPoint
        self.keyDes = curDes.copy()
        self.G = G.copy()
        self.is_initialized.set()
        self.gps_failure_count = 0
        print("视觉重定位成功，关键帧已更新！")

        # 使用视觉定位的观测值更新位置，保留卡尔曼速度（修改备份状态，不污染主状态）
        obs = [cenLonLat[0], cenLonLat[1], height, yaw]

        if self.kf.backup_state:
            prev_vel = self.kf.backup_state['x'][4:, 0].tolist()
            z_init = np.array(obs + prev_vel)
            self.kf.backup_state['x'][:, 0] = z_init
            self.kf.backup_state['last_t'] = time.time()
            print("已更新备份Kalman状态（位置更新，速度保留）")
        else:
            print("无备份Kalman状态可更新")

        print("Kalman 状态已更新（位置来自视觉观测，速度保留原滤波状态）")

    def perturb_and_relocalize(self):
        print(
            f"[Debug] is_initialized: {self.is_initialized.is_set()}, preKpts_img is None: {self.preKpts_img is None}")

        if self.preKpts_img is None:
            print("无法扰动重定位，缺少图像")
            return
        else:
            self.kf.restore_full_state()  # 恢复备份的完整状态用于预测
            fallback_state = self.kf.get_state()[:4]  # 从备份状态开始预测

        print("执行扰动式重定位 based on (恢复状态):", fallback_state)
        # 从Kalman滤波器提取位置状态
        lon, lat, h, yaw = fallback_state

        # 从Kalman滤波器提取速度状态
        state = self.kf.get_state()
        vx, vy, vz, vyaw = state[4:8]

        # 关键修正：dt设为真实视频帧率0.04秒（25FPS）
        #dt = 0.05
        num_preds = 30  # 预测30帧，共1.5秒未来轨迹

        max_yaw_change = np.deg2rad(30)  # 航向角最大变化限制为5度（0.087弧度）

        pred_variants = []

        # 轨迹预测重定位点（0.04秒间隔）
        for i in range(num_preds):
            t = (i + 1) * self.velocitydt
            print("the self.velocitydt is", self.velocitydt)
            pred_lon = lon + vx * t
            pred_lat = lat + vy * t
            pred_h = h + vz * t

            raw_pred_yaw = yaw + vyaw * t
            yaw_diff = raw_pred_yaw - yaw
            if abs(yaw_diff) > max_yaw_change:
                print("预测期间yaw过大！只取五度")
                pred_yaw = yaw + np.sign(yaw_diff) * max_yaw_change
            else:
                pred_yaw = raw_pred_yaw

            variant = [pred_lon, pred_lat, pred_h, pred_yaw]
            pred_variants.append(variant)

        # 启发式扰动（基于最后一个预测点）
        delta_lon = 10 / 111000  # 约10米
        delta_lat = 10 / 111000  # 约10米
        delta_h = 5  # ±5米
        delta_yaw = 0.1  # ±0.1弧度
        # 预测的最后一个值
        base_lon, base_lat, base_h, base_yaw = pred_variants[-1]

        perturb_variants = [
            [base_lon + delta_lon, base_lat, base_h, base_yaw],
            [base_lon - delta_lon, base_lat, base_h, base_yaw],
            [base_lon, base_lat + delta_lat, base_h, base_yaw],
            [base_lon, base_lat - delta_lat, base_h, base_yaw],
            [base_lon, base_lat, base_h + delta_h, base_yaw],
            [base_lon, base_lat, base_h - delta_h, base_yaw],
            [base_lon, base_lat, base_h, base_yaw + delta_yaw],
            [base_lon, base_lat, base_h, base_yaw - delta_yaw],
        ]

        total_attempts = 0
        successful = False

        # 尝试轨迹预测点
        start_time = time.time()
        for i, variant in enumerate(pred_variants):
            print(f"尝试预测重定位 Variant #{i + 1}: {variant}")
            self.force_relocalize(variant)
            time.sleep(0.1)
            total_attempts += 1
            print("the total attempts is", total_attempts)

            if self.is_initialized.is_set():
                successful = True
                print(f"预测点 Variant #{i + 1} 重定位成功！对应预测点: {variant}")
                break

        pred_time = time.time() - start_time

        # 如果预测失败，尝试启发式扰动点
        perturb_time = 0
        if not successful:
            perturb_start_time = time.time()
            for i, variant in enumerate(perturb_variants):
                print(f"尝试扰动重定位 Variant #{num_preds + i + 1}: {variant}")
                self.force_relocalize(variant)
                time.sleep(0.1)
                total_attempts += 1

                if self.is_initialized.is_set():
                    successful = True
                    print(f"扰动点 Variant #{num_preds + i + 1} 重定位成功！对应扰动点: {variant}")
                    break
            perturb_time = time.time() - perturb_start_time

        # 统计和报告
        print("=" * 50)
        print(f"预测每次花费的时间：{pred_time}")
        print(f"扰动每次花费的时间: {perturb_time}")
        print(f"总尝试重定位次数：{total_attempts}")
        print(f"轨迹预测点数：{len(pred_variants)}，耗时：{pred_time:.2f}s")
        print(f"扰动点数：{len(perturb_variants)}，耗时：{perturb_time:.2f}s")
        print("=" * 50)

        if not successful:
            print("所有扰动重定位尝试均失败。")

    # 视觉追踪线程的处理函数
    def track(self):
        preH = np.eye(3)
        sift = cv2.SIFT_create()

        count = 0
        times_to_restart = 10
        failure_count = 0
        h_empty_count = 0
        h_invalid_count = 0

        while not self.is_stopped.is_set():
            print("start track")
            if not self.is_initialized.is_set():
                time.sleep(1)
                continue

            try:
                image_ptr = self.queImage.get(timeout=1)
            except queue.Empty:
                continue

            cur = image_ptr['img'].copy()

            if cur is None:
                print(" get cur image empty ")
                continue

            if not self.queKeyFrame.empty():
                with self.mutex:
                    keyFrame = self.queKeyFrame.get()
                    self.keyKpts = keyFrame['keyPoint']
                    self.keyDes = keyFrame['descriptor'].copy()
                    self.G = keyFrame['G'].copy()

            curKpts, curDes = sift.detectAndCompute(cur, None)
            bf = cv2.BFMatcher()
            matches_knn = bf.knnMatch(curDes, self.keyDes, k=2)
            matches = []
            thresh = 0.5
            for m, n in matches_knn:
                if m.distance < thresh * n.distance:
                    matches.append(m)

            ret, H = GeometricTransformEstimator.comHomography(curKpts, self.keyKpts, matches)

            if not ret:
                # 这里要触发五次再重定位，重定位：提取最新的卡尔曼滤波器数据重新进行开始的optimizeGPS线程
                failure_count += 1
                print(f"初始匹配失败，当前连续失败次数: {failure_count}")
                if failure_count >= 5:
                    print("连续5次初始匹配失败，触发重定位！")
                    self.force_relocalize(self.kf.get_state())
                    failure_count = 0
                times_to_restart -= 1
                continue

            cur_corners = np.float32(
                [[0, 0], [0, self.HEIGHT - 1], [self.WIDTH - 1, self.HEIGHT - 1], [self.WIDTH - 1, 0]])

            if GeometricTransformEstimator.isRightH(H):
                print(" right H ")
                print("matches size ", len(matches))
                failure_count = 0
            else:
                print(" error H ")
                matches_h = []
                matches_knn_h = bf.knnMatch(curDes, self.preDes, k=2)
                for m, n in matches_knn_h:
                    if m.distance < thresh * n.distance:
                        matches_h.append(m)

                ret, h = GeometricTransformEstimator.comHomography(curKpts, self.preKpts, matches_h)

                if not ret:
                    print("  h is empty ")
                    # 这里直接两次触发再重定位
                    h_empty_count += 1
                    print(f"回退匹配失败，h为空，当前连续次数: {h_empty_count}")
                    if h_empty_count >= 2:
                        print("连续2次 h为空，触发重定位！")
                        self.force_relocalize(self.kf.get_state())
                        h_empty_count = 0
                    times_to_restart -= 1
                    continue

                #H = preH @ h
                if not GeometricTransformEstimator.isRightH(H):
                    # 这里直接五次触发再重定位
                    h_invalid_count += 1
                    print(f"累计H不合法，当前连续非法次数: {h_invalid_count}")
                    if h_invalid_count >= 5:
                        print("连续5次 H 不合法，触发重定位！")
                        self.force_relocalize(self.kf.get_state())
                        h_invalid_count = 0
                    times_to_restart -= 1
                    continue
                else:
                    H = preH @ h
                    h_invalid_count = 0
                    h_empty_count = 0
                    failure_count = 0

            self.preKpts = curKpts
            self.preDes = curDes.copy()
            preH = H.copy()
            self.preKpts_img = cur.copy()

            dst_corners = cv2.perspectiveTransform(np.array([cur_corners]), (self.G @ H))[0]

            center = np.mean(dst_corners, axis=0)
            lonlat = self.gdal.imagexy2lonlat(center[1], center[0])
            height = self.gdal.getH(dst_corners)

            widthRect = np.linalg.norm(dst_corners[3] - dst_corners[0])
            if not np.isfinite(self.G).all():
                print("G 无效（含 NaN），跳过该帧")
                self.g_nan_count += 1
                if self.g_nan_count >= 5:
                    print("连续5次 G 为 NaN，触发重定位！")
                    self.force_relocalize(self.kf.get_state())
                    self.g_nan_count = 0
                continue
            else:
                self.g_nan_count = 0  # 成功就清零

            if widthRect < 1e-2:
                print("当前H:\n", H)
                print("当前G:\n", self.G)
                print("G@H:\n", self.G @ H)
                print("dst_corners:", dst_corners)
                print("widthRect 过小，跳过该帧")
                continue
            angle = math.acos((dst_corners[3][0] - dst_corners[0][0]) / widthRect)

            if dst_corners[3][1] > dst_corners[0][1]:
                angle = angle  # 顺时针旋转
            else:
                angle = -angle  # 逆时针旋转

            # 输出原始定位
            print(f"lonlat height angle : {lonlat[0]}, {lonlat[1]}, {height} {angle}")

            #self.gps_failure_count = 0

            # 当前时间戳
            cur_time = image_ptr['time_stamp']
            dt = 0.2
            if self.kf.last_t is not None:
                dt = max(cur_time - self.kf.last_t, 1e-6)  # 防止 dt 为 0 = 0.05
                self.velocitydt = dt
                #前一张图和后面一张图的时间
                print("the dt is", dt)

            # 构建观测值和速度
            obs = [lonlat[0], lonlat[1], height, angle]
            with self.mutex:
                self.last_obs = obs

            # 初始化卡尔曼滤波器状态（仅在第一次）
            if self.kf.last_t is None:
                vel = [0, 0, 0, 0]  # 初始速度设为0
                z_init = np.array(obs + vel)
                self.kf.x[:, 0] = z_init
                self.kf.last_t = cur_time
               # self.last_obs = obs
                filtered = self.kf.get_state()  # 初始化也赋一次值
            if self.last_obs is None:
                vel = [0, 0, 0, 0]
            else:
                try:
                    vel = [(a - b) / dt for a, b in zip(obs, self.last_obs)]
                except ZeroDivisionError:
                    vel = [0, 0, 0, 0]

                z = np.array(obs + vel)

                if abs(z[2]) > 10000 or abs(z[3]) > 600:  # 防止高度/角度跳变
                    print(" z 异常值过大，拒绝更新！", z)
                    continue

                # 检查是否有非法值（nan/inf）
                if not np.isfinite(z).all():
                    print("Kalman input z 非法（包含 NaN 或 Inf）:", z)
                    self.is_stopped.set()
                    return

                # 执行滤波
                try:
                    self.kf.predict(dt)
                    self.kf.update(z)
                    filtered = self.kf.get_state()
                except Exception as e:
                    print(" Kalman 滤波器出错：", e)
                    import traceback
                    traceback.print_exc()
                    self.is_stopped.set()
                    return

                self.kf.last_t = cur_time
                self.last_obs = obs

            # 当前的经纬度（度）
            latitude = 32.1390453  # 纬度
            longitude = 118.5290453  # 经度

            # 经纬度速度（度/秒），假设这些来自 Kalman 滤波器
            lon_velocity_deg_per_sec = filtered[4]  # 经度速度，单位：度/秒
            lat_velocity_deg_per_sec = filtered[5]  # 纬度速度，单位：度/秒

            # 将纬度转换为弧度
            latitude_rad = math.radians(latitude)

            # 计算经纬度每度对应的米数
            meters_per_degree_lon = 111320 * math.cos(latitude_rad)  # 经度每度的米数
            meters_per_degree_lat = 110574  # 纬度每度的米数（固定）

            lon_velocity_mps = abs(filtered[4] * meters_per_degree_lon)  # 经度速度，单位：米/秒
            lat_velocity_mps = abs(filtered[5] * meters_per_degree_lat)  # 纬度速度，单位：米/秒

            # 打印结果
            print(" Kalman filtered result:")
            print(f" Lon: {filtered[0]:.7f}, Lat: {filtered[1]:.7f}")
            print(f"Alt: {filtered[2]:.1f} |  Yaw: {filtered[3]:.3f}")
            #print(f"Lonv: {lon_velocity_mps: .3f} m/s, Latv: {lat_velocity_mps: .3f} m/s")
            print("-" * 40)
            print(f"经度速度: {lon_velocity_mps:.2f} m/s，纬度速度: {lat_velocity_mps:.2f} m/s")

            #  时间间隔（系统运行节奏打印）
            current_time = time.time()
            if self.last_time is not None:
                elapsed_time = current_time - self.last_time
                #每一次track需要花费的时间
                print(f"运行时间间隔: {elapsed_time:.6f} 秒")
            self.last_time = current_time

            #  输出队列
            output_data = {
                'lon': lonlat[0],
                'lat': lonlat[1],
                'height': height,
                'yaw': angle,
                'time_stamp': image_ptr['time_stamp'],
                'match_success': True
            }
            filtered_output = {
                'lon': filtered[0],
                'lat': filtered[1],
                'height': filtered[2],
                'yaw': filtered[3],
                'time_stamp': image_ptr['time_stamp'],
                'match_success': True,
                'filtered': True
            }
            # 计算水平距离差（单位：米）
            from geopy.distance import geodesic
            pos_filtered = (filtered[1], filtered[0])  # (lat, lon)
            pos_obs = (obs[1], obs[0])  # (lat, lon)

            distance_m = geodesic(pos_filtered, pos_obs).meters

            if distance_m < 50:
                with self.mutex:
                    self.kf.backup_full_state()  # 稳定时备份

            if obs[2] > 600 or distance_m > 120:
                print(f" 滤波与视觉定位相差 {distance_m:.2f} 米，触发重捕捉")
                self.force_relocalize(filtered)
                continue

            with self.mutex:
                if not self.is_stopped.is_set():
                    self.output_queue.put(output_data)
                    self.output_queue.put(filtered_output)

            #  每隔 5 帧或需要优化时，推入队列
            if count % 5 == 0 or self.to_optimize.is_set():
                if self.to_optimize.is_set():
                    self.to_optimize.clear()

                count = 1
                frame = {
                    'image': cur,
                    'keyPoint': curKpts,
                    'descriptor': curDes,
                    'quad': dst_corners
                }
                with self.mutex:
                    if not self.is_stopped.is_set():
                        self.queFrame.safe_put(frame)
                print("queFrame.size ", self.queFrame.qsize())
            count += 1

    # 帧间优化线程的处理函数
    def optimizeF2F(self):
        mak = 1.0
        scale = 0.3
        var = [(1.0 / mak) * (1 - scale), (1.0 / mak) * (1 + scale)]
        sift = cv2.SIFT_create()

        while not self.is_stopped.is_set():
            print("---optimizeF2F---")
            if not self.is_initialized.is_set():
                time.sleep(1)
                continue

            try:
                frame = self.queFrame.get(timeout=1)
            except queue.Empty:
                continue

            img = frame['image']
            keyPoint = frame['keyPoint']
            descriptor = frame['descriptor']
            pt = frame['quad']

            G = None
            rotateMat = None
            base = None
            begin = None
            beRot = None
            bCrop = None

            quad = [None] * 4
            rect(pt, quad)
            image, begin = crop(self.baseImage, quad)

            if image is None:
                print("optimizeF2F crop image empty")
                continue

            base, rotateMat, beRot = rotate(image, quad, begin)
            if base is None:
                print("optimizeF2F rotate base empty")
                continue

            bCrop = base.shape[:2]
            w, h = self.WIDTH, self.HEIGHT
            if bCrop[1] / bCrop[0] > w / h:
                w = int(bCrop[1] * h / bCrop[0])
                h = self.HEIGHT
            else:
                h = int(bCrop[0] * w / bCrop[1])
                w = self.WIDTH
            base = cv2.resize(base, (w, h))
            base_gray = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)
            cv2.imshow("base",base)
            cv2.imshow("img",img)

            #显示当前图像和优化后的基准图像
            img_with_kpts = cv2.drawKeypoints(img, keyPoint, None, (0, 255, 0),
                                             flags=cv2.DrawMatchesFlags_DRAW_RICH_KEYPOINTS)
            base_with_kpts = cv2.drawKeypoints(base, keyPoint, None, (0, 255, 0),
                                              flags=cv2.DrawMatchesFlags_DRAW_RICH_KEYPOINTS)

            #cv2.imshow("Current Image with Keypoints", img_with_kpts)  # 显示当前图像的特征点
            #cv2.imshow("Optimized Base Image with Keypoints", base_with_kpts)  # 显示基准图像的特征点

            #等待按键事件（避免窗口卡死）
            cv2.waitKey(1)

            cropKeyPoint, cropDes = sift.detectAndCompute(base_gray, None)
            bf = cv2.BFMatcher()
            matches_knn = bf.knnMatch(descriptor, cropDes, k=2)
            matches = []
            thresh = 0.90
            for m, n in matches_knn:
                if m.distance < thresh * n.distance:
                    matches.append(m)

            print("optimizeF2F match size :", len(matches))

            ret, G = GeometricTransformEstimator.comAffine(keyPoint, cropKeyPoint, matches)

            if not ret or not GeometricTransformEstimator.isRightG(G, var):
                print("optimize failed")
                self.to_optimize.set()
                continue
            else:
                print(G)
                print("optimizeF2F successfully")

                TMatrix = generateTransformMatrix(bCrop, beRot, w, h, begin, rotateMat)
                G = TMatrix @ G

                keyFrame = {'keyPoint': keyPoint, 'descriptor': descriptor, 'G': G}
                with self.mutex:
                    if not self.is_stopped.is_set():
                        self.queKeyFrame.safe_put(keyFrame)

                print("queKeyFrame :", self.queKeyFrame.qsize())
                print(f"queGPSFrame size: {self.queGPSFrame.qsize()}")
                print(f"queImage size: {self.queImage.qsize()}")
                print(f"queKeyFrame size: {self.queKeyFrame.qsize()}")

    def stop(self):
        self.is_running = False
        self.is_updating = False  # 停止更新标志
        self.is_stopped.set()
        # 清空队列，防止线程继续处理
        with self.mutex:
            while not self.queGPSFrame.empty():
                self.queGPSFrame.get()
            while not self.queImage.empty():
                self.queImage.get()
            while not self.queKeyFrame.empty():
                self.queKeyFrame.get()
            while not self.queFrame.empty():
                self.queFrame.get()
        print("已停止所有线程")