import cv2
import numpy as np
import math
def crop(baseImage, quad):
    hEnd, wEnd = 0, 0
    begin = [quad[0][1], quad[0][0]]

    for i in range(4):
        if begin[1] > quad[i][0]:
            begin[1] = quad[i][0]
        if wEnd < quad[i][0]:
            wEnd = quad[i][0]
        if begin[0] > quad[i][1]:
            begin[0] = quad[i][1]
        if hEnd < quad[i][1]:
            hEnd = quad[i][1]

    # 防止裁剪超出图像边界
    begin[0] = max(0, begin[0])
    hEnd = min(baseImage.shape[0] - 1, hEnd)
    begin[1] = max(0, begin[1])
    wEnd = min(baseImage.shape[1] - 1, wEnd)

    if begin[0] >= hEnd or begin[1] >= wEnd:
        return None, None

    return baseImage[int(begin[0]):int(hEnd), int(begin[1]):int(wEnd)], begin
#给定两点确定一条直线Ax+By+C=0
def calcCoefFromLine2d(pt1, pt2):
    A = pt1[1] - pt2[1]
    B = pt2[0] - pt1[0]
    C = pt1[0] * pt2[1] - pt2[0] * pt1[1]
    return [A, B, C]
#参数 pt 是一个包含 4 个点的列表,表示两条直线的交点坐标
def getLineCrossPoint(pt):
    coef1 = calcCoefFromLine2d(pt[0], pt[2])
    coef2 = calcCoefFromLine2d(pt[1], pt[3])

    d = coef1[0] * coef2[1] - coef2[0] * coef1[1]
    x = (coef1[1] * coef2[2] - coef2[1] * coef1[2]) / d
    y = (coef2[0] * coef1[2] - coef1[0] * coef2[2]) / d

    return [x, y]
#沿着从 crossPoint 指向 pt 的方向，找到距离 crossPoint 为 r 的那个新点
def comNewPoint(r, crossPoint, pt):
    d = math.hypot(pt[0] - crossPoint[0], pt[1] - crossPoint[1])
    ptNew_x = r * (pt[0] - crossPoint[0]) / d + crossPoint[0]
    ptNew_y = r * (pt[1] - crossPoint[1]) / d + crossPoint[1]
    return [ptNew_x, ptNew_y]
#使用给定的 4 个点，计算两条对角线的交点。这个交点可以看成原始四边形的中心点。
#遍历这 4 个点，找到距离交点最远的那个距离（max_dis）。这个距离通常代表原始四边形的“半径”或范围。
#将其沿着相同方向拉伸（或缩放）到距离交点等于 max_dis 的位置。
def rect(pt, quad):
    # 计算四边形对角线交点
    crossPoint = getLineCrossPoint(pt)

    max_dis = 0
    # 找到四个点中距离交点最远的距离
    for i in range(4):
        dis = math.hypot(pt[i][0] - crossPoint[0], pt[i][1] - crossPoint[1])
        if max_dis < dis:
            max_dis = dis

    # 根据最大距离调整四边形的顶点，使其形成规则矩形
    for i in range(4):
        quad[i] = comNewPoint(max_dis, crossPoint, pt[i])

def rotate(src, quad, begin):
    pt = []
    for i in range(4):
        pt.append([quad[i][0] - begin[1], quad[i][1] - begin[0]])

    widthRect = math.hypot(pt[3][0] - pt[0][0], pt[3][1] - pt[0][1])
    angle = math.degrees(math.acos((pt[3][0] - pt[0][0]) / widthRect))

    if pt[3][1] > pt[0][1]:
        angle = angle
    else:
        angle = -angle

    center = getLineCrossPoint(pt)
    #[[cos(θ)·s - sin(θ)·s tx]
    #[sin(θ)·s cos(θ)·s ty]]
    #它的作用是对图像中任意点 [x, y] 做 旋转 + 缩放 + 平移 变换，属于 2D 仿射变换的一种。你也可以把它想象成从图像坐标  旋转后的新图像坐标的转换映射
    rotateMat = cv2.getRotationMatrix2D((center[0], center[1]), angle, 1.0)

    # 获取旋转后图像的边界框
    #src.shape = (720, 1280, 3)
    rows, cols = src.shape[:2]
    corners = np.array([[0, 0], [0, rows], [cols, rows], [cols, 0]])
    rotated_corners = cv2.transform(np.array([corners]), rotateMat)[0]
    # xy分别取第0，1列
    x_coords = rotated_corners[:, 0]
    y_coords = rotated_corners[:, 1]
    bbox = [int(min(x_coords)), int(min(y_coords)), int(max(x_coords) - min(x_coords)), int(max(y_coords) - min(y_coords))]

    rotateMat[0, 2] -= bbox[0]
    rotateMat[1, 2] -= bbox[1]

    imgRot = cv2.warpAffine(src, rotateMat, (bbox[2], bbox[3]), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))

    # 裁剪多余的黑边
    for i in range(4):
        ptMat = np.array([[pt[i][0]], [pt[i][1]], [1.0]])
        ptMat = np.dot(rotateMat, ptMat)
        pt[i][0] = ptMat[0, 0]
        pt[i][1] = ptMat[1, 0]

    beRot = [min([p[1] for p in pt]), min([p[0] for p in pt])]
    endh = max([p[1] for p in pt])
    endw = max([p[0] for p in pt])

    if beRot[0] < 0:
        beRot[0] = 0
    if beRot[1] < 0:
        beRot[1] = 0

    if endw >= imgRot.shape[1]:
        endw = imgRot.shape[1] - 1

    if endh >= imgRot.shape[0]:
        endh = imgRot.shape[0] - 1

    if beRot[0] > endh - 1 or beRot[1] > endw - 1:
        return None, None, None

    dst = imgRot[int(beRot[0]):int(endh), int(beRot[1]):int(endw)]
    return dst, rotateMat, beRot

def generateTransformMatrix(bCrop, beRot, w, h, begin, rotateMat):
    crop = np.array([[bCrop[1] / w, 0, beRot[1]], [0, bCrop[0] / h, beRot[0]], [0, 0, 1]])
    trans = np.array([[1, 0, begin[1]], [0, 1, begin[0]], [0, 0, 1]])

    reverseRotation = np.vstack([rotateMat, [0, 0, 1]])
    reverseRotation = np.linalg.inv(reverseRotation)

    return trans @ reverseRotation @ crop
#剪切图->旋转图上的坐标逆旋转回原图->考虑初始裁剪时的偏移