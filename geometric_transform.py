import cv2
import numpy as np
class GeometricTransformEstimator:
    @staticmethod
    #返回 True 和计算得到的 3×3 仿射矩阵。
    def comAffine(keyPoint1, keyPoint2, matches):
        if len(matches) < 3:
            return False, None
        pt1 = np.float32([keyPoint1[m.queryIdx].pt for m in matches])
        pt2 = np.float32([keyPoint2[m.trainIdx].pt for m in matches])

        affine_matrix, status = cv2.estimateAffine2D(pt1, pt2)
        if affine_matrix is None:
            return False, None

        # Convert affine matrix to 3x3 matrix
        Fundamental = np.eye(3)
        Fundamental[:2, :] = affine_matrix

        return True, Fundamental

    @staticmethod
    #返回 True 和计算得到的单应矩阵（取元组中的第一个元素）
    def comHomography(keyPoint1, keyPoint2, matches):
        pt1 = np.float32([keyPoint1[m.queryIdx].pt for m in matches])
        pt2 = np.float32([keyPoint2[m.trainIdx].pt for m in matches])

        if len(pt1) < 4:
            return False, None

        Fundamental = cv2.findHomography(pt1, pt2, cv2.RANSAC, 4)
        if Fundamental is None or Fundamental[0] is None:
            return False, None

        return True, Fundamental[0]

    @staticmethod
    def isRightG(G, validK):
        if G is None or G.size == 0:
            return False

        a = G[0, 0]
        b = G[1, 1]
        c = abs(a - b)

        if (a < validK[0]) or (a > validK[1]) or (b < validK[0]) or (b > validK[1]) or c > 0.2:
            return False

        return True

    @staticmethod
    def isRightH(H):
        if H is None or H.size == 0:
            return False

        a = H[0, 0]
        b = H[1, 1]

        if (abs(a - b) < 0.15) and (abs(H[2, 0]) < 0.0005) and (abs(H[2, 1]) < 0.0005):
            return True
        return False
