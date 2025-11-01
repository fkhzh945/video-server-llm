import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:5003', // 匹配uvicorn实际运行端口
        changeOrigin: true,
        logLevel: 'debug', // 添加调试日志
        // 不移除/api前缀，因为后端API路由包含/api
        rewrite: (path) => path
      }
    }
  }
})