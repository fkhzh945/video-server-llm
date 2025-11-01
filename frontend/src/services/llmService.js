import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '../router'

/**
 * LLM服务接口，用于与后端的大语言模型服务交互
 */
class LLMService {
  constructor() {
    // 从localStorage获取token，如果没有则返回null
    this.getToken = () => {
      return localStorage.getItem('userToken') || sessionStorage.getItem('userToken') || null
    }
    
    // 创建axios实例
    this.client = axios.create({
      baseURL: '/api',
      timeout: 120000, // 增加超时时间到120秒
      headers: {
        'Content-Type': 'application/json'
      }
    })
    
    // 请求拦截器，添加token
    this.client.interceptors.request.use(
      config => {
        const token = this.getToken()
        if (token) {
          config.headers.Authorization = `Bearer ${token}`
        }
        // 初始化重试相关配置
        config.retry = config.retry || 3; // 默认重试次数
        config.retryDelay = config.retryDelay || 2000; // 默认重试延迟
        return config
      },
      error => {
        return Promise.reject(error)
      }
    )
    
    // 添加重试逻辑
    // 保存原始的request方法引用
    const originalRequest = this.client.request;
    
    // 创建重试函数
    const retry = (config) => {
      return new Promise((resolve, reject) => {
        // 直接使用原始的request方法，避免递归调用
        originalRequest.call(this.client, config)
          .then(resolve)
          .catch((error) => {
            // 检查是否可以重试
            if (!config || config.retry <= 0) {
              console.error(`请求已达到最大重试次数，失败:`, error);
              return reject(error);
            }
            
            // 只在网络错误、超时或服务器错误时重试
            if (!error.response || error.code === 'ECONNABORTED' || 
                (error.response && error.response.status >= 500)) {
              // 准备重试配置
              const retryConfig = { ...config };
              retryConfig.retry -= 1;
              const remainingRetries = retryConfig.retry;
              console.log(`请求重试中，剩余 ${remainingRetries} 次, URL: ${retryConfig.url}`);
              
              // 计算延迟时间（指数退避）
              const delay = config.retryDelay * (config.retry - remainingRetries);
              
              // 设置定时器执行重试
              setTimeout(() => {
                console.log(`执行重试请求，延迟 ${delay}ms, URL: ${retryConfig.url}`);
                resolve(retry(retryConfig));
              }, delay);
            } else {
              // 非服务器错误，不重试
              reject(error);
            }
          });
      });
    };
    
    // 重写request方法，添加重试逻辑
    this.client.request = function(config) {
      return retry(config);
    };
    
    // 响应拦截器，处理错误
    this.client.interceptors.response.use(
      response => response,
      error => {
        // 处理401错误
        if (error.response && error.response.status === 401) {
          ElMessage.error('登录已过期，请重新登录')
          // 清除token
          localStorage.removeItem('userToken')
          sessionStorage.removeItem('userToken')
          localStorage.removeItem('userInfo')
          sessionStorage.removeItem('userInfo')
          // 跳转登录页
          router.push('/login')
        }
        return Promise.reject(error)
      }
    )
  }
  
  /**
   * 聊天流接口
   * @param {string} userQuery - 用户查询
   * @param {object} options - 选项
   * @param {function} onData - 数据回调
   * @param {function} onComplete - 完成回调
   * @param {function} onError - 错误回调
   */
  async chatStream(userQuery, options = {}, onData, onComplete, onError) {
    try {
      // 构建请求参数
      const params = {
        user_query: userQuery,
        conversation_id: options.conversation_id,
        ...(({ conversation_id, ...rest }) => rest)(options) // 移除conversation_id
      }

      // 发送请求
      const response = await this.client.post('/llm/chat', params)
      const responseData = response.data
      
      // 处理UI资源
      if (responseData.ui_resource) {
        if (onData) {
          onData({ 
            ui_resource: responseData.ui_resource,
            content: responseData.response || ""
          })
        }
        if (onComplete) {
          onComplete()
        }
      } else {
        // 模拟打字效果
        const fullResponse = responseData.response || "抱歉，我无法理解您的请求。"
        
        let currentIndex = 0
        const chunkSize = Math.floor(fullResponse.length / 10) || 1
        
        const typeNextChunk = () => {
          if (currentIndex < fullResponse.length) {
            const chunkEnd = Math.min(currentIndex + chunkSize, fullResponse.length)
            const chunk = fullResponse.substring(currentIndex, chunkEnd)
            
            if (onData) {
              onData({ content: chunk })
            }
            
            currentIndex = chunkEnd
            
            setTimeout(typeNextChunk, Math.random() * 100 + 50)
          } else {
            if (onComplete) {
              onComplete()
            }
          }
        }
        
        setTimeout(typeNextChunk, 300)
      }

    } catch (error) {
      console.error('Chat stream error:', error)
      
      // 增强错误信息
      const enhancedError = new Error(`Chat stream error: ${error.message}`)
      enhancedError.originalError = error
      enhancedError.url = '/api/llm/chat'
      enhancedError.timestamp = new Date().toISOString()
      
      // 处理错误
      if (onError) {
        onError(enhancedError)
      } else {
        throw enhancedError
      }
    }
  }

