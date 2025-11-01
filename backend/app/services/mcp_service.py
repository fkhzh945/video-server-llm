# 外部MCP服务器对接模块 - 完全符合MCP规范实现
from typing import List, Dict, Any, Optional, AsyncGenerator, Iterator, Tuple
import os
import json
import asyncio
import logging
import uuid
import time
import re
from datetime import datetime, timedelta
from fastapi.security import base
import httpx

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 外部MCP服务器配置缓存（私有，通过函数访问）
_external_mcp_servers = {}
# 会话池管理
_sessions_pool = {}
# 工具列表缓存
_mcp_tools_cache = {}
# 日志频率控制
_last_log_time = {}
# 导出的服务器配置变量（保持向后兼容）
external_mcp_servers = _external_mcp_servers

# 标准MCP客户端 - 完全符合MCP规范
class MCPClient:
    def __init__(self, base_url: str, timeout: float = 30.0, system_name: str = None, headers: dict = None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.system_name = system_name  # 添加system_name属性
        self.headers = headers or {}  # 存储从配置文件加载的headers
        self.client = httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True
        )
        self.session_id = None  # 初始为None，让服务器生成会话ID
        self.request_id = f"req-{uuid.uuid4().hex[:8]}"  # 生成固定的请求ID，用于所有请求
        self._last_response_content = None  # 存储最后一次响应内容用于调试
        self._initialized = False  # 初始化状态标志
        self._initializing = False  # 初始化中的锁标志
        self._initialize_lock = asyncio.Lock()  # 初始化锁，防止并发初始化
        self.is_connected = False  # 连接状态标志
        self.ping_task = None  # ping任务引用，避免重复创建
        self.initialization_in_progress = False  # 初始化进行中标志，用于工具列表查询等待

    async def _ensure_initialized(self):
        """
        确保客户端已初始化，使用锁防止并发初始化
        这是一个通用方法，被所有需要初始化的操作调用
        """
        # 快速路径：如果已经初始化完成，直接返回
        if self._initialized:
            self.initialization_in_progress = False
            return True
            
        # 使用锁确保只有一个协程执行初始化
        async with self._initialize_lock:
            # 双重检查：另一个协程可能已经完成了初始化
            if self._initialized:
                self.initialization_in_progress = False
                return True
                
            # 设置初始化进行中标志
            self.initialization_in_progress = True
            
            # 执行初始化
            logger.info(f"[{self.session_id}] 开始MCP客户端初始化")
            try:
                # 首先尝试使用标准initialize格式初始化
                if not self.session_id:
                    await self._initialize_session()
                
                # 然后执行常规初始化
                result = await self.initialize()
                self._initialized = True
                logger.info(f"[{self.session_id}] 初始化结果: {result}")
                return result
            finally:
                # 无论初始化成功失败，都设置初始化完成标志
                self.initialization_in_progress = False
    
    async def _initialize_session(self):
        """
        使用标准MCP initialize格式初始化会话
        严格按照test_mcp_post_method.py中的成功实践实现
        """
        try:
            logger.info("[初始化] 使用标准initialize格式初始化会话")
            
            # 使用从配置文件加载的base_url，而不是硬编码URL
            base_url = self.base_url.rstrip('/')
            url = base_url
            
            logger.info(f"[初始化] 使用配置的URL: {url}")
            
            # 构建标准请求头
            headers = {
                "Accept": "application/json",
                "Content-Type": "application/json"
            }
            # 优先使用实例初始化时传入的Authorization header
            if self.headers and 'Authorization' in self.headers:
                headers['Authorization'] = self.headers['Authorization']
            # 如果没有传入，则使用默认值作为后备
            elif 'Authorization' not in headers:
                headers['Authorization'] = "Bearer mcp_video_api_key_2024"
            
            # 发送标准初始化请求
            payload = {"type": "initialize"}
            logger.info(f"[初始化] 发送初始化请求到: {url}")
            
            response = await self.client.post(
                url,
                headers=headers,
                json=payload,
                follow_redirects=False
            )
            
            logger.info(f"[初始化] 初始化响应状态码: {response.status_code}")
            logger.info(f"[初始化] 初始化响应头: {dict(response.headers)}")
            
            # 提取会话ID
            if response.status_code == 200:
                for key in response.headers:
                    if key.lower() == "mcp-session-id":
                        self.session_id = response.headers[key]
                        logger.info(f"[初始化] 成功获取会话ID: {self.session_id}")
                        break
                        
        except Exception as e:
            logger.warning(f"[初始化] 标准初始化请求失败: {str(e)}")
    
    async def aclose(self):
        await self.client.aclose()
    
    async def ping(self) -> Dict[str, Any]:
        """服务器健康检查
        按照标准MCP流程：发送ping命令检查服务器可用性
        """
        logger.info(f"[{self.session_id}] 执行服务器健康检查")
        
        # 构建基础请求头
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json"
        }
        # 优先使用实例初始化时传入的Authorization header
        if self.headers and 'Authorization' in self.headers:
            headers['Authorization'] = self.headers['Authorization']
        # 如果没有传入，则使用默认值作为后备
        elif 'Authorization' not in headers:
            headers['Authorization'] = "Bearer mcp_video_api_key_2024"  # 添加API密钥
        
        # 构建JSON-RPC请求体 - ping方法（使用更简单的格式）
        payload = {
            "jsonrpc": "2.0",
            "method": "ping",
            "id": self.request_id
        }
        
        try:
            # 确保URL以/mcp结尾
            base_url = self.base_url.rstrip('/')
            final_url = base_url
            
            # 确保客户端已初始化
            await self._ensure_initialized()
            
            if self.session_id:
                logger.info(f"[{self.session_id}] ping请求 - 使用会话ID")
                # 构建包含会话ID的请求头
                request_headers = headers.copy()
                request_headers["mcp-session-id"] = self.session_id
                
                # 发送请求
                response = await self.client.post(
                    final_url,
                    headers=request_headers,
                    json=payload,
                    follow_redirects=False
                )
                
                # 存储响应内容用于调试
                try:
                    self._last_response_content = response.text
                    logger.debug(f"[{self.session_id}] ping响应内容: {self._last_response_content[:500]}...")
                except Exception:
                    pass
                    
                logger.info(f"[{self.session_id}] ping响应状态码: {response.status_code}")
                
                # 尝试解析响应 - 处理SSE格式
                if response.status_code == 200:
                    try:
                        response_text = response.text
                        # 检查是否为SSE格式
                        if response_text.startswith("event:"):
                            # 解析SSE格式的响应
                            lines = response_text.split("\n")
                            for line in lines:
                                if line.startswith("data:"):
                                    data_part = line[5:].strip()
                                    if data_part:
                                        data = json.loads(data_part)
                                        if "result" in data:
                                            return {"status": "healthy", "data": data["result"]}
                                        elif "error" in data:
                                            # 即使有错误，但服务器响应了，也视为健康
                                            logger.info(f"[{self.session_id}] ping服务器响应: 错误 - {data['error']['message']}")
                                            return {"status": "healthy", "error": data["error"], "server_available": True}
                        else:
                            # 尝试解析为普通JSON
                            data = response.json()
                            if "result" in data:
                                return {"status": "healthy", "data": data["result"]}
                            elif "error" in data:
                                return {"status": "healthy", "error": data["error"], "server_available": True}
                    except (json.JSONDecodeError, Exception) as e:
                        logger.warning(f"[{self.session_id}] 解析ping响应失败: {str(e)}")
                        # 如果能收到200响应，至少说明服务器在线
                        return {"status": "healthy", "note": "服务器响应但解析失败", "server_available": True}
                      
                # 即使状态码不是200，如果能正常通信，也可以认为服务器状态可检测
                return {"status": "error", "error": f"HTTP状态码: {response.status_code}"}
            else:
                logger.error(f"[{self.session_id}] 无法获取会话ID，ping失败")
                return {"status": "error", "error": "无法获取会话ID"}
                
        except Exception as e:
            logger.error(f"[{self.session_id}] ping失败: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> AsyncGenerator[Dict[str, Any], None]:
        """
        调用MCP工具，按照标准MCP规范发送POST请求到/mcp端点，使用tools/call方法
        支持SSE格式响应，返回异步生成器
        
        Args:
            tool_name: 工具名称
            parameters: 工具参数
            
        Yields:
            包含result或error的事件字典
        """
        # 确保客户端已初始化
        await self._ensure_initialized()
        
        # 构建正确的URL - 严格按照mcp.txt中的格式
        base_url = self.base_url.rstrip('/')
        url = base_url  # 保持/mcp格式，不带末尾斜杠

        
        # 构建符合mcp.txt格式的JSON-RPC请求体
        payload = {
            "jsonrpc": "2.0",
            "id": self.request_id,  # 使用数字ID，与mcp.txt中的示例保持一致
            "method": "tools/call",
            "params": {
                "_meta": {
                    "progressToken": 2
                },
                "name": tool_name,
                "arguments": parameters
            }
        }
        
        # 构建标准请求头 - 严格按照mcp.txt中的格式
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json"
        }
        
        # 添加会话ID头
        if self.session_id:
            headers["mcp-session-id"] = self.session_id
            logger.info(f"[{self.session_id}] 添加会话ID到请求头: {self.session_id}")
        
        try:
            logger.info(f"[{self.session_id}] 发送POST请求到: {url}")
            logger.debug(f"[{self.session_id}] 发送的JSON-RPC请求内容: {json.dumps(payload, ensure_ascii=False)}")
            
            # 发送POST请求
            response = await self.client.post(
                url,
                headers=headers,
                json=payload,
                follow_redirects=False,
                timeout=60  # 增加超时时间，确保足够处理工具调用
            )
            
            # 更新会话ID
            response_session_id = response.headers.get("MCP-Session-ID") or response.headers.get("mcp-session-id")
            if response_session_id and response_session_id != self.session_id:
                logger.info(f"[{self.session_id}] 获取到新会话ID: {response_session_id}")
                self.session_id = response_session_id
            
            # 记录响应状态
            logger.info(f"[{self.session_id}] 工具调用响应状态码: {response.status_code}")
            
            # 获取响应内容 - 确保使用正确的异步方法调用
            try:
                # 直接使用response.text()方法，确保不是将其作为字符串
                if hasattr(response, 'text') and callable(response.text):
                    response_text = await response.text()
                    self._last_response_content = response_text
                    logger.info(f"[{self.session_id}] 响应内容已获取，长度: {len(response_text)}")
                else:
                    # 如果response.text不是可调用的，则尝试直接获取内容
                    if hasattr(response, 'content'):
                        # 如果content是bytes类型，尝试解码
                        if isinstance(response.content, bytes):
                            try:
                                response_text = response.content.decode('utf-8')
                            except UnicodeDecodeError:
                                # 如果utf-8解码失败，尝试其他编码或转为字符串
                                response_text = str(response.content)
                        else:
                            response_text = str(response.content)
                    else:
                        response_text = "无法获取响应内容"
                    logger.warning(f"[{self.session_id}] 响应对象不支持text()方法，已使用content属性，内容长度: {len(response_text)}")
            except Exception as e:
                logger.error(f"[{self.session_id}] 获取响应内容失败: {str(e)}")
                yield {"error": f"获取响应内容失败: {str(e)}"}
                return

            # 处理200 OK响应
            if response.status_code == 200:
                # 检查是否是SSE格式响应
                if 'text/event-stream' in response.headers.get('content-type', ''):
                    logger.info(f"[{self.session_id}] 工具调用处理SSE格式响应")
                    
                    # 分割SSE事件 - 处理不同的行分隔符
                    events = re.split(r'\r?\n\r?\n', response_text)
                    logger.info(f"[{self.session_id}] 分割到 {len(events)} 个SSE事件")
                    
                    for event in events:
                        if not event.strip():
                            continue
                        
                        logger.debug(f"[{self.session_id}] 处理SSE事件: {event}")
                        
                        # 提取data部分 - 更健壮的正则表达式匹配
                        data_matches = re.findall(r'data:\s*(.+)', event)
                        for data_line in data_matches:
                            if not data_line:
                                continue
                            
                            try:
                                # 解析JSON数据
                                data = json.loads(data_line)
                                logger.info(f"[{self.session_id}] 工具调用解析到SSE事件数据: {data}")
                                
                                # 检查是否包含result
                                if "result" in data:
                                    yield {"result": data["result"]}
                                # 检查是否包含error
                                elif "error" in data:
                                    yield {"error": data["error"]}
                                else:
                                    logger.warning(f"[{self.session_id}] SSE事件不包含result或error字段: {data}")
                                    # 即使没有明确的result字段，也尝试yield整个data，以便上层处理
                                    yield {"result": data}
                                    
                            except json.JSONDecodeError as e:
                                logger.error(f"[{self.session_id}] 工具调用解析SSE数据失败: {str(e)}, 数据: {data_line}")
                                # 尝试更宽松的解析，比如去掉可能的多余字符
                                try:
                                    # 尝试清理数据行
                                    clean_data = data_line.strip().strip('"')
                                    data = json.loads(clean_data)
                                    logger.info(f"[{self.session_id}] 使用清理后的数据成功解析: {data}")
                                    yield {"result": data}
                                except:
                                    pass
                else:
                    # 尝试解析为普通JSON响应
                    try:
                        data = json.loads(response_text)
                        logger.info(f"[{self.session_id}] 工具调用解析到普通JSON响应: {data}")
                        
                        if "result" in data:
                            yield {"result": data["result"]}
                        elif "error" in data:
                            yield {"error": data["error"]}
                        else:
                            logger.warning(f"[{self.session_id}] JSON响应不包含result或error字段: {data}")
                    except json.JSONDecodeError as e:
                        logger.error(f"[{self.session_id}] 解析JSON响应失败: {str(e)}, 响应内容: {response_text}")
            else:
                logger.error(f"[{self.session_id}] 工具调用返回非200状态码: {response.status_code}")
                yield {"error": f"HTTP错误: {response.status_code}"}
        
        except Exception as e:
            error_message = str(e)
            logger.error(f"[{self.session_id}] 工具调用异常: {error_message}")
            yield {"error": error_message}
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """
        获取 MCP 服务提供的所有工具
        按照标准MCP规范发送POST请求到/mcp端点，使用tools/list方法
        确保在MCP服务初始化完成后才开始查询工具列表
        
        Returns:
            List[Dict]: 解析后的工具列表，可直接用于LLM调用
        """
        # 确保客户端已初始化
        await self._ensure_initialized()
        
        # 等待初始化完成（如果正在进行中）
        max_wait_time = 10  # 最大等待时间（秒）
        wait_interval = 0.5  # 等待间隔（秒）
        elapsed_time = 0
        
        while self.initialization_in_progress and elapsed_time < max_wait_time:
            logger.info(f"[{self.session_id}] 等待MCP服务初始化完成...")
            await asyncio.sleep(wait_interval)
            elapsed_time += wait_interval
            
        if self.initialization_in_progress:
            logger.warning(f"[{self.session_id}] 初始化超时，将尝试获取工具列表")
            
        logger.info(f"[{self.session_id}] 开始获取工具列表")
        
        # 严格按照测试文件格式，直接使用/mcp端点（不带末尾斜杠）
        base_url = self.base_url.rstrip('/')
        url = base_url

        # 使用正确的JSON-RPC格式发送tools/list请求 - 严格按照mcp.txt中的成功格式
        request_formats = [
            {
                "jsonrpc": "2.0",
                "id": self.request_id,  # 使用数字ID而不是字符串，与mcp.txt成功示例格式完全一致
                "method": "tools/list",
                "params": {
                    "_meta": {
                        "progressToken": 1
                    }
                }
            }
        ]
        
        # 构建标准请求头 - 严格按照测试文件格式
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json"
        }
        # 优先使用实例初始化时传入的Authorization header
        if self.headers and 'Authorization' in self.headers:
            headers['Authorization'] = self.headers['Authorization']
        # 如果没有传入，则使用默认值作为后备
        elif 'Authorization' not in headers:
            headers['Authorization'] = "Bearer mcp_video_api_key_2024"
        
        max_retries = 2
        
        # 使用构建好的单个URL进行尝试
        base_urls = [url]  # 修正：定义base_urls为包含单个URL的列表
        for url in base_urls:
            logger.info(f"[{self.session_id}] 尝试URL: {url}")
            
            # 对每种请求格式进行尝试
            for payload in request_formats:
                logger.info(f"[{self.session_id}] 尝试请求格式: {json.dumps(payload)}")
                
                retry_count = 0
                while retry_count < max_retries:
                    try:
                        # 创建新的请求头副本，避免跨请求污染
                        request_headers = headers.copy()
                        
                        # 确保使用标准的mcp-session-id格式（小写，与mcp.txt中的格式一致）
                        if self.session_id:
                            request_headers["mcp-session-id"] = self.session_id
                            logger.info(f"[{self.session_id}] 添加会话ID到请求头: {self.session_id}")
                        else:
                            logger.warning(f"[None] 没有会话ID，尝试使用响应头中可能返回的会话ID")
                        
                        # 构建完整URL
                        logger.info(f"[{self.session_id}] 发送POST请求到: {url}")
                        
                        # 只使用POST请求获取工具列表（符合MCP规范）
                        # 发送POST请求
                        logger.info(f"[{self.session_id}] 尝试POST请求到: {url}")
                        logger.info(f"[{self.session_id}] 发送的JSON-RPC请求内容: {json.dumps(payload, ensure_ascii=False)}")
                        logger.info(f"[{self.session_id}] 发送的请求头: {dict(request_headers)}")
                        response = await self.client.post(
                            url,
                            headers=request_headers,
                            json=payload,
                            follow_redirects=False  # 不自动跟随重定向，手动处理
                        )
                        
                        # 存储响应内容用于调试
                        response_text = response.text
                        self._last_response_content = response_text
                        logger.info(f"[{self.session_id}] 响应状态码: {response.status_code}")
                        logger.info(f"[{self.session_id}] 响应头: {dict(response.headers)}")
                        logger.info(f"[{self.session_id}] 响应内容长度: {len(response_text)}")
                        logger.info(f"[{self.session_id}] 响应内容: {response_text}")  # 使用info级别记录完整响应内容
                        
                        # 处理307重定向
                        if response.status_code == 307:
                            location = response.headers.get('location')
                            if location:
                                logger.info(f"[{self.session_id}] 处理307重定向到: {location}")
                                
                                # 保持使用小写的mcp-session-id格式
                                if self.session_id:
                                    request_headers["mcp-session-id"] = self.session_id
                                
                                # 保持POST方法进行重定向
                                response = await self.client.post(
                                    location,
                                    headers=request_headers,
                                    json=payload,
                                    follow_redirects=False
                                )
                                
                                # 更新响应信息
                                response_text = response.text
                                self._last_response_content = response_text
                                logger.info(f"[{self.session_id}] 重定向后响应状态码: {response.status_code}")
                                logger.debug(f"[{self.session_id}] 重定向后响应内容: {response_text[:500]}..." if len(response_text) > 500 else response_text)
                        
                        # 更新会话ID - 统一使用标准格式
                        response_session_id = response.headers.get("MCP-Session-ID") or response.headers.get("mcp-session-id")
                        if response_session_id and response_session_id != self.session_id:
                            logger.info(f"[{self.session_id}] 获取到新会话ID: {response_session_id}")
                            self.session_id = response_session_id
                        
                        # 处理200 OK响应
                        if response.status_code == 200:
                            # 尝试多种方式解析响应
                            # 1. 尝试解析为标准JSON-RPC响应
                            try:
                                # 详细记录JSON解析过程
                                logger.info(f"[{self.session_id}] 开始解析JSON响应")
                                data = json.loads(response_text)
                                logger.info(f"[{self.session_id}] 解析JSON响应成功，响应内容: {data}")
                                
                                # 检查是否包含错误
                                if "error" in data:
                                    error_code = data["error"].get("code")
                                    error_msg = data["error"].get("message", "未知错误")
                                    error_data = data["error"].get("data", "")
                                    logger.warning(f"[{self.session_id}] 收到JSON-RPC错误: {error_code} - {error_msg} - {error_data}")
                                    # 如果是参数错误，尝试下一种格式
                                    if error_code == -32602 and "Invalid request parameters" in error_msg:
                                        logger.info(f"[{self.session_id}] 当前参数结构无效，继续尝试下一种结构")
                                        break  # 跳出重试循环，尝试下一种格式
                                # 检查是否包含结果
                                elif "result" in data:
                                    # 处理不同的结果结构
                                    logger.info(f"[{self.session_id}] 响应包含result字段，类型: {type(data['result']).__name__}")
                                    if isinstance(data["result"], list):
                                        # 结果直接是工具列表
                                        tools = data["result"]
                                        logger.info(f"[{self.session_id}] 成功获取工具列表，数量: {len(tools)}")
                                        self._save_tools_list_to_file(tools)
                                        
                                        # 动态更新LLM服务的工具列表
                                        try:
                                            # 导入LLM服务的全局工具注册表
                                            from app.services.llm_service import mcp_tools_registry
                                            # 更新工具列表
                                            if hasattr(self, 'system_name'):
                                                mcp_tools_registry[self.system_name] = tools
                                                logger.info(f"[{self.session_id}] 已将工具列表动态更新到LLM服务")
                                        except Exception as e:
                                            logger.warning(f"[{self.session_id}] 更新LLM工具列表失败: {str(e)}")
                                        
                                        return tools
                                    elif isinstance(data["result"], dict):
                                        logger.info(f"[{self.session_id}] result字段是字典，内容: {data['result'].keys()}")
                                        if "tools" in data["result"]:
                                              # 结果包含tools字段
                                              tools = data["result"]["tools"]
                                              logger.info(f"[{self.session_id}] 成功获取工具列表，数量: {len(tools)}")
                                              self._save_tools_list_to_file(tools)
                                              
                                              # 动态更新LLM服务的工具列表
                                              try:
                                                  # 导入LLM服务的全局工具注册表
                                                  from app.services.llm_service import mcp_tools_registry
                                                  # 更新工具列表
                                                  if hasattr(self, 'system_name'):
                                                      mcp_tools_registry[self.system_name] = tools
                                                      logger.info(f"[{self.session_id}] 已将工具列表动态更新到LLM服务")
                                              except Exception as e:
                                                  logger.warning(f"[{self.session_id}] 更新LLM工具列表失败: {str(e)}")
                                              
                                              return tools
                                        else:
                                            logger.warning(f"[{self.session_id}] result字典中没有tools字段")
                                    else:
                                        # 其他结果结构
                                        logger.info(f"[{self.session_id}] 获取到非标准结果结构: {data['result']}")
                                else:
                                    logger.warning(f"[{self.session_id}] 响应既没有error也没有result字段: {list(data.keys())}")
                                    # 返回空列表作为后备
                                    return []
                            except json.JSONDecodeError as e:
                                logger.warning(f"[{self.session_id}] 无法解析为标准JSON，错误: {str(e)}，响应内容: {response_text}")
                            
                            # 2. 尝试处理SSE格式响应
                            if 'text/event-stream' in response.headers.get('content-type', ''):
                                logger.debug(f"[{self.session_id}] 处理SSE格式响应")
                                tools = []
                                
                                # 分割SSE事件
                                events = response_text.split('\n\n')
                                for event in events:
                                    if not event.strip():
                                        continue
                                    
                                    # 提取data部分
                                    data_lines = [line[5:].strip() for line in event.split('\n') if line.startswith('data:')]
                                    for data_line in data_lines:
                                        if not data_line:
                                            continue
                                        
                                        try:
                                            data = json.loads(data_line)
                                            logger.debug(f"[{self.session_id}] 解析SSE数据: {data}")
                                            
                                            # 检查错误
                                            if "error" in data:
                                                error_code = data["error"].get("code")
                                                error_msg = data["error"].get("message", "未知错误")
                                                logger.warning(f"[{self.session_id}] SSE响应错误: {error_code} - {error_msg}")
                                                if error_code == -32602 and "Invalid request parameters" in error_msg:
                                                    break  # 尝试下一种格式
                                            # 检查结果
                                            elif "result" in data:
                                                if isinstance(data["result"], list):
                                                    tools = data["result"]
                                                elif isinstance(data["result"], dict) and "tools" in data["result"]:
                                                    tools = data["result"]["tools"]
                                                
                                                if tools:
                                                    logger.info(f"[{self.session_id}] 从SSE响应成功获取工具列表，数量: {len(tools)}")
                                                    self._save_tools_list_to_file(tools)
                                                    
                                                    # 动态更新LLM服务的工具列表
                                                    try:
                                                        # 导入LLM服务的全局工具注册表
                                                        from app.services.llm_service import mcp_tools_registry
                                                        # 更新工具列表
                                                        if hasattr(self, 'system_name'):
                                                            mcp_tools_registry[self.system_name] = tools
                                                            logger.info(f"[{self.session_id}] 已将SSE响应的工具列表动态更新到LLM服务")
                                                    except Exception as e:
                                                        logger.warning(f"[{self.session_id}] 更新LLM工具列表失败: {str(e)}")
                                                    
                                                    return tools
                                        except json.JSONDecodeError as e:
                                            logger.warning(f"[{self.session_id}] 解析SSE数据行失败: {str(e)}")
                                            continue
                            
                            # 3. 其他响应格式处理
                            logger.info(f"[{self.session_id}] 无法识别响应格式，尝试备用解析策略")
                            # 这里可以添加更多的备用解析逻辑
                        
                        # 如果当前格式和重试都失败，准备重试
                        retry_count += 1
                        if retry_count < max_retries:
                            logger.info(f"[{self.session_id}] 请求格式重试 {retry_count}/{max_retries}")
                        
                    except httpx.HTTPError as e:
                        logger.error(f"[{self.session_id}] HTTP错误: {str(e)}")
                        # 添加详细异常信息用于调试
                        import traceback
                        logger.debug(f"[{self.session_id}] HTTP错误栈: {traceback.format_exc()}")
                        
                        # 如果是重定向错误，尝试手动处理
                        if hasattr(e, 'response') and e.response:
                            logger.debug(f"[{self.session_id}] 错误响应头: {dict(e.response.headers)}")
                            if hasattr(e.response, 'text'):
                                logger.debug(f"[{self.session_id}] 错误响应内容: {e.response.text[:500]}...")
                        
                        retry_count += 1
                        if retry_count < max_retries:
                            logger.info(f"[{self.session_id}] HTTP错误后重试 {retry_count}/{max_retries}")
                    except Exception as e:
                        logger.error(f"[{self.session_id}] 处理工具列表请求时发生未知错误: {str(e)}")
                        import traceback
                        logger.debug(f"[{self.session_id}] 未知错误栈: {traceback.format_exc()}")
                        retry_count += 1
                        
                        # 如果尝试了所有重试次数都失败，继续下一种格式
                        if retry_count >= max_retries:
                            logger.info(f"[{self.session_id}] 请求格式所有重试都失败，尝试下一种格式")
                # 内层循环结束 - 所有格式
            # 中层循环结束 - 所有URL
        
        # 所有URL和格式都失败，尝试从保存的文件中恢复工具列表
        logger.error(f"[{self.session_id}] 所有URL和请求格式都失败，无法获取工具列表")
        if hasattr(self, '_last_response_content') and self._last_response_content:
            logger.debug(f"[{self.session_id}] 最后一次响应内容: {self._last_response_content[:500]}..." if len(self._last_response_content) > 500 else self._last_response_content)
        
        # 尝试从文件加载之前保存的工具列表
        try:
            latest_path = os.path.join(os.getcwd(), "tool_results", "available_tools_latest.json")
            if os.path.exists(latest_path):
                with open(latest_path, 'r', encoding='utf-8') as f:
                    cached_tools = json.load(f)
                    if isinstance(cached_tools, list):
                        logger.info(f"[{self.session_id}] 从缓存文件恢复工具列表，共{len(cached_tools)}个工具")
                        return cached_tools
        except Exception as e:
            logger.error(f"[{self.session_id}] 从缓存文件加载工具列表失败: {str(e)}")
        
        # 返回空列表作为后备，避免None值导致调用方出错
        tools_list = []
        self._save_tools_list_to_file(tools_list)
        return tools_list

    def _save_tools_list_to_file(self, tools_list):
        """
        保存工具列表到文件
        
        Args:
            tools_list: 工具列表
        
        Returns:
            str: 保存的文件路径或None
        """
        try:
            # 确保结果目录存在
            result_dir = os.path.join(os.getcwd(), "tool_results")
            os.makedirs(result_dir, exist_ok=True)
            
            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"available_tools_{timestamp}.json"
            filepath = os.path.join(result_dir, filename)
            
            # 保存结果
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(tools_list, f, ensure_ascii=False, indent=2)
            
            # 只保存latest版本，不输出保存成功的日志，以避免终端显示文件路径
            latest_path = os.path.join(result_dir, "available_tools_latest.json")
            with open(latest_path, 'w', encoding='utf-8') as f:
                json.dump(tools_list, f, ensure_ascii=False, indent=2)
            logger.debug(f"[{self.session_id}] 工具列表已更新")
            
            return filepath
        except Exception as e:
            logger.error(f"[{self.session_id}] 保存工具列表到文件失败: {str(e)}")
            return None
            
    async def _process_tool_response(self, response):
        """处理工具响应，提取工具列表并保存到文件"""
        try:
            if response.status_code == 200:
                content = response.text
                self._last_response_content = content  # save response content for debugging
                logger.info(f"[{self.session_id}] 响应内容长度: {len(content)}")
                logger.debug(f"[{self.session_id}] 响应内容前100字符: {content[:100]}...")
                
                # 检查是否是JSON格式
                if content.strip().startswith('{'):
                    try:
                        data = response.json()
                        logger.debug(f"[{self.session_id}] 解析JSON响应: {data}")
                        
                        # 检查工具列表
                        if "result" in data:
                            result = data["result"]
                            # 支持两种格式：{"result": {"tools": [...]}} 或 {"result": [...]}
                            if isinstance(result, dict) and "tools" in result:
                                tools = result["tools"]
                            elif isinstance(result, list):
                                tools = result
                            else:
                                logger.warning(f"[{self.session_id}] 不支持的结果格式: {type(result)}")
                                return []
                                
                            logger.info(f"[{self.session_id}] 成功获取工具列表，数量: {len(tools)}")
                            # 保存工具列表到文件
                            self._save_tools_list_to_file(tools)
                            return tools
                    except json.JSONDecodeError:
                        logger.warning(f"[{self.session_id}] JSON解析失败")
                
                # 增强的SSE格式处理
                tools = []
                current_data = ""
                
                for line in content.splitlines():
                    line = line.strip()
                    logger.debug(f"[{self.session_id}] 处理SSE行: {line}")
                    
                    # 处理data:行
                    if line.startswith("data:"):
                        data_part = line[5:].strip()
                        current_data += data_part
                        
                        try:
                            # 尝试解析当前累积的数据
                            data = json.loads(current_data)
                            logger.debug(f"[{self.session_id}] 解析SSE数据成功: {data}")
                            
                            # 检查工具列表
                            if "result" in data:
                                result = data["result"]
                                # 支持两种格式：{"result": {"tools": [...]}} 或 {"result": [...]}
                                if isinstance(result, dict) and "tools" in result:
                                    tools = result["tools"]
                                elif isinstance(result, list):
                                    tools = result
                                else:
                                    current_data = ""
                                    continue
                                    
                                logger.info(f"[{self.session_id}] 从SSE获取工具列表，数量: {len(tools)}")
                                # 保存工具列表到文件
                                self._save_tools_list_to_file(tools)
                                return tools
                            
                            # 重置数据
                            current_data = ""
                        except json.JSONDecodeError:
                            logger.debug(f"[{self.session_id}] 部分数据，继续累积")
                    # 空行表示事件结束
                    elif line == "" and current_data:
                        try:
                            data = json.loads(current_data)
                            logger.debug(f"[{self.session_id}] 事件结束，解析数据: {data}")
                            
                            if "result" in data:
                                result = data["result"]
                                # 支持两种格式：{"result": {"tools": [...]}} 或 {"result": [...]}
                                if isinstance(result, dict) and "tools" in result:
                                    tools = result["tools"]
                                elif isinstance(result, list):
                                    tools = result
                                else:
                                    continue
                                    
                                logger.info(f"[{self.session_id}] 从完整SSE事件获取工具列表: {len(tools)}")
                                # 保存工具列表到文件
                                self._save_tools_list_to_file(tools)
                                return tools
                        except json.JSONDecodeError:
                            pass
                        finally:
                            current_data = ""
                
                # 最终尝试解析累积的数据
                if current_data:
                    try:
                        data = json.loads(current_data)
                        if "result" in data:
                            result = data["result"]
                            # 支持两种格式：{"result": {"tools": [...]}} 或 {"result": [...]}
                            if isinstance(result, dict) and "tools" in result:
                                tools = result["tools"]
                            elif isinstance(result, list):
                                tools = result
                            else:
                                return []
                                
                            logger.info(f"[{self.session_id}] 从最终数据获取工具列表: {len(tools)}")
                            # 保存工具列表到文件
                            self._save_tools_list_to_file(tools)
                            return tools
                    except json.JSONDecodeError:
                        pass
                
                # 正常处理错误响应，不返回模拟数据
                if "Invalid request parameters" in content or "error" in content:
                    logger.warning(f"[{self.session_id}] 收到错误响应: {content[:100]}...")
                
                logger.warning(f"[{self.session_id}] 无法从响应中提取工具列表")
                return []
                            
            # 如果是202 Accepted，记录日志后返回
            elif response.status_code == 202:
                logger.info(f"[{self.session_id}] 收到202 Accepted，记录状态后继续处理")
                # 已完全移除GET请求相关代码
                # 将重试逻辑移到合适的循环位置
                logger.warning(f"[{self.session_id}] 202 Accepted状态码，无法立即获取工具列表")
                
        except Exception as e:
            logger.error(f"[{self.session_id}] 处理响应失败: {str(e)}")
            
        return None
    
    async def initialize(self):
        """
        初始化MCP客户端连接
        解决 "Received request before initialization was complete" 错误
        根据MCP规范，发送标准的initialize请求
        """
        logger.info(f"[{self.session_id}] 开始MCP客户端初始化")
        
        # 构建基础请求头
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json"
        }
        # 优先使用实例初始化时传入的Authorization header
        if self.headers and 'Authorization' in self.headers:
            headers['Authorization'] = self.headers['Authorization']
        # 如果没有传入，则使用默认值作为后备
        elif 'Authorization' not in headers:
            headers['Authorization'] = "Bearer mcp_video_api_key_2024"
        
        # 构建初始化请求体 - 严格按照MCP协议规范
        payload = {
            "jsonrpc": "2.0",
            "id": 0,  # 按照协议使用数字ID
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",  # 与协议示例保持一致
                "capabilities": {
                    "sampling": {},
                    "elicitation": {},
                    "roots": {"listChanged": True}
                },
                "clientInfo": {
                    "name": "def-client",  # 
                    "version": "0.1.0"
                }
            }
        }
        
        try:
            # 确保URL以/mcp结尾
            base_url = self.base_url.rstrip('/')
            url = base_url
            
            logger.info(f"[{self.session_id}] 发送初始化请求到: {url}")
            
            # 发送初始化请求
            response = await self.client.post(
                url,
                headers=headers,
                json=payload,
                follow_redirects=False
            )
            
            logger.info(f"[{self.session_id}] 初始化响应状态码: {response.status_code}")
            logger.debug(f"[{self.session_id}] 初始化响应内容: {response.text}")
            
            # 处理307重定向
            if response.status_code == 307:
                location = response.headers.get('location')
                if location:
                    logger.info(f"[{self.session_id}] 处理初始化重定向到: {location}")
                    response = await self.client.post(
                        location,
                        headers=headers,
                        json=payload,
                        follow_redirects=False
                    )
            
            # 更新会话ID
            response_session_id = response.headers.get("mcp-session-id") or response.headers.get("MCP-Session-ID")
            if response_session_id:
                logger.info(f"[{self.session_id}] 初始化获取到会话ID: {response_session_id}")
                self.session_id = response_session_id
            
            # 如果成功获取会话ID，发送notifications/initialized通知
            if self.session_id and response.status_code == 200:
                logger.info(f"[{self.session_id}] 发送notifications/initialized通知")
                await self._send_initialized_notification()
            
            logger.info(f"[{self.session_id}] MCP客户端初始化完成")
            return True
        except Exception as e:
            logger.error(f"[{self.session_id}] MCP客户端初始化失败: {str(e)}")
            # 初始化失败不应阻止后续操作，返回False表示需要使用备选方案
            return False
    
    async def _send_initialized_notification(self):
        """
        发送notifications/initialized通知，这是MCP协议要求的第二步
        严格按照mcp.txt中的协议规范实现
        """
        if not self.session_id:
            logger.warning("无法发送initialized通知，因为没有会话ID")
            return
        
        # 构建通知请求头
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "mcp-protocol-version": "2025-06-18",
            "mcp-session-id": self.session_id
        }
        # 优先使用实例初始化时传入的Authorization header
        if self.headers and 'Authorization' in self.headers:
            headers['Authorization'] = self.headers['Authorization']
        # 如果没有传入，则使用默认值作为后备
        elif 'Authorization' not in headers:
            headers['Authorization'] = "Bearer mcp_video_api_key_2024"
        
        # 构建通知请求体 - 严格按照协议规范
        payload = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized"
        }
        
        try:
            # 确保URL以/mcp结尾
            base_url = self.base_url.rstrip('/')
            url = base_url if base_url.endswith('/mcp') else f"{base_url}/mcp"
            
            logger.info(f"[{self.session_id}] 发送notifications/initialized请求到: {url}")
            
            # 发送通知请求
            response = await self.client.post(
                url,
                headers=headers,
                json=payload,
                follow_redirects=False
            )
            
            logger.info(f"[{self.session_id}] notifications/initialized响应状态码: {response.status_code}")
            
            # 更新会话ID（如果有新的）
            response_session_id = response.headers.get("mcp-session-id") or response.headers.get("MCP-Session-ID")
            if response_session_id and response_session_id != self.session_id:
                logger.info(f"[{self.session_id}] notifications/initialized获取到新会话ID: {response_session_id}")
                self.session_id = response_session_id
            
            # 202状态码表示成功接受通知
            if response.status_code == 202:
                logger.info(f"[{self.session_id}] notifications/initialized通知成功")
                
                # 根据MCP协议规范，发送notifications/initialized后需要建立长连接
                logger.info(f"[{self.session_id}] 开始建立MCP长连接")
                asyncio.create_task(self._establish_long_connection())
                
                return True
            else:
                logger.warning(f"[{self.session_id}] notifications/initialized通知响应状态码异常: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"[{self.session_id}] 发送notifications/initialized通知失败: {str(e)}")
            return False
    
    async def _establish_long_connection(self):
        """
        建立MCP长连接
        严格按照mcp.txt中的协议规范实现，客户端应每隔15秒主动发送ping请求
        """
        # 增加更详细的日志，确保能看到这个方法被调用
        logger.info(f"长连接建立方法被调用，当前会话ID: {self.session_id}")
        
        if not self.session_id:
            logger.warning("无法建立长连接，因为没有会话ID")
            return
        
        # 构建长连接请求头，Accept必须同时接受application/json和text/event-stream
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "Authorization": "Bearer mcp_video_api_key_2024",
            "mcp-protocol-version": "2025-06-18",
            "mcp-session-id": self.session_id
        }
        
        # 连接状态标志
        self.is_connected = False
        # 初始化最后ping时间
        self.last_ping_time = time.time()
        
        # 启动ping任务
        ping_task = None
        
        try:
            # 确保URL以/mcp结尾
            base_url = self.base_url.rstrip('/')
            url=base_url
  
            
            logger.info(f"[{self.session_id}] 发送POST长连接请求到: {url}")
            
            # 创建一个新的客户端用于长连接
            async with httpx.AsyncClient(timeout=None) as long_conn_client:
                # 使用stream方法处理长连接，使用POST请求
                # 建立长连接时发送标准的ping请求
                payload = {
                    "jsonrpc": "2.0",
                    "method": "ping",
                    "id": self.request_id
                }
                
                async with long_conn_client.stream(
                    "POST",
                    url,
                    headers=headers,
                    json=payload
                ) as response:
                    # 一旦收到响应，就认为长连接请求已发送
                    logger.info(f"[{self.session_id}] 长连接请求已发送，响应状态码: {response.status_code}")
                    
                    # 长连接已建立，设置连接状态
                    self.is_connected = True
                    logger.info(f"[{self.session_id}] 长连接已建立，开始监听事件流")
                    
                    # 设置event_stream属性供ping管理任务使用
                    self.event_stream = response
                    
                    # 启动客户端ping管理任务（包含发送和检测）
                    ping_task = asyncio.create_task(self._manage_ping())
                    logger.info(f"[{self.session_id}] ping管理任务已启动，将通过长连接每15秒发送一次ping请求")
                    
                    try:
                        # 持续读取服务器发送的事件流
                        logger.info(f"[{self.session_id}] 开始读取服务器事件流")
                        async for line in response.aiter_lines():
                            line = line.strip()
                            if line:
                                logger.debug(f"[{self.session_id}] 收到服务器消息: {line}")
                                
                                # 更新最后收到消息的时间（作为ping检查依据）
                                self.last_ping_time = time.time()
                                self.last_activity_time = time.time()  # 同时更新last_activity_time
                                logger.info(f"[{self.session_id}] 收到服务器消息，更新最后活动时间")
                    except asyncio.CancelledError:
                        # 任务被取消时正常退出
                        logger.warning(f"[{self.session_id}] 长连接任务被取消")
                    except ConnectionError as e:
                        # 明确识别连接错误作为断开的判定条件
                        logger.error(f"[{self.session_id}] 长连接断开: {str(e)}")
                        self.is_connected = False
                    except httpx.ReadTimeout as e:
                        # 读取超时也作为连接断开的判定条件
                        logger.error(f"[{self.session_id}] 长连接读取超时: {str(e)}")
                        self.is_connected = False
                    except Exception as e:
                        # 其他异常可能不是真正的连接断开，只记录错误
                        logger.error(f"[{self.session_id}] 长连接处理异常: {str(e)}", exc_info=True)
                    finally:
                        # 取消ping任务
                        if ping_task and not ping_task.done():
                            logger.info(f"[{self.session_id}] 取消ping管理任务")
                            ping_task.cancel()
                            try:
                                await ping_task
                            except asyncio.CancelledError:
                                pass
                        
                        # 清理event_stream属性
                        if hasattr(self, 'event_stream'):
                            self.event_stream = None
                        
                        # 只有在真正建立过连接后断开才触发重连
                        if self.is_connected:
                            logger.warning(f"[{self.session_id}] 长连接已断开，准备重连")
                            # 延迟重连，避免立即重试
                            asyncio.create_task(self._delayed_reconnect())
                        else:
                            logger.warning(f"[{self.session_id}] 长连接未成功建立，不触发重连")
        except ConnectionError as e:
            # 连接建立过程中的连接错误
            logger.error(f"[{self.session_id}] 建立长连接时连接错误: {str(e)}")
            # 延迟重连
            asyncio.create_task(self._delayed_reconnect())
        except Exception as e:
            # 其他建立连接时的异常
            logger.error(f"[{self.session_id}] 建立长连接失败: {str(e)}", exc_info=True)
            # 确保ping任务被正确清理
            if ping_task and not ping_task.done():
                ping_task.cancel()
                
            # 清理event_stream属性
            if hasattr(self, 'event_stream'):
                self.event_stream = None
    
    async def _delayed_reconnect(self):
        """
        延迟重连，避免频繁重连
        """
        logger.info(f"[{self.session_id}] 延迟3秒后开始重连")
        await asyncio.sleep(3)  # 延迟3秒后重连
        if self.is_connected:
            logger.info(f"[{self.session_id}] 连接已恢复，取消重连")
            return
        logger.info(f"[{self.session_id}] 开始执行重连逻辑")
        asyncio.create_task(self._reconnect())
    
    async def _reconnect(self):
        """
        处理断开连接后的重连逻辑
        按照MCP协议规范，先尝试使用现有会话ID重连，如果失败则重新初始化
        """
        # 避免立即重连，添加退避时间
        retry_delay = 5  # 初始重连延迟5秒
        max_retries = 5
        retry_count = 0
        
        while retry_count < max_retries:
            retry_count += 1
            logger.info(f"[{self.session_id}] 开始第{retry_count}次重连尝试")
            
            try:
                # 1. 先尝试使用现有会话ID重新建立长连接
                if self.session_id:
                    logger.info(f"[{self.session_id}] 尝试使用现有会话ID重连")
                    # 使用临时标志记录是否需要重新初始化
                    need_reinitialize = False
                    
                    # 尝试直接重连
                    try:
                        # 构建重连请求头，Accept必须同时接受application/json和text/event-stream
                        headers = {
                            "Accept": "application/json, text/event-stream",
                            "Content-Type": "application/json",
                            "mcp-protocol-version": "2025-06-18",
                            "mcp-session-id": self.session_id
                        }
                        # 优先使用实例初始化时传入的Authorization header
                        if self.headers and 'Authorization' in self.headers:
                            headers['Authorization'] = self.headers['Authorization']
                        # 如果没有传入，则使用默认值作为后备
                        elif 'Authorization' not in headers:
                            headers['Authorization'] = "Bearer mcp_video_api_key_2024"
                        
                        # 确保URL以/mcp结尾
                        base_url = self.base_url.rstrip('/')
                        url = base_url
                        
                        # 尝试建立连接，使用POST请求而不是GET
                        async with httpx.AsyncClient(timeout=10) as test_client:
                            # 使用ping请求进行重连测试
                            payload = {
                                "jsonrpc": "2.0",
                                "method": "ping",
                                "id": self.request_id
                            }
                            
                            async with test_client.stream(
                                "POST",
                                url,
                                headers=headers,
                                json=payload
                            ) as response:
                                # 如果能成功建立连接，状态码应该是200
                                if response.status_code == 200:
                                    logger.info(f"[{self.session_id}] 使用现有会话ID重连成功")
                                    # 连接测试成功，启动完整的长连接
                                    logger.info(f"[{self.session_id}] 重连测试成功，准备建立完整长连接")
                                    asyncio.create_task(self._establish_long_connection())
                                    return
                                else:
                                    logger.warning(f"[{self.session_id}] 使用现有会话ID重连失败，状态码: {response.status_code}")
                                    need_reinitialize = True
                    except Exception as e:
                        logger.error(f"[{self.session_id}] 使用现有会话ID重连测试失败: {str(e)}")
                        need_reinitialize = True
                    
                    # 如果需要重新初始化
                    if need_reinitialize:
                        logger.info(f"[{self.session_id}] 开始重新初始化MCP客户端")
                        # 清空会话ID，准备重新初始化
                        old_session_id = self.session_id
                        self.session_id = None
                        
                        # 重新初始化客户端
                        success = await self.initialize()
                        if success:
                            logger.info(f"[{old_session_id}] -> [{self.session_id}] MCP客户端重新初始化成功")
                            return
                        else:
                            logger.error(f"[{old_session_id}] MCP客户端重新初始化失败")
                else:
                    # 没有会话ID，直接重新初始化
                    success = await self.initialize()
                    if success:
                        logger.info(f"[重新初始化] MCP客户端初始化成功")
                        return
            except Exception as e:
                logger.error(f"[{self.session_id}] 重连过程中发生异常: {str(e)}")
            
            # 重连失败，等待后重试，使用指数退避策略
            wait_time = min(retry_delay * (2 ** (retry_count - 1)), 60)  # 最大等待60秒
            logger.info(f"[{self.session_id}] 重连失败，将在{wait_time:.1f}秒后重试")
            await asyncio.sleep(wait_time)
        
        logger.error(f"[{self.session_id}] 达到最大重连次数({max_retries})，放弃重连")
    
    async def _manage_ping(self):
        """
        管理客户端ping逻辑
        每隔15秒通过长连接主动发送ping请求，并监控连接状态
        """
        try:
            logger.info(f"[{self.session_id}] ping管理任务启动，将通过长连接每15秒发送一次ping请求")
            
            ping_interval = 15  # 每隔15秒发送一次ping
            ping_timeout_seconds = 60  # 60秒没活动则认为超时
            
            while True:
                # 等待指定的ping间隔
                await asyncio.sleep(ping_interval)
                
                # 检查会话ID和连接状态
                if not self.session_id or not getattr(self, 'is_connected', False):
                    logger.info(f"[{self.session_id}] 未连接或无会话ID，停止ping管理")
                    break
                
                # 检查长连接是否存在且未关闭
                if not hasattr(self, 'event_stream') or self.event_stream is None or self.event_stream.is_closed:
                    logger.warning(f"[{self.session_id}] 长连接不存在或已关闭，无法发送ping请求")
                    self.is_connected = False
                    asyncio.create_task(self._delayed_reconnect())
                    break
                
                # 检查是否超时
                current_time = time.time()
                last_activity = getattr(self, 'last_activity_time', 0)
                time_since_last_activity = current_time - last_activity
                
                if time_since_last_activity > ping_timeout_seconds:
                    logger.warning(f"[{self.session_id}] 超过{ping_timeout_seconds}秒无活动，连接可能已断开")
                    # 设置连接状态为断开
                    self.is_connected = False
                    # 触发重连
                    asyncio.create_task(self._delayed_reconnect())
                    break
                
                # 通过长连接发送ping请求
                try:
                    # 构建ping请求
                    ping_payload = {
                        "jsonrpc": "2.0",
                        "method": "ping",
                        "id": self.request_id
                    }
                    
                    logger.info(f"[{self.session_id}] 通过长连接发送ping请求")
                    # 通过长连接发送ping请求
                    await self.event_stream.write(f"{json.dumps(ping_payload)}\n")
                    await self.event_stream.drain()
                    logger.info(f"[{self.session_id}] ping请求已通过长连接发送成功")
                    
                    # 更新最后ping时间
                    self.last_ping_time = time.time()
                    
                except Exception as e:
                    logger.error(f"[{self.session_id}] 通过长连接发送ping请求异常: {str(e)}")
                    # 连接可能已断开，触发重连
                    self.is_connected = False
                    asyncio.create_task(self._delayed_reconnect())
                    break
                    
        except asyncio.CancelledError:
            logger.info(f"[{self.session_id}] ping管理任务被取消")
        except Exception as e:
            logger.error(f"[{self.session_id}] ping管理任务异常: {str(e)}", exc_info=True)
    

            
 

