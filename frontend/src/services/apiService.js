import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '../router'

// 创建axios实例
const api = axios.create({
  baseURL: '/api', // 与Vite配置的代理路径一致
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器
api.interceptors.request.use(
  config => {
    // 添加认证token
    const token = localStorage.getItem('userToken') || sessionStorage.getItem('userToken');
    if (token) {
      config.headers['Authorization'] = `Bearer ${token}`;
    }
    
    // 记录详细请求日志，特别是登录请求
    console.log('API请求:', config.method.toUpperCase(), config.url);
    if (config.url === '/auth/login') {
      console.log('登录请求配置:', {
        method: config.method,
        url: config.url,
        baseURL: config.baseURL,
        timeout: config.timeout,
        headers: config.headers,
        proxy: config.proxy
      });
    }
    return config;
  },
  error => {
    console.error('请求错误:', error);
    console.error('错误详情:', JSON.stringify(error, null, 2));
    return Promise.reject(error);
  }
)

// 响应拦截器
api.interceptors.response.use(
  response => {
    return response.data
  },
  error => {
    console.error('响应错误:', error)
    
    // 处理不同的错误情况
    if (error.response) {
      switch (error.response.status) {
        case 401:
          ElMessage.error('未授权，请重新登录')
          // 清除存储中的token和用户信息
          localStorage.removeItem('userToken');
          sessionStorage.removeItem('userToken');
          localStorage.removeItem('userInfo');
          sessionStorage.removeItem('userInfo');
          // 跳转到登录页面
          router.push('/login');
          break
        default:
          ElMessage.error(
            error.response.data?.detail || 
            error.response.data?.message || 
            '请求失败'
          )
      }
    } else if (error.request) {
      // 请求已发出但没有收到响应
      ElMessage.error('网络错误，请检查您的网络连接')
    } else {
      // 请求配置出错
      ElMessage.error('请求配置错误')
    }
    
    return Promise.reject(error)
  }
)

// 认证相关API
const login = async (credentials) => {
  return await api.post('/auth/login', credentials);
};

const logout = async () => {
  try {
    console.log('调用登出API: /auth/logout');
    const response = await api.post('/auth/logout');
    console.log('登出API调用成功:', response.data);
    return response.data;
  } catch (error) {
    // 即使logout失败也不抛出错误，让用户可以正常退出
    console.error('Logout API error:', error);
    return {};
  }
};

const verifyToken = async (token) => {
  try {
    if (!token) {
      console.warn('Token is empty');
      return false;
    }
    
    // 尝试调用token验证API
    try {
      // 如果后端没有实现verify接口，可以尝试调用一个轻量级的接口来间接验证token
      // 这里使用一个简单的方式：调用一个需要认证的接口（比如用户信息接口）
      // 如果接口返回401，则token无效
      const response = await api.get('/auth/verify', { 
        params: { token },
        // 为验证请求设置单独的错误处理，不触发全局的401重定向
        validateStatus: function(status) {
          return status === 200 || status === 401; // 接受200和401状态码
        }
      });
      return response.valid !== undefined ? response.valid : response.status === 200;
    } catch (apiError) {
      // 如果API调用失败（例如接口不存在），使用本地检查作为后备
      console.warn('Token verification API call failed, using fallback method:', apiError);
      
      // 简单的本地token有效性检查
      // 检查token是否包含必要的部分（JWT格式通常为三段式）
      const tokenParts = token.split('.');
      if (tokenParts.length !== 3) {
        return false;
      }
      
      try {
        // 尝试解码token的第二部分（payload）以检查过期时间
        const payload = JSON.parse(atob(tokenParts[1]));
        // 如果payload中有exp字段，检查token是否过期
        if (payload.exp && payload.exp < Date.now() / 1000) {
          console.warn('Token has expired');
          return false;
        }
        // 如果通过基本检查，返回true（在没有后端验证的情况下，这是合理的妥协）
        return true;
      } catch (decodeError) {
        // 解码失败，token可能无效
        console.warn('Failed to decode token payload:', decodeError);
        return false;
      }
    }
  } catch (error) {
    console.error('Token verification error:', error);
    return false;
  }
};

// 认证服务
export const authService = {
  login,
  logout,
  verifyToken
};

export default api