  // 缓存上一次的结果
  #lastHistoryResult = null;
  // 缓存的时间戳
  #lastHistoryTimestamp = 0;
  // 缓存有效期（毫秒）
  #cacheDuration = 5000;
  // 用于存储正在进行的请求Promise
  #pendingHistoryRequest = null;
  
  /**
   * 获取对话历史
   * @param {number} limit - 限制数量
   * @returns {Promise} 对话历史
   */
  async getChatHistory(limit = 20) {
    // 如果已经有正在进行的请求，直接返回该请求的Promise
    if (this.#pendingHistoryRequest) {
      console.log('对话历史请求正在进行中，直接等待请求完成');
      return this.#pendingHistoryRequest;
    }
    
    // 检查缓存 - 页面刷新时不使用缓存，确保获取最新数据
    const now = Date.now();
    if (this.#lastHistoryResult && now - this.#lastHistoryTimestamp < this.#cacheDuration) {
      console.log('缓存的对话历史可用，但页面刷新时强制获取新数据');
      // 不返回缓存，继续获取新数据
    }
    
    // 创建新的请求Promise并保存
    this.#pendingHistoryRequest = this.#executeHistoryRequest(limit);
    
    try {
      // 等待请求完成并返回结果
      const result = await this.#pendingHistoryRequest;
      return result;
    } finally {
      // 无论成功失败，都清除pending请求标志
      this.#pendingHistoryRequest = null;
    }
  }
  
  // 实际执行请求的私有方法
  async #executeHistoryRequest(limit = 20) {
    // 检查token
    const token = this.getToken();
    if (!token) {
      console.warn('用户未登录，无法获取对话历史');
      ElMessage.warning('请先登录再查看对话历史');
      return { conversations: [] };
    }
    
    try {
      // 发送请求
      const response = await this.client.get('/llm/conversation-history', {
        params: { limit },
        timeout: 30000 // 30秒超时
      });
      
      // 确保返回的数据结构包含conversations数组
      const result = response.data && response.data.conversations 
        ? response.data 
        : { conversations: response.data || [] };
        
      // 更新缓存
      this.#lastHistoryResult = result;
      this.#lastHistoryTimestamp = Date.now();
      
      console.log('返回的对话历史数据结构:', result);
      return result;
    } catch (error) {
      console.error('获取对话历史失败:', error);
      // 处理各种错误情况
      if (error.code === 'ECONNABORTED') {
        ElMessage.error('获取对话历史超时，请检查网络连接');
      } else if (error.response && error.response.status === 401) {
        ElMessage.warning('登录已过期，请重新登录');
        localStorage.removeItem('userToken');
        sessionStorage.removeItem('userToken');
        setTimeout(() => {
          router.push('/login');
        }, 1500);
      } else {
        ElMessage.error('获取对话历史时发生错误');
      }
      // 返回空数组作为默认值
      return { conversations: [] };
    }
  }

  /**
   * 获取会话消息
   * @param {string} conversationId - 会话ID
   * @returns {Promise} 会话消息
   */
  async getChatMessages(conversationId) {
    try {
      const response = await this.client.get(`/llm/conversation-history/${conversationId}/messages`)
      if (response.data.success && response.data.data) {
        return response.data.data;
      }
      return []
    } catch (error) {
      console.error('获取会话消息失败:', error)
      if (error.response && error.response.status === 401) {
        ElMessage.warning('登录已过期，请重新登录');
      } else {
        ElMessage.error('获取会话消息时发生错误');
      }
      throw error
    }
  }

  /**
   * 删除对话历史
   * @param {string} conversationId - 会话ID
   * @returns {Promise} 删除结果
   */
  async deleteChatHistory(conversationId) {
    try {
      const response = await this.client.delete(`/llm/conversation-history/${conversationId}`)
      return response.data
    } catch (error) {
      console.error('删除对话历史失败:', error)
      throw error
    }
  }

  /**
   * 上传图片
   * @param {File} file - 图片文件
   * @returns {Promise} 上传结果
   */
  async uploadImage(file) {
    try {
      const formData = new FormData()
      formData.append('image', file)
      
      const response = await this.client.post('/llm/upload-image', formData, {
        headers: {
          'Content-Type': 'multipart/form-data'
        }
      })
      return response.data
    } catch (error) {
      console.error('Image upload error:', error)
      // 如果上传失败，返回模拟的图片URL（开发环境用）
      return {
        image_url: `https://via.placeholder.com/300x200?text=${encodeURIComponent(file.name)}`,
        message: '使用模拟图片URL（开发环境）'
      }
    }
  }
  
  /**
   * 上传文件
   * @param {File} file - 文件
   * @returns {Promise} 上传结果
   */
  async uploadFile(file) {
    try {
      const formData = new FormData()
      formData.append('file', file)
      
      const response = await this.client.post('/llm/upload-file', formData, {
        headers: {
          'Content-Type': 'multipart/form-data'
        }
      })
      return response.data
    } catch (error) {
      console.error('File upload error:', error)
      // 如果上传失败，返回模拟的文件URL（开发环境用）
      return {
        file_url: `https://example.com/files/${file.name}`,
        message: '使用模拟文件URL（开发环境）'
      }
    }
  }
}

// 导出单例实例
export const llmService = new LLMService()

// 导出类供测试使用
export { LLMService }