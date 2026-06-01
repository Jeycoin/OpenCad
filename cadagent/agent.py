import json
import os
from typing import Any

from .parser import CadParser
from .llm import LLMClient
from .tools import ToolRegistry, create_tool_registry


class CadAgent:
    def __init__(
        self,
        api_key: str = None,
        base_url: str = None,
        model: str = None,
        dwg_file: str = None,
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ):
        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._llm: LLMClient | None = None
        self.tools: ToolRegistry = create_tool_registry()
        self._parsed_data: dict | None = None
        self._dwg_file: str | None = None
        self._chat_history: list[dict] = []

        if dwg_file:
            self.load_dwg(dwg_file)

    def _ensure_llm(self):
        if self._llm is None:
            self._llm = LLMClient(
                api_key=self._api_key, base_url=self._base_url, model=self._model
            )

    @property
    def model(self) -> str:
        return self._model

    @model.setter
    def model(self, value: str):
        self._model = value
        if self._llm is not None:
            self._llm = LLMClient(
                api_key=self._api_key, base_url=self._base_url, model=self._model
            )

    def load_dwg(self, file_path: str):
        abs_path = os.path.abspath(file_path)
        if not os.path.exists(abs_path):
            raise FileNotFoundError(f"文件不存在: {abs_path}")

        parser = CadParser()
        parser.connect()
        parser.open(abs_path)
        self._parsed_data = parser.parse(include_paperspace=False)
        parser.close()
        self._dwg_file = abs_path
        self.tools._parsed_data = self._parsed_data
        self.tools._current_file = abs_path

        entity_count = self._parsed_data.get("模型空间", {}).get("图元数量", 0)
        print(f"[Agent] 已加载图纸: {self._parsed_data.get('文件名')} ({entity_count} 个图元)")

    @property
    def is_loaded(self) -> bool:
        return self._parsed_data is not None

    @property
    def cad_data_json(self) -> str:
        if self._parsed_data is None:
            return "{}"
        return json.dumps(self._parsed_data, ensure_ascii=False, indent=2)

    def _build_context(self) -> str:
        entities = self._parsed_data.get("模型空间", {}).get("图元", [])
        type_counts: dict[str, int] = {}
        layer_counts: dict[str, int] = {}
        for e in entities:
            t = e.get("类型", "Unknown")
            type_counts[t] = type_counts.get(t, 0) + 1
            lyr = e.get("图层", "(无)")
            layer_counts[lyr] = layer_counts.get(lyr, 0) + 1

        top_types = sorted(type_counts.items(), key=lambda x: -x[1])[:8]
        top_layers = sorted(layer_counts.items(), key=lambda x: -x[1])[:8]

        lines = [
            f"图纸: {self._parsed_data.get('文件名', '?')}",
            f"图元总数: {len(entities)}",
            f"图层数: {len(layer_counts)}",
            "主要图元类型: " + ", ".join(f"{t}({c})" for t, c in top_types),
            "主要图层: " + ", ".join(f"{l}({c})" for l, c in top_layers),
        ]
        return "\n".join(lines)

    def ask(self, question: str) -> str:
        if not self.is_loaded:
            return "请先使用 load_dwg() 加载图纸文件，或通过命令行指定 --dwg 参数。"

        self._chat_history.append({"role": "user", "content": question})

        tools_def = self.tools.get_definitions()
        tools_desc = json.dumps(tools_def, ensure_ascii=False, indent=2)

        system_prompt = f"""你是一个 CAD 图纸参数查询 Agent。当前图纸概况：

{self._build_context()}

你有以下工具可用：
{tools_desc}

工作流程：
1. 分析用户问题，识别关键词（构件名、参数名、图层名等）
2. 调用最合适的工具获取数据：
   - 查某个构件 → 先用 search_text 搜索关键词
   - 查具体参数 → 用 query_parameter 指定参数名
   - 了解图纸结构 → 用 get_statistics
   - 浏览某图层 → 用 search_by_layer
   - 查看详情 → 用 get_entity_detail
3. 基于工具返回的真实数据生成答案

请返回 JSON：
{{"tool": "工具名", "params": {{"参数名": "值"}} }}

重要：必须调用工具获取数据后再回答，不要凭空编造！"""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ]

        self._ensure_llm()
        response = self._llm.chat(messages, temperature=self.temperature, max_tokens=min(self.max_tokens, 1024))

        tool_result = self._process_tool_response(response)
        if tool_result == response:
            self._chat_history.append({"role": "assistant", "content": response})
            return response

        try:
            parsed = json.loads(response)
        except json.JSONDecodeError:
            self._chat_history.append({"role": "assistant", "content": response})
            return response

        if "answer" in parsed:
            self._chat_history.append({"role": "assistant", "content": tool_result})
            return tool_result

        final_prompt = f"""工具返回结果：
{tool_result[:3000]}

请用中文简洁准确地回答用户问题："{question}"
规则：先给答案（参数名: 值），再说明数据来源（序号、图层）。未找到则明确告知。"""
        final_messages = [{"role": "user", "content": final_prompt}]
        final_answer = self._llm.chat(final_messages, temperature=self.temperature, max_tokens=self.max_tokens)
        self._chat_history.append({"role": "assistant", "content": final_answer})
        return final_answer

    def execute_tool(self, tool_name: str, **kwargs) -> str:
        tool = self.tools.get(tool_name)
        if tool is None:
            available = [t.name for t in self.tools.get_all()]
            return f"未知工具 '{tool_name}'，可用工具: {available}"
        return tool.func(**kwargs)

    def _process_tool_response(self, llm_response: str) -> str:
        try:
            parsed = json.loads(llm_response)
            if "answer" in parsed:
                return parsed["answer"]
            if "tool" in parsed:
                tool_name = parsed["tool"]
                params = parsed.get("params", {})
                result = self.execute_tool(tool_name, **params)
                return result
        except json.JSONDecodeError:
            pass
        return llm_response

    def clear_history(self):
        self._chat_history = []

    def chat(self):
        print("\n" + "=" * 60)
        print("  CadAgent - 智能 CAD 图纸参数查询系统")
        print("=" * 60)
        if self.is_loaded:
            print(f"  当前图纸: {self._parsed_data.get('文件名', '未知')}")
            print(f"  图元总数: {self._parsed_data.get('模型空间', {}).get('图元数量', 0)}")
        else:
            print("  未加载图纸")
        print("  输入 'quit' 或 'exit' 退出")
        print("=" * 60 + "\n")

        while True:
            try:
                question = input(">>> ").strip()
                if not question:
                    continue
                if question.lower() in ("quit", "exit", "q"):
                    print("再见！")
                    break
                answer = self.ask(question)
                print(f"\n{answer}\n")
            except KeyboardInterrupt:
                print("\n再见！")
                break
            except Exception as e:
                print(f"[错误] {e}")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="CadAgent - 智能 CAD 图纸参数查询系统")
    parser.add_argument("--dwg", "-d", type=str, help="DWG 图纸文件路径")
    parser.add_argument("--query", "-q", type=str, help="直接查询问题（非交互模式）")
    parser.add_argument("--api-key", type=str, default=None, help="MIMO API Key")
    parser.add_argument("--base-url", type=str, default=None, help="MIMO API Base URL")
    parser.add_argument("--model", type=str, default=None, help="模型名称")
    args = parser.parse_args()

    if not args.dwg:
        print("用法: python -m cadagent.agent --dwg <图纸路径> [--query <问题>]")
        print("示例: python -m cadagent.agent --dwg ./1.dwg/1.dwg")
        print("      python -m cadagent.agent --dwg ./1.dwg/1.dwg --query '过滤网的高度是多少？'")
        return

    agent = CadAgent(
        api_key=args.api_key,
        base_url=args.base_url,
        model=args.model,
    )
    agent.load_dwg(args.dwg)

    if args.query:
        answer = agent.ask(args.query)
        print(answer)
    else:
        agent.chat()


if __name__ == "__main__":
    main()
