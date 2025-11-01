from fastapi import APIRouter, HTTPException, Query, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
import json
import re
import logging
import httpx
import uuid

# 获取日志记录器
logger = logging.getLogger(__name__)

# 导入服务
from app.services.llm_service import llm_service
from app.services.database import save_conversation, get_conversation_history, get_conversation_messages, delete_conversation, delete_all_conversations, get_conversation_by_id
from app.services.mcp_service import get_available_mcp_servers
from app.services.auth_service import get_current_active_user, User, oauth2_scheme
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import Security

# 使用正确的认证依赖
# 已从app.services.auth_service导入get_current_active_user

# 从mcp_service导入函数
from app.services.mcp_service import async_call_mcp_tool, call_external_mcp_server_streaming

# 创建路由器
llm_router = APIRouter()


class ChatRequest(BaseModel):
    """聊天请求模型"""
    user_query: str
    history: Optional[List[Dict[str, str]]] = None
    conversation_id: Optional[int] = None


class ChatResponse(BaseModel):
    """聊天响应模型"""
    response: str
    tool_calls: Optional[List[Dict[str, Any]]] = None


@llm_router.get("/conversation-history")
async def get_conversations(
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_active_user)
):
    """
    获取用户的对话历史记录
    
    Args:
        limit: 返回的最大记录数
        current_user: 当前用户信息
    
    Returns:
        List[Dict]: 对话历史记录列表
    """
    try:
        logger.info(f"获取对话历史，用户: {current_user.username}, 限制: {limit}")
        
        # 调用数据库服务获取对话历史
        history = await get_conversation_history(current_user.username, limit)
        
        logger.info(f"成功获取 {len(history)} 条对话历史记录")
        
        return JSONResponse(
            content={
                "success": True,
                "conversations": history,
                "total": len(history)
            },
            media_type="application/json; charset=utf-8"
        )
    except Exception as e:
        logger.error(f"获取对话历史失败: {str(e)}")
        return JSONResponse(
            content={
                "success": False,
                "error": f"获取对话历史失败: {str(e)}"
            },
            media_type="application/json; charset=utf-8",
            status_code=500
        )

@llm_router.get("/conversation-history/{conversation_id}")
async def get_conversation_messages_by_id(
    conversation_id: int,
    current_user: User = Depends(get_current_active_user)
):
    """
    获取指定会话ID的所有消息记录
    
    Args:
        conversation_id: 会话ID
        current_user: 当前用户信息
    
    Returns:
        Dict: 包含会话所有消息的响应
    """
    try:
        logger.info(f"获取特定会话的所有消息，用户: {current_user.username}, 会话ID: {conversation_id}")
        
        # 调用数据库服务获取特定会话的所有消息
        messages = await get_conversation_messages(
            user_id=current_user.username, 
            conversation_id=conversation_id
        )
        
        logger.info(f"成功获取会话ID {conversation_id} 的 {len(messages)} 条消息记录")
        
        return JSONResponse(
            content={
                "success": True,
                "conversation_id": conversation_id,
                "messages": messages,
                "total": len(messages)
            },
            media_type="application/json; charset=utf-8"
        )
    except Exception as e:
        logger.error(f"获取会话消息失败: {str(e)}", exc_info=True)
        return JSONResponse(
            content={
                "success": False,
                "error": f"获取会话消息失败: {str(e)}"
            },
            media_type="application/json; charset=utf-8",
            status_code=500
        )

@llm_router.delete("/conversation-history/{conversation_id}")
async def delete_conversation_by_id(
    conversation_id: int,
    current_user: User = Depends(get_current_active_user)
):
    """
    删除指定的对话历史记录
    
    Args:
        conversation_id: 对话记录ID
        current_user: 当前用户信息
    
    Returns:
        Dict: 删除结果
    """
    try:
        logger.info(f"删除对话记录，用户: {current_user.username}, 记录ID: {conversation_id}")
        
        # 调用数据库服务删除对话
        success = await delete_conversation(conversation_id, current_user.username)
        
        if success:
            logger.info(f"成功删除对话记录，ID: {conversation_id}")
            return JSONResponse(
                content={
                    "success": True,
                    "message": "对话记录删除成功"
                },
                media_type="application/json; charset=utf-8"
            )
        else:
            logger.warning(f"对话记录不存在或无权限删除，ID: {conversation_id}")
            return JSONResponse(
                content={
                    "success": False,
                    "error": "对话记录不存在或无权限删除"
                },
                media_type="application/json; charset=utf-8",
                status_code=404
            )
    except Exception as e:
        logger.error(f"删除对话记录失败: {str(e)}")
        return JSONResponse(
            content={
                "success": False,
                "error": f"删除对话记录失败: {str(e)}"
            },
            media_type="application/json; charset=utf-8",
            status_code=500
        )


