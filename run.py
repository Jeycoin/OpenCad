import argparse
import json
import os
import sys

from cadagent import CadAgent

DEFAULT_API_KEY = os.environ.get("MIMO_API_KEY", "")
DEFAULT_BASE_URL = os.environ.get("MIMO_BASE_URL", "https://api.xiaomimimo.com/v1")
DEFAULT_MODEL = os.environ.get("MIMO_MODEL", "mimo-v2.5-pro")
DEFAULT_TEMPERATURE = 0.1
DEFAULT_MAX_TOKENS = 2048


class Console:
    def __init__(self, args):
        self.agent = CadAgent(
            api_key=args.api_key or DEFAULT_API_KEY,
            base_url=args.base_url or DEFAULT_BASE_URL,
            model=args.model or DEFAULT_MODEL,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
        )
        self.dwg_path = args.dwg
        self.top_n = args.top_n

        if self.dwg_path:
            self._cmd_dwg(self.dwg_path)

    def run(self):
        self._print_banner()
        while True:
            try:
                raw = input(">>> ").strip()
                if not raw:
                    continue
                self._dispatch(raw)
            except KeyboardInterrupt:
                print("\n再见！")
                break
            except Exception as e:
                print(f"[错误] {e}")

    def _dispatch(self, raw: str):
        if raw.lower() in ("quit", "exit", "q"):
            print("再见！")
            sys.exit(0)

        if raw.startswith("/"):
            parts = raw[1:].split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1] if len(parts) > 1 else ""
            self._handle_command(cmd, arg)
        else:
            if not self.agent.is_loaded:
                print("请先用 /dwg <路径> 加载图纸")
                return
            print()
            answer = self.agent.ask(raw)
            print(answer)
            print()

    def _handle_command(self, cmd: str, arg: str):
        handlers = {
            "help": self._cmd_help,
            "h": self._cmd_help,
            "dwg": self._cmd_dwg,
            "temp": self._cmd_temp,
            "temperature": self._cmd_temp,
            "tokens": self._cmd_tokens,
            "max_tokens": self._cmd_tokens,
            "model": self._cmd_model,
            "api_key": self._cmd_api_key,
            "config": self._cmd_config,
            "c": self._cmd_config,
            "clear": self._cmd_clear,
            "history": self._cmd_history,
            "tool": self._cmd_tool,
            "t": self._cmd_tool,
            "tools": self._cmd_list_tools,
            "export": self._cmd_export,
            "top": self._cmd_top,
        }

        handler = handlers.get(cmd)
        if handler:
            handler(arg)
        else:
            print(f"未知命令: /{cmd}，输入 /help 查看帮助")

    def _cmd_help(self, _):
        print("""
══════════════════ 超参数控制 ══════════════════
  /temp <0.0~2.0>      设置 Temperature (默认 0.1)
  /tokens <数值>        设置 MaxTokens (默认 2048)
  /model <模型名>       切换模型 (默认 mimo-v2.5-pro)
  /api_key <key>        设置 API Key

══════════════════ 图纸操作 ══════════════════
  /dwg <路径>           加载 DWG 图纸文件
  /export [路径]        导出当前图纸结构化为 JSON 文件

══════════════════ 数据浏览 ══════════════════
  /top <N>              查看图纸前 N 个图元摘要
  /tools                列出所有可用工具
  /tool <工具名> [JSON参数]  直接调用工具

══════════════════ 对话控制 ══════════════════
  /clear                清空对话历史
  /history              查看对话历史
  /config               查看当前所有超参数
  /help                 显示此帮助

══════════════════ 其他 ══════════════════
  quit / exit / q       退出程序
  直接输入文本           向 Agent 提问
""")

    def _cmd_dwg(self, arg: str):
        if not arg:
            print("用法: /dwg <文件路径>")
            return
        try:
            self.agent.load_dwg(arg)
            self.dwg_path = arg
        except Exception as e:
            print(f"[错误] 加载失败: {e}")

    def _cmd_temp(self, arg: str):
        try:
            val = float(arg)
            if val < 0 or val > 2:
                print("Temperature 范围: 0.0 ~ 2.0")
                return
            self.agent.temperature = val
            print(f"Temperature → {val}")
        except ValueError:
            print("用法: /temp <0.0~2.0>，当前值: {:.2f}".format(self.agent.temperature))

    def _cmd_tokens(self, arg: str):
        try:
            val = int(arg)
            if val < 1 or val > 65536:
                print("MaxTokens 范围: 1 ~ 65536")
                return
            self.agent.max_tokens = val
            print(f"MaxTokens → {val}")
        except ValueError:
            print(f"用法: /tokens <数值>，当前值: {self.agent.max_tokens}")

    def _cmd_model(self, arg: str):
        if not arg:
            print(f"当前模型: {self.agent.model}")
            return
        self.agent.model = arg
        print(f"模型 → {arg}")

    def _cmd_api_key(self, arg: str):
        if not arg:
            print("用法: /api_key <你的API Key>")
            return
        self.agent._api_key = arg
        self.agent._llm = None
        print("API Key 已更新")

    def _cmd_config(self, _):
        status = "已加载" if self.agent.is_loaded else "未加载"
        dwg = self.agent._dwg_file or "—"
        entity_count = 0
        if self.agent._parsed_data:
            entity_count = self.agent._parsed_data.get("模型空间", {}).get("图元数量", 0)

        print(f"""
══════════════ 当前配置 ══════════════
  API Key:      {'***' + self.agent._api_key[-4:] if self.agent._api_key else '未设置'}
  Model:        {self.agent.model}
  Temperature:  {self.agent.temperature}
  MaxTokens:    {self.agent.max_tokens}
  DWG 图纸:     {dwg}
  图纸状态:     {status} ({entity_count} 图元)
  历史轮数:     {len(self.agent._chat_history) // 2}
══════════════════════════════════════
""")

    def _cmd_clear(self, _):
        self.agent.clear_history()
        print("对话历史已清空")

    def _cmd_history(self, _):
        if not self.agent._chat_history:
            print("(无历史)")
            return
        for i, msg in enumerate(self.agent._chat_history[-20:], 1):
            role = "👤 用户" if msg["role"] == "user" else "🤖 Agent"
            content = msg["content"][:120]
            print(f"  [{i}] {role}: {content}")

    def _cmd_top(self, arg: str):
        if not self.agent.is_loaded:
            print("请先用 /dwg 加载图纸")
            return
        n = self.top_n
        if arg:
            try:
                n = int(arg)
            except ValueError:
                print("用法: /top <数量>")
                return

        entities = self.agent._parsed_data["模型空间"]["图元"]
        print()
        for i, e in enumerate(entities[:n], 1):
            obj_type = e.get("类型", "?")
            layer = e.get("图层", "?")
            text = e.get("文字内容", "")[:40]
            block = e.get("块名", "")
            length = e.get("长度")
            radius = e.get("半径")

            tags = []
            if text:
                tags.append(f"文字='{text}'")
            if block:
                tags.append(f"块名='{block}'")
            if length:
                tags.append(f"长度={length}")
            if radius:
                tags.append(f"半径={radius}")
            desc = " | ".join(tags) if tags else ""
            print(f"  [{i}] {obj_type} | 图层={layer} | {desc}")

        print(f"\n  显示了前 {min(n, len(entities))}/{len(entities)} 个图元")

    def _cmd_tool(self, arg: str):
        if not self.agent.is_loaded:
            print("请先用 /dwg 加载图纸")
            return

        parts = arg.split(maxsplit=1)
        tool_name = parts[0]
        params = {}
        if len(parts) > 1:
            try:
                params = json.loads(parts[1])
            except json.JSONDecodeError:
                print("参数格式无效，请使用 JSON，如: /tool query_parameter {\"entity_name\":\"G\"}")
                return

        result = self.agent.execute_tool(tool_name, **params)
        print()
        print(result)

    def _cmd_list_tools(self, _):
        tools = self.agent.tools.get_definitions()
        print()
        for t in tools:
            required = t.get("parameters", {}).get("required", [])
            required_str = ", ".join(required) if required else "无"
            print(f"  /tool {t['name']}")
            print(f"     {t['description']}")
            print(f"     必填参数: {required_str}")
            print()

    def _cmd_export(self, arg: str):
        if not self.agent.is_loaded:
            print("请先用 /dwg 加载图纸")
            return
        path = arg or "cad_export.json"
        data = self.agent._parsed_data
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"已导出到: {os.path.abspath(path)}")

    def _print_banner(self):
        print()
        print("╔" + "═" * 58 + "╗")
        print("║" + "  CadAgent — 智能 CAD 图纸参数查询系统".center(52) + "║")
        print("╠" + "═" * 58 + "╣")
        print("║" + "  输入问题直接提问，输入 /help 查看命令".center(52) + "║")
        print("║" + "  输入 quit / exit / q 退出".center(50) + "║")
        print("╚" + "═" * 58 + "╝")
        if self.agent.is_loaded:
            count = self.agent._parsed_data.get("模型空间", {}).get("图元数量", 0)
            print(f"  📐 已加载: {self.agent._parsed_data.get('文件名')} ({count} 图元)")
        else:
            print(f"  ⚠ 未加载图纸，请使用 /dwg <路径> 加载")
        print(f"  ⚙ model={self.agent.model}  temp={self.agent.temperature}  max_tokens={self.agent.max_tokens}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="CadAgent — 智能 CAD 图纸参数查询控制台",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run.py --dwg ./1.dwg/1.dwg
  python run.py --dwg ./1.dwg/1.dwg --temp 0.3 --tokens 4096
  python run.py --dwg ./1.dwg/1.dwg --model mimo-v2.5-pro --top 20

启动后可用命令:
  /help        查看所有命令
  /config      查看当前超参数
  /temp 0.5    设置 temperature
  /tokens 4096 设置 max_tokens
  /top 20      查看前 20 个图元
        """,
    )
    parser.add_argument("--dwg", "-d", type=str, help="DWG 图纸文件路径")
    parser.add_argument("--api-key", type=str, default=None, help="MIMO API Key")
    parser.add_argument("--base-url", type=str, default=None, help="MIMO API Base URL")
    parser.add_argument("--model", "-m", type=str, default=None, help="模型名称")
    parser.add_argument("--temp", "-t", type=float, default=DEFAULT_TEMPERATURE, dest="temperature",
                        help=f"LLM Temperature (默认 {DEFAULT_TEMPERATURE})")
    parser.add_argument("--tokens", "-k", type=int, default=DEFAULT_MAX_TOKENS, dest="max_tokens",
                        help=f"LLM MaxTokens (默认 {DEFAULT_MAX_TOKENS})")
    parser.add_argument("--top", "-n", type=int, default=10, dest="top_n",
                        help="/top 命令默认显示的图元数量 (默认 10)")

    args = parser.parse_args()
    Console(args).run()


if __name__ == "__main__":
    main()
