import threading
class RTXSettings:
    def __init__(self):
        # 相机内参
        self.camera_intrinsic = {"Fx": 550, "Fy": 550}

        # 原始分辨率
        self.raw_resolution = {"raw_width": 1280, "raw_height": 720}

        # 处理后的分辨率
        self.process_resolution = {"process_width": 640, "process_height": 360}

        # 基础路径，用于存储相关文件路径（例如基准图像路径）
        self.base_path = ""

        # GPS 数据，包括经度、纬度、高度和航向角
        self.gps_data = {"longitude": 118.5290453, "latitude": 32.1396552, "altitude": 500, "heading": 0.0}

        # 锁，用于多线程环境下的同步
        self.mutex = threading.Lock()

    def __str__(self):
        # 返回设置的字符串表示，方便打印和调试
        return f"Camera Intrinsic: {self.camera_intrinsic}\nRaw Resolution: {self.raw_resolution}\nProcess Resolution: {self.process_resolution}\nBase Path: {self.base_path}\nGPS Data: {self.gps_data}"