# MCP兼容性层 - 使用HTTP客户端实现
class MCPCompatibilityLayer:
    """MCP SDK兼容性层，使用标准HTTP客户端实现"""
    
    @staticmethod
    def create_client(server_config: Dict[str, Any], system_name: str = None) -> Optional[MCPClient]:
        """创建MCP客户端实例
        
        Args:
            server_config: MCP服务器配置字典
            system_name: 系统名称，用于在工具注册表中标识
            
        Returns:
            MCP客户端实例
        """
        url = server_config.get('url', '').strip('`')
        timeout = server_config.get('timeout', 30)
        headers = server_config.get('headers', {})
        
        if not url:
            logger.error("MCP服务器URL为空")
            return None
        
        logger.info(f"创建MCP客户端: {url}")
        logger.debug(f"使用服务器配置的headers: {headers}")
        
        try:
            return MCPClient(url, timeout=timeout, system_name=system_name, headers=headers)
        except Exception as e:
            logger.error(f"创建MCP客户端失败: {str(e)}")
            return None

# 更新会话最后活动时间
def _update_last_activity(server_name: str):
    """更新会话最后活动时间"""
    if server_name in _sessions_pool:
        client, _ = _sessions_pool[server_name]
        _sessions_pool[server_name] = (client, datetime.now())

