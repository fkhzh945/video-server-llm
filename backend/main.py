#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
视频LLM系统后端服务
"""

import os
import logging
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# 配置日志
# 从环境变量获取日志级别，默认DEBUG
mcp_log_level = os.getenv("MCP_LOG_LEVEL", "DEBUG").upper()
LOG_LEVEL = getattr(logging, mcp_log_level, logging.DEBUG)

logging.basicConfig(
    level=LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 为特定模块设置更高的日志级别，减少过多的调试输出
# 降低aiosqlite的日志详细程度，避免过多的SQL执行日志
logging.getLogger('aiosqlite').setLevel(logging.WARNING)
# 降低passlib的日志详细程度
logging.getLogger('passlib').setLevel(logging.WARNING)
# 显式为llm相关模块设置DEBUG级别
logging.getLogger('app.api.llm_router').setLevel(logging.DEBUG)
logging.getLogger('app.services.llm_service').setLevel(logging.DEBUG)

# 打印日志配置信息
logger.info(f"日志配置 - 日志级别: {logging.getLevelName(LOG_LEVEL)}")

# 全局变量
mcp_integration = None

# 应用启动和关闭事件
@asynccontextmanager
async def lifespan(app: FastAPI):
    global mcp_integration
    # 启动时执行
    logger.info("应用启动初始化")
    
    # 初始化数据库连接
    from app.services.database import init_db
    await init_db()
    
    # 初始化MCP服务
    await initialize_mcp_service()
    
    yield
    
    # 关闭时执行
    logger.info("应用关闭")
    
    # 清理MCP会话
    try:
        # 如果有MCP集成实例，则清理
        if mcp_integration:
            logger.info("清理MCP会话")
            # 添加完整的清理逻辑
            if hasattr(mcp_integration, 'cleanup'):
                await mcp_integration.cleanup()
            elif hasattr(mcp_integration, 'close_all_connections'):
                await mcp_integration.close_all_connections()
            mcp_integration = None
    except Exception as e:
        logger.error(f"MCP会话清理失败: {str(e)}")
        # 确保出错时也设置为None
        try:
            mcp_integration = None
        except:
            pass  # 忽略可能的错误

# 创建FastAPI应用
app = FastAPI(
    title="视频LLM系统API",
    description="视频LLM系统后端服务API",
    version="1.0.0",
    lifespan=lifespan
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 在生产环境中应该设置具体的前端域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
# 正确导入路由器实例
from app.api.auth_router import router as auth_router
from app.api.llm_router import llm_router

# 注册路由
app.include_router(auth_router, prefix="/api")
app.include_router(llm_router, prefix="/api/llm")

# 根路径
@app.get("/")
async def root():
    return {
        "message": "视频LLM系统后端服务",
        "version": "1.0.0",
        "docs": "/docs"
    }

# 健康检查
@app.get("/health")
async def health_check():
    return {"status": "healthy"}

# 初始化MCP服务
async def initialize_mcp_service():
    global mcp_integration
    try:
        # 如果已经初始化过，先清理旧实例
        if mcp_integration:
            logger.info("清理旧的MCP服务实例")
            # 添加清理逻辑
            try:
                # 尝试调用清理方法（如果存在）
                if hasattr(mcp_integration, 'cleanup'):
                    await mcp_integration.cleanup()
            except Exception as cleanup_err:
                logger.error(f"清理旧MCP实例失败: {str(cleanup_err)}")
            mcp_integration = None
        
        # 先导入mcp_service模块，确保configure_mcp_server()执行
        import app.services.mcp_service
        logger.info("MCP服务配置已加载")
        
        # 然后创建LLM MCP集成实例
        from app.services.mcp_service import LLMMCPIntegration
        mcp_integration = LLMMCPIntegration()
        logger.info("MCP服务初始化")
        
        # 在事件循环启动后异步初始化所有MCP客户端连接
        if mcp_integration:
            await mcp_integration.initialize_all_clients_async()
            logger.info("MCP客户端连接初始化完成")
    except Exception as e:
        logger.error(f"MCP服务初始化失败: {str(e)}")
        # 确保出错时mcp_integration为None
        mcp_integration = None

# 主函数
if __name__ == "__main__": 
    # 从环境变量获取端口，默认5003
    port = int(os.getenv("SERVER_PORT", "5003"))
    
    # 显示启动配置
    logger.info(f"后端服务启动配置:")
    logger.info(f"  - 服务地址: http://0.0.0.0:{port}")
    logger.info(f"  - API文档: http://0.0.0.0:{port}/docs")
    
    # 注意：MCP服务的详细初始化将在FastAPI的lifespan事件中处理
    # 这里只做简单的准备工作
    logger.info("开始初始化MCP服务连接...")
    try:
        # 先导入mcp_service模块，确保configure_mcp_server()执行
        import app.services.mcp_service
        logger.info("MCP服务初始化完成并已注入工具列表到LLM")
    except Exception as e:
        logger.error(f"MCP服务初始化失败: {str(e)}")
    
    # 直接使用uvicorn.run启动服务
    # 关闭热更新功能，避免服务卡死
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        log_level="info",
        # 单个worker进程
        workers=1
    )