<template>
  <div class="ui-resource-renderer">
    <!-- 设备列表渲染 -->
    <div v-if="uiResource.type === 'device_list'" class="device-list-container">
      <h4 class="resource-title">设备列表</h4>
      <div class="device-grid">
        <div 
          v-for="device in uiResource.data" 
          :key="device.id" 
          class="device-card"
        >
          <div class="device-header">
            <h5 class="device-name">{{ device.name || device.id }}</h5>
            <div class="device-status" :class="getDeviceStatusClass(device)">
              <div class="status-dot"></div>
              <span>{{ getDeviceStatusText(device) }}</span>
            </div>
          </div>
          
          <div class="device-info">
            <div class="info-item">
              <span class="label">设备ID：</span>
              <span class="value">{{ device.id }}</span>
            </div>
            <div class="info-item" v-if="device.location">
              <span class="label">位置：</span>
              <span class="value">{{ device.location }}</span>
            </div>
            <div class="info-item" v-if="device.type">
              <span class="label">类型：</span>
              <span class="value">{{ device.type }}</span>
            </div>
            <div class="info-item" v-if="device.last_online">
              <span class="label">最后在线：</span>
              <span class="value">{{ formatTime(device.last_online) }}</span>
            </div>
          </div>
          
          <div class="device-actions">
            <button 
              class="action-btn primary" 
              @click="handleLiveView(device)"
              :disabled="!isDeviceOnline(device)"
            >
              <span class="btn-icon">📹</span> 实时预览
            </button>
            <button 
              class="action-btn success" 
              @click="handlePlayback(device)"
              :disabled="!isDeviceOnline(device)"
            >
              <span class="btn-icon">⏯️</span> 录像回放
            </button>
          </div>
        </div>
      </div>
    </div>
    
    <!-- 原始HTML渲染 -->
    <div v-else-if="uiResource.type === 'rawHtml'" class="raw-html-container">
      <div v-html="uiResource.content"></div>
    </div>
    
    <!-- 文本内容渲染 -->
    <div v-else-if="uiResource.type === 'text'" class="text-container">
      <pre class="text-content">{{ uiResource.content }}</pre>
    </div>
    
    <!-- 默认渲染 -->
    <div v-else class="default-container">
      <div class="resource-info">
        <h4 class="resource-type">{{ uiResource.type || '未知类型' }}</h4>
        <p class="resource-content">{{ JSON.stringify(uiResource.content, null, 2) }}</p>
      </div>
    </div>
  </div>
</template>

<script>
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

export default {
  name: 'UIResourceRenderer',
  props: {
    uiResource: {
      type: Object,
      required: true,
      default: () => ({
        type: '',
        content: null,
        data: null
      })
    }
  },
  setup(props) {
    const router = useRouter()
    
    const formatTime = (timestamp) => {
      if (!timestamp) return '未知'
      try {
        const date = new Date(timestamp)
        return date.toLocaleString('zh-CN')
      } catch (error) {
        return timestamp
      }
    }
    
    const isDeviceOnline = (device) => {
      return device.status && device.status === 'online'
    }
    
    const getDeviceStatusClass = (device) => {
      return {
        'status-online': isDeviceOnline(device),
        'status-offline': !isDeviceOnline(device)
      }
    }
    
    const getDeviceStatusText = (device) => {
      return isDeviceOnline(device) ? '在线' : '离线'
    }
    
    const handleLiveView = (device) => {
      if (!isDeviceOnline(device)) {
        ElMessage.warning('设备离线，无法进行实时预览')
        return
      }
      
      router.push({
        path: `/live-view/${device.id}`,
        query: { deviceName: device.name || device.id }
      })
    }
    
    const handlePlayback = (device) => {
      if (!isDeviceOnline(device)) {
        ElMessage.warning('设备离线，无法进行录像回放')
        return
      }
      
      router.push({
        path: `/playback-view/${device.id}`,
        query: { deviceName: device.name || device.id }
      })
    }
    
    return {
      formatTime,
      isDeviceOnline,
      getDeviceStatusClass,
      getDeviceStatusText,
      handleLiveView,
      handlePlayback
    }
  }
}
</script>

<style scoped>
.ui-resource-renderer {
  width: 100%;
}

/* 设备列表样式 */
.device-list-container {
  padding: 16px;
}

.resource-title {
  margin: 0 0 16px 0;
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.device-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.device-card {
  background: white;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 16px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  transition: all 0.3s ease;
}

.device-card:hover {
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
  transform: translateY(-2px);
}

.device-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.device-name {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}

.device-status {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 8px;
  border-radius: 12px;
  font-size: 11px;
  font-weight: 500;
}

.status-online {
  background-color: #f0f9eb;
  color: #67c23a;
}

.status-offline {
  background-color: #fef0f0;
  color: #f56c6c;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: currentColor;
}

.device-info {
  margin-bottom: 12px;
}

.info-item {
  display: flex;
  margin-bottom: 6px;
  font-size: 12px;
  line-height: 1.4;
}

.info-item .label {
  color: #909399;
  min-width: 60px;
}

.info-item .value {
  color: #606266;
  flex: 1;
}

.device-actions {
  display: flex;
  gap: 8px;
}

.action-btn {
  flex: 1;
  padding: 6px 8px;
  border: 1px solid;
  border-radius: 4px;
  font-size: 11px;
  cursor: pointer;
  transition: all 0.3s;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
}

.action-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.action-btn.primary {
  background: white;
  color: #409eff;
  border-color: #409eff;
}

.action-btn.primary:hover:not(:disabled) {
  background: #409eff;
  color: white;
}

.action-btn.success {
  background: white;
  color: #67c23a;
  border-color: #67c23a;
}

.action-btn.success:hover:not(:disabled) {
  background: #67c23a;
  color: white;
}

.btn-icon {
  font-size: 12px;
}

/* 原始HTML容器样式 */
.raw-html-container {
  padding: 16px;
  background: white;
  border-radius: 8px;
  border: 1px solid #e0e0e0;
}

/* 文本容器样式 */
.text-container {
  padding: 16px;
  background: #f5f7fa;
  border-radius: 8px;
  border: 1px solid #e0e0e0;
}

.text-content {
  margin: 0;
  font-size: 14px;
  line-height: 1.6;
  color: #303133;
  white-space: pre-wrap;
  word-break: break-word;
}

/* 默认容器样式 */
.default-container {
  padding: 16px;
  background: #f5f7fa;
  border-radius: 8px;
  border: 1px solid #e0e0e0;
}

.resource-info {
  font-size: 14px;
  line-height: 1.6;
}

.resource-type {
  margin: 0 0 8px 0;
  color: #303133;
  font-weight: 600;
}

.resource-content {
  margin: 0;
  color: #606266;
  white-space: pre-wrap;
  word-break: break-word;
}

/* 深色模式支持 */
:global(.dark-mode) .device-card,
:global(.dark-mode) .raw-html-container,
:global(.dark-mode) .text-container,
:global(.dark-mode) .default-container {
  background: #2d2d2d;
  border-color: #404040;
}

:global(.dark-mode) .resource-title,
:global(.dark-mode) .device-name,
:global(.dark-mode) .resource-type {
  color: #e0e0e0;
}

:global(.dark-mode) .info-item .value,
:global(.dark-mode) .text-content,
:global(.dark-mode) .resource-content {
  color: #a0a0a0;
}

:global(.dark-mode) .info-item .label {
  color: #808080;
}
</style>