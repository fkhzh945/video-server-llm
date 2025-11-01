import os
import json
import requests
import asyncio
import aiohttp
import logging
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field

# 配置日志
logger = logging.getLogger(__name__)

# 全局变量：存储从MCP服务获取的工具列表
mcp_tools_registry = {}

# 全局变量：标记是否已从MCP服务获取过工具列表
mcp_tools_loaded = False

# 导入外部MCP服务器相关功能
from app.services.mcp_service import get_available_mcp_servers, async_call_mcp_tool

# 获取配置
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:5001/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-3.5-turbo")


class FunctionCall(BaseModel):
    """OpenAI标准的函数调用模型"""
    name: str
    arguments: str = "{}"


class ToolCall(BaseModel):
    """OpenAI标准的工具调用模型"""
    type: str = "function"
    function: FunctionCall


class Message(BaseModel):
    """OpenAI标准的消息模型"""
    role: str
    content: Optional[str] = None
    name: Optional[str] = None
    tool_calls: Optional[List[ToolCall]] = None
    tool_call_id: Optional[str] = None


class LLMResponse(BaseModel):
    """LLM响应模型"""
    content: Optional[str] = None
    tool_calls: Optional[List[ToolCall]] = None
    message: Optional[Message] = None


class LLMService:
    """LLM服务类"""
    
    def __init__(self):
        self.api_key = LLM_API_KEY
        self.base_url = LLM_BASE_URL
        self.model = LLM_MODEL
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
    
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """获取可用工具列表，优先使用从MCP获取的工具"""
        global mcp_tools_registry
        
        # 初始化空工具列表
        tools = []
        
        # 添加从MCP服务获取的工具列表
        try:
            for server_name, server_tools in mcp_tools_registry.items():
                logger.info(f"添加{server_name}的工具列表，共{len(server_tools)}个工具")
                
                # 为每个MCP工具创建OpenAI格式的工具定义
                for tool in server_tools:
                    if isinstance(tool, dict) and 'name' in tool and 'description' in tool and 'parameters' in tool:
                        # 为工具名称添加服务器前缀，避免冲突
                        tool_name = f"{server_name}_{tool['name']}"
                        tools.append({
                            "type": "function",
                            "function": {
                                "name": tool_name,
                                "description": tool['description'],
                                "parameters": tool['parameters'],
                                "_mcp_server": server_name,
                                "_mcp_tool": tool['name']
                            }
                        })
                        logger.debug(f"成功添加{server_name}的工具: {len(tool_name)}")
                    logger.debug(f"未添加[{server_name}]工具: {tool['name']} - {tool['description']} ")    

        except Exception as e:
            logger.error(f"添加MCP工具到可用工具列表失败: {str(e)}")
        
        logger.info(f"最终可用工具列表数量: {len(tools)}")
        return tools
    
    def generate_prompt(self, user_query: str, history: Optional[List[Dict[str, str]]] = None) -> List[Dict[str, str]]:
        """生成提示词"""
        # 动态生成工具列表描述
        tools_description = []
        if mcp_tools_registry:
            for server_name, server_tools in mcp_tools_registry.items():
                tools_description.append(f"\n{server_name}可用工具：")
                for tool in server_tools:
                    if isinstance(tool, dict) and 'name' in tool and 'description' in tool:
                        tools_description.append(f"- {tool['name']}: {tool['description']}")
        else:
            tools_description.append("目前没有可用工具，请稍后再试。")
            
        system_prompt = (
            "你是一个视频管理系统的智能助手，负责处理用户关于视频监控设备的查询和操作。\n"
            f"{''.join(tools_description)}\n"
            "\n"
            "请特别注意：\n"
            "- 当用户查询设备时，需要提取位置信息（如门口、大厅）、设备状态（如在线、离线）和设备类型等参数\n"
            "- 极其重要：当用户使用'所有'、'全部'、'all'、'every'等词语时，表示查询所有设备，这种情况下，请不要设置keyword参数，只设置status和device_type参数\n"
            "- 根据用户的具体需求，选择最合适的工具进行调用，确保参数完整且符合要求\n"
            "- 对于设备操作（如预览、回放），必须先确认设备ID信息\n"
             "### 输出要求\n"
            "- 所有输出必须符合 Markdown 格式\n"
            "- 工具调用时，只输出 JSON，不要有任何额外文字\n"
            "- 直接回答时，使用自然语言，可包含 Markdown 格式（如加粗、列表）\n"
            "\n"
            "\n"
            "请根据用户的问题，决定是直接回答还是调用相应的工具。如果需要调用工具，请使用工具调用格式；如果有足够信息直接回答用户，请用自然语言回复。"
        )
        
        messages = [
            {"role": "system", "content": system_prompt}
        ]
        
        # 添加历史对话，确保格式正确
        if history:
            for item in history:
                # 只添加有效的历史记录条目（必须包含role和content字段）
                if isinstance(item, dict) and 'role' in item and 'content' in item:
                    messages.append(item)
                else:
                    print(f"忽略无效的历史记录条目: {item}")
        
        # 添加用户当前查询
        messages.append({"role": "user", "content": user_query})
        
        return messages
    
    async def call_llm(self, messages: List[Dict[str, str]], user_id: str = "default_user") -> LLMResponse:
        """调用LLM服务生成回复"""
        try:
            # 构建完整的消息列表（直接使用传入的messages，其中已包含系统提示）
            full_messages = messages
            
            # 调用外部LLM服务
            response = await self._call_siliconflow_llm(full_messages)
            
            # 解析LLM响应
            if "tool_calls" in response:
                # LLM返回了工具调用
                tool_calls = []
                for tool_call in response["tool_calls"]:
                    # 兼容OpenAI格式
                    if tool_call["type"] == "function":
                        function = tool_call["function"]
                                                
                        tool_calls.append(ToolCall(
                            type="function",
                            function=FunctionCall(
                                name=function["name"],
                                arguments=function["arguments"]
                            )
                        ))
                # 这里我们只返回工具调用，由上层调用方执行工具调用并等待结果
                return LLMResponse(tool_calls=tool_calls)
            else:
                # LLM直接回答用户
                return LLMResponse(content=response.get("content", ""))
            
        except Exception as e:
            logger.warning(f"LLM调用错误: {str(e)}")
            return LLMResponse(content="抱歉LLM不可用,请稍后再试。")
    
    
    async def _call_siliconflow_llm(self, messages: List[Dict[str, str]]) -> Dict[str, Any]:
        """调用SiliconFlow LLM服务，使用真实的LLM API进行参数识别和工具调用生成"""
        try:
            # 提取用户查询
            user_query = messages[-1]["content"] if messages else ""
            user_query = str(user_query).strip()  # 确保是字符串类型并去除首尾空格
            logger.info(f"分析用户查询: {user_query}")
            
            # 构建API请求体，允许LLM自动选择合适的工具
            request_body = {
                "model": self.model,
                "messages": messages,
 #               "tools": self.get_available_tools(),
                "tool_choice": "auto",  # 让LLM自动选择最合适的工具
                "temperature": 0.7
            }
            
            logger.info(f"准备调用LLM API，模型: {self.model}")
            
            # 异步调用LLM API
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json=request_body
                ) as response:
                    
                    if response.status == 200:
                        result = await response.json()
                        logger.debug(f"LLM API调用成功，响应: {result}")
                        
                        # 解析响应
                        if "choices" in result and len(result["choices"]) > 0:
                            choice = result["choices"][0]
                            
                            # 检查是否有工具调用
                            if "message" in choice and "tool_calls" in choice["message"]:
                                # 直接返回LLM生成的工具调用
                                return {
                                    "tool_calls": choice["message"]["tool_calls"]
                                }
                            elif "message" in choice and "content" in choice["message"]:
                                # 返回LLM的直接回答
                                content = choice["message"]["content"]
                                logger.info(f"LLM返回内容: {content}")   
                                return {"content": content}                        
                        # 响应格式异常
                        logger.warning(f"LLM API响应格式异常")
                        return {"content": "抱歉，系统暂时无法处理您的请求。请稍后再试。"}
                    else:
                        # API调用失败
                        error_text = await response.text()
                        logger.warning(f"LLM API调用失败，状态码: {response.status}, 错误: {error_text}")
                        
                        # 如果API调用失败，返回默认回复
                        return {"content": "抱歉，系统暂时无法连接到语言模型服务。请稍后再试。"}
                        
        except Exception as e:
            # 异常处理
            logger.info(f"调用LLM API时发生异常: {str(e)}")
            
            # 如果发生异常，返回默认回复
            return {"content": "抱歉，系统处理您的请求时发生错误。请稍后再试。"}
    
    async def call_external_mcp(self, server_name: str, tool_name: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """异步调用外部MCP服务器工具"""
        try:
            # 调用外部MCP服务器，修复参数名：将params改为parameters以匹配函数定义
            result = await async_call_mcp_tool(server_name, tool_name, parameters=params)
            
            # 打印info等级日志，记录MCP调用返回值
            logger.info(f"MCP调用返回值 - 服务器: {server_name}, 工具: {tool_name}, 返回值: {json.dumps(result, ensure_ascii=False)}")
            
            # 优化响应格式，确保返回给用户友好的结果
            if result.get("status") == "success":
                # 成功情况下，尝试提取content或直接返回result
                success_result = result.get("result", {})
                # 检查是否有content字段需要提取
                if isinstance(success_result, dict) and "content" in success_result:
                    return {
                        "status": "success",
                        "message": "操作成功",
                        "data": success_result["content"]
                    }
                return {
                    "status": "success",
                    "message": "操作成功",
                    "data": success_result
                }
            else:
                # 错误情况下，确保返回友好的错误消息
                error_message = result.get("message", "操作失败")
                # 如果错误消息包含原始技术错误，确保用户看到友好提示
                if "视频服务暂时不可用" not in error_message:
                    # 检查是否是连接错误或服务错误
                    if any(keyword in error_message.lower() for keyword in ["connection", "连接", "拒绝", "refused", "unavailable", "不可用"]):
                        error_message = "视频服务暂时不可用或故障，请稍后再试或者联系管理员。"
                return {
                    "status": "error",
                    "message": error_message
                }
        except Exception as e:
            logger.error(f"处理MCP调用结果时出错: {str(e)}")
            return {
                "status": "error",
                "message": "视频服务暂时不可用或故障，请稍后再试或者联系管理员。"
            }


# 创建LLM服务实例
llm_service = LLMService()