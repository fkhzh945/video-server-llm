<template>
  <div class="login-container">
    <div class="login-wrapper">
      <!-- 左侧Logo区域 -->
      <div class="logo-section">
        <div class="logo-icon">
          <el-icon class="icon-large"><VideoPlay /></el-icon>
        </div>
        <h1 class="system-title">智能视频监控平台助手</h1>
        <p class="system-subtitle">基于LLM的视频云平台管理系统</p>
        
        <!-- 装饰元素 -->
        <div class="decorative-shapes">
          <div class="shape circle-1"></div>
          <div class="shape circle-2"></div>
          <div class="shape circle-3"></div>
        </div>
      </div>
      
      <!-- 右侧登录表单 -->
      <div class="login-form">
        <h2 class="login-title">用户登录</h2>
        
        <!-- 错误提示 -->
        <el-alert
          v-if="errorMessage"
          :title="errorMessage"
          type="error"
          show-icon
          class="error-alert"
          :closable="false"
        />
        
        <!-- 登录表单 -->
        <div class="form-group">
          <label for="username">用户名</label>
          <el-input
            v-model="loginForm.username"
            placeholder="请输入用户名"
            @keyup.enter="handleLogin"
            class="form-input"
          prefix-icon="el-icon-user"
            id="username"
          />
        </div>
        
        <div class="form-group">
          <label for="password">密码</label>
          <el-input
            v-model="loginForm.password"
            type="password"
            placeholder="请输入密码"
            @keyup.enter="handleLogin"
            class="form-input"
          prefix-icon="el-icon-lock"
            show-password
            id="password"
          />
        </div>
        
        <div class="form-options">
          <el-checkbox v-model="rememberMe" class="remember-checkbox">记住我</el-checkbox>
          <a href="#" class="forgot-password">忘记密码？</a>
        </div>
        
        <!-- 登录按钮 -->
        <el-button
          type="primary"
          @click="handleLogin"
          :loading="isLoading"
          class="login-button"
          :icon="isLoading ? Loading : ArrowRight"
          :disabled="isLoading"
        >
          {{ isLoading ? '登录中...' : '登录' }}
        </el-button>
        
        <!-- 测试账号提示 -->
        <div class="simple-test-accounts">
          <div class="test-account-title">测试账号信息</div>
          <div class="test-account-item">
            <span>管理员: </span>
            <code>admin/secret</code>
          </div>
          <div class="test-account-item">
            <span>普通用户: </span>
            <code>user/secret</code>
          </div>
        </div>
      </div>
    </div>
    
    <!-- 底部版权信息 -->
    <div class="login-footer">
      <p>© 2025  fkhzh945 版权所有</p>
    </div>
  </div>
</template>

<script>
import { authService } from '../services/apiService';
import { useRouter } from 'vue-router';
import { useStore } from '../store';
import { ElMessage } from 'element-plus';
import { 
  User, 
  Lock, 
  VideoPlay, 
  ArrowRight, 
  Loading, 
  InfoFilled 
} from '@element-plus/icons-vue';

