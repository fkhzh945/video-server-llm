<template>
  <div class="video-player-container">
    <div class="video-wrapper" :class="{ 'video-loading': loading }">
      <div v-if="loading" class="loading-overlay">
        <div class="el-loading-spinner">
          <svg viewBox="25 25 50 50" class="circular">
            <circle cx="50" cy="50" r="20" fill="none" class="path"></circle>
          </svg>
        </div>
        <p class="loading-text">{{ loadingText || '正在加载视频流...' }}</p>
      </div>
      
      <div v-if="error" class="error-overlay">
        <el-icon class="error-icon"><CircleCloseFilled /></el-icon>
        <p class="error-text">{{ errorMessage || '视频加载失败' }}</p>
        <el-button type="primary" size="small" @click="handleRetry">重试</el-button>
      </div>
      
      <video 
        v-show="!error && !loading"
        ref="videoRef"
        :src="videoUrl"
        :poster="poster"
        controls
        autoplay
        muted
        playsinline
        @play="handlePlay"
        @pause="handlePause"
        @error="handleVideoError"
        @loadedmetadata="handleMetadataLoaded"
        class="video-element"
      >
        您的浏览器不支持HTML5视频播放。
      </video>
      
      <!-- RTSP流特殊处理 (使用HLS方式播放) -->
      <div v-if="isRtspStream && !error && !loading" class="rtsp-info">
        <div class="stream-info">
          <el-icon><InfoFilled /></el-icon>
          <span>RTSP流已转换为HLS格式播放</span>
        </div>
      </div>
    </div>
    
    <div class="video-controls">
      <div class="control-group">
        <el-button 
          size="small" 
          @click="toggleMute"
          :icon="isMuted ? 'VideoPause' : 'VideoPlay'"
          circle
          :title="isMuted ? '取消静音' : '静音'"
        />
        
        <el-button 
          size="small" 
          @click="toggleFullscreen"
          :icon="isFullscreen ? 'SwitchButton' : 'Expand'"
          circle
          :title="isFullscreen ? '退出全屏' : '全屏播放'"
        />
        
        <el-button 
          size="small" 
          @click="handleRefresh"
          icon="Refresh"
          circle
          title="刷新视频流"
        />
      </div>
      
      <div class="video-info">
        <div class="resolution-info">
          <span>{{ resolutionText }}</span>
        </div>
        <div class="status-info" :class="statusClass">
          <span>{{ statusText }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { CircleCloseFilled, InfoFilled, VideoPlay, VideoPause, Expand, SwitchButton, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

export default {
  name: 'VideoPlayer',
  components: {
    CircleCloseFilled,
    InfoFilled,
    VideoPlay,
    VideoPause,
    Expand,
    SwitchButton,
    Refresh
  },
  props: {
    src: {
      type: String,
      required: true
    },
    poster: {
      type: String,
      default: ''
    },
    autoPlay: {
      type: Boolean,
      default: true
    },
    muted: {
      type: Boolean,
      default: true
    }
  },
  emits: ['play', 'pause', 'error', 'loaded', 'fullscreen-change'],
  setup(props, { emit }) {
    const videoRef = ref(null)
    const loading = ref(true)
    const error = ref(false)
    const errorMessage = ref('')
    const isMuted = ref(props.muted)
    const isFullscreen = ref(false)
    const resolutionText = ref('--x--')
    const statusText = ref('准备中')
    const statusClass = ref('status-waiting')
    const streamKey = ref(Date.now()) // 用于强制刷新视频
    
    // 判断是否为RTSP流
    const isRtspStream = computed(() => {
      return props.src && props.src.toLowerCase().startsWith('rtsp://')
    })
    
    // 处理视频URL，将RTSP转为HLS
    const videoUrl = computed(() => {
      if (!props.src) return ''
      
      if (isRtspStream.value) {
        // 将RTSP流转换为HLS格式进行播放
        // 这里假设后端或流媒体服务器提供了转换服务
        // 实际项目中需要根据具体的流媒体服务器配置进行调整
        const encodedRtsp = encodeURIComponent(props.src)
        return `${import.meta.env.VITE_RTSP_STREAM_URL || 'http://localhost:8080/stream'}?url=${encodedRtsp}&key=${streamKey.value}`
      }
      
      return props.src
    })
    
    const handlePlay = () => {
      statusText.value = '播放中'
      statusClass.value = 'status-playing'
      emit('play')
    }
    
    const handlePause = () => {
      statusText.value = '已暂停'
      statusClass.value = 'status-paused'
      emit('pause')
    }
    
    const handleVideoError = (e) => {
      console.error('视频播放错误:', e)
      loading.value = false
      error.value = true
      statusText.value = '播放错误'
      statusClass.value = 'status-error'
      
      // 根据错误类型设置提示信息
      switch (e.target.error.code) {
        case e.target.error.MEDIA_ERR_ABORTED:
          errorMessage.value = '视频加载被用户中止'
          break
        case e.target.error.MEDIA_ERR_NETWORK:
          errorMessage.value = '网络错误导致视频加载失败'
          break
        case e.target.error.MEDIA_ERR_DECODE:
          errorMessage.value = '视频解码失败'
          break
        case e.target.error.MEDIA_ERR_SRC_NOT_SUPPORTED:
          errorMessage.value = '视频格式不支持'
          break
        default:
          errorMessage.value = '视频播放失败，请检查网络或设备'
      }
      
      emit('error', e.target.error)
    }
    
    const handleMetadataLoaded = () => {
      loading.value = false
      error.value = false
      
      if (videoRef.value) {
        const { videoWidth, videoHeight } = videoRef.value
        resolutionText.value = `${videoWidth}x${videoHeight}`
      }
      
      statusText.value = '准备就绪'
      statusClass.value = 'status-ready'
      emit('loaded')
    }
    
    const toggleMute = () => {
      if (videoRef.value) {
        videoRef.value.muted = !isMuted.value
        isMuted.value = videoRef.value.muted
      }
    }
    
    const toggleFullscreen = () => {
      const videoWrapper = videoRef.value?.parentElement
      
      if (!document.fullscreenElement) {
        if (videoWrapper?.requestFullscreen) {
          videoWrapper.requestFullscreen()
        } else if (videoWrapper?.webkitRequestFullscreen) {
          videoWrapper.webkitRequestFullscreen()
        } else if (videoWrapper?.msRequestFullscreen) {
          videoWrapper.msRequestFullscreen()
        }
      } else {
        if (document.exitFullscreen) {
          document.exitFullscreen()
        } else if (document.webkitExitFullscreen) {
          document.webkitExitFullscreen()
        } else if (document.msExitFullscreen) {
          document.msExitFullscreen()
        }
      }
    }
    
    const handleRefresh = () => {
      loading.value = true
      error.value = false
      streamKey.value = Date.now() // 强制刷新视频
      
      if (videoRef.value) {
        videoRef.value.load()
      }
      
      ElMessage.success('正在刷新视频流...')
    }
    
    const handleRetry = () => {
      handleRefresh()
    }
    
    const handleFullscreenChange = () => {
      isFullscreen.value = !!document.fullscreenElement
      emit('fullscreen-change', isFullscreen.value)
    }
    
    // 监听静音状态变化
    watch(() => props.muted, (newValue) => {
      isMuted.value = newValue
      if (videoRef.value) {
        videoRef.value.muted = newValue
      }
    })
    
    // 监听自动播放状态变化
    watch(() => props.autoPlay, (newValue) => {
      if (videoRef.value && !loading.value && !error.value) {
        if (newValue && videoRef.value.paused) {
          videoRef.value.play().catch(err => {
            console.warn('自动播放失败:', err)
          })
        } else if (!newValue && !videoRef.value.paused) {
          videoRef.value.pause()
        }
      }
    })
    
    onMounted(() => {
      document.addEventListener('fullscreenchange', handleFullscreenChange)
      document.addEventListener('webkitfullscreenchange', handleFullscreenChange)
      document.addEventListener('MSFullscreenChange', handleFullscreenChange)
      
      // 初始化视频设置
      if (videoRef.value) {
        videoRef.value.muted = isMuted.value
        
        if (props.autoPlay) {
          videoRef.value.play().catch(err => {
            console.warn('自动播放失败:', err)
            // 自动播放失败时，不显示错误，保持加载状态
          })
        }
      }
    })
    
    onUnmounted(() => {
      document.removeEventListener('fullscreenchange', handleFullscreenChange)
      document.removeEventListener('webkitfullscreenchange', handleFullscreenChange)
      document.removeEventListener('MSFullscreenChange', handleFullscreenChange)
      
      // 清理资源
      if (videoRef.value) {
        videoRef.value.pause()
        videoRef.value.src = ''
        videoRef.value.load()
      }
    })
    
    return {
      videoRef,
      loading,
      error,
      errorMessage,
      videoUrl,
      isMuted,
      isFullscreen,
      isRtspStream,
      resolutionText,
      statusText,
      statusClass,
      handlePlay,
      handlePause,
      handleVideoError,
      handleMetadataLoaded,
      toggleMute,
      toggleFullscreen,
      handleRefresh,
      handleRetry
    }
  }
}
</script>

<style scoped>
.video-player-container {
  background: #000;
  border-radius: 8px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  height: 100%;
}

.video-wrapper {
  position: relative;
  flex: 1;
  background: #000;
  min-height: 0;
}

.video-element {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.video-loading .video-element {
  visibility: hidden;
}

.loading-overlay,
.error-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  background: rgba(0, 0, 0, 0.7);
  color: #fff;
}

.loading-text,
.error-text {
  margin-top: 16px;
  font-size: 14px;
}

.error-icon {
  font-size: 48px;
  color: #f56c6c;
  margin-bottom: 16px;
}

.error-overlay .el-button {
  margin-top: 16px;
}

.rtsp-info {
  position: absolute;
  bottom: 10px;
  right: 10px;
  z-index: 10;
}

.stream-info {
  background: rgba(0, 0, 0, 0.6);
  color: #fff;
  padding: 6px 12px;
  border-radius: 4px;
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.video-controls {
  background: #1a1a1a;
  padding: 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-top: 1px solid #333;
}

.control-group {
  display: flex;
  gap: 8px;
}

.video-info {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}

.resolution-info,
.status-info {
  font-size: 12px;
  color: #999;
}

.status-playing {
  color: #67c23a;
}

.status-paused {
  color: #e6a23c;
}

.status-error {
  color: #f56c6c;
}

.status-waiting {
  color: #909399;
}

.status-ready {
  color: #409eff;
}

/* 全屏状态下的样式调整 */
.video-wrapper:fullscreen {
  background: #000;
  display: flex;
  justify-content: center;
  align-items: center;
}

.video-wrapper:fullscreen .video-element {
  max-width: 100%;
  max-height: 100%;
}

@media (max-width: 768px) {
  .video-controls {
    padding: 8px;
    flex-direction: column;
    gap: 8px;
  }
  
  .video-info {
    align-items: center;
  }
  
  .rtsp-info {
    position: static;
    margin: 8px;
    text-align: center;
  }
}
</style>