import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import store from './store'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import './assets/main.css'

// 创建Vue应用实例
const app = createApp(App)

// 注册插件
app.use(router)
app.use(store)
app.use(ElementPlus)

// 全局挂载store，便于在模板中访问
app.config.globalProperties.$store = store

// 全局错误处理
app.config.errorHandler = (err, instance, info) => {
  console.error('全局错误:', err)
  console.error('组件实例:', instance)
  console.error('错误信息:', info)
}

// 挂载应用
app.mount('#app')

// 初始化应用
store.dispatch('checkAuth')
store.dispatch('initSettings')