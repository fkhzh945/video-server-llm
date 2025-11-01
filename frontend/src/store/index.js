import { createStore } from 'vuex';
import { authService } from '../services/apiService';

// Export useStore to be used in components
export { useStore } from 'vuex';

// Create and export the store instance
const store = createStore({
  state: {
    // 用户认证状态
    isLoggedIn: false,
    user: null,
    token: null,
    
    // UI状态
    loading: false,
    error: null,
    
    // 系统配置
    settings: {
      theme: 'light'
    }
  },
  
  mutations: {
    // 用户认证相关mutations
    setUser(state, { user, token }) {
      // 只有当用户信息或token真正变化时才更新状态
      const newIsLoggedIn = !!user && !!token;
      const userChanged = JSON.stringify(state.user) !== JSON.stringify(user);
      const tokenChanged = state.token !== token;
      
      if (userChanged || tokenChanged || state.isLoggedIn !== newIsLoggedIn) {
        state.user = user;
        state.token = token;
        state.isLoggedIn = newIsLoggedIn;
      }
    },
    
    clearUser(state) {
      state.user = null;
      state.token = null;
      state.isLoggedIn = false;
      // 清除存储中的token
      localStorage.removeItem('userToken');
      localStorage.removeItem('userInfo');
      sessionStorage.removeItem('userToken');
      sessionStorage.removeItem('userInfo');
    },
    
    // UI状态相关mutations
    setLoading(state, isLoading) {
      state.loading = isLoading;
    },
    
    setError(state, error) {
      state.error = error;
    },
    
    clearError(state) {
      state.error = null;
    },
    
    // 系统配置相关mutations
    setSettings(state, settings) {
      state.settings = { ...state.settings, ...settings };
      // 保存设置到本地存储
      localStorage.setItem('appSettings', JSON.stringify(state.settings));
    }
  },
  
  actions: {
    // 用户认证相关actions
    async login({ commit }, credentials) {
      commit('setLoading', true);
      commit('clearError');
      
      try {
        const response = await authService.login(credentials);
        commit('setUser', {
          user: response.user,
          token: response.access_token
        });
        return response;
      } catch (error) {
        commit('setError', error.response?.data?.detail || '登录失败');
        throw error;
      } finally {
        commit('setLoading', false);
      }
    },
    
    async logout({ commit }) {
      console.log('开始执行登出操作');
      commit('setLoading', true);
      
      try {
        console.log('正在调用authService.logout()');
        await authService.logout();
        console.log('authService.logout()调用成功');
      } catch (error) {
        console.error('Logout error:', error);
      } finally {
        console.log('执行清除用户信息操作');
        commit('clearUser');
        commit('setLoading', false);
        console.log('登出流程完成');
      }
    },
    
    // 初始化时检查本地存储的认证信息
    async checkAuth({ commit }) {
      // 优先检查localStorage（记住我）
      let token = localStorage.getItem('userToken');
      let userInfoStr = localStorage.getItem('userInfo');
      
      // 如果没有，检查sessionStorage
      if (!token) {
        token = sessionStorage.getItem('userToken');
        userInfoStr = sessionStorage.getItem('userInfo');
      }
      
      if (token && userInfoStr) {
        try {
          // 解析用户信息
          const userInfo = JSON.parse(userInfoStr);
          
          // 验证token是否有效
          const isValid = await authService.verifyToken(token);
          if (isValid) {
            commit('setUser', {
              user: userInfo,
              token
            });
            console.log('已恢复用户认证状态并验证token有效');
          } else {
            // token无效时清除认证信息
            console.warn('token验证失败，清除认证信息');
            commit('clearUser');
          }
        } catch (parseError) {
          console.error('解析用户信息失败:', parseError);
          commit('clearUser');
        }
      } else {
        console.log('未找到有效的认证信息');
      }
    },
    
    // 初始化应用设置
    initSettings({ commit }) {
      try {
        const savedSettings = localStorage.getItem('appSettings');
        if (savedSettings) {
          commit('setSettings', JSON.parse(savedSettings));
        }
      } catch (error) {
        console.error('Init settings error:', error);
      }
    }
  },
  
  getters: {
    // 用户认证相关getters
    isAuthenticated: state => state.isLoggedIn,
    currentUser: state => state.user,
    authToken: state => state.token,
    
    // UI状态相关getters
    isLoading: state => state.loading,
    hasError: state => !!state.error,
    errorMessage: state => state.error,
    
    // 系统配置相关getters
    theme: state => state.settings.theme
  }
});

export default store;