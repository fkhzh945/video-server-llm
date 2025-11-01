from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from typing import Dict, Any

from ..services.auth_service import (
    auth_service,
    LoginRequest,
    LoginResponse,
    get_current_active_user,
    User
)

router = APIRouter(prefix="/auth", tags=["authentication"])

@router.post("/login", response_model=LoginResponse, summary="用户登录")
async def login(login_data: LoginRequest) -> LoginResponse:
    """
    用户登录接口
    
    - **username**: 用户名
    - **password**: 密码
    
    成功后返回JWT访问令牌和用户信息
    """
    result = await auth_service.login(login_data.username, login_data.password)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return result

@router.post("/login/form", response_model=LoginResponse, summary="用户登录(表单方式)")
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()) -> LoginResponse:
    """
    用于OAuth2兼容的表单登录接口
    
    - **username**: 用户名
    - **password**: 密码
    
    成功后返回JWT访问令牌和用户信息
    """
    result = await auth_service.login(form_data.username, form_data.password)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return result

@router.post("/logout", summary="用户登出")
async def logout(
    current_user: User = Depends(get_current_active_user)
) -> Dict[str, str]:
    """
    用户登出接口
    
    需要提供有效的JWT令牌
    """
    # 记录用户登出日志
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"用户登出操作: {current_user.username}")
    
    # 在实际应用中，这里可能需要将token加入黑名单
    return {"message": "登出成功"}

@router.get("/me", response_model=Dict[str, Any], summary="获取当前用户信息")
async def get_me(
    current_user: User = Depends(get_current_active_user)
) -> Dict[str, Any]:
    """
    获取当前登录用户的信息
    
    需要提供有效的JWT令牌
    """
    return {
        "username": current_user.username,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "disabled": current_user.disabled
    }

@router.get("/verify", summary="验证令牌")
async def verify_token(
    current_user: User = Depends(get_current_active_user)
) -> Dict[str, Any]:
    """
    验证JWT令牌是否有效
    
    需要提供有效的JWT令牌
    """
    return {
        "valid": True,
        "username": current_user.username,
        "message": "令牌有效"
    }