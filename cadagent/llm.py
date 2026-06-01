import os
from openai import OpenAI


class LLMClient:
    def __init__(
        self,
        api_key: str = None,
        base_url: str = None,
        model: str = None,
    ):
        self.api_key = api_key or os.environ.get("MIMO_API_KEY", "")
        self.base_url = base_url or os.environ.get("MIMO_BASE_URL", "https://api.xiaomimimo.com/v1")
        self.model = model or os.environ.get("MIMO_MODEL", "mimo-v2.5-pro")

        if not self.api_key:
            raise ValueError(
                "请设置 MIMO_API_KEY 环境变量，或在初始化 LLMClient 时传入 api_key 参数"
            )

        self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)

    def chat(self, messages: list[dict], temperature: float = 0.1, max_tokens: int = 2048) -> str:
        response = self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_completion_tokens=max_tokens,
        )
        return response.choices[0].message.content

    def query_cad(
        self, user_question: str, cad_data_json: str, chat_history: list[dict] = None
    ) -> str:
        system_prompt = """你是一个专业的 CAD 图纸参数查询助手。你的任务是：
1. 根据用户的问题，从提供的结构化 CAD 图纸数据 (JSON 格式) 中精准查找目标参数。
2. 如果找到了匹配的参数，直接返回参数名称、数值和单位，格式清晰。
3. 如果找不到相关参数，如实告知用户，并说明图纸中包含哪些可能相关的图元。
4. 回答简洁、准确、无歧义，只返回图纸中真实存在的数据。
5. 回答使用中文。

CAD 图纸结构化数据如下：
"""
        messages = [{"role": "system", "content": system_prompt + cad_data_json}]
        if chat_history:
            messages = [{"role": "system", "content": system_prompt + cad_data_json}] + chat_history
        messages.append({"role": "user", "content": user_question})
        return self.chat(messages, temperature=0.1, max_tokens=2048)
