# 导入
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel
import os
from dotenv import load_dotenv

# 导入数据库服务
from ..services.database import get_user_by_username

# 加载环境变量
load_dotenv()

# JWT配置
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-here-change-in-production")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# 密码加密上下文
# 只使用pbkdf2_sha256加密方案，完全避免bcrypt的72字节密码长度限制问题
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

# OAuth2密码Bearer
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# 用户模型
class User(BaseModel):
    username: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    disabled: Optional[bool] = None

# 用户数据库模型
class UserInDB(User):
    hashed_password: str

# 现在使用数据库存储用户信息，不再需要模拟数据库

# Token数据模型
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    user: Dict[str, Any]

# 密码验证函数
def verify_password(plain_password: str, hashed_password: str) -> bool:
    # bcrypt限制密码长度不能超过72字节，需要截断
    truncated_password = plain_password[:72]
    return pwd_context.verify(truncated_password, hashed_password)

# 获取密码哈希值
def get_password_hash(password: str) -> str:
    # bcrypt限制密码长度不能超过72字节，需要截断
    truncated_password = password[:72]
    return pwd_context.hash(truncated_password)

# 从数据库获取用户
async def get_user(username: str) -> Optional[UserInDB]:
    user_dict = await get_user_by_username(username)
    if user_dict:
        return UserInDB(**user_dict)
    return None

# 认证用户
async def authenticate_user(username: str, password: str) -> Optional[UserInDB]:
    user = await get_user(username)
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user

# 创建访问令牌
def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# 获取当前用户
async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username)
    except JWTError:
        raise credentials_exception
    user = await get_user(token_data.username)
    if user is None:
        raise credentials_exception
    return user

# 获取当前活跃用户
async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    if current_user.disabled:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user

# 认证服务类
class AuthService:
    @staticmethod
    async def login(username: str, password: str) -> Optional[LoginResponse]:
        """用户登录"""
        user = await authenticate_user(username, password)
        if not user:
            return None
        
        # 创建访问令牌
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.username}, expires_delta=access_token_expires
        )
        
        # 返回登录响应，包含user_id
        # 从数据库获取用户完整信息以获取user_id
        user_dict = await get_user_by_username(username)
        return LoginResponse(
            access_token=access_token,
            token_type="bearer",
            user={
                "user_id": user_dict.get('id') if user_dict else None,
                "username": user.username,
                "email": user.email,
                "full_name": user.full_name
            }
        )
    
    @staticmethod
    async def verify_token(token: str) -> Optional[Dict[str, Any]]:
        """验证令牌并返回用户信息"""
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            username: str = payload.get("sub")
            if username is None:
                return None
            user = await get_user(username)
            if user is None:
                return None
            return {
                "username": user.username,
                "email": user.email,
                "full_name": user.full_name
            }
        except JWTError:
            return None
    
    @staticmethod
    def logout(token: str) -> bool:
        """用户登出（在实际应用中，可能需要将token加入黑名单）"""
        # 这里只是简单返回True，实际应用中可能需要更复杂的处理
        # 如将token加入Redis黑名单等
        return True

# 创建认证服务实例
auth_service = AuthService()