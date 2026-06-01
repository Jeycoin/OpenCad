import json
import os
from dataclasses import dataclass
from typing import Any, Callable

from .parser import CadParser


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    func: Callable


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}
        self._cad_parser: CadParser | None = None
        self._parsed_data: dict | None = None
        self._current_file: str = ""

    def register(self, tool: Tool):
        self._tools[tool.name] = tool

    def get_all(self) -> list[Tool]:
        return list(self._tools.values())

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def get_definitions(self) -> list[dict]:
        return [
            {
                "name": t.name,
                "description": t.description,
                "parameters": t.parameters,
            }
            for t in self._tools.values()
        ]


def _entity_summary(entity: dict, max_text_len: int = 80) -> str:
    parts = [entity.get("类型", "?")]
    layer = entity.get("图层", "")
    if layer:
        parts.append(f"图层={layer}")
    text = entity.get("文字内容", "")
    if text:
        clean = text.replace("{", "").replace("}", "").replace("\\", "").replace(";", " ")[:max_text_len]
        parts.append(f"文字='{clean}'")
    block = entity.get("块名", "")
    if block:
        parts.append(f"块='{block}'")
    for key in ("长度", "半径", "直径", "面积", "高度", "宽度", "周长"):
        val = entity.get(key)
        if val is not None:
            parts.append(f"{key}={round(val, 2)}")
    attrs = entity.get("属性")
    if attrs:
        for a in attrs:
            parts.append(f"属性.{a.get('标签', '')}={a.get('值', '')}")
    return " | ".join(parts)


def _find_entities(data: dict) -> list[dict]:
    return data.get("模型空间", {}).get("图元", [])


def _require_data(registry: ToolRegistry) -> list[dict] | None:
    if registry._parsed_data is None:
        return None
    return _find_entities(registry._parsed_data)


def _error(msg: str) -> str:
    return json.dumps({"error": msg}, ensure_ascii=False)


