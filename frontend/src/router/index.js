import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue'
import ChatPage from '../views/ChatPage.vue'
import NotFound from '../views/NotFound.vue'

// 创建路由
const router = createRouter({
  history: createWebHistory('/'),
  routes: [
    {
      path: '/',
      // 根路径重定向到登录页
      redirect: '/login'
    },
    {
      path: '/chat',
      name: 'chat',
      component: ChatPage,
      meta: {
        requiresAuth: true,
        title: '智能视频监控平台助手 - 对话'
      }
    },
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: {
        requiresAuth: false,
        title: '智能视频监控平台助手 - 登录'
      }
    },
    {
      path: '/404',
      name: 'not-found',
      component: NotFound,
      meta: {
        title: '页面不存在'
      }
    },
    // 未匹配的路由重定向到404页面
    {
      path: '/:pathMatch(.*)*',
      redirect: '/404'
    }
  ]
})

// 路由守卫，处理登录状态和页面标题
router.beforeEach((to, from, next) => {
  // 设置页面标题
  if (to.meta.title) {
    document.title = to.meta.title
  } else {
    document.title = '智能视频监控平台助手'
  }
  
  // 检查路由是否需要认证
  const requiresAuth = to.matched.some(record => record.meta.requiresAuth)
  
  // 检查登录状态，更严格的验证
  const isAuthenticated = () => {
    try {
      const token = localStorage.getItem('userToken') || sessionStorage.getItem('userToken')
      const userInfoStr = localStorage.getItem('userInfo') || sessionStorage.getItem('userInfo')
      // 只有当token和userInfo都存在且不为空时，才视为已认证
      return token && token.trim() && userInfoStr && userInfoStr.trim()
    } catch (error) {
      return false
    }
  }
  
  const authenticated = isAuthenticated()
    
  // 避免循环重定向
  if (requiresAuth && !authenticated) {
    // 未认证用户访问受保护路由，重定向到登录页
    if (to.path !== '/login') {
      next({
        path: '/login',
        query: { redirect: to.fullPath }
      })
    } else {
      // 已经在登录页，继续导航
      next()
    }
  } else if (to.path === '/login' && authenticated) {
    // 已认证用户尝试访问登录页，重定向到聊天页面
    // 避免从/chat重定向到/chat造成的循环
    if (from.path !== '/chat') {
      next('/chat')
    } else {
      next()
    }
  } else {
    // 正常导航
    next()
  }
})

export default router