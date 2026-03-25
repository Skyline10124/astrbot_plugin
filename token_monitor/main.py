"""
Token Monitor - AstrBot Star Plugin
记录每次 LLM 响应的 token 消耗，并支持查看日报/月报。
"""

import os
import sys
import json
from datetime import datetime, timedelta

from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api import logger
from astrbot.api.provider import LLMResponse, ProviderRequest

plugin_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, plugin_dir)
from token_monitor_core import TokenMonitor, get_daily_token_report, get_monthly_token_report


@register("TokenMonitor", "Atri", "Token 用量监控插件，记录每次消耗并生成日报/月报", "1.0.0")
class TokenMonitorPlugin(Star):
    """
    Token 用量监控插件。

    功能：
    - 自动记录每次 LLM 响应的 token 消耗
    - 支持 /token_report 查看日报或月报
    - 支持 /token_log 手动记录 token 用量

    用法：
        /token_report [today|yesterday|monthly] - 查看用量报告
        /token_log <模型名> <输入token数> <输出token数> - 手动记录
    """

    def __init__(self, context: Context):
        super().__init__(context)
        self.monitor = TokenMonitor()
        self._pending_model = None
        self._pending_session = None
        self._provider_model_map = self._load_provider_model_map()
        logger.info("[TokenMonitor] Token 监控插件已加载。")

    def _load_provider_model_map(self):
        """从 AstrBot 配置文件加载 Provider ID 到模型名的映射。"""
        # 插件路径：C:\Users\astra\.astrbot\data\plugins\token_monitor\main.py
        # 配置路径：C:\Users\astra\.astrbot\data\cmd_config.json
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        data_dir = os.path.dirname(os.path.dirname(plugin_dir))  # plugins/token_monitor → plugins → data
        config_path = os.path.join(data_dir, "cmd_config.json")
        
        model_map = {}
        try:
            logger.debug("[TokenMonitor] 尝试加载配置文件: %s", config_path)
            # 配置文件有 BOM 头，需要用 utf-8-sig 编码
            with open(config_path, "r", encoding="utf-8-sig") as f:
                config = json.load(f)
                providers = config.get("provider", [])
                for prov in providers:
                    prov_id = prov.get("id", "")
                    model = prov.get("model", "")
                    if prov_id and model:
                        model_map[prov_id] = model
                        logger.debug("[TokenMonitor] 配置映射: %s -> %s", prov_id, model)
            logger.info("[TokenMonitor] 成功加载 %d 个Provider模型映射", len(model_map))
        except Exception as e:
            logger.error("[TokenMonitor] 加载配置文件失败: %s", e)
        return model_map

    def _get_provider_id(self, event: AstrMessageEvent) -> str:
        """获取当前使用的 Provider ID。"""
        try:
            provider = self.context.get_using_provider(event.session_id)
            if provider:
                meta = provider.meta()
                if meta and hasattr(meta, "id"):
                    return str(meta.id)
        except Exception as e:
            logger.debug("[TokenMonitor] 获取Provider ID失败: %s", e)
        return ""

    def _get_model_name(self, event: AstrMessageEvent, request: ProviderRequest) -> str:
        """
        多种方式尝试获取模型名称。
        优先级：request.model > 配置映射 > Provider实例 > unknown
        """
        # 方式1: 从请求中直接获取
        model = getattr(request, "model", None)
        if model:
            return str(model)
        
        # 方式2: 从配置映射获取
        provider_id = self._get_provider_id(event)
        if provider_id and provider_id in self._provider_model_map:
            return self._provider_model_map[provider_id]
        
        # 方式3: 从 Provider 实例获取
        try:
            provider = self.context.get_using_provider(event.session_id)
            if provider:
                meta = provider.meta()
                if meta and hasattr(meta, "model") and meta.model:
                    return str(meta.model)
                model = getattr(provider, "model", None)
                if model:
                    return str(model)
        except Exception as e:
            logger.debug("[TokenMonitor] 从Provider获取模型名失败: %s", e)
        
        # 方式4: 如果都没有，返回 unknown
        return "unknown"

    @filter.on_llm_request()
    async def on_llm_request(self, event: AstrMessageEvent, request: ProviderRequest):
        """在 LLM 请求发出前，记录当前使用的模型名。"""
        session_id = event.session_id
        model = self._get_model_name(event, request)
        
        # 按 session 存储模型名，避免多会话混乱
        if model != "unknown":
            self._pending_model = model
            self._pending_session = session_id
            logger.debug("[TokenMonitor] 捕获到模型名: %s (会话: %s)", model, session_id)

    @filter.on_llm_response()
    async def on_llm_response(self, event: AstrMessageEvent, resp: LLMResponse):
        """自动记录每次 LLM 响应的 token 消耗。"""
        try:
            usage = resp.usage
            if usage is None:
                return
            
            # 获取 token 用量
            input_tokens = getattr(usage, "input", 0) or 0
            output_tokens = getattr(usage, "output", 0) or 0
            total_tokens = getattr(usage, "total", 0) or 0
            if total_tokens == 0:
                total_tokens = input_tokens + output_tokens
            if total_tokens <= 0:
                return

            # 获取模型名（优先使用同一会话的模型名）
            session_id = event.session_id
            if self._pending_session == session_id and self._pending_model:
                model = self._pending_model
            else:
                model = "unknown"
            
            self.monitor.log_usage(
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                request_type="dialogue",
            )
            logger.debug(
                "[TokenMonitor] %s: 输入=%d, 输出=%d, 总计=%d (会话: %s)",
                model, input_tokens, output_tokens, total_tokens, session_id
            )
            
            # 清空已使用的模型名
            if self._pending_session == session_id:
                self._pending_model = None
                self._pending_session = None
                
        except Exception as e:
            logger.error("[TokenMonitor] 记录 token 用量时出错: %s", e)

    @filter.command("token_report")
    async def cmd_token_report(self, event: AstrMessageEvent):
        """
        查看 token 用量报告。
        用法：/token_report [today|yesterday|monthly]
        """
        text = event.message_str or ""
        parts = text.strip().split()
        arg = parts[1] if len(parts) > 1 else "today"

        if arg == "yesterday":
            date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            report = get_daily_token_report(date)
        elif arg == "monthly":
            report = get_monthly_token_report()
        else:
            report = get_daily_token_report()

        if report is None:
            report = "暂无 token 用量记录。"
        yield event.plain_result(report)

    @filter.command("token_log")
    async def cmd_token_log(self, event: AstrMessageEvent):
        """
        手动记录 token 用量。
        用法：/token_log <模型名> <输入token数> <输出token数>
        """
        text = event.message_str or ""
        parts = text.strip().split()
        if len(parts) < 4:
            yield event.plain_result(
                "用法：/token_log <模型名> <输入token数> <输出token数>"
            )
            return
        try:
            model = parts[1]
            inp = int(parts[2])
            out = int(parts[3])
            self.monitor.log_usage(model, inp, out, "manual")
            yield event.plain_result(
                "已记录：{} - 共 {} tokens（输入: {}, 输出: {}）".format(
                    model, inp + out, inp, out
                )
            )
        except ValueError:
            yield event.plain_result("token 数量必须为整数。")