from osgeo import gdal, osr
import math
# ---------------------------- CoordinateConverter 类 ----------------------------
class CoordinateConverter:
    def __init__(self, tif_path, voconfig):
        import os
        # 设置 PROJ_LIB 环境变量，请根据您的实际路径进行修改,找到坐标变换需要的数据文件
        os.environ['PROJ_LIB'] = r'E:\Anaconda\envs\DL\Library\share\proj'  # 替换为您的路径
        print(f"PROJ_LIB 环境变量设置为: {os.environ['PROJ_LIB']}")
        # 注册所有的 GDAL 驱动
        gdal.AllRegister()
        gdal.UseExceptions()  # 启用 GDAL 异常处理
        # 设置 GDAL 配置以支持 Unicode 路径
        gdal.SetConfigOption("GDAL_FILENAME_IS_UTF8", "YES")
        # 打开影像文件，只读模式
        self.dataset = gdal.Open(tif_path)
        if self.dataset is None:
            raise RuntimeError(f"无法打开基准 TIFF 文件: {tif_path}")
        else:
            print(f"成功打开基准 TIFF 文件: {tif_path}")

        # 初始化投影坐标系
        self.projection = self.dataset.GetProjectionRef()
        print("Projection WKT:", self.projection)  # 打印投影信息， 得到影像的投影描述（WKT格式）
        self.geo_transform = self.dataset.GetGeoTransform()
        print("GeoTransform:", self.geo_transform)#仿射变换参数，通过 GetGeoTransform() 得到影像的六参数仿射变换矩阵（一个包含 6 个数值的元组），这个矩阵描述了如何将图像的行、列坐标转换成投影坐标（例如，x, y 坐标）

        #初始化空间参考系统（SRS）
        self.srs = osr.SpatialReference()#创建 osr.SpatialReference 对象，并从影像的 WKT 投影信息中导入数据。
        self.srs.ImportFromWkt(self.projection)
        self.srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)  # 确保使用传统的轴顺序

        self.geo_srs = self.srs.CloneGeogCS()
        #使用 CloneGeogCS() 得到一个地理坐标系统（通常是 WGS84），即一个只含经纬度的坐标系统。
        self.geo_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)  # 确保使用传统的轴顺序

        self.to_geo_transform = osr.CoordinateTransformation(self.srs, self.geo_srs)
        self.to_proj_transform = osr.CoordinateTransformation(self.geo_srs, self.srs)
        #to_geo_transform：用于将影像投影坐标转换为地理坐标（经纬度）。
        #to_proj_transform：用于将地理坐标转换回影像的投影坐标。
        # 从 VOConfig 获取参数
        self.Fx = voconfig['fx']
        self.Fy = voconfig['fy']
        self.WIDTH_L = voconfig['raw_width']
        self.HEIGHT_L = voconfig['raw_height']

    def imagexy2lonlat(self, row, column):
        ##利用影像的 GeoTransform 将图像中给定的行（row）和列（col）转换为投影坐标（x_geo, y_geo）
        x_geo, y_geo = self.imagexy2geo(row, column)
        #利用前面创建的 to_geo_transform 对象将投影坐标转换为经纬度（lon, lat）。这样可以得到真实的地理坐标。
        lon, lat = self.geo2lonlat(x_geo, y_geo)
        return lon, lat

    #分别实现将经纬度转换为投影坐标，再由投影坐标转换为图像像素坐标
    def lonlat2imagexy(self, lon, lat):
        x_geo, y_geo = self.lonlat2geo(lon, lat)
        col, row = self.geo2imagexy(x_geo, y_geo)
        return col, row
    #给定图像边界上的四个点（像素坐标），通过先转换为投影坐标，再根据相机内参和影像分辨率计算出对应的地面距离，最终返回一个“高度”值。
    def getH(self, image_xy):
        # 计算图像边界中点的地理坐标
        pt1_x = 0.5 * (image_xy[0][0] + image_xy[1][0])
        pt1_y = 0.5 * (image_xy[0][1] + image_xy[1][1])
        g1_x, g1_y = self.imagexy2geo(pt1_y, pt1_x)

        pt2_x = 0.5 * (image_xy[2][0] + image_xy[3][0])
        pt2_y = 0.5 * (image_xy[2][1] + image_xy[3][1])
        g2_x, g2_y = self.imagexy2geo(pt2_y, pt2_x)

        # 计算图像宽度对应的地面距离
        d1 = math.hypot(g1_x - g2_x, g1_y - g2_y)
        h1 = self.Fx * d1 / self.WIDTH_L

        # 计算图像高度对应的地面距离
        pt1_x = 0.5 * (image_xy[0][0] + image_xy[3][0])
        pt1_y = 0.5 * (image_xy[0][1] + image_xy[3][1])
        g1_x, g1_y = self.imagexy2geo(pt1_y, pt1_x)

        pt2_x = 0.5 * (image_xy[1][0] + image_xy[2][0])
        pt2_y = 0.5 * (image_xy[1][1] + image_xy[2][1])
        g2_x, g2_y = self.imagexy2geo(pt2_y, pt2_x)

        d2 = math.hypot(g1_x - g2_x, g1_y - g2_y)
        h2 = self.Fy * d2 / self.HEIGHT_L

        h = (h1 + h2) / 2  # 计算平均高度

        return h
    #根据中心经纬度、飞行高度、航向角和图像宽高比计算出图像中一个矩形区域的四个角点坐标（像素坐标）
    def centerLonLat2Rec(self, cenLonLat, height, yaw, ratio):
        l = math.hypot(self.WIDTH_L, self.HEIGHT_L)
        distance = height * (l / 2) / self.Fx
        alpha = math.atan(ratio)
        cengeo_x, cengeo_y = self.lonlat2geo(cenLonLat[0], cenLonLat[1])

        # 计算四个角点的角度，逆时针方向
        angle = [
            -alpha + yaw,               # 左上角
            alpha - math.pi + yaw,      # 左下角
            -alpha - math.pi + yaw,     # 右下角
            alpha + yaw                 # 右上角
        ]

        pt = []
        for a in angle:
            gx = cengeo_x + (distance * math.sin(a))
            gy = cengeo_y + (distance * math.cos(a))
            col, row = self.geo2imagexy(gx, gy)
            pt.append([col, row])
        return pt

    def geo2lonlat(self, x_geo, y_geo):
        lon, lat, _ = self.to_geo_transform.TransformPoint(x_geo, y_geo)
        return lon, lat

    def lonlat2geo(self, lon, lat):
        x_geo, y_geo, _ = self.to_proj_transform.TransformPoint(lon, lat)
        return x_geo, y_geo

    def imagexy2geo(self, row, col):
        x_geo = self.geo_transform[0] + col * self.geo_transform[1] + row * self.geo_transform[2]
        y_geo = self.geo_transform[3] + col * self.geo_transform[4] + row * self.geo_transform[5]
        return x_geo, y_geo

    def geo2imagexy(self, x_geo, y_geo):
        inv_geo_transform = gdal.InvGeoTransform(self.geo_transform)
        col, row = gdal.ApplyGeoTransform(inv_geo_transform, x_geo, y_geo)
        return int(col), int(row)