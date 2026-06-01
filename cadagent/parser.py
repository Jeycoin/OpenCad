import json
import os
import time
from typing import Any

from pyautocad import Autocad


class CadParser:
    def __init__(self):
        self._acad = None
        self._doc = None

    def connect(self):
        self._acad = Autocad(create_if_not_exists=True)
        self._acad.app.Visible = True
        return self

    @property
    def acad(self):
        if self._acad is None:
            self.connect()
        return self._acad

    @property
    def doc(self):
        return self._doc

    def open(self, file_path: str):
        path = os.path.abspath(file_path)
        self._doc = self._acad.app.Documents.Open(path)
        self._doc.Activate()
        return self

    def _safe_get(self, obj, attr, default=None):
        try:
            val = getattr(obj, attr)
            if val is None:
                return default
            return val
        except Exception:
            return default

    def _extract_point(self, point_variant):
        if point_variant is None:
            return None
        try:
            return [round(point_variant[0], 4),
                    round(point_variant[1], 4),
                    round(point_variant[2], 4)]
        except Exception:
            return None

    def _extract_entity(self, entity) -> dict[str, Any]:
        obj_name = self._safe_get(entity, "ObjectName", "Unknown")
        info: dict[str, Any] = {
            "类型": obj_name,
            "图层": self._safe_get(entity, "Layer", ""),
            "颜色": self._safe_get(entity, "Color", 0),
            "线型": self._safe_get(entity, "Linetype", ""),
            "句柄": self._safe_get(entity, "Handle", ""),
        }

        if obj_name == "AcDbLine":
            info["起点"] = self._extract_point(self._safe_get(entity, "StartPoint"))
            info["终点"] = self._extract_point(self._safe_get(entity, "EndPoint"))
            info["长度"] = self._safe_get(entity, "Length")
            info["角度"] = self._safe_get(entity, "Angle")

        elif obj_name == "AcDbCircle":
            info["圆心"] = self._extract_point(self._safe_get(entity, "Center"))
            info["半径"] = self._safe_get(entity, "Radius")
            info["直径"] = self._safe_get(entity, "Diameter")
            info["周长"] = self._safe_get(entity, "Circumference")
            info["面积"] = self._safe_get(entity, "Area")

        elif obj_name == "AcDbArc":
            info["圆心"] = self._extract_point(self._safe_get(entity, "Center"))
            info["半径"] = self._safe_get(entity, "Radius")
            info["起始角度"] = self._safe_get(entity, "StartAngle")
            info["终止角度"] = self._safe_get(entity, "EndAngle")
            info["弧长"] = self._safe_get(entity, "ArcLength")

        elif obj_name == "AcDbPolyline" or obj_name == "AcDb2dPolyline":
            coords = []
            try:
                crd = entity.Coordinates
                for i in range(0, len(crd), 2):
                    coords.append([round(crd[i], 4), round(crd[i + 1], 4)])
            except Exception:
                pass
            info["顶点坐标"] = coords
            info["顶点数"] = len(coords)
            info["面积"] = self._safe_get(entity, "Area")
            info["长度"] = self._safe_get(entity, "Length")
            info["是否闭合"] = self._safe_get(entity, "Closed", False)

        elif obj_name == "AcDbText":
            info["文字内容"] = self._safe_get(entity, "TextString", "")
            info["插入点"] = self._extract_point(self._safe_get(entity, "InsertionPoint"))
            info["高度"] = self._safe_get(entity, "Height")
            info["旋转角度"] = self._safe_get(entity, "Rotation")
            info["文字样式"] = self._safe_get(entity, "StyleName", "")

        elif obj_name == "AcDbMText":
            info["文字内容"] = self._safe_get(entity, "TextString", "")
            info["插入点"] = self._extract_point(self._safe_get(entity, "InsertionPoint"))
            info["宽度"] = self._safe_get(entity, "Width")
            info["高度"] = self._safe_get(entity, "Height")

        elif obj_name == "AcDbBlockReference":
            info["块名"] = self._safe_get(entity, "Name", "")
            info["插入点"] = self._extract_point(self._safe_get(entity, "InsertionPoint"))
            info["X比例"] = self._safe_get(entity, "XScaleFactor")
            info["Y比例"] = self._safe_get(entity, "YScaleFactor")
            info["Z比例"] = self._safe_get(entity, "ZScaleFactor")
            info["旋转角度"] = self._safe_get(entity, "Rotation")
            attrs = []
            try:
                if entity.HasAttributes:
                    for attr in entity.GetAttributes():
                        attrs.append({
                            "标签": self._safe_get(attr, "TagString", ""),
                            "值": self._safe_get(attr, "TextString", ""),
                        })
            except Exception:
                pass
            if attrs:
                info["属性"] = attrs

        elif obj_name == "AcDbAlignedDimension" or obj_name == "AcDbRotatedDimension":
            info["标注文字"] = self._safe_get(entity, "Measurement")
            info["标注文本"] = self._safe_get(entity, "TextOverride", "")
            info["起点"] = self._extract_point(self._safe_get(entity, "ExtLine1Point"))
            info["终点"] = self._extract_point(self._safe_get(entity, "ExtLine2Point"))

        elif obj_name == "AcDbHatch":
            info["面积"] = self._safe_get(entity, "Area")
            info["图案名称"] = self._safe_get(entity, "PatternName", "")
            info["图案类型"] = self._safe_get(entity, "PatternType")

        elif obj_name == "AcDbEllipse":
            info["圆心"] = self._extract_point(self._safe_get(entity, "Center"))
            info["长轴"] = self._extract_point(self._safe_get(entity, "MajorAxis"))
            info["短轴比例"] = self._safe_get(entity, "RadiusRatio")

        elif obj_name == "AcDbSpline":
            info["面积"] = self._safe_get(entity, "Area")
            info["阶数"] = self._safe_get(entity, "Degree")
            info["控制点数"] = self._safe_get(entity, "NumberOfControlPoints")
            info["拟合点数"] = self._safe_get(entity, "NumberOfFitPoints")

        elif obj_name == "AcDbPoint":
            info["坐标"] = self._extract_point(self._safe_get(entity, "Coordinates"))

        return info

    def _iter_entities(self, space) -> list:
        entities = []
        count = self._safe_get(space, "Count", 0)
        for i in range(count):
            try:
                entity = space.Item(i)
                info = self._extract_entity(entity)
                if info:
                    entities.append(info)
            except Exception:
                continue
        if not entities:
            for i in range(1, count + 1):
                try:
                    entity = space.Item(i)
                    info = self._extract_entity(entity)
                    if info:
                        entities.append(info)
                except Exception:
                    continue
        return entities

    def parse(self, include_paperspace: bool = False) -> dict[str, Any]:
        if self._doc is None:
            raise RuntimeError("请先调用 open() 打开图纸")

        result: dict[str, Any] = {
            "文件名": self._safe_get(self._doc, "Name", ""),
            "路径": self._safe_get(self._doc, "Path", ""),
            "图元总数": 0,
            "模型空间": {"图元": [], "图元数量": 0},
        }

        time.sleep(0.5)
        model_entities = list(self._acad.iter_objects())
        parsed = []
        for entity in model_entities:
            try:
                info = self._extract_entity(entity)
                if info:
                    parsed.append(info)
            except Exception:
                continue
        result["模型空间"]["图元"] = parsed
        result["模型空间"]["图元数量"] = len(parsed)

        if include_paperspace:
            try:
                paper_entities = self._iter_entities(self._doc.PaperSpace)
            except Exception:
                paper_entities = []
            result["图纸空间"] = {"图元": paper_entities, "图元数量": len(paper_entities)}

        result["图元总数"] = len(parsed)
        return result

    def parse_to_json(self, include_paperspace: bool = False) -> str:
        data = self.parse(include_paperspace)
        return json.dumps(data, ensure_ascii=False, indent=2)

    def close(self):
        if self._doc is not None:
            try:
                self._doc.Close(False)
            except Exception:
                pass
            self._doc = None

    def quit(self):
        self.close()
        if self._acad is not None:
            try:
                self._acad.Quit()
            except Exception:
                pass
            self._acad = None