# 加载外部MCP服务器配置
def load_external_mcp_servers():
    """从环境变量或文件加载外部MCP服务器配置"""
    global _external_mcp_servers
    
    # 从环境变量加载
    mcp_config_str = os.getenv("MCP_SERVERS_CONFIG", "")
    if mcp_config_str:
        try:
            config = json.loads(mcp_config_str)
            if "mcpServers" in config:
                _external_mcp_servers = config["mcpServers"]
                logger.info(f"已加载 {len(_external_mcp_servers)} 个外部MCP服务器配置")
        except json.JSONDecodeError as e:
            logger.error(f"解析MCP服务器配置失败: {str(e)}")
    
    # 从文件加载
    config_file = os.getenv("MCP_SERVERS_CONFIG_FILE", "./mcp_servers_config.json")
    if os.path.exists(config_file):
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                if "mcpServers" in config:
                    _external_mcp_servers = config["mcpServers"]
                    logger.info(f"已从文件加载 {len(_external_mcp_servers)} 个外部MCP服务器配置")
        except Exception as e:
            logger.error(f"从文件加载MCP服务器配置失败: {str(e)}")

# 配置MCP服务
def configure_mcp_server():
    """配置MCP服务，加载外部MCP服务器配置"""
    load_external_mcp_servers()
    logger.info("外部MCP服务器配置加载完成")