export default {
  name: 'LoginView',
  components: {
    User,
    Lock,
    VideoPlay,
    ArrowRight,
    Loading,
    InfoFilled
  },
  data() {
    return {
      loginForm: {
        username: '',
        password: ''
      },
      rememberMe: false,
      isLoading: false,
      errorMessage: ''
    };
  },
  setup() {
    const router = useRouter();
    const store = useStore();
    
    return {
      router,
      store
    };
  },
  mounted() {
    // 检查是否已登录
    if (this.store.state.isLoggedIn) {
      this.router.push('/chat');
    }
    
    // 从localStorage读取之前保存的用户名，实现记住我功能
    this.loadRememberedUsername();
    
    // 尝试自动填充测试账号
    this.autoFillTestAccount();
  },
  methods: {
     // 从localStorage加载记住的用户信息
    loadRememberedUsername() {
      try {
        // 检查是否有保存的token（记住我的标识）
        const token = localStorage.getItem('userToken');
        const savedUserInfo = localStorage.getItem('userInfo');
        
        if (token && savedUserInfo) {
          const userInfo = JSON.parse(savedUserInfo);
          // 如果找到用户信息，自动填充用户名
          this.loginForm.username = userInfo.username || '';
          // 设置记住我为选中状态
          this.rememberMe = true;
          console.log('已加载记住的用户信息:', this.loginForm.username);
          
          // 注意：出于安全考虑，我们不会保存和恢复密码
            // 但我们可以提示用户已记住他们
            if (this.loginForm.username) {
              ElMessage({
                message: `欢迎回来，${this.loginForm.username}`,
                type: 'success',
                showClose: false,
                duration: 2000
              });
            }
        }
      } catch (error) {
        console.error('读取记住的用户信息失败:', error);
        // 发生错误时清除可能损坏的本地存储数据
        localStorage.removeItem('userToken');
        localStorage.removeItem('userInfo');
      }
    },
    async handleLogin() {
      // 表单验证
      if (!this.loginForm.username || !this.loginForm.password) {
        this.errorMessage = '请输入用户名和密码';
        return;
      }
      
      this.isLoading = true;
      this.errorMessage = '';
      
      try {
        // 调用API服务登录
        const response = await authService.login(this.loginForm);
        
        if (response && response.access_token) {
          // 保存token和用户信息
          this.store.commit('setUser', {
            token: response.access_token,
            user: response.user
          });
          
          // 如果选择记住我，保存到localStorage
          if (this.rememberMe) {
            localStorage.setItem('userToken', response.access_token);
            localStorage.setItem('userInfo', JSON.stringify(response.user));
            console.log('已记住用户信息到localStorage');
          } else {
            // 否则保存到sessionStorage
            sessionStorage.setItem('userToken', response.access_token);
            sessionStorage.setItem('userInfo', JSON.stringify(response.user));
            // 确保清除localStorage中的信息
            localStorage.removeItem('userToken');
            localStorage.removeItem('userInfo');
            console.log('已保存用户信息到sessionStorage');
          }
          
          ElMessage.success('登录成功');
          // 跳转到聊天页面
          this.router.push('/chat');
        } else {
          this.errorMessage = '登录失败，请检查用户名和密码';
        }
      } catch (error) {
        console.error('Login error:', error);
        this.errorMessage = error.response?.data?.detail || '登录失败，请稍后重试';
      } finally {
        this.isLoading = false;
      }
    },
    
    // 自动填充测试账号功能
    autoFillTestAccount() {
      // 可选功能：仅在开发环境下自动填充
      if (process.env.NODE_ENV === 'development') {
        // 可以根据需要取消注释下面的代码
        // this.loginForm.username = 'user';
        // this.loginForm.password = 'secret';
      }
    }
  }
};
</script>

<style scoped>
.login-container {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  padding: 20px;
  position: relative;
  overflow: hidden;
}

/* 背景装饰 */
.login-container::before {
  content: '';
  position: absolute;
  width: 600px;
  height: 600px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.08);
  top: -10%;
  left: -10%;
  filter: blur(90px);
  animation: float 8s ease-in-out infinite;
}

.login-container::after {
  content: '';
  position: absolute;
  width: 500px;
  height: 500px;
  border-radius: 50%;
  background: rgba(102, 126, 234, 0.15);
  bottom: -15%;
  right: -15%;
  filter: blur(80px);
  animation: float 10s ease-in-out infinite reverse;
}

@keyframes float {
  0%, 100% {
    transform: translate(0, 0);
  }
  50% {
    transform: translate(30px, 30px);
  }
}

.login-wrapper {
  max-width: 1100px;
  margin: auto;
  width: 100%;
  background: white;
  border-radius: 24px;
  box-shadow: 0 20px 80px rgba(0, 0, 0, 0.12), 0 10px 30px rgba(0, 0, 0, 0.08);
  display: flex;
  overflow: hidden;
  position: relative;
  z-index: 1;
  animation: slideUp 0.5s ease-out;
  border: 1px solid rgba(255, 255, 255, 0.2);
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(40px) scale(0.95);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@media (max-width: 768px) {
  .login-wrapper {
    flex-direction: column;
  }
}

/* 左侧Logo区域 */
.logo-section {
  flex: 1;
  background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
  color: white;
  padding: 60px 60px 60px;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  position: relative;
  overflow: hidden;
  border-radius: 24px 0 0 24px;
  transition: all 0.3s ease;
}

.logo-icon {
  width: 100px;
  height: 100px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 80px;
  backdrop-filter: blur(10px);
  border: 2px solid rgba(255, 255, 255, 0.2);
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% {
    transform: scale(1);
  }
  50% {
    transform: scale(1.05);
  }
}

.icon-large {
  font-size: 48px;
  color: white;
}

.system-title {
  font-size: 2.8rem;
  margin-bottom: 15px;
  font-weight: 700;
  line-height: 1.2;
  position: relative;
  z-index: 1;
  text-shadow: 0 2px 4px rgba(0,0,0,0.2);
}

.system-subtitle {
  font-size: 1.2rem;
  opacity: 0.9;
  line-height: 1.6;
  position: relative;
  z-index: 1;
  max-width: 80%;
}

/* 装饰图形 */
.decorative-shapes {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  z-index: 0;
}

.shape {
  position: absolute;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.1);
  animation: floatShapes 15s ease-in-out infinite;
}