@llm_router.get("/conversation-history/{conversation_id}/messages")
async def get_conversation_messages(
    conversation_id: int,
    current_user: User = Depends(get_current_active_user)
):
    """
    获取特定会话的详细消息
    
    Args:
        conversation_id: 对话记录ID
        current_user: 当前用户信息
    
    Returns:
        Dict: 会话消息
    """
    try:
        logger.info(f"获取会话消息，用户: {current_user.username}, 记录ID: {conversation_id}")
        # 调用数据库服务获取特定对话
        conversation = await get_conversation_by_id(conversation_id, current_user.username)
        
        if conversation:
            logger.info(f"成功获取会话消息，ID: {conversation_id}")
            return JSONResponse(
                content={
                    "success": True,
                    "data": conversation
                },
                media_type="application/json; charset=utf-8"
            )
        else:
            logger.warning(f"对话历史不存在或无权限访问，ID: {conversation_id}")
            return JSONResponse(
                content={
                    "success": False,
                    "error": "对话历史不存在或无权限访问"
                },
                media_type="application/json; charset=utf-8",
                status_code=404
            )
    except Exception as e:
        logger.error(f"获取对话消息失败: {str(e)}")
        return JSONResponse(
            content={
                "success": False,
                "error": f"获取对话消息失败: {str(e)}"
            },
            media_type="application/json; charset=utf-8",
            status_code=500
        )

@llm_router.delete("/conversation-history")
async def delete_all_user_conversations(
    current_user: User = Depends(get_current_active_user)
):
    """
    删除用户的所有对话历史记录
    
    Args:
        current_user: 当前用户信息
    
    Returns:
        Dict: 删除结果
    """
    try:
        logger.info(f"删除用户所有对话记录，用户: {current_user.username}")
        
        # 调用数据库服务删除所有对话
        deleted_count = await delete_all_conversations(current_user.username)
        
        logger.info(f"成功删除 {deleted_count} 条对话记录")
        return JSONResponse(
            content={
                "success": True,
                "message": "所有对话记录删除成功",
                "deleted_count": deleted_count
            },
            media_type="application/json; charset=utf-8"
        )
    except Exception as e:
        logger.error(f"删除所有对话记录失败: {str(e)}")
        return JSONResponse(
            content={
                "success": False,
                "error": f"删除所有对话记录失败: {str(e)}"
            },
            media_type="application/json; charset=utf-8",
            status_code=500
        )