# 获取外部MCP服务器配置
def get_external_mcp_servers() -> Dict[str, Dict[str, Any]]:
    """获取外部MCP服务器配置
    
    Returns:
        Dict: MCP服务器配置字典
    """
    return _external_mcp_servers

# 获取或创建MCP会话
async def get_or_create_mcp_session(server_name: str) -> Optional[MCPClient]:
    """获取或创建MCP会话
    
    Args:
        server_name: MCP服务器名称
        
    Returns:
        MCP客户端实例或None
    """
    # 检查服务器配置
    server_config = get_external_mcp_servers().get(server_name)
    if not server_config:
        logger.error(f"MCP服务器配置不存在: {server_name}")
        return None
    
    # 检查必要字段
    if not isinstance(server_config, dict) or 'url' not in server_config:
        logger.error(f"MCP服务器配置格式错误: {server_name}")
        return None
    
    # 检查会话池
    if server_name in _sessions_pool:
        client, last_activity = _sessions_pool[server_name]
        if client:
            try:
                # 测试连接
                await client.list_tools()
                logger.debug(f"复用MCP服务器连接: {server_name}")
                _update_last_activity(server_name)
                return client
            except Exception as e:
                logger.warning(f"MCP连接测试失败，创建新连接: {str(e)}")
                # 清理失效连接
                try:
                    if hasattr(client, 'aclose'):
                        await client.aclose()
                except Exception:
                    pass
                del _sessions_pool[server_name]
    
    # 创建新连接
    logger.info(f"创建新的MCP服务器连接: {server_name}")
    try:
        # 创建配置字典
        server_config_dict = {
            "url": server_config.get("url", "").strip('`'),
            "timeout": server_config.get("timeout", 30),
            "headers": server_config.get("headers", {})
        }
        logger.error(f"{server_name}  url:{server_config_dict['url']}")
        # 使用兼容层创建客户端，并传递系统名称
        client = MCPCompatibilityLayer.create_client(server_config_dict, system_name=server_name)
        if not client:
            logger.error(f"创建MCP客户端失败: {server_name}")
            return None
        
        # 执行客户端初始化，确保在使用前完成初始化流程
        try:
            await client.initialize()
            logger.info(f"MCP服务器初始化成功: {server_name}")
        except Exception as e:
            # 记录错误但继续创建会话
            logger.warning(f"MCP服务器初始化过程出现异常: {str(e)}")
        
        # 添加到会话池
        _sessions_pool[server_name] = (client, datetime.now())
        logger.info(f"MCP会话已创建: {server_name}")
        return client
        
    except Exception as e:
        logger.error(f"创建MCP连接失败: {str(e)}")
        # 即使创建失败也返回客户端实例（如果创建成功）
        if 'client' in locals() and client:
            return client
        return None