.circle-1 {
  width: 150px;
  height: 150px;
  top: 20px;
  right: 20px;
  animation-delay: 0s;
}

.circle-2 {
  width: 100px;
  height: 100px;
  bottom: 40px;
  left: 40px;
  animation-delay: 2s;
}

.circle-3 {
  width: 80px;
  height: 80px;
  bottom: 30%;
  right: 30%;
  animation-delay: 5s;
}

@keyframes floatShapes {
  0%, 100% {
    transform: translate(0, 0) scale(1);
  }
  25% {
    transform: translate(-15px, 15px) scale(1.05);
  }
  50% {
    transform: translate(10px, 20px) scale(0.95);
  }
  75% {
    transform: translate(15px, -15px) scale(1.03);
  }
}

/* 右侧表单区域 */
.login-form {
  flex: 1;
  padding: 60px 50px 80px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  position: relative;
  z-index: 1;
  gap: 28px;
}

.login-title {
  font-size: 2.2rem;
  margin-bottom: 20px;
  color: #333;
  text-align: center;
  font-weight: 700;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  position: relative;
}

.login-title::after {
  content: '';
  position: absolute;
  bottom: -10px;
  left: 50%;
  transform: translateX(-50%);
  width: 60px;
  height: 4px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 2px;
}
.error-alert {
  margin-bottom: 15px;
  border-radius: 12px;
  overflow: hidden;
  animation: shake 0.5s ease-in-out;
}

@keyframes shake {
  0%, 100% { transform: translateX(0); }
  10%, 30%, 50%, 70%, 90% { transform: translateX(-5px); }
  20%, 40%, 60%, 80% { transform: translateX(5px); }
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.form-group label {
  display: block;
  margin-bottom: 8px;
  font-weight: 600;
  color: #555;
  font-size: 0.95rem;
}

/* Element Plus Input 样式覆盖 */
:deep(.el-input__wrapper) {
  border-radius: 12px;
  border: 2px solid #e0e0e0;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  overflow: hidden;
  background: white;
}

:deep(.el-input__wrapper):hover {
  border-color: #667eea;
  box-shadow: 0 0 0 2px rgba(102, 126, 234, 0.08);
  background: #fafbff;
}

:deep(.el-input__wrapper.is-focus) {
  border-color: #667eea;
  box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.15);
  transform: translateY(-1px);
  background: white;
}

:deep(.el-input__inner) {
  font-size: 1rem;
  padding: 15px 18px;
  height: auto;
  line-height: 1.5;
  background: transparent;
  border: none;
}

:deep(.el-input__prefix-inner) {
  margin-right: 8px;
}

:deep(.el-input__prefix-inner .el-icon) {
  font-size: 18px;
  color: #999;
  transition: color 0.3s ease;
}

:deep(.el-input__wrapper.is-focus .el-icon) {
  color: #667eea;
  transform: scale(1.1);
  transition: all 0.3s ease;
}

.form-options {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 0.95rem;
  margin-bottom: 10px;
}

.remember-checkbox :deep(.el-checkbox__label) {
  color: #555;
  font-size: 0.95rem;
  transition: color 0.3s ease;
}

.remember-checkbox :deep(.el-checkbox__label:hover) {
  color: #667eea;
}

.forgot-password {
  color: #667eea;
  text-decoration: none;
  transition: all 0.3s ease;
  font-size: 0.95rem;
  position: relative;
  padding-bottom: 1px;
}

