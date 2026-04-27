import numpy as np
class KalmanFilter8D:
    def __init__(self, dt=0.2):
        self.dt = dt
        self.backup_state = None
        self.x = np.zeros((8, 1))  # 状态向量
        self.P = np.eye(8) * 1e-2

        self.F = np.eye(8)
        for i in range(4):
            self.F[i, i + 4] = dt  # 加速度积分到位置

        self.H = np.eye(8)

        self.R = np.diag([
            1e-4,     # lon
            1e-4,     # lat
            60,    # alt
            0.17,  # yaw
            1e-3, 1e-3, 20, 0.25  # 速度部分
        ])

        self.Q = np.eye(8)
        for i in range(4):
            self.Q[i, i] = 1e-9
            self.Q[i + 4, i + 4] = 1e-5

        self.last_t = None

    def predict(self, dt=None):
        if dt:
            for i in range(4):
                self.F[i, i + 4] = dt
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q

    def update(self, z):
        z = np.array(z).reshape((8, 1))
        y = z - self.H @ self.x
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.P = (np.eye(8) - K @ self.H) @ self.P

    def get_state(self):
        return self.x.flatten()

    # 新增：备份完整Kalman滤波器状态
    def backup_full_state(self):
        self.backup_state = {
            'x': self.x.copy(),
            'P': self.P.copy(),
            'F': self.F.copy(),
            'H': self.H.copy(),
            'R': self.R.copy(),
            'Q': self.Q.copy(),
        }
        print("已备份稳定的Kalman状态")

    # 新增：恢复备份状态（用于扰动重定位时）
    def restore_full_state(self):
        if self.backup_state:
            self.x = self.backup_state['x'].copy()
            self.P = self.backup_state['P'].copy()
            self.F = self.backup_state['F'].copy()
            self.H = self.backup_state['H'].copy()
            self.R = self.backup_state['R'].copy()
            self.Q = self.backup_state['Q'].copy()
            print(" 已恢复Kalman滤波状态至备份点")
        else:
            print("尚未备份任何Kalman状态，无法恢复！")