# 异步获取MCP服务器工具列表
async def async_get_mcp_server_tools(server_name: str) -> Optional[List[Dict[str, Any]]]:
    """获取MCP服务器工具列表
    
    Args:
        server_name: MCP服务器名称
        
    Returns:
        工具列表或空列表（确保系统稳定）
    """
    # 检查缓存
    cache_key = server_name
    if cache_key in _mcp_tools_cache:
        tools, cache_time = _mcp_tools_cache[cache_key]
        if (datetime.now() - cache_time).total_seconds() < 1800:  # 30分钟缓存
            logger.debug(f"使用缓存的工具列表: {server_name}")
            return tools
    
    # 获取客户端
    client = await get_or_create_mcp_session(server_name)
    if not client:
        logger.error(f"无法获取MCP会话: {server_name}")
        return []
    
    try:
        # 调用list_tools方法获取工具列表
        tools_list = await client.list_tools()
        
        # 更新缓存
        _mcp_tools_cache[cache_key] = (tools_list, datetime.now())
        logger.info(f"成功获取MCP工具列表: {server_name}, 共{len(tools_list)}个工具")
        return tools_list
        
    except Exception as e:
        logger.error(f"获取MCP工具列表失败: {str(e)}")
        return []

# 异步调用MCP工具
async def async_call_mcp_tool(
    server_name: str,
    tool_name: str,
    parameters: Dict[str, Any],
    stream: bool = False
) -> Dict[str, Any]:
    """异步调用MCP工具
    
    Args:
        server_name: MCP服务器名称
        tool_name: 工具名称
        parameters: 工具参数
        stream: 是否使用流式调用
        
    Returns:
        工具调用结果
    """
    # 验证参数
    if not server_name or not tool_name:
        return {
            "status": "error",
            "code": 400,
            "message": "缺少必要参数"
        }
    
    # 获取客户端
    client = await get_or_create_mcp_session(server_name)
    if not client:
        return {
            "status": "error",
            "code": 503,
            "message": "视频服务暂时不可用或故障，请稍后再试或者联系管理员。"
        }
    
    try:
        # 收集流式调用的结果
        final_result = None
        async for event in client.call_tool(tool_name, parameters):
            if "result" in event:
                final_result = event["result"]
                # 检查是否包含错误信息
                if isinstance(final_result, dict) and "isError" in final_result and final_result["isError"]:
                    # 提取错误信息
                    error_text = "未知错误"
                    if "content" in final_result and isinstance(final_result["content"], list):
                        for item in final_result["content"]:
                            if isinstance(item, dict) and "text" in item:
                                error_text = item["text"]
                    # 检查是否是连接错误
                    if "Failed to establish a new connection" in error_text or "Connection refused" in error_text:
                        logger.error(f"视频服务连接失败: {error_text}")
                        return {
                            "status": "error",
                            "code": 503,
                            "message": "视频服务暂时不可用或故障，请稍后再试或者联系管理员。"
                        }
                    return {
                        "status": "error",
                        "code": 500,
                        "message": error_text
                    }
            elif "error" in event:
                error_message = str(event["error"])
                # 检查是否是连接错误
                if "Failed to establish a new connection" in error_message or "Connection refused" in error_message:
                    logger.error(f"视频服务连接失败: {error_message}")
                    return {
                        "status": "error",
                        "code": 503,
                        "message": "视频服务暂时不可用或故障，请稍后再试或者联系管理员。"
                    }
                return {
                    "status": "error",
                    "code": 500,
                    "message": error_message
                }
        
        if final_result is not None:
            return {
                "status": "success",
                "result": final_result
            }
        else:
            return {
                "status": "error",
                "code": 500,
                "message": "未收到工具调用结果"
            }
            
    except Exception as e:
        error_message = str(e)
        logger.error(f"调用MCP工具失败: {error_message}")
        # 检查是否是连接错误
        if "Failed to establish a new connection" in error_message or "Connection refused" in error_message:
            return {
                "status": "error",
                "code": 503,
                "message": "视频服务暂时不可用或故障，请稍后再试或者联系管理员。"
            }
        return {
            "status": "error",
            "code": 500,
            "message": error_message
        }

