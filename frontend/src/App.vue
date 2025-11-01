<template>
  <div class="app-container">
    <!-- 根据登录状态渲染不同布局 -->
    <template v-if="isLoggedIn">
      <!-- 已登录状态：直接显示路由视图（ChatPage），不包含额外的顶部导航 -->
      <!-- ChatPage组件已包含完整的侧边栏和顶部用户菜单 -->
      <router-view />
    </template>
    
    <!-- 未登录状态：显示登录相关页面 -->
    <template v-else>
      <router-view />
    </template>
  </div>
</template>

<script>
import { computed, onMounted } from 'vue'
import { useStore } from 'vuex'
import { useRouter } from 'vue-router'

export default {
  name: 'App',
  setup() {
    const store = useStore()
    const router = useRouter()
    
    // 计算属性
    const isLoggedIn = computed(() => store.state.isLoggedIn)
    
    // 检查本地存储中的登录状态
    onMounted(async () => {
      try {
        // 已登录用户直接跳转到聊天页面
        // checkAuth已在main.js中调用，避免重复调用导致接口调用两次
        if (isLoggedIn.value && (router.currentRoute.value.path === '/' || router.currentRoute.value.path === '/login')) {
          // 延迟执行路由跳转，避免与路由守卫冲突
          setTimeout(() => {
            router.push('/chat')
          }, 50)
        }
      } catch (error) {
        console.error('页面初始化失败:', error)
        // 即使失败也不清除认证信息，避免意外退出登录
      }
    })
    
    // 清除认证数据的辅助函数
    const clearAuthData = () => {
      // 清除store中的用户状态，使用专门的clearUser mutation
      store.commit('clearUser')
      
      // 已在clearUser mutation中处理了存储清除，这里无需重复操作
    }
    
    return {
      isLoggedIn
    }
  }
}
</script>

<style>
/* 全局样式重置 */
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

html, body {
  height: 100%;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen',
    'Ubuntu', 'Cantarell', 'Fira Sans', 'Droid Sans', 'Helvetica Neue',
    sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  background-color: #f5f5f5;
  overflow: hidden;
}

#app {
  height: 100vh;
  width: 100vw;
  overflow: hidden;
}

.app-container {
  height: 100vh;
  width: 100vw;
  overflow: hidden;
}

/* 滚动条样式优化 */
::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}

::-webkit-scrollbar-track {
  background: #f1f1f1;
  border-radius: 3px;
}

::-webkit-scrollbar-thumb {
  background: #c1c1c1;
  border-radius: 3px;
  transition: background 0.3s;
}

::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}

/* 通用动画效果 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

/* 防止内容超出容器 */
.router-view-container {
  height: 100%;
  width: 100%;
  overflow: hidden;
}

/* 确保Element Plus组件样式正确应用 */
.el-message {
  min-width: 280px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  border-radius: 8px;
}

.el-notification {
  border-radius: 8px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
}

/* 确保模态框样式正确 */
.el-dialog {
  border-radius: 12px;
  overflow: hidden;
}

.el-dialog__header {
  background: #f8fafc;
  border-bottom: 1px solid #e2e8f0;
}

/* 确保按钮样式统一 */
.el-button {
  border-radius: 6px;
  transition: all 0.3s ease;
}

/* 响应式设计基础 */
@media (max-width: 768px) {
  html, body {
    font-size: 14px;
  }
}
</style>