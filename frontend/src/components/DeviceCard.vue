<template>
  <div class="device-card">
    <div class="device-header">
      <h3 class="device-name">{{ device.name }}</h3>
      <div class="device-status" :class="deviceStatusClass">
        <div class="status-dot"></div>
        <span>{{ deviceStatusText }}</span>
      </div>
    </div>
    
    <div class="device-info">
      <div class="info-item">
        <span class="label">设备ID：</span>
        <span class="value">{{ device.id }}</span>
      </div>
      <div class="info-item">
        <span class="label">位置：</span>
        <span class="value">{{ device.location || '未知' }}</span>
      </div>
      <div class="info-item">
        <span class="label">类型：</span>
        <span class="value">{{ device.type || '摄像头' }}</span>
      </div>
      <div class="info-item" v-if="device.last_online">
        <span class="label">最后在线：</span>
        <span class="value">{{ formatTime(device.last_online) }}</span>
      </div>
    </div>
    
    <div class="device-actions">
      <el-button 
        type="primary" 
        size="small" 
        @click="handleLiveView"
        :disabled="!isDeviceOnline"
      >
        <el-icon><VideoCamera /></el-icon> 实时预览
      </el-button>
      <el-button 
        type="success" 
        size="small" 
        @click="handlePlayback"
        :disabled="!isDeviceOnline"
      >
        <el-icon><Timer /></el-icon> 录像回放
      </el-button>
    </div>
  </div>
</template>

<script>
import { VideoCamera, Timer } from '@element-plus/icons-vue'
import { formatTime } from '../services/apiService'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

export default {
  name: 'DeviceCard',
  components: {
    VideoCamera,
    Timer
  },
  props: {
    device: {
      type: Object,
      required: true,
      default: () => ({
        id: '',
        name: '',
        status: 'offline',
        location: '',
        type: '摄像头',
        last_online: null
      })
    }
  },
  setup(props) {
    const router = useRouter()
    
    const handleLiveView = () => {
      if (!props.device.status || props.device.status !== 'online') {
        ElMessage.warning('设备离线，无法进行实时预览')
        return
      }
      
      router.push({
        path: `/live-view/${props.device.id}`,
        query: { deviceName: props.device.name }
      })
    }
    
    const handlePlayback = () => {
      if (!props.device.status || props.device.status !== 'online') {
        ElMessage.warning('设备离线，无法进行录像回放')
        return
      }
      
      router.push({
        path: `/playback-view/${props.device.id}`,
        query: { deviceName: props.device.name }
      })
    }
    
    return {
      router,
      handleLiveView,
      handlePlayback,
      formatTime
    }
  },
  computed: {
    isDeviceOnline() {
      return this.device.status && this.device.status === 'online'
    },
    deviceStatusClass() {
      return {
        'status-online': this.isDeviceOnline,
        'status-offline': !this.isDeviceOnline
      }
    },
    deviceStatusText() {
      return this.isDeviceOnline ? '在线' : '离线'
    }
  }
}
</script>

<style scoped>
.device-card {
  background: #ffffff;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  transition: all 0.3s ease;
  border: 1px solid #ebeef5;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.device-card:hover {
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
  transform: translateY(-2px);
}

.device-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.device-name {
  font-size: 18px;
  font-weight: 600;
  color: #333;
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}

.device-status {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 12px;
  font-size: 12px;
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
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: currentColor;
}

.device-info {
  flex: 1;
  margin-bottom: 16px;
}

.info-item {
  display: flex;
  margin-bottom: 8px;
  font-size: 14px;
  line-height: 1.5;
}

.info-item:last-child {
  margin-bottom: 0;
}

.label {
  color: #909399;
  margin-right: 8px;
  width: 60px;
  flex-shrink: 0;
}

.value {
  color: #606266;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.device-actions {
  display: flex;
  gap: 10px;
  margin-top: auto;
}

.device-actions .el-button {
  flex: 1;
}

@media (max-width: 768px) {
  .device-card {
    padding: 16px;
  }
  
  .device-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
  }
  
  .device-name {
    font-size: 16px;
  }
  
  .info-item {
    flex-direction: column;
    margin-bottom: 10px;
  }
  
  .label {
    width: auto;
    margin-bottom: 2px;
  }
  
  .device-actions {
    flex-direction: column;
  }
}
</style>