# 流式调用MCP服务器工具
async def call_external_mcp_server_streaming(server_name: str, tool_name: str, params: Dict = None, **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """流式调用MCP服务器工具
    
    Args:
        server_name: MCP服务器名称
        tool_name: 工具名称
        params: 工具参数
        **kwargs: 额外参数
        
    Yields:
        流式响应事件
    """
    # 验证配置
    if server_name not in get_external_mcp_servers():
        yield {
            "type": MCPSpecConstants.EVENT_ERROR,
            "data": {"error": f"MCP服务器不存在: {server_name}", "code": "SERVER_NOT_FOUND"}
        }
        return
    
    # 获取客户端
    client = await get_or_create_mcp_session(server_name)
    if not client:
        yield {
            "type": MCPSpecConstants.EVENT_ERROR,
            "data": {"error": f"无法创建MCP会话: {server_name}", "code": "SESSION_ERROR"}
        }
        return
    
    # 确保参数为字典
    params = params or {}
    
    try:
        logger.info(f"流式调用MCP工具: {server_name}.{tool_name}")
        
        # 使用call_tool方法进行流式调用
        async for event in client.call_tool(tool_name, params):
            yield event
        
        # 更新会话活动时间
        _update_last_activity(server_name)
        
    except Exception as e:
        logger.error(f"流式调用失败: {str(e)}")
        yield {
            "type": MCPSpecConstants.EVENT_ERROR,
            "data": {"error": str(e), "code": "STREAM_ERROR"}
        }

# 获取可用的MCP服务器列表
def get_available_mcp_servers() -> Dict[str, Dict[str, Any]]:
    """获取可用的MCP服务器配置字典"""
    return get_external_mcp_servers()

# 异步检查MCP连接状态
async def check_mcp_connection_status(server_name: str) -> Dict[str, Any]:
    """异步检查MCP连接状态
    
    Args:
        server_name: MCP服务器名称
        
    Returns:
        连接状态信息
    """
    result = {
        "server_name": server_name,
        "status": "disconnected",
        "implementation": "MCP规范HTTP客户端"
    }
    
    # 检查配置
    if server_name not in get_external_mcp_servers():
        result["error"] = "服务器配置不存在"
        return result
    
    # 尝试获取或创建会话
    client = await get_or_create_mcp_session(server_name)
    if client:
        result["status"] = "connected"
    else:
        result["error"] = "连接失败"
    
    return result

# 异步清理过期会话
async def cleanup_expired_sessions():
    """清理过期的MCP会话"""
    current_time = datetime.now()
    expired_sessions = []
    
    for server_name, (client, last_activity) in _sessions_pool.items():
        if (current_time - last_activity).total_seconds() > 300:  # 5分钟过期
            expired_sessions.append(server_name)
    
    for server_name in expired_sessions:
        client, _ = _sessions_pool[server_name]
        try:
            if hasattr(client, 'aclose'):
                await client.aclose()
            logger.info(f"清理过期会话: {server_name}")
        except Exception as e:
            logger.warning(f"清理会话时出错: {str(e)}")
        finally:
            del _sessions_pool[server_name]
    
    # 清理过期工具缓存
    expired_caches = []
    for server_name, (_, cache_time) in _mcp_tools_cache.items():
        if (current_time - cache_time).total_seconds() > 1800:  # 30分钟过期
            expired_caches.append(server_name)
    
    for server_name in expired_caches:
        del _mcp_tools_cache[server_name]

# 同步版本的清理函数
def cleanup_expired_sessions_sync():
    """同步清理过期会话"""
    asyncio.run(cleanup_expired_sessions())

# 同步获取工具列表
def get_mcp_server_tools_sync(server_name: str) -> Optional[List[Dict[str, Any]]]:
    """同步获取MCP工具列表"""
    return asyncio.run(async_get_mcp_server_tools(server_name))

# 模块导出变量
__all__ = [
    'get_external_mcp_servers',
    'get_available_mcp_servers',
    'async_get_mcp_server_tools',
    'get_mcp_server_tools_sync',
    'async_call_mcp_tool',
    'call_external_mcp_server_streaming',
    'check_mcp_connection_status',
    'cleanup_expired_sessions',
    'cleanup_expired_sessions_sync',
    '_async_get_mcp_server_tools'  # 向后兼容
]

# 向后兼容的函数别名
_async_get_mcp_server_tools = async_get_mcp_server_tools

# LLM MCP集成类 - 管理多个MCP服务器和工具调用
class LLMMCPIntegration:
    def __init__(self):
        """初始化LLM MCP集成类
        
        自动从配置加载所有MCP服务器并创建客户端实例
        管理工具列表并提供给LLM使用
        """
        self.mcp_clients = {}
        self.tool_list_cache = {}  # 缓存各服务器的工具列表
        self._load_mcp_clients()
    
    def _load_mcp_clients(self):
        """从配置加载MCP客户端"""
        servers_config = get_external_mcp_servers()
        for server_name, config in servers_config.items():
            try:
                url = config.get('url', '').strip('`')
                timeout = config.get('timeout', 30)
                if url:
                    # 创建客户端时指定system_name
                    self.mcp_clients[server_name] = MCPClient(url, timeout=timeout, system_name=server_name)
                    logger.info(f"已加载MCP客户端: {server_name} -> {url}")
                    # 初始化该服务器的工具列表缓存
                    self.tool_list_cache[server_name] = (None, datetime.min)  # 初始值：工具列表为None，缓存时间为最小
                    logger.info(f"MCP客户端已准备就绪，等待初始化连接: {server_name}")
            except Exception as e:
                logger.error(f"加载MCP客户端失败: {server_name} - {str(e)}")
    
    async def initialize_all_clients_async(self):
        """异步初始化所有MCP客户端连接
        
        这个方法需要在异步事件循环启动后调用
        """
        logger.info("开始异步初始化所有MCP客户端连接")
        
        # 为每个客户端创建一个异步任务
        tasks = []
        for server_name in self.mcp_clients:
            task = asyncio.create_task(self._initialize_single_client_async(server_name))
            tasks.append(task)
        
        # 等待所有初始化任务完成
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
            logger.info("所有MCP客户端初始化任务已完成")
        else:
            logger.warning("没有MCP客户端需要初始化")
    
    async def _initialize_single_client_async(self, server_name: str):
        """异步初始化单个MCP客户端连接
        
        Args:
            server_name: MCP服务器名称
        """
        if server_name not in self.mcp_clients:
            logger.warning(f"跳过初始化不存在的MCP客户端: {server_name}")
            return
        
        client = self.mcp_clients[server_name]
        try:
            logger.info(f"开始初始化MCP客户端连接: {server_name} -> {client.base_url}")
            # 尝试调用客户端的初始化方法
            # 注意：这里需要等待初始化完成
            # 由于_initialize_session是私有的，我们通过调用一个会触发初始化的方法
            # 例如获取工具列表，这会自动触发初始化
            tools = await async_get_mcp_server_tools(server_name)
            if tools:
                logger.info(f"MCP客户端初始化成功，已获取工具列表: {server_name}, 工具数量: {len(tools)}")
                self.tool_list_cache[server_name] = (tools, datetime.now())
            else:
                logger.warning(f"MCP客户端初始化完成，但未获取到工具列表: {server_name}")
        except Exception as e:
            logger.error(f"MCP客户端初始化失败: {server_name} - {str(e)}")
            # 记录最后响应内容用于调试
            if hasattr(client, '_last_response_content') and client._last_response_content:
                logger.error(f"最后响应内容: {client._last_response_content}")
    
    async def get_tools_for_llm(self, system: str, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        获取指定系统的工具列表，用于提供给LLM
        
        Args:
            system: 系统名称，对应配置中的MCP服务器名称
            force_refresh: 是否强制刷新工具列表
            
        Returns:
            List[Dict]: 格式化后的工具列表，可直接提供给LLM使用
        """
        if system not in self.mcp_clients:
            logger.error(f"未知系统: {system}")
            return []
        
        # 检查缓存
        if not force_refresh and system in self.tool_list_cache:
            tools, cache_time = self.tool_list_cache[system]
            # 缓存有效期10分钟
            if tools is not None and (datetime.now() - cache_time).total_seconds() < 600:
                logger.info(f"使用缓存的工具列表: {system}, 共{len(tools)}个工具")
                return tools
        
        # 获取工具列表
        client = self.mcp_clients[system]
        try:
            # 确保客户端已初始化
            await client._ensure_initialized()
            
            # 获取工具列表
            raw_tools = await client.list_tools()
            
            # 格式化工具列表，确保包含LLM需要的字段
            formatted_tools = []
            for tool in raw_tools:
                # 确保工具字典包含必要字段
                if isinstance(tool, dict):
                    # 确保有名称和描述
                    if 'name' not in tool and 'id' in tool:
                        tool['name'] = tool['id']
                    if 'description' not in tool and 'summary' in tool:
                        tool['description'] = tool['summary']
                    
                    # 确保参数格式正确
                    if 'parameters' not in tool and 'params' in tool:
                        tool['parameters'] = tool['params']
                    
                    formatted_tools.append(tool)
            
            # 更新缓存
            self.tool_list_cache[system] = (formatted_tools, datetime.now())
            logger.info(f"已获取并格式化工具列表: {system}, 共{len(formatted_tools)}个工具")
            return formatted_tools
        except Exception as e:
            logger.error(f"获取工具列表失败: {system} - {str(e)}")
            
            # 尝试从本地缓存文件加载
            try:
                latest_path = os.path.join(os.getcwd(), "tool_results", "available_tools_latest.json")
                if os.path.exists(latest_path):
                    with open(latest_path, 'r', encoding='utf-8') as f:
                        cached_tools = json.load(f)
                        if isinstance(cached_tools, list):
                            logger.info(f"从本地文件恢复工具列表: {system}, 共{len(cached_tools)}个工具")
                            # 更新缓存
                            self.tool_list_cache[system] = (cached_tools, datetime.now())
                            return cached_tools
            except Exception as file_error:
                logger.error(f"从本地文件加载工具列表失败: {file_error}")
            
            return []
    
    async def get_tools_for_llm(self, system: str, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        获取指定系统的工具列表，用于提供给LLM
        
        Args:
            system: 系统名称，对应配置中的MCP服务器名称
            force_refresh: 是否强制刷新工具列表
            
        Returns:
            List[Dict]: 格式化后的工具列表，可直接提供给LLM使用
        """
        if system not in self.mcp_clients:
            logger.error(f"未知系统: {system}")
            return []
        
        # 检查缓存
        if not force_refresh and system in self.tool_list_cache:
            tools, cache_time = self.tool_list_cache[system]
            # 缓存有效期10分钟
            if tools is not None and (datetime.now() - cache_time).total_seconds() < 600:
                logger.info(f"使用缓存的工具列表: {system}, 共{len(tools)}个工具")
                return tools
        
        # 获取工具列表
        client = self.mcp_clients[system]
        try:
            # 确保客户端已初始化
            await client._ensure_initialized()
            
            # 获取工具列表
            raw_tools = await client.list_tools()
            
            # 格式化工具列表，确保包含LLM需要的字段
            formatted_tools = []
            for tool in raw_tools:
                # 确保工具字典包含必要字段
                if isinstance(tool, dict):
                    # 确保有名称和描述
                    if 'name' not in tool and 'id' in tool:
                        tool['name'] = tool['id']
                    if 'description' not in tool and 'summary' in tool:
                        tool['description'] = tool['summary']
                    
                    # 确保参数格式正确
                    if 'parameters' not in tool and 'params' in tool:
                        tool['parameters'] = tool['params']
                    
                    # 确保参数有类型和描述
                    if 'parameters' in tool and isinstance(tool['parameters'], dict):
                        if 'properties' in tool['parameters']:
                            for param_name, param_info in tool['parameters']['properties'].items():
                                if 'type' not in param_info:
                                    param_info['type'] = 'string'  # 默认类型
                                if 'description' not in param_info:
                                    param_info['description'] = f'参数 {param_name}'
                    
                    formatted_tools.append(tool)
            
            # 更新缓存
            self.tool_list_cache[system] = (formatted_tools, datetime.now())
            logger.info(f"已获取并格式化工具列表: {system}, 共{len(formatted_tools)}个工具")
            return formatted_tools
        except Exception as e:
            logger.error(f"获取工具列表失败: {system} - {str(e)}")
            
            # 尝试从本地缓存文件加载
            try:
                latest_path = os.path.join(os.getcwd(), "tool_results", "available_tools_latest.json")
                if os.path.exists(latest_path):
                    with open(latest_path, 'r', encoding='utf-8') as f:
                        cached_tools = json.load(f)
                        if isinstance(cached_tools, list):
                            logger.info(f"从本地文件恢复工具列表: {system}, 共{len(cached_tools)}个工具")
                            # 更新缓存
                            self.tool_list_cache[system] = (cached_tools, datetime.now())
                            return cached_tools
            except Exception as file_error:
                logger.error(f"从本地文件加载工具列表失败: {file_error}")
            
            return []
    
    async def run_tool(self, system: str, tool_name: str, input_args: dict) -> Dict[str, Any]:
        """
        调用指定系统的工具
        
        Args:
            system: 系统名称，对应配置中的MCP服务器名称
            tool_name: 工具名称
            input_args: 工具输入参数
            
        Returns:
            Dict: 工具调用结果，包含status和result字段
            
        Raises:
            ValueError: 当系统不存在时抛出
        """
        client = self.mcp_clients.get(system)
        if not client:
            raise ValueError(f"未知系统: {system}")
    
        try:
            # 确保客户端已初始化
            await client._ensure_initialized()
            
            # 调用工具并收集结果
            final_result = None
            error_info = None
            
            async for event in client.call_tool(tool_name, input_args):
                if "result" in event:
                    final_result = event["result"]
                elif "error" in event:
                    error_info = event["error"]
                    break
                # 处理流式输出，实时记录
                elif "part" in event:
                    logger.debug(f"工具调用进度: {system}.{tool_name} - {event['part']}")
            
            # 返回格式化的结果
            if final_result is not None:
                logger.info(f"工具调用成功: {system}.{tool_name}")
                return {
                    "status": "success",
                    "result": final_result,
                    "system": system,
                    "tool": tool_name
                }
            elif error_info is not None:
                logger.error(f"工具调用失败: {system}.{tool_name} - {error_info}")
                return {
                    "status": "error",
                    "error": error_info,
                    "system": system,
                    "tool": tool_name
                }
            else:
                logger.error(f"工具调用未返回结果: {system}.{tool_name}")
                return {
                    "status": "error",
                    "error": "未收到工具调用结果",
                    "system": system,
                    "tool": tool_name
                }
        except Exception as e:
            logger.error(f"调用工具异常: {system}.{tool_name} - {str(e)}")
            return {
                "status": "error",
                "error": str(e),
                "system": system,
                "tool": tool_name
            }
    
    async def aclose(self):
        """关闭所有MCP客户端连接"""
        for client in self.mcp_clients.values():
            try:
                await client.aclose()
            except Exception:
                pass

# 模块加载时配置
configure_mcp_server()