@llm_router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, current_user: User = Depends(get_current_active_user)):
    """处理用户自然语言查询"""
    # 初始化响应对象，确保始终有response字段
    response_to_return = {"response": ""}
    
    try:
        logger.info(f"收到用户查询: {request.user_query}")
        # 生成提示词
        messages = llm_service.generate_prompt(request.user_query, request.history)
        
        # 调用LLM，使用认证用户的用户名
        llm_response = await llm_service.call_llm(messages, current_user.username)
        
        # 处理工具调用
        tool_calls_data = []
        
        # 首先检查标准的tool_calls格式
        if llm_response.tool_calls:
            logger.info(f"LLM返回了标准格式工具调用: {llm_response.tool_calls}")
            # 记录工具调用（适配OpenAI标准格式）
            for call in llm_response.tool_calls:
                if hasattr(call, 'function') and call.function:
                    tool_calls_data.append({
                        "name": call.function.name,
                        "arguments": json.loads(call.function.arguments if call.function.arguments else "{}")
                    })
            logger.info(f"解析后的标准工具调用数据: {tool_calls_data}")
        
        # 如果标准格式没有找到，检查是否有非标准格式的工具调用
        if not tool_calls_data and llm_response.content:
            llm_response_content = llm_response.content or ""
            logger.info(f"开始检查非标准格式工具调用，内容长度: {len(llm_response_content)},内容：{llm_response_content}")
            
            # 优先级1: 查找任何JSON块，这是最可靠的格式
            # 尝试匹配任何JSON块，包括可能的数组格式
            json_block_matches = re.findall(r'```json\s*([\{\[][^`]*[\}\]])\s*```', llm_response_content, re.DOTALL)
            for json_block_match in json_block_matches:
                try:
                    json_content = json_block_match.strip()
                    tool_data = json.loads(json_content)
                    
                    # 检查是否是数组格式
                    if isinstance(tool_data, list) and tool_data:
                        # 取第一个元素作为工具调用
                        first_item = tool_data[0]
                        if isinstance(first_item, dict):
                            if 'name' in first_item or 'tool_name' in first_item:
                                tool_name = first_item.get('name') or first_item.get('tool_name')
                                args_field = 'arguments' if 'arguments' in first_item else 'parameters' if 'parameters' in first_item else '{}'
                                tool_calls_data = [{
                                    "tool": tool_name,
                                    "params": first_item[args_field] if isinstance(first_item[args_field], dict) else json.loads(first_item[args_field] if first_item[args_field] else "{}")
                                }]
                                break
                    # 检查是否是单个对象格式
                    elif isinstance(tool_data, dict):
                        if 'name' in tool_data or 'tool_name' in tool_data:
                            tool_name = tool_data.get('name') or tool_data.get('tool_name')
                            args_field = 'arguments' if 'arguments' in tool_data else 'parameters' if 'parameters' in tool_data else '{}'
                            tool_calls_data = [{
                                "tool": tool_name,
                                "params": tool_data[args_field] if isinstance(tool_data[args_field], dict) else json.loads(tool_data[args_field] if tool_data[args_field] else "{}")
                            }]
                            break
                except json.JSONDecodeError as e:
                    logger.warning(f"JSON解析错误: {str(e)}")
                    continue
            
            # 如果JSON块没有找到，尝试在整个内容中提取工具调用信息
            if not tool_calls_data:
                try:
                    # 首先检查特殊的<|tool|>格式
                    tool_block_pattern = r'<\|tool\|>([^<]+)<\|/>'
                    tool_block_match = re.search(tool_block_pattern, llm_response_content)
                    if tool_block_match:
                        logger.debug(f"发现<|tool|>格式的工具调用")
                        tool_content = tool_block_match.group(1).strip()
                        # 解析工具名称和参数
                        lines = tool_content.split('\n')
                        if lines:
                            tool_name = lines[0].strip()
                            tool_params = {}
                            # 解析参数行，格式为 param_name: param_value
                            for line in lines[1:]:
                                if ':' in line:
                                    param_parts = line.split(':', 1)
                                    if len(param_parts) == 2:
                                        param_name = param_parts[0].strip()
                                        param_value = param_parts[1].strip()
                                        tool_params[param_name] = param_value
                            tool_calls_data = [{
                                "tool": tool_name,
                                "params": tool_params
                            }]
                            logger.debug(f"解析<|tool|>格式成功，工具名: {tool_name}，参数: {tool_params}")
                    
                    # 如果特殊格式没有找到，尝试直接从文本中提取JSON对象
                    elif not tool_calls_data:
                        json_start = llm_response_content.find('{')
                        json_end = llm_response_content.rfind('}')
                        if json_start != -1 and json_end != -1 and json_end > json_start:
                            json_content = llm_response_content[json_start:json_end+1]
                            try:
                                tool_data = json.loads(json_content)
                                if isinstance(tool_data, dict) and 'tool' in tool_data:
                                    # 正确处理参数字段
                                    if 'arguments' in tool_data:
                                        args_field = 'arguments'
                                    elif 'parameters' in tool_data:
                                        args_field = 'parameters'
                                    elif 'params' in tool_data:
                                        args_field = 'params'
                                    else:
                                        args_field = None
                                        
                                    if args_field and args_field in tool_data:
                                        tool_calls_data = [{
                                            "tool": tool_data['tool'],
                                            "params": tool_data[args_field] if isinstance(tool_data[args_field], dict) else json.loads(tool_data[args_field] if tool_data[args_field] else "{}")
                                        }]
                                    else:
                                        tool_calls_data = [{
                                            "tool": tool_data['tool'],
                                            "params": {}
                                        }]
                            except json.JSONDecodeError:
                                pass
                except Exception as inner_e:
                    logger.warning(f"提取工具调用信息时发生错误: {str(inner_e)}")
        
        # 处理工具调用结果
        if tool_calls_data:
            logger.info(f"执行工具调用: {tool_calls_data}")
            # 直接使用初始化的response_to_return
            response_to_return["tool_calls"] = tool_calls_data

            # 获取第一个工具调用
            tool_call = tool_calls_data[0]
            tool_name = tool_call.get("tool")
            tool_args = tool_call.get("params", {})     
            logger.debug(f"准备调用工具: {tool_name}，参数: {tool_args}")
            # 调用MCP服务执行工具调用
            try:
                # 假设使用视频系统作为服务器名称
                server_prefix = "视频系统"
                mcp_tool_name = tool_name
                # 使用正确导入的async_call_mcp_tool函数并确保参数名正确
                mcp_result = await async_call_mcp_tool(
                    server_name=server_prefix,
                    tool_name=mcp_tool_name,
                    parameters=tool_args,
                    stream=False
                )
                
                if mcp_result.get("status") == "success":
                    logger.info(f"MCP服务调用成功，返回数据")
                    # 处理返回数据
                    data = mcp_result.get("result", {})
                    
                    # 根据mcp.txt中的响应格式，正确解析工具返回的内容
                    # 检查是否是标准的MCP响应格式（包含content数组）
                    if isinstance(data, dict) and "content" in data and isinstance(data["content"], list):
                        # 提取content中的文本内容
                        content_texts = []
                        for item in data["content"]:
                            if isinstance(item, dict) and "text" in item:
                                content_texts.append(item["text"])
                        
                        # 如果有文本内容，尝试解析为JSON
                        if content_texts:
                            try:
                                # 假设第一个文本内容是JSON格式的数据
                                parsed_data = json.loads(content_texts[0])
                                logger.info(f"成功解析MCP工具返回的JSON数据")
                                data = parsed_data
                            except json.JSONDecodeError:
                                # 如果不是JSON，保持原始数据
                                logger.info(f"MCP工具返回的内容不是JSON格式")
                    
                    # 常规数据转换处理
                    if isinstance(data, list):
                        data = [item.to_dict() if hasattr(item, 'to_dict') else item for item in data]
                    elif hasattr(data, 'to_dict'):
                        data = data.to_dict()
                                        
                    # 生成纯文本响应作为备用
                    response_text = f"已执行{server_prefix}服务的{mcp_tool_name}工具"
                    
                    # 如果数据中有content字段，将其内容也包含在响应中
                    if isinstance(data, dict) and "content" in data:
                        content_data = data["content"]
                        # 根据content的类型进行不同处理
                        if isinstance(content_data, list):
                            # 如果content是列表，尝试提取其中的文本或JSON数据
                            content_texts = []
                            for item in content_data:
                                if isinstance(item, dict) and "text" in item:
                                    content_texts.append(item["text"])
                                elif isinstance(item, (str, dict, list)):
                                    # 直接添加文本或转换为字符串
                                    content_texts.append(str(item))
                                
                                if content_texts:
                                    response_text += "\n\n" + "\n".join(content_texts)
                        else:
                            # 如果content不是列表，直接添加到响应
                            response_text += "\n\n" + str(content_data)
                    # 如果数据本身就是详细信息，也添加到响应
                    elif data and data != {}:
                        response_text += "\n\n" + str(data)
                    
                    # 使用MCP UI Server库创建HTML内容
                    response_html = ""
                    title = f"{server_prefix}服务 - {mcp_tool_name}工具执行结果"
                    
                    # 根据数据类型生成纯文本内容
                    plain_text_content = []
                    if isinstance(data, dict) and "data" in data and isinstance(data["data"], list):
                        devices = data["data"]
                        if devices and isinstance(devices[0], dict) and "device_id" in devices[0]:
                            # 构建设备列表纯文本
                            plain_text_content.append(f"=== {title} ===")
                            plain_text_content.append(f"找到 {len(devices)} 台在线设备：")
                            plain_text_content.append("-" * 100)
                            # 表头
                            plain_text_content.append(f"{'设备ID':<15}{'设备名称':<20}{'位置':<15}{'型号':<15}{'IP地址':<15}{'分辨率':<10}")
                            plain_text_content.append("-" * 100)
                            
                            for device in devices:
                                plain_text_content.append(
                                    f"{device.get('device_id', ''):<15}"
                                    f"{device.get('name', ''):<20}"
                                    f"{device.get('location', ''):<15}"
                                    f"{device.get('model', ''):<15}"
                                    f"{device.get('ip_address', ''):<15}"
                                    f"{device.get('resolution', ''):<10}"
                                )
                            
                            plain_text_content.append("-" * 100)
                    
                    # 通用纯文本封装逻辑
                    if not plain_text_content:  # 如果没有设备列表数据，初始化纯文本内容
                        plain_text_content.append(f"=== {title} ===")
                        
                        # 如果数据中有content字段，将其内容也包含在响应中
                        if isinstance(data, dict) and "content" in data:
                            content_data = data["content"]
                            # 根据content的类型进行不同处理
                            if isinstance(content_data, list):
                                # 如果content是列表，尝试提取其中的文本或JSON数据
                                for item in content_data:
                                    if isinstance(item, dict) and "text" in item:
                                        plain_text_content.append(item["text"])
                                    elif isinstance(item, (str, dict, list)):
                                        # 直接添加文本或转换为字符串
                                        plain_text_content.append(str(item))
                            else:
                                # 如果content不是列表，直接添加到响应
                                plain_text_content.append(str(content_data))
                        # 如果数据本身就是详细信息，也添加到响应
                        elif data and data != {}:
                            plain_text_content.append(str(data))
                    
                    # 更新响应文本
                    response_to_return["response"] = response_text
                else:
                    error_msg = mcp_result.get('message', '未知错误')
                    logger.error(f"MCP服务调用失败: {error_msg}")
                    response_to_return["response"] = f"MCP服务调用失败: {error_msg}"
                    response_to_return["error"] = True
            except Exception as e:
                # 保存对话历史
                try:
                    logger.info(f"在MCP工具调用后尝试保存对话历史，用户: {current_user.username}, conversation_id: {request.conversation_id}")
                    saved_conversation_id = await save_conversation(current_user.username, request.user_query, response_to_return.get("response", ""), None, request.conversation_id)
                    logger.info(f"MCP工具调用后的对话历史保存完成，保存的会话ID: {saved_conversation_id}")
                except Exception as e:
                    logger.error(f"保存对话历史失败: {str(e)}", exc_info=True)
                logger.error(f"MCP服务调用异常: {str(e)}")
                # 确保response字段存在
                error_response = {"response": "服务调用过程中出现错误，请稍后再试"}
                return JSONResponse(
                    content=error_response,
                    media_type="application/json; charset=utf-8"
                )
            
            # 保存对话历史
            try:
                logger.info(f"尝试保存对话历史，用户: {current_user.username}, conversation_id: {request.conversation_id}")
                saved_conversation_id = await save_conversation(current_user.username, request.user_query, response_to_return.get("response", ""), None, request.conversation_id)
                logger.info(f"对话历史保存完成，保存的会话ID: {saved_conversation_id}")
            except Exception as e:
                logger.error(f"保存对话历史失败: {str(e)}", exc_info=True)
        else:
            # 普通回复路径
            response_to_return["response"] = llm_response.content or ""
            

            
            # 统一保存对话历史
            try:
                response_text = response_to_return.get("response", "")
                logger.info(f"尝试保存对话历史，用户: {current_user.username}, conversation_id: {request.conversation_id}")
                saved_conversation_id = await save_conversation(current_user.username, request.user_query, response_text, None, request.conversation_id)
                logger.info(f"对话历史保存完成，保存的会话ID: {saved_conversation_id}")
            except Exception as e:
                logger.error(f"保存对话历史失败: {str(e)}", exc_info=True)
        
        # 统一的响应字段检查和修复逻辑
        # 确保response字段存在且不为None
        if "response" not in response_to_return or response_to_return["response"] is None:
            response_to_return["response"] = ""
            logger.warning("响应中response字段缺失或为None，已设置为空字符串")
        # 确保response是字符串类型
        elif not isinstance(response_to_return["response"], str):
            response_to_return["response"] = str(response_to_return["response"])
            logger.warning(f"响应中response字段不是字符串类型，已转换为字符串: {type(response_to_return['response']).__name__}")
        
        # 统一返回响应
        return JSONResponse(
            content=response_to_return,
            media_type="application/json; charset=utf-8"
        )
    except Exception as e:
        logger.error(f"聊天处理异常: {str(e)}", exc_info=True)
        # 确保错误响应也有有效的response字段
        error_response = {"response": f"处理请求时发生错误: {str(e)}"}
        return JSONResponse(
            content=error_response,
            media_type="application/json; charset=utf-8"
        )