def create_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()

    def parse_dwg(file_path: str) -> str:
        abs_path = os.path.abspath(file_path)
        if not os.path.exists(abs_path):
            return _error(f"文件不存在: {abs_path}")
        try:
            parser = CadParser()
            parser.connect()
            parser.open(abs_path)
            data = parser.parse(include_paperspace=False)
            parser.close()
            registry._parsed_data = data
            registry._current_file = abs_path
            registry._cad_parser = parser
            return json.dumps(data, ensure_ascii=False, indent=2)
        except Exception as e:
            return _error(f"解析失败: {str(e)}")

    registry.register(Tool(
        name="parse_dwg",
        description="解析 DWG 图纸文件，提取所有图元的结构化数据",
        parameters={
            "type": "object",
            "properties": {"file_path": {"type": "string", "description": "DWG 文件路径"}},
            "required": ["file_path"],
        },
        func=parse_dwg,
    ))

    def get_statistics() -> str:
        entities = _require_data(registry)
        if entities is None:
            return _error("请先使用 parse_dwg 工具解析图纸")

        type_counts: dict[str, int] = {}
        layer_counts: dict[str, int] = {}
        for e in entities:
            t = e.get("类型", "Unknown")
            type_counts[t] = type_counts.get(t, 0) + 1
            lyr = e.get("图层", "(无)")
            layer_counts[lyr] = layer_counts.get(lyr, 0) + 1

        type_list = sorted(type_counts.items(), key=lambda x: -x[1])
        layer_list = sorted(layer_counts.items(), key=lambda x: -x[1])

        return json.dumps({
            "文件名": registry._parsed_data.get("文件名"),
            "图元总数": len(entities),
            "图元类型分布": [{"类型": t, "数量": c} for t, c in type_list],
            "图层分布": [{"图层": l, "数量": c} for l, c in layer_list],
        }, ensure_ascii=False, indent=2)

    registry.register(Tool(
        name="get_statistics",
        description="获取图纸统计信息：图元类型分布、图层分布。每次对话应首先调用此工具了解图纸概况。",
        parameters={"type": "object", "properties": {}, "required": []},
        func=get_statistics,
    ))

    def get_layers() -> str:
        entities = _require_data(registry)
        if entities is None:
            return _error("请先使用 parse_dwg 工具解析图纸")
        layers = sorted(set(e.get("图层", "(无)") for e in entities))
        return json.dumps({"图层列表": layers, "图层数量": len(layers)}, ensure_ascii=False, indent=2)

    registry.register(Tool(
        name="get_layers",
        description="列出图纸中所有图层名称",
        parameters={"type": "object", "properties": {}, "required": []},
        func=get_layers,
    ))

    def search_text(keyword: str, limit: int = 20) -> str:
        entities = _require_data(registry)
        if entities is None:
            return _error("请先使用 parse_dwg 工具解析图纸")
        kw = keyword.lower()
        matched = []
        for i, e in enumerate(entities, 1):
            text = json.dumps(e, ensure_ascii=False).lower()
            if kw in text:
                matched.append({"序号": i, "摘要": _entity_summary(e)})
        count = len(matched)
        result = {
            "关键词": keyword,
            "匹配数量": count,
            "结果": matched[:limit],
        }
        if count > limit:
            result["提示"] = f"仅显示前 {limit} 条，共 {count} 条匹配。可缩小关键词或用 get_entity_detail 查看详情。"
        return json.dumps(result, ensure_ascii=False, indent=2)

    registry.register(Tool(
        name="search_text",
        description="全文搜索图纸文字内容和属性，关键词匹配（不区分大小写）。最常用的查询工具。",
        parameters={
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "description": "搜索关键词，如 '过滤网'、'电机'、'法兰' 等"},
                "limit": {"type": "integer", "description": "返回结果上限，默认 20"},
            },
            "required": ["keyword"],
        },
        func=search_text,
    ))

    def search_by_layer(layer: str, keyword: str = "") -> str:
        entities = _require_data(registry)
        if entities is None:
            return _error("请先使用 parse_dwg 工具解析图纸")
        kw = keyword.lower()
        matched = []
        for i, e in enumerate(entities, 1):
            if e.get("图层", "") != layer:
                continue
            if kw and kw not in json.dumps(e, ensure_ascii=False).lower():
                continue
            matched.append({"序号": i, "摘要": _entity_summary(e)})
        if len(matched) > 30:
            matched = matched[:30]
        return json.dumps({
            "图层": layer,
            "关键词": keyword or "(全部)",
            "匹配数量": len(matched),
            "结果": matched,
        }, ensure_ascii=False, indent=2)

    registry.register(Tool(
        name="search_by_layer",
        description="在指定图层中搜索图元，可按关键词进一步筛选",
        parameters={
            "type": "object",
            "properties": {
                "layer": {"type": "string", "description": "图层名称，从 get_layers 获取"},
                "keyword": {"type": "string", "description": "可选，在图层内进一步搜索的关键词"},
            },
            "required": ["layer"],
        },
        func=search_by_layer,
    ))

    def get_entity_detail(index: int) -> str:
        entities = _require_data(registry)
        if entities is None:
            return _error("请先使用 parse_dwg 工具解析图纸")
        if index < 1 or index > len(entities):
            return _error(f"序号超出范围 (1~{len(entities)})")
        entity = dict(entities[index - 1])
        entity["序号"] = index
        return json.dumps(entity, ensure_ascii=False, indent=2)

    registry.register(Tool(
        name="get_entity_detail",
        description="获取指定序号图元的全部属性（坐标、尺寸、文字内容等）。序号从其他工具返回结果中获取。",
        parameters={
            "type": "object",
            "properties": {"index": {"type": "integer", "description": "图元序号"}},
            "required": ["index"],
        },
        func=get_entity_detail,
    ))

    def get_entities_by_type(entity_type: str, limit: int = 20) -> str:
        entities = _require_data(registry)
        if entities is None:
            return _error("请先使用 parse_dwg 工具解析图纸")
        matched = []
        for i, e in enumerate(entities, 1):
            if entity_type in str(e.get("类型", "")):
                matched.append({"序号": i, "摘要": _entity_summary(e)})
        count = len(matched)
        return json.dumps({
            "类型筛选": entity_type,
            "匹配数量": count,
            "结果": matched[:limit],
        }, ensure_ascii=False, indent=2)

    registry.register(Tool(
        name="get_entities_by_type",
        description="按图元类型筛选，如 'Line'、'Text'、'Circle'、'BlockReference' 等",
        parameters={
            "type": "object",
            "properties": {
                "entity_type": {"type": "string", "description": "图元类型关键词，如 Line、Circle、BlockReference"},
                "limit": {"type": "integer", "description": "返回上限，默认 20"},
            },
            "required": ["entity_type"],
        },
        func=get_entities_by_type,
    ))

    def query_parameter(entity_name: str, parameter_name: str = None) -> str:
        entities = _require_data(registry)
        if entities is None:
            return _error("请先使用 parse_dwg 工具解析图纸")

        matched = []
        for i, e in enumerate(entities, 1):
            text = str(e.get("文字内容", "")) + str(e.get("块名", ""))
            if entity_name.lower() in text.lower():
                matched.append((i, e))

        if not matched and len(matched) < 5:
            for i, e in enumerate(entities, 1):
                text = json.dumps(e, ensure_ascii=False).lower()
                if entity_name.lower() in text:
                    matched.append((i, e))

        if not matched:
            return json.dumps({
                "未找到": f"图纸中未找到包含 '{entity_name}' 的图元",
                "建议": "请使用 search_text 工具搜索相关内容",
            }, ensure_ascii=False, indent=2)

        results = []
        for idx, m in matched[:20]:
            if parameter_name:
                found = {}
                for key, val in m.items():
                    if parameter_name.lower() in str(key).lower():
                        found[key] = val
                if found:
                    results.append({"序号": idx, "摘要": _entity_summary(m), "参数": found})
            else:
                results.append({"序号": idx, "摘要": _entity_summary(m), "全部参数": {k: v for k, v in m.items() if k not in ("类型", "图层", "颜色", "线型", "句柄")}})

        if parameter_name and not results:
            available_keys = set()
            for _, m in matched[:5]:
                available_keys.update(k for k in m.keys() if k not in ("类型", "图层", "颜色", "线型", "句柄"))
            return json.dumps({
                "匹配图元数": len(matched),
                "提示": f"找到了 {entity_name} 相关图元，但未找到参数 '{parameter_name}'",
                "可用参数": list(available_keys),
            }, ensure_ascii=False, indent=2)

        return json.dumps(results[:20], ensure_ascii=False, indent=2)

    registry.register(Tool(
        name="query_parameter",
        description="根据构件名称关键词精准查询其技术参数（高度、宽度、半径、面积、坐标等）",
        parameters={
            "type": "object",
            "properties": {
                "entity_name": {"type": "string", "description": "构件名称关键词"},
                "parameter_name": {"type": "string", "description": "可选，具体参数名，如 '高度'、'宽度'、'半径'、'坐标'"},
            },
            "required": ["entity_name"],
        },
        func=query_parameter,
    ))

    return registry