.forgot-password::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  width: 0;
  height: 1px;
  background: #667eea;
  transition: width 0.3s ease;
}

.forgot-password:hover {
  color: #764ba2;
}

.forgot-password:hover::after {
  width: 100%;
}

/* 登录按钮 */
.login-button {
  width: 100%;
  padding: 25px 14px;
  font-size: 1.1rem;
  font-weight: 600;
  border-radius: 12px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border: none;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  background-size: 200% auto;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  position: relative;
  overflow: hidden;
}

.login-button::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.2), transparent);
  transition: left 0.5s ease;
}

.login-button:hover::before {
  left: 100%;
}

.login-button:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 12px 20px rgba(102, 126, 234, 0.45);
  background-position: right center;
}

.login-button:active:not(:disabled) {
  transform: translateY(0);
  box-shadow: 0 6px 12px rgba(102, 126, 234, 0.3);
}

.login-button:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}

/* 测试账号提示 */
.simple-test-accounts {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 16px;
  text-align: center;
}

.test-account-title {
  font-weight: 600;
  color: #333;
  margin-bottom: 12px;
  font-size: 1rem;
}

.test-account-item {
  margin-bottom: 8px;
  font-size: 0.95rem;
  color: #666;
}

.test-account-item:last-child {
  margin-bottom: 0;
}

.test-account-item code {
  background: #e2e8f0;
  padding: 2px 6px;
  border-radius: 4px;
  font-family: 'Monaco', 'Menlo', monospace;
  color: #667eea;
  font-weight: 500;
  font-size: 0.9rem;
}

/* 底部版权 */
.login-footer {
  text-align: center;
  color: white;
  padding: 25px 20px;
  font-size: 0.9rem;
  opacity: 0.8;
  position: relative;
  z-index: 1;
}

.login-footer p {
  margin: 0;
}

/* 响应式设计优化 */
@media (max-width: 1600px) {
  .login-wrapper {
    max-width: 1000px;
  }
  
  .logo-section,
  .login-form {
    padding: 60px 50px;
  }
}

@media (max-width: 992px) {
  .login-wrapper {
    max-width: 850px;
  }
  
  .system-title {
    font-size: 2.2rem;
  }
  
  .login-title {
    font-size: 2rem;
  }
  
  .login-form {
    padding: 50px 40px;
  }
}

@media (max-width: 768px) {
  .login-container {
    padding: 16px;
  }
  
  .login-wrapper {
    border-radius: 20px;
  }
  
  .logo-section {
    padding: 40px 30px;
    text-align: center;
    border-radius: 20px 20px 0 0;
  }
  
  .logo-icon {
    width: 80px;
    height: 80px;
    margin: 0 auto 24px;
  }
  
  .icon-large {
    font-size: 36px;
  }
  
  .system-subtitle {
    max-width: 100%;
    margin: 0 auto;
  }
  
  .login-form {
    padding: 40px 30px;
    gap: 24px;
  }
  
  .form-options {
    flex-direction: column;
    align-items: flex-start;
    gap: 12px;
  }
  
  .forgot-password {
    align-self: flex-end;
  }
  
  .login-title::after {
    width: 40px;
    height: 3px;
    bottom: -8px;
  }
}

@media (max-width: 480px) {
  .system-title {
    font-size: 2rem;
  }
  
  .login-title {
    font-size: 1.6rem;
  }
  
  .logo-section,
  .login-form {
    padding: 30px 20px;
  }
  
  .account-details {
    flex-direction: column;
  }
}

/* 平滑动画效果 */
.login-wrapper,
.logo-icon,
.login-button,
.form-input {
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

/* 加载状态优化 */
:deep(.el-loading-spinner) {
  transform: scale(0.9);
}

/* 聚焦样式 */
*:focus {
  outline: none;
}

/* 平滑滚动 */
html {
  scroll-behavior: smooth;
}

/* 防止点击抖动 */
.login-button,
.forgot-password {
  -webkit-tap-highlight-color: transparent;
}

/* 增强输入体验 */
:deep(.el-input__inner)::placeholder {
  color: #bbb;
  font-size: 0.95rem;
  transition: color 0.3s ease;
}

:deep(.el-input__wrapper:hover .el-input__inner::placeholder) {
  color: #999;
}
</style>