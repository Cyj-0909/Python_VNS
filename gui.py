import sys
import os
import queue
import psutil
import threading
import csv
from datetime import datetime
from PyQt5.QtWidgets import *
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPixmap, QPainter, QColor, QPen
from settings import RTXSettings  # 引入 RTXSettings 配置类
from visual_odometry import VO  # 引入视觉里程计 (VO) 类
class CircularProgress(QWidget):
    def __init__(self, label, color="#4c91c7"):
        super().__init__()
        self.percent = 0
        self.label = label
        self.color = QColor(color)
        #控件大小
        self.setFixedSize(120,120)

    def setPercent(self, percent):
        self.percent = percent
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#e0e0e0"),8))
        # 在矩形区域画一个圆环
        painter.drawArc(10,10,100,100,0,360*16)
        # 在矩形区域画一个进度圆环
        painter.setPen(QPen(self.color,8))
        painter.drawArc(10, 10, 100, 100, 90 * 16, -int(self.percent * 3.6 * 16))
        painter.setPen(Qt.black)
        # 居中画文字
        painter.drawText(self.rect(), Qt.AlignCenter, f"{self.label}\n{self.percent:.0f}%")

# 主窗口
class VOGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Visual Navigation Matching System')
        self.resize(1000, 600)
        self.settings = RTXSettings()
        self.vo_instance = None
        self.output_queue = queue.Queue()
        self.csv_file_path = ""
        self.setStyleSheet("""
            QWidget {background-color:#f5f7fa;font-family:'Times New Roman';}
            QTabBar::tab {background-color:#dfe6ee;padding:10px;font-size:13px;border-radius:6px;margin-right:5px;}
            QTabBar::tab:selected {background-color:#8aaae5;color:white;}
            QPushButton {background-color:#8aaae5;color:white;padding:6px;border-radius:6px;}
            QPushButton:hover {background-color:#7292cf;}
            QLineEdit,QTextEdit{background-color:white;border-radius:6px;padding:4px;border:1px solid #ccc;}
            QLabel{color:#333;}
        """)
        self.initUI()

    def initUI(self):
        layout = QHBoxLayout(self)
        left_layout = QVBoxLayout()
        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabBar::tab {
                background: #dfe6ee;
                padding: 10px 20px;           /* 上下10px，左右20px 提供间距 */
                margin-right: 10px;           /* 每个标签之间有间隙 */
                font: 13px 'Times New Roman'; /* 字体更优雅 */
                border-radius: 8px;
                min-width: 120px;             /* 保证标签宽度一致 */
            }
            QTabBar::tab:selected {
                background: #8aaae5;
                color: white;
            }
            QTabWidget::pane {
                border: none;
                margin-top: 10px;
            }
        """)

        tabs.addTab(self.cameraTab(), "Camera Settings")
        tabs.addTab(self.resolutionTab(), "Resolution Settings")
        tabs.addTab(self.gpsTab(), "GPS Information")
        tabs.addTab(self.pathTab(), "File Paths")
        left_layout.addWidget(tabs)

        btn_layout = QHBoxLayout()

        btn_update = QPushButton("🔄⚙️Update Settings")
        btn_start = QPushButton("▶️Start Matching")
        btn_stop = QPushButton("⏹️Stop Matching")
        btn_layout.addWidget(btn_update)
        btn_layout.addWidget(btn_start)
        btn_layout.addWidget(btn_stop)
        left_layout.addLayout(btn_layout)

        self.output_text = QTextEdit()
        self.output_text.setPlaceholderText("🔍 Logs will appear here...")
        left_layout.addWidget(self.output_text)
        layout.addLayout(left_layout, 2)

        right_layout = QVBoxLayout()
        self.img_label = QLabel("Reference Image")
        self.img_label.setAlignment(Qt.AlignCenter)
        self.img_label.setFixedSize(300,180)
        self.img_label.setStyleSheet("""
            background-color: #f5f7fa;
            border-radius: 6px;
        """)
        right_layout.addWidget(self.img_label)
        satellite_label = QLabel("🛰️ Satellite Map")
        satellite_label.setAlignment(Qt.AlignCenter)
        satellite_label.setStyleSheet("font: bold 14px 'Times New Roman'; color: #555;")
        right_layout.addWidget(satellite_label)

        status_layout = QHBoxLayout()
        self.cpu_widget = CircularProgress("CPU")
        self.ram_widget = CircularProgress("RAM","#7db954")
        status_layout.setSpacing(8)
        status_layout.addWidget(self.cpu_widget)
        status_layout.addWidget(self.ram_widget)
        # 包一层中间垂直布局来控制整体位置
        status_wrapper = QVBoxLayout()
        status_wrapper.addLayout(status_layout)

        # 加一个弹性空白空间推动它往上
        status_wrapper.addStretch()

        # 加入右侧大布局
        right_layout.addLayout(status_wrapper)
        # 作者信息：署名 + 时间 + 地点，贴在右下角
        author_label = QLabel(" Designed by XXX\n📅 2025-03-23\n📍 Nanjing, China")
        author_label.setAlignment(Qt.AlignRight | Qt.AlignBottom)
        author_label.setStyleSheet("""
            QLabel {
                font: italic 10pt 'Times New Roman';
                color: #888;
                margin-top: 10px;
                margin-bottom: 5px;
                margin-right: 10px;
            }
        """)

        author_box = QHBoxLayout()
        author_box.addStretch()               # 推动作者信息靠右
        author_box.addWidget(author_label)
        right_layout.addLayout(author_box)   # 添加到底部

        layout.addLayout(right_layout,1)

        btn_update.clicked.connect(self.update_settings)
        btn_start.clicked.connect(self.start_scene_matching)
        btn_stop.clicked.connect(self.stop_scene_matching)
        btn_update.setStyleSheet("""
            QPushButton {
                background-color: #7dbbf1;
                color: white;
                font-weight: bold;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background-color: #65a8e0;
            }
        """)
        btn_start.setStyleSheet("""
            QPushButton {
                background-color: #5dbb9c;
                color: white;
                font-weight: bold;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background-color: #4aa384;
            }
        """)
        btn_stop.setStyleSheet("""
            QPushButton {
                background-color: #f18b6d;
                color: white;
                font-weight: bold;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background-color: #e1785a;
            }
        """)

        # 定时更新 CPU/RAM 状态
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(1000)

        # 定时检查输出队列，刷新左下角文本框 & 写入 CSV
        self.output_timer = QTimer()
        self.output_timer.timeout.connect(self.update_output)
        self.output_timer.start(50)  # 每0.05秒检查一次

    def cameraTab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.fx_entry = QLineEdit("596")
        self.fx_entry.setFixedWidth(120)

        self.fy_entry = QLineEdit("596")
        self.fy_entry.setFixedWidth(120)

        layout.addRow("Fx:", self.fx_entry)
        layout.addRow("Fy:", self.fy_entry)

        return tab

    def resolutionTab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.raw_width_entry = QLineEdit("1280")
        self.raw_width_entry.setFixedWidth(120)

        self.raw_height_entry = QLineEdit("720")
        self.raw_height_entry.setFixedWidth(120)

        self.proc_width_entry = QLineEdit("640")
        self.proc_width_entry.setFixedWidth(120)

        self.proc_height_entry = QLineEdit("360")
        self.proc_height_entry.setFixedWidth(120)

        layout.addRow("Raw Width:", self.raw_width_entry)
        layout.addRow("Raw Height:", self.raw_height_entry)
        layout.addRow("Process Width:", self.proc_width_entry)
        layout.addRow("Process Height:", self.proc_height_entry)

        return tab

    def gpsTab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.lon_entry = QLineEdit("118.5290453")
        self.lon_entry.setFixedWidth(120)

        self.lat_entry = QLineEdit("32.1396552")
        self.lat_entry.setFixedWidth(120)

        self.alt_entry = QLineEdit("500")
        self.alt_entry.setFixedWidth(120)

        self.heading_entry = QLineEdit("0.0")
        self.heading_entry.setFixedWidth(120)

        layout.addRow("Longitude:", self.lon_entry)
        layout.addRow("Latitude:", self.lat_entry)
        layout.addRow("Altitude:", self.alt_entry)
        layout.addRow("Heading:", self.heading_entry)

        return tab

    def pathTab(self):
        tab=QWidget();layout=QFormLayout(tab)
        self.base_path_edit=QLineEdit()
        btn_ref=QPushButton("Choose Folder")
        btn_ref.clicked.connect(lambda:self.base_path_edit.setText(QFileDialog.getExistingDirectory()))
        ref_row=QHBoxLayout();ref_row.addWidget(self.base_path_edit);ref_row.addWidget(btn_ref)
        layout.addRow("Reference Path:",ref_row)

        self.video_path_edit=QLineEdit()
        btn_vid=QPushButton("Choose Video")
        btn_vid.clicked.connect(lambda:self.video_path_edit.setText(QFileDialog.getOpenFileName()[0]))
        vid_row=QHBoxLayout();vid_row.addWidget(self.video_path_edit);vid_row.addWidget(btn_vid)
        layout.addRow("Video Path:",vid_row)
        return tab

    def load_image(self):
        path,_=QFileDialog.getOpenFileName(self,"Open Image","*.jpg;*.jpeg")
        if path:
            pixmap=QPixmap(path).scaled(300,180,Qt.KeepAspectRatio)
            self.img_label.setPixmap(pixmap)

    def auto_load_reference_image(self):
        folder = self.base_path_edit.text()
        if not os.path.exists(folder):
            return
        jpgs = [f for f in os.listdir(folder) if f.lower().endswith(('.jpg', '.jpeg'))]
        if jpgs:
            first_image = os.path.join(folder, jpgs[0])
            pixmap = QPixmap(first_image).scaled(300, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.img_label.setPixmap(pixmap)
        else:
            self.img_label.setText("No JPG Found")

    def update_settings(self):
        with self.settings.mutex:
            self.settings.camera_intrinsic["Fx"]=float(self.fx_entry.text())
            self.settings.camera_intrinsic["Fy"]=float(self.fy_entry.text())
            self.settings.raw_resolution["raw_width"]=int(self.raw_width_entry.text())
            self.settings.raw_resolution["raw_height"]=int(self.raw_height_entry.text())
            self.settings.process_resolution["process_width"]=int(self.proc_width_entry.text())
            self.settings.process_resolution["process_height"]=int(self.proc_height_entry.text())
            self.settings.base_path=self.base_path_edit.text()
            self.settings.gps_data["longitude"]=float(self.lon_entry.text())
            self.settings.gps_data["latitude"]=float(self.lat_entry.text())
            self.settings.gps_data["altitude"]=float(self.alt_entry.text())
            self.settings.gps_data["heading"]=float(self.heading_entry.text())
        self.output_text.append("Settings updated.")
        self.auto_load_reference_image()

    def start_scene_matching(self):

        output_folder = r"E:\MyVNS"
        os.makedirs(output_folder, exist_ok=True)
        self.kalman_csv_path = os.path.join(output_folder, datetime.now().strftime("%Y%m%d_%H%M%S") + "_kalman.csv")
        with open(self.kalman_csv_path, "w", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["时间戳", "滤波后经度", "滤波后纬度", "滤波后高度", "滤波后航向角"])

        base_path = self.base_path_edit.text()
        video_path = self.video_path_edit.text()

        if not os.path.exists(video_path):
            QMessageBox.warning(self, "Error", "Video file does not exist.")
            return
        if not os.path.exists(base_path):
            QMessageBox.warning(self, "Error", "Reference folder does not exist.")
            return

        self.update_settings()

        voconfig = {
            'process_width': self.settings.process_resolution['process_width'],
            'process_height': self.settings.process_resolution['process_height'],
            'base_path': base_path,
            'fx': self.settings.camera_intrinsic['Fx'],
            'fy': self.settings.camera_intrinsic['Fy'],
            'raw_width': self.settings.raw_resolution['raw_width'],
            'raw_height': self.settings.raw_resolution['raw_height']
        }
        output_folder = r"E:\MyVNS"
        os.makedirs(output_folder, exist_ok=True)

        self.csv_file_path = os.path.join(output_folder, datetime.now().strftime("%Y%m%d_%H%M%S") + ".csv")
        with open(self.csv_file_path, "w", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["时间戳", "经度", "纬度", "高度", "航向角"])

        self.kalman_csv_path = os.path.join(output_folder, datetime.now().strftime("%Y%m%d_%H%M%S") + "_kalman.csv")
        with open(self.kalman_csv_path, "w", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["时间戳", "滤波后经度", "滤波后纬度", "滤波后高度", "滤波后航向角"])

        self.vo_instance = VO(voconfig, self.settings, video_path, self.output_queue)
        self.output_text.append("🎯 Scene matching started.")

    def stop_scene_matching(self):
        if self.vo_instance:
            self.vo_instance.stop()
            self.vo_instance = None
            self.output_text.append("🛑 Scene matching stopped.")

    from datetime import datetime

    def update_output(self):
        if self.vo_instance and self.vo_instance.is_running:
            while not self.output_queue.empty():
                data = self.output_queue.get()
                if data.get('match_success', False):
                    raw_ts = float(data['time_stamp'])
                    formatted_time = datetime.fromtimestamp(raw_ts).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

                    if data.get('filtered', False):
                        #  卡尔曼滤波结果输出
                        self.output_text.append(
                            f"📉 [Kalman] ⏱ {formatted_time}\n"
                            f"📍 Lon: {data['lon']:.7f}, Lat: {data['lat']:.7f}\n"
                            f"📏 Alt: {data['height']:.1f}  |  🧭 Yaw: {data['yaw']:.3f}\n" + "-" * 40
                        )
                        #  写入卡尔曼 CSV
                        with open(self.kalman_csv_path, "a", newline="") as csvfile:
                            writer = csv.writer(csvfile)
                            writer.writerow([formatted_time, data['lon'], data['lat'], data['height'], data['yaw']])
                    else:
                        #  原始视觉导航结果输出
                        self.output_text.append(
                            f"🔍 [Vision] ⏱ {formatted_time}\n"
                            f"📍 Lon: {data['lon']:.7f}, Lat: {data['lat']:.7f}\n"
                            f"📏 Alt: {data['height']:.1f}  |  🧭 Yaw: {data['yaw']:.3f}\n" + "-" * 40
                        )
                        #  写入原始 CSV
                        with open(self.csv_file_path, "a", newline="") as csvfile:
                            writer = csv.writer(csvfile)
                            writer.writerow([formatted_time, data['lon'], data['lat'], data['height'], data['yaw']])

    def update_stats(self):
        self.cpu_widget.setPercent(psutil.cpu_percent())
        self.ram_widget.setPercent(psutil.virtual_memory().percent)