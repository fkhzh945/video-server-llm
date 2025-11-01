<template>
  <div class="chat-page">
    <!-- 左侧导航栏 -->
    <div class="sidebar" :class="{ 'sidebar-expanded': isSidebarExpanded }">
      <!-- 顶部Logo和标题 -->
      <div class="sidebar-header">
        <div class="logo-container">
          <el-icon class="logo-icon"><ChatRound /></el-icon>
          <span class="logo-text" v-if="isSidebarExpanded">智能助手</span>
        </div>
      </div>
      
      <!-- 中间功能区块 -->
      <div class="sidebar-menu">
        <!-- 上部分菜单组 -->
        <div class="menu-group menu-group-top">
          <!-- 功能菜单项 -->
          <div 
            class="menu-item function-item" 
            :class="{ active: activeFunction === 'chat' }"
            @click="activateFunction('chat')"
          >
            <el-icon><ChatLineSquare /></el-icon>
            <span v-if="isSidebarExpanded">对话功能</span>
          </div>
          <div 
            class="menu-item function-item" 
            onclick="alert('功能未实现')"
          >
            <el-icon><Avatar /></el-icon>
            <span v-if="isSidebarExpanded">智能体</span>
          </div>
        </div>
        
        <!-- 弹性占位元素，将下部分菜单推到底部 -->
        <div class="menu-spacer"></div>
        
        <!-- 下部分菜单组 -->
        <div class="menu-group menu-group-bottom">
          <div 
            class="menu-item function-item" 
            :class="{ active: activeFunction === 'help' }"
            @click="activateFunction('help')"
          >
            <el-icon><HelpFilled /></el-icon>
            <span v-if="isSidebarExpanded">使用帮助</span>
          </div>
          <div 
            class="menu-item function-item" 
            :class="{ active: activeFunction === 'feedback' }"
            @click="activateFunction('feedback')"
          >
            <el-icon><MessageIcon /></el-icon>
            <span v-if="isSidebarExpanded">意见反馈</span>
          </div>
        </div>
      </div>
      
      <!-- 底部用户功能 -->
      <div class="sidebar-footer">
        <el-dropdown @command="handleUserCommand" trigger="click">
          <div class="user-menu-wrapper" @click.stop>
            <div class="user-avatar">
              {{ username ? username.charAt(0).toUpperCase() : 'U' }}
            </div>
            <div class="user-info" v-if="isSidebarExpanded">
              <div class="username">{{ username }}</div>
              <div class="user-role">{{ userRole }}</div>
            </div>
            <el-icon class="dropdown-arrow"><CaretBottom /></el-icon>
          </div>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="settings">
                <el-icon><Setting /></el-icon>
                <span>设置</span>
              </el-dropdown-item>
              <el-dropdown-item command="clearCache">
                <el-icon><Delete /></el-icon>
                <span>清除缓存</span>
              </el-dropdown-item>
              <div class="dropdown-divider"></div>
              <el-dropdown-item command="logout" type="danger">
                <el-icon><SwitchButton /></el-icon>
                <span>退出登录</span>
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>
    
    <!-- 主容器 -->
    <div class="main-container">
    <!-- 对话历史侧边栏 - 仅在激活对话功能时显示 -->
    <div class="chat-history-sidebar" v-show="activeFunction === 'chat'" :class="{ 'sidebar-expanded': isSidebarExpanded }">
      <div class="history-sidebar-header">
        <h3 class="history-title" >对话历史</h3>
      </div>
      <div class="history-content-wrapper">
        <el-button 
          class="new-chat-btn" 
          type="primary" 
          plain 
          @click="newChat"
        >
          <el-icon><Plus /></el-icon>
          <span>新建对话</span>
        </el-button>
        
        <!-- 对话历史列表 -->
        <div class="chat-history-list">
          <div
            v-for="(history, index) in chatHistories"
            :key="history.id"
            :class="['history-item', { active: currentChatIndex === index }]"
            @click="loadChatHistory(index)"
          >
            <div class="history-content">
              <div class="history-title">{{ truncateText(history.title, 20) }}</div>
              <div class="history-time">{{ formatTime(history.timestamp) }}</div>
            </div>
            <div class="delete-action-wrapper">
              <el-dropdown trigger="click" @command="handleDeleteCommand(index)">
                <span class="delete-trigger">...</span>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="delete" type="danger">
                      <el-icon><Delete /></el-icon>
                      <span>删除对话</span>
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </div>
          <div v-if="chatHistories.length === 0" class="empty-history">
            <Document class="empty-icon" />
            <p>暂无对话历史</p>
          </div>
        </div>
      </div>
    </div>
    
    <!-- 主对话区域 -->
    <div class="main-content">
      <!-- 顶部控制栏 -->
      <div class="main-header">
        <div class="header-left">
          <el-button 
            type="text" 
            size="small" 
            @click="toggleSidebar"
            class="sidebar-toggle"
          >
            <el-icon><Menu /></el-icon>
          </el-button>
          <h2 class="current-title">
            {{ activeFunction === 'chat' ? (currentChatTitle || '新对话') : 
               activeFunction === 'help' ? '使用帮助' : '意见反馈' }}
          </h2>
        </div>
        <div class="header-right" v-if="activeFunction === 'chat'">
          <el-button type="text" size="small" @click="showHistoryToggle" title="历史对话">
            <el-icon><Clock /></el-icon>
          </el-button>
          <el-button type="text" size="small" @click="exportChat" title="导出对话">
            <el-icon><Download /></el-icon>
          </el-button>
        </div>
      </div>
      
      <!-- 对话功能内容 -->
      <div v-if="activeFunction === 'chat'">
        <!-- 对话消息区域 -->
        <div class="chat-messages" ref="chatMessagesRef">
          <!-- 欢迎信息 -->
          <div v-if="messages.length === 0" class="welcome-message">
            <div class="welcome-container">
              <div class="welcome-avatar">
                <el-icon><MessageIcon /></el-icon>
              </div>
              <h3>欢迎使用智能视频监控平台助手</h3>
              <p>我是您的智能助手，可以帮助您查询设备列表、设备详情、实时预览、录像回放等视频系统常用功能。</p>
              <div class="suggestion-tags">
                <el-tag 
                  v-for="(tag, index) in suggestionTags" 
                  :key="index" 
                  @click="handleSuggestion(tag)"
                  effect="plain"
                  class="suggestion-tag"
                >
                  {{ tag }}
                </el-tag>
              </div>
            </div>
          </div>
          
          <!-- 消息列表 -->
          <div 
            v-for="(message, index) in messages" 
            :key="index" 
            :class="['message-item', message.role]"
          >
            <div class="message-avatar">
              <!-- 用户消息使用用户图标 -->
              <el-icon v-if="message.role === 'user'" class="avatar-icon"><User /></el-icon>
              <!-- 助手消息使用机器人图标 -->
              <el-icon v-else class="avatar-icon"><ChatRound /></el-icon>
            </div>
            <div class="message-content">
              <!-- 文本内容 -->
              <div class="message-text" v-html="formatMessageContent(message.content)" v-if="message.content"></div>
              
              <!-- UI资源渲染 -->
              <div class="ui-resource-container" v-if="message.ui_resource">
                <UIResourceRenderer :ui-resource="message.ui_resource" />
              </div>
              
              <div class="message-actions">
                <span class="message-time">{{ formatTime(message.timestamp) }}</span>
                <div class="action-buttons">
                  <!-- 助手消息显示复制选项下拉菜单 -->
                  <el-dropdown 
                    v-if="message.role === 'assistant'" 
                    @command="handleCopyCommand(message.content, message.timestamp)"
                  >
                    <el-button 
                      type="text" 
                      size="small"
                      title="复制选项"
                    >
                      <el-icon><DocumentCopy /></el-icon>
                    </el-button>
                    <template #dropdown>
                      <el-dropdown-menu>
                        <el-dropdown-item command="copy">复制</el-dropdown-item>
                        <el-dropdown-item command="copyMarkdown">复制为Markdown格式</el-dropdown-item>
                      </el-dropdown-menu>
                    </template>
                  </el-dropdown>
                  <!-- 用户消息只显示简单的复制按钮 -->
                  <el-button 
                    v-else 
                    type="text" 
                    size="small"
                    title="复制"
                    @click="copyMessage(message.content)"
                  >
                    <el-icon><DocumentCopy /></el-icon>
                  </el-button>
                  <el-button 
                    type="text" 
                    size="small" 
                    @click="regenerateMessage(index)"
                    title="重新生成"
                    v-if="message.role === 'assistant'"
                  >
                    <el-icon><RefreshRight /></el-icon>
                  </el-button>
                </div>
              </div>
            </div>
          </div>
          
          <!-- 加载中状态 -->
          <div v-if="loading" class="loading-indicator">
            <div class="loading-content">
              <el-avatar :size="36" class="loading-avatar">
                <InfoFilled />
              </el-avatar>
              <div class="loading-text">
                <el-skeleton :rows="3" animated />
              </div>
            </div>
          </div>
        </div>
        
        <!-- 输入区域 -->
        <div class="chat-input">
          <el-input
            v-model="userQuery"
            type="textarea"
            :rows="2"
            placeholder="请输入您的指令..."
            resize="none"
            @keyup.enter.ctrl="sendMessage"
            @keyup.enter.exact="sendMessage"
            class="main-input"
          />
          <div class="input-bottom-section">
            <!-- 左侧工具按钮 -->
            <div class="input-tools">
              <el-button type="text" size="small" @click="attachFile" title="上传文件">
                <el-icon><Upload /></el-icon>
              </el-button>
              <el-button type="text" size="small" @click="attachImage" title="上传图片">
                <el-icon><Picture /></el-icon>
              </el-button>
              <el-button type="text" size="small" @click="clearChat" title="清空对话">
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
             <span style="color: #999; font-size: 13px; margin-left: auto; display: inline-block; line-height: 32px;">按 Enter 发送消息，Ctrl+Enter 换行</span>
            <!-- 右侧发送按钮 -->
            <el-button type="primary" @click="sendMessage" :loading="loading" class="send-button">
              发送
            </el-button>
          </div>
        </div>
      </div>
      
      <!-- 使用帮助内容 -->
      <div v-if="activeFunction === 'help'" class="help-content">
        <div class="help-container">
          <h3>智能视频监控平台助手使用指南</h3>
          
          <div class="help-section">
            <h4>基本功能</h4>
            <ul>
              <li><strong>设备查询：</strong>您可以询问"有哪些摄像头"、"查看所有设备"等，获取设备列表信息。</li>
              <li><strong>实时预览：</strong>您可以说"预览前门摄像头"、"查看客厅的实时画面"等，获取实时视频画面。</li>
              <li><strong>录像回放：</strong>您可以说"查看昨天下午3点的门口录像"、"回放客厅今天上午的监控"等，获取历史录像。</li>
              <li><strong>设备状态：</strong>您可以询问"哪些设备在线"、"检查设备状态"等，获取设备运行情况。</li>
            </ul>
          </div>
          
          <div class="help-section">
            <h4>常用指令示例</h4>
            <div class="command-examples">
              <el-tag 
                v-for="(example, index) in [
                  '显示所有设备列表',
                  '预览客厅摄像头',
                  '回放昨天的门口录像',
                  '检查设备状态',
                  '导出最近的对话',
                  '新建对话'
                ]" 
                :key="index" 
                @click="activateFunction('chat'); userQuery = example"
                effect="plain"
                class="example-tag"
              >
                {{ example }}
              </el-tag>
            </div>
          </div>
          
          <div class="help-section">
            <h4>注意事项</h4>
            <ul>
              <li>请确保您已正确登录系统，否则可能无法访问某些功能。</li>
              <li>录像回放功能可能受到存储策略的限制，只能查看最近一段时间的录像。</li>
              <li>如遇系统问题，请尝试刷新页面或联系管理员。</li>
            </ul>
          </div>
        </div>
      </div>
      
      <!-- 意见反馈内容 -->
      <div v-if="activeFunction === 'feedback'" class="feedback-content">
        <div class="feedback-container">
          <h3>意见反馈</h3>
          <p>感谢您使用智能视频监控平台助手！我们非常重视您的反馈，这将帮助我们不断改进产品。</p>
          
          <el-form label-width="100px" class="feedback-form">
            <el-form-item label="反馈类型">
              <el-radio-group v-model="feedbackType">
                <el-radio label="功能建议">功能建议</el-radio>
                <el-radio label="问题反馈">问题反馈</el-radio>
                <el-radio label="其他">其他</el-radio>
              </el-radio-group>
            </el-form-item>
            
            <el-form-item label="反馈内容">
              <el-input
                v-model="feedbackContent"
                type="textarea"
                :rows="5"
                placeholder="请详细描述您的建议或遇到的问题..."
              />
            </el-form-item>
            
            <el-form-item label="联系方式">
              <el-input
                v-model="feedbackContact"
                placeholder="请留下您的邮箱或手机号，方便我们联系您（选填）"
              />
            </el-form-item>
            
            <el-form-item>
              <el-button type="primary" @click="submitFeedback" :loading="submittingFeedback">
                {{ submittingFeedback ? '提交中...' : '提交反馈' }}
              </el-button>
              <el-button @click="resetFeedback">重置</el-button>
            </el-form-item>
          </el-form>
        </div>
      </div>
    </div>
    </div>
  </div>

  <!-- 设置对话框 -->
  <el-dialog
    v-model="showSettingsDialog"
    title="设置"
    width="400px"
    center
  >
    <el-form label-width="120px">
      <el-form-item label="自动滚动">
        <el-switch v-model="settings.autoScroll" />
      </el-form-item>
      <el-form-item label="深色模式">
        <el-switch v-model="settings.darkMode" @change="toggleDarkMode" />
      </el-form-item>
      <el-form-item label="通知提醒">
        <el-switch v-model="settings.notifications" />
      </el-form-item>
      <el-form-item label="最大历史记录数">
        <el-input-number
          v-model="settings.maxHistoryCount"
          :min="1"
          :max="100"
          :step="1"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <span class="dialog-footer">
        <el-button @click="showSettingsDialog = false">取消</el-button>
        <el-button type="primary" @click="saveSettings">保存设置</el-button>
      </span>
    </template>
  </el-dialog>
</template>

<script>
import { ref, computed, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { useStore } from 'vuex'
import { ElMessage, ElMessageBox } from 'element-plus'
import dayjs from 'dayjs'
import {
  Plus,
  Message as MessageIcon,
  Document,
  Delete,
  User,
  Setting,
  ChatRound,
  ChatLineRound,
  InfoFilled,
  SwitchButton,
  CaretBottom,
  Download,
  Menu,
  DocumentCopy,
  RefreshRight,
  Picture,
  Upload,
  Clock,
  CloseBold,
  ArrowRight,
  Loading,
  HelpFilled,
  ChatLineSquare,
  Avatar
} from '@element-plus/icons-vue'

import { llmService } from '../services/llmService'
import UIResourceRenderer from '../components/UIResourceRenderer.vue'

export default {
  name: 'ChatPage',
  components: {
    Plus,
    MessageIcon,
    Document,
    Delete,
    User,
    Setting,
    ChatRound,
    ChatLineRound,
    InfoFilled,
    SwitchButton,
    CaretBottom,
    Download,
    Menu,
    DocumentCopy,
    RefreshRight,
    Picture,
    Upload,
    Clock,
    CloseBold,
    ArrowRight,
    Loading,
    HelpFilled,
    ChatLineSquare,
    Avatar,
    UIResourceRenderer
  },
  setup() {
    const router = useRouter()
    const store = useStore()
    const chatMessagesRef = ref(null)
    const userQuery = ref('')
    const messages = ref([])
    const loading = ref(false)
    const toolResult = ref(null)
    const chatHistories = ref([])
    const currentChatIndex = ref(-1)
    const isSidebarExpanded = ref(true)
    const showChatHistory = ref(true)
    const showHelp = ref(false)
    const showFeedback = ref(false)
    const showAbout = ref(false)
    const showSidebar = ref(true)
    const isMobile = ref(false)
    const activeFunction = ref('chat') // 默认激活对话功能
    const showSettingsDialog = ref(false)
    

    
    // 反馈相关数据
    const feedbackType = ref('功能建议')
    const feedbackContent = ref('')
    const feedbackContact = ref('')
    const submittingFeedback = ref(false)
    
    // 设置选项
    const settings = ref({
      autoScroll: true,
      darkMode: false,
      notifications: true,
      maxHistoryCount: 20
      })
    
    // 使用导入的llmService单例
    
    // 计算属性
    const username = computed(() => store.state.user?.username || '用户')
    const userRole = computed(() => store.state.user?.role || '普通用户')
    const currentChatTitle = computed(() => {
      if (currentChatIndex.value >= 0 && chatHistories.value.length > currentChatIndex.value) {
        return truncateText(chatHistories.value[currentChatIndex.value].title, 30)
      }
      return ''
    })
    const suggestionTags = [
      '列出所有在线设备',
      '如何查询设备的详情',
      '如何查看设备实时画面',
      '查询设备历史录像',
      '如何使用系统系统'
    ]

    // 格式化时间
    const formatTime = (timestamp) => {
      if (!timestamp) return ''
      const messageTime = dayjs(timestamp)
      const today = dayjs().startOf('day')
      
      // 如果是当天的消息，显示时分秒
      if (messageTime.isSame(today, 'day')) {
        return messageTime.format('HH:mm:ss')
      } else {
        // 非当天消息显示完整格式：年月日 时分秒
        return messageTime.format('YYYY/MM/DD HH:mm:ss')
      }
    }
    
    // 截断文本
    const truncateText = (text, maxLength) => {
      if (!text) return ''
      return text.length > maxLength ? text.substring(0, maxLength) + '...' : text
    }
    
    // 解析Python字典格式字符串为JavaScript对象
    const parsePythonDict = (str) => {
      try {
        // 尝试从{'devices': 开始识别Python字典格式
        if (str.includes("{'devices':")) {
          // 尝试替换Python字典的单引号为双引号
          const jsonStr = str.replace(/'/g, '"')
          // 替换Python的True/False/None为JavaScript的true/false/null
          .replace(/\bTrue\b/g, 'true')
          .replace(/\bFalse\b/g, 'false')
          .replace(/\bNone\b/g, 'null')
          return JSON.parse(jsonStr)
        }
        return null
      } catch (e) {
        return null
      }
    }
    

    
    // 格式化参数显示
    const formatParams = (params) => {
      if (!params) return '{}'
      // 如果是数组，以列表形式展示
      if (Array.isArray(params)) {
        if (params.length === 0) return '[]'
        return `[<div class="array-items">${params.map(item => 
          `<div class="array-item">${typeof item === 'object' ? JSON.stringify(item) : item}</div>`
        ).join('')}</div>]`
      }
      // 如果是对象，保持JSON格式
      return JSON.stringify(params)
    }
    
    // 格式化消息内容
    const formatMessageContent = (content) => {
      // 如果内容是字符串，直接处理换行
      if (typeof content === 'string') {
        return content.replace(/\n/g, '<br>')
      }
      // 如果内容是对象，尝试解析为ui.example格式
      if (typeof content === 'object' && content !== null) {
        let result = ''
        // 处理response字段（不包含设备列表，设备列表已通过ui_resource处理）
        if (content.response) {
          result += `<div class="response-content">${content.response.replace(/\n/g, '<br>')}</div>`
        }
        return result
      }
      // 默认返回空字符串
      return ''
    }
        
    // 滚动到底部
    const scrollToBottom = () => {
      if (settings.value.autoScroll && chatMessagesRef.value) {
        // 移除延迟，直接滚动
        chatMessagesRef.value.scrollTop = chatMessagesRef.value.scrollHeight
      }
    }
    
    // 发送消息
    const sendMessage = async () => {
      if (!userQuery.value.trim()) {
        ElMessage.warning('请输入消息内容')
        return
      }

      // 保存用户查询内容到临时变量
      const queryContent = userQuery.value.trim()

      // 添加用户消息
      const userMessage = {
        role: 'user',
        content: queryContent,
        timestamp: new Date()
      }
      messages.value.push(userMessage)

      // 清空输入框
      userQuery.value = ''
      
      // 滚动到底部
      await nextTick()
      scrollToBottom()

      loading.value = true
      toolResult.value = null
      
      // 创建助手消息占位符
      const assistantMessage = {
        role: 'assistant',
        content: '', // 初始为空，将通过流式响应填充
        timestamp: new Date(),
        isStreaming: true
      }
      messages.value.push(assistantMessage)

      try {
        // 构建历史消息格式
        const historyMessages = messages.value.slice(0, -1).map(msg => ({
          role: msg.role,
          content: msg.content
        }))
        
        // 处理设备列表数据并转换为ui_resource格式
    const processDeviceList = (content) => {
      // 查找response中的Python字典格式设备列表
      if (typeof content === 'object' && content.response) {
        const lines = content.response.split('\n')
        for (let line of lines) {
          line = line.trim()
          const parsedData = parsePythonDict(line)
          if (parsedData && parsedData.devices && Array.isArray(parsedData.devices)) {
            // 转换为UIResourceRenderer所需的格式
            const deviceList = parsedData.devices.map(device => ({
              // 将device_id映射为id，因为UIResourceRenderer使用id字段
              id: device.device_id,
              name: device.name,
              status: device.status,
              location: device.location,
              type: device.type,
              last_online: device.last_online,
              // 保留原始设备数据
              ...device
            }))
            
            return {
              type: 'device_list',
              data: deviceList,
              total: parsedData.total // 保留总数信息
            }
          }
        }
      }
      return null
    }
    
    // 准备聊天选项，包括历史消息和会话ID
    const chatOptions = {
      history: historyMessages
    }
    
    // 如果是在历史对话中继续对话，添加conversation_id
    if (currentChatIndex.value !== -1 && chatHistories.value[currentChatIndex.value]) {
      // 现在使用正确的conversation_id
      chatOptions.conversation_id = chatHistories.value[currentChatIndex.value].id
      console.log('在历史对话中继续，传递会话ID:', chatOptions.conversation_id)
    }
    
    // 使用真实的LLM接口进行流式响应
    await llmService.chatStream(
      queryContent,
      chatOptions,
      (data) => {
        // 检查是否是完整的ui.example格式响应
        if (data.response && (data.tool_calls || data.ui_resource)) {
          // 完整格式响应，直接替换content
          assistantMessage.content = data;
          
          // 如果没有现成的ui_resource，尝试处理设备列表
          if (!data.ui_resource) {
            const deviceListResource = processDeviceList(data)
            if (deviceListResource) {
              assistantMessage.ui_resource = deviceListResource;
            }
          } else {
            assistantMessage.ui_resource = data.ui_resource;
          }
        } else {
          // 传统流式响应
          if (data.content) {
            // 如果content是字符串，追加内容
            if (typeof data.content === 'string') {
              if (typeof assistantMessage.content === 'string') {
                assistantMessage.content += data.content;
              } else {
                assistantMessage.content = data.content;
              }
            } 
            // 如果content是对象，直接替换
            else if (typeof data.content === 'object') {
              assistantMessage.content = data.content;
              
              // 尝试处理设备列表
              const deviceListResource = processDeviceList(data.content)
              if (deviceListResource) {
                assistantMessage.ui_resource = deviceListResource;
              }
            }
          }
          
          // 处理UI资源
          if (data.ui_resource) {
            assistantMessage.ui_resource = data.ui_resource;
          }
        }
        
        messages.value = [...messages.value]; // 触发Vue响应式更新
        nextTick().then(() => scrollToBottom());
      },
          () => {
            // 完成时的回调
            assistantMessage.isStreaming = false;
            // 更新助手消息的时间戳为响应完成的时间
            assistantMessage.timestamp = new Date();
            messages.value = [...messages.value]; // 触发Vue响应式更新
          },
          (error) => {
            // 出错时的回调
            throw error;
          }
        );
        
        // 保存对话历史
        if (currentChatIndex.value === -1) {
          // 注意：实际的会话ID将由后端在第一次响应时创建并返回
          // 这里创建的临时ID会在收到后端响应后更新
          const tempId = Date.now()
          const newHistory = {
            id: tempId, // 临时ID
            title: truncateText(userMessage.content, 50),
            timestamp: new Date(),
            messages: [...messages.value]
          }
          chatHistories.value.unshift(newHistory)
          currentChatIndex.value = 0
          // saveChatHistories() // 屏蔽本地保存，只使用后端会话
          console.log('新建对话，仅通过后端API管理会话，临时ID:', tempId)
          
          // 注意：在实际场景中，应该监听后端返回的会话ID并更新本地状态
        } else {
          chatHistories.value[currentChatIndex.value].messages = [...messages.value]
          chatHistories.value[currentChatIndex.value].timestamp = new Date()
          // saveChatHistories() // 屏蔽本地保存，只使用后端会话
          console.log('更新对话，仅通过后端API管理会话')
        }
      } catch (error) {
        console.error('发送消息失败:', error)
        
        // 根据错误类型显示不同的错误信息
        let errorMessage = '抱歉，服务器暂时无法响应。请检查网络连接或稍后再试。'
        
        if (error.response) {
          // 服务器返回了错误状态码
          if (error.response.status === 401) {
            errorMessage = '登录已过期，请重新登录'
          } else if (error.response.status === 500) {
            errorMessage = '服务器内部错误，请稍后再试'
          } else if (error.response.status === 404) {
            errorMessage = '接口不存在，请检查网络配置'
          }
        } else if (error.request) {
          // 请求已发送但没有收到响应
          errorMessage = '无法连接到服务器，请检查网络连接'
        }
        
        ElMessage.error(errorMessage)
        
        // 更新错误提示消息
        assistantMessage.content = errorMessage
        assistantMessage.isError = true
        assistantMessage.isStreaming = false
        
        // 触发Vue响应式更新
        messages.value = [...messages.value]
      } finally {
        loading.value = false
        await nextTick()
        scrollToBottom()
      }
    }
    
    // 通知相关函数
    const showNotification = (title, body) => {
      if ('Notification' in window && Notification.permission === 'granted') {
        new Notification(title, { body });
      }
    }
    
    const requestNotificationPermission = async () => {
      if ('Notification' in window) {
        if (Notification.permission !== 'granted' && Notification.permission !== 'denied') {
          await Notification.requestPermission();
        }
      }
    }
    
    // 流式响应实现（简化版本）
    const simulateStreamingResponse = async (query, history, assistantMessage) => {
      try {
        // 预设回复库
        const presetResponses = {
          'Introduction': {
            content: 'Hello! I am a video content analysis assistant. I can help you analyze video content, extract key information, and provide relevant answers. I support multiple video formats, and I can recognize video events, people, scenes, etc. What can I help you with?',
            delay: 20
          },
          'How to analyze video': {
            content: 'To analyze video, you can follow these steps: \n\n1. Click on the upper-left "Analyze video" button \n2. Input video URL or upload local video file \n3. Wait for video processing to complete (this may take some time, depending on video length) \n4. Video processing completed, you can ask questions about video content \n\nI will automatically extract video key information, including people, scenes, dialogs, etc., to answer your questions.',
            delay: 15
          },
          'Support which video formats': {
            content: 'Currently I support video formats including: \n\n- MP4 (.mp4)\n- AVI (.avi)\n- MOV (.mov)\n- WebM (.webm)\n- FLV (.flv)\n\nFor different video formats, processing time may vary. Larger video files or high resolution videos may require longer processing time. If you encounter format compatibility issues, try converting video to MP4 format, which is the most widely supported format.',
            delay: 18
          }
        };

        // 查找是否有匹配的预设回复
        const presetResponse = Object.entries(presetResponses).find(([keyword]) => 
          query.toLowerCase().includes(keyword.toLowerCase())
        );
        
        // 如果找到预设回复，则使用预设内容，否则使用默认回复
        let responseContent = presetResponse ? presetResponse[1].content : 
          'This is the response for your query. I am using a simulated stream response to show typing machine effect. In actual use, here will display the response from server.';
        
        // 设置打字速度
        const delay = presetResponse ? presetResponse[1].delay : 30;
        
        // 模拟打字机效果
        for (let i = 0; i < responseContent.length; i++) {
          assistantMessage.content += responseContent[i];
          messages.value = [...messages.value]; // 触发Vue响应式更新
          
          // 自动滚动到底部
          if (settings.value.autoScroll) {
            await nextTick();
            scrollToBottom();
          }
          
          // 等待一段时间模拟打字速度
          await new Promise(resolve => setTimeout(resolve, delay));
        }
        
        // 打字完成
        assistantMessage.isStreaming = false;
        messages.value = [...messages.value]; // 触发Vue响应式更新
        
      } catch (error) {
        console.error('流式响应出错:', error);
        assistantMessage.content = '抱歉，服务器暂时无法响应。请检查网络连接或稍后再试。';
        assistantMessage.isError = true;
        assistantMessage.isStreaming = false;
        messages.value = [...messages.value]; // 触发Vue响应式更新
      }
    }
    
    // 清空消息
    const clearMessages = () => {
      messages.value = []
    }
    
    // 新建对话
    const newChat = () => {
      currentChatIndex.value = -1
      clearMessages()
    }
    
    // 上传文件 - 重新实现以确保正确的作用域
    function attachFile() {
      return new Promise(async (resolve, reject) => {
        try {
          // 创建文件输入元素
          const input = document.createElement('input')
          input.type = 'file'
          input.multiple = false
          input.accept = '*'
          input.style.display = 'none'
          document.body.appendChild(input)
          
          // 使用Promise包装文件选择
          const filePromise = new Promise((resolveFile, rejectFile) => {
            input.onchange = (event) => {
              if (event.target.files && event.target.files[0]) {
                resolveFile(event.target.files[0])
              } else {
                rejectFile(new Error('未选择文件'))
              }
            }
            input.oncancel = () => rejectFile(new Error('取消选择'))
          })
          
          // 触发文件选择对话框
          input.click()
          const file = await filePromise
          
          // 显示上传中状态
          loading.value = true
          
          try {
            // 模拟文件上传（实际应该调用后端API）
            // const response = await llmService.uploadFile(file)
            
            // 模拟成功响应
            await new Promise(resolve => setTimeout(resolve, 1000))
            
            // 显示成功消息
            ElMessage.success('文件上传成功')
            
            // 添加文件信息到输入框
            userQuery.value += `\n文件已上传: ${file.name}`
            
            resolve({ success: true, file: file.name })
          } catch (error) {
            console.error('文件上传失败:', error)
            ElMessage.error('文件上传失败，请重试')
            reject(error)
          } finally {
            loading.value = false
            document.body.removeChild(input)
          }
        } catch (error) {
          console.error('打开文件选择器失败:', error)
          if (error.message !== '未选择文件' && error.message !== '取消选择') {
            ElMessage.error('操作失败，请重试')
          }
          reject(error)
        }
      })
    }
    
    // 上传图片 - 重新实现以确保正确的作用域
    async function attachImage() {
      try {
        // 创建图片输入元素
        const input = document.createElement('input')
        input.type = 'file'
        input.multiple = false
        input.accept = 'image/*'
        input.style.display = 'none'
        document.body.appendChild(input)
        
        // 使用Promise包装文件选择
        const filePromise = new Promise((resolveFile, rejectFile) => {
          input.onchange = (event) => {
            if (event.target.files && event.target.files[0]) {
              resolveFile(event.target.files[0])
            } else {
              rejectFile(new Error('未选择图片'))
            }
          }
          input.oncancel = () => rejectFile(new Error('取消选择'))
        })
        
        // 触发图片选择对话框
        input.click()
        const file = await filePromise
        
        // 显示上传中状态
        loading.value = true
        
        try {
          // 模拟图片上传（实际应该调用后端API）
          // const response = await llmService.uploadImage(file)
          
          // 模拟成功响应
          await new Promise(resolve => setTimeout(resolve, 1000))
          
          // 显示成功消息
          ElMessage.success('图片上传成功')
          
          // 添加图片信息到输入框
          userQuery.value += `\n图片已上传: ${file.name}`
          
          return { success: true, file: file.name }
        } catch (error) {
          console.error('图片上传失败:', error)
          ElMessage.error('图片上传失败，请重试')
          throw error
        } finally {
          loading.value = false
          document.body.removeChild(input)
        }
      } catch (error) {
        console.error('打开图片选择器失败:', error)
        if (error.message !== '未选择图片' && error.message !== '取消选择') {
          ElMessage.error('操作失败，请重试')
        }
        throw error
      }
    }
    
    // 清空对话 - 重新实现以确保正确的作用域
    async function clearChat() {
      try {
        const confirmResult = await ElMessageBox.confirm(
          '确定要清空当前对话吗？此操作不可恢复。',
          '确认清空',
          {
            confirmButtonText: '确定',
            cancelButtonText: '取消',
            type: 'warning',
            center: true
          }
        )
        
        if (confirmResult === 'confirm') {
          clearMessages()
          ElMessage.success('对话已清空')
          return { success: true }
        } else {
          return { success: false }
        }
      } catch (error) {
        // 用户取消操作不显示错误
        if (error !== 'cancel') {
          console.error('清空对话失败:', error)
          ElMessage.error('操作失败，请重试')
          throw error
        } else {
          return { success: false }
        }
      }
    }
    
    // 加载对话历史
    const loadChatHistory = async (index) => {
      if (index >= 0 && index < chatHistories.value.length) {
        currentChatIndex.value = index
        
        // 获取对应的会话历史记录
        const history = chatHistories.value[index]
        
        // 显示加载状态
        loading.value = true
        
        try {
          // 从后端API获取会话消息，现在使用conversation_id
          console.log('尝试加载会话消息，conversation_id:', history.id)
          const conversationData = await llmService.getChatMessages(history.id)
          
          // 检查是否成功获取到数据
          if (conversationData) {
            // 构建消息列表，根据后端返回的数据结构
            const formattedMessages = []
            
            // 判断返回的是数组还是单个对象
            if (Array.isArray(conversationData)) {
              console.log('加载到多条对话记录，记录数:', conversationData.length)
              // 处理数组情况 - 多条对话记录
              // 按创建时间排序，确保消息顺序正确
              conversationData.sort((a, b) => new Date(a.created_at || 0) - new Date(b.created_at || 0))
              
              conversationData.forEach(record => {
                // 为每条记录添加用户查询消息
                if (record.user_query) {
                  formattedMessages.push({
                    role: 'user',
                    content: record.user_query,
                    timestamp: new Date(record.created_at || Date.now()),
                    ui_resource: null
                  })
                }
                
                // 为每条记录添加LLM响应消息
                if (record.llm_response) {
                  formattedMessages.push({
                    role: 'assistant',
                    content: record.llm_response,
                    timestamp: new Date(record.created_at || Date.now()),
                    ui_resource: null
                  })
                }
              })
            } else {
              // 兼容处理单个记录的情况
              console.log('加载到单条对话记录')
              // 添加用户查询消息
              if (conversationData.user_query) {
                formattedMessages.push({
                  role: 'user',
                  content: conversationData.user_query,
                  timestamp: new Date(conversationData.created_at || Date.now()),
                  ui_resource: null
                })
              }
              
              // 添加LLM响应消息
              if (conversationData.llm_response) {
                formattedMessages.push({
                  role: 'assistant',
                  content: conversationData.llm_response,
                  timestamp: new Date(conversationData.created_at || Date.now()),
                  ui_resource: null
                })
              }
            }
            
            // 更新消息列表
            messages.value = formattedMessages
            
            // 更新本地聊天历史中的消息（可选，用于离线缓存）
            history.messages = [...formattedMessages]
            
            console.log('成功从后端加载会话消息，格式化后的消息数量:', formattedMessages.length)
          } else {
            // 如果没有获取到数据，抛出错误以便回退到本地缓存
            throw new Error('未获取到会话数据')
          }
        } catch (error) {
          console.error('加载会话消息失败:', error)
          
          // 移除本地缓存降级逻辑，即使出错也只使用空消息列表
          messages.value = []
          ElMessage.warning('无法从服务器加载会话消息')
        } finally {
          // 无论成功失败，都停止加载状态并滚动到底部
          loading.value = false
          await nextTick()
          scrollToBottom()
        }
      }
    }
    
    // 处理删除命令
    const handleDeleteCommand = async (index) => {
      // 调用现有的删除方法
      await deleteChatHistory(index);
    };

    // 删除对话历史
    const deleteChatHistory = async (index) => {
      ElMessageBox.confirm('确定要删除这条对话历史吗？', '删除确认', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })
        .then(async () => {
          try {
            // 获取要删除的对话历史记录
            const history = chatHistories.value[index]
            
            // 调用后端API删除对话历史
            if (history.id && !isNaN(history.id)) {
              await llmService.deleteChatHistory(history.id)
            }
            
            // 从本地状态中移除
            chatHistories.value.splice(index, 1)
            if (currentChatIndex.value === index) {
              currentChatIndex.value = -1
              clearMessages()
            } else if (currentChatIndex.value > index) {
              currentChatIndex.value--
            }
            // saveChatHistories() // 屏蔽本地保存，只使用后端会话
            console.log('删除对话，仅通过后端API管理会话')
            ElMessage.success('删除成功')
          } catch (error) {
            console.error('删除对话历史失败:', error)
            ElMessage.error('删除失败，请重试')
          }
        })
        .catch(() => {})
    }
    
    // 保存对话历史
    const saveChatHistories = () => {
      try {
        // 应用最大历史记录数限制（仅在内存中处理，不保存到本地）
        if (chatHistories.value.length > settings.value.maxHistoryCount) {
          // 移除最旧的历史记录，保留最新的指定数量
          chatHistories.value = chatHistories.value.slice(0, settings.value.maxHistoryCount)
        }
        
        // 屏蔽本地保存功能
        console.log('对话历史仅通过后端API管理，本地保存已禁用')
        // localStorage.setItem('chatHistories', JSON.stringify(chatHistories.value))
      } catch (error) {
        console.error('保存对话历史相关操作失败:', error)
      }
    }
    
    // 处理推荐问题
    const handleSuggestion = async (tag) => {
      // 设置输入框内容
      userQuery.value = tag
      
      // 添加用户消息
      const userMessage = {
        role: 'user',
        content: tag,
        timestamp: new Date()
      }
      messages.value.push(userMessage)
      
      // 清空输入框
      userQuery.value = ''
      
      // 滚动到底部
      await nextTick()
      scrollToBottom()

      loading.value = true
      toolResult.value = null
      
      // 创建助手消息占位符
      const assistantMessage = {
        role: 'assistant',
        content: '', // 初始为空，将通过流式响应填充
        timestamp: new Date(),
        isStreaming: true
      }
      messages.value.push(assistantMessage)

      try {
        // 构建历史消息格式
        const historyMessages = messages.value.slice(0, -1).map(msg => ({
          role: msg.role,
          content: msg.content
        }))
        
        // 使用真实的LLM接口进行流式响应
        await llmService.chatStream(
          tag,
          { history: historyMessages },
          (data) => {
            // 收到数据时的回调
            if (data.content) {
              assistantMessage.content += data.content;
              messages.value = [...messages.value]; // 触发Vue响应式更新
              nextTick().then(() => scrollToBottom());
            }
            
            // 处理UI资源
            if (data.ui_resource) {
              assistantMessage.ui_resource = data.ui_resource;
              messages.value = [...messages.value]; // 触发Vue响应式更新
              nextTick().then(() => scrollToBottom());
            }
          },
          () => {
            // 完成时的回调
            assistantMessage.isStreaming = false;
            // 更新助手消息的时间戳为响应完成的时间
            assistantMessage.timestamp = new Date();
            messages.value = [...messages.value]; // 触发Vue响应式更新
          },
          (error) => {
            // 出错时的回调
            throw error;
          }
        );
        
        // 保存对话历史
        if (currentChatIndex.value === -1) {
          const newHistory = {
            id: Date.now(),
            title: truncateText(userMessage.content, 50),
            timestamp: new Date(),
            messages: [...messages.value]
          }
          chatHistories.value.unshift(newHistory)
          currentChatIndex.value = 0
          // saveChatHistories() // 屏蔽本地保存，只使用后端会话
          console.log('新建对话，仅通过后端API管理会话')
        } else {
          chatHistories.value[currentChatIndex.value].messages = [...messages.value]
          chatHistories.value[currentChatIndex.value].timestamp = new Date()
          // saveChatHistories() // 屏蔽本地保存，只使用后端会话
          console.log('更新对话，仅通过后端API管理会话')
        }
      } catch (error) {
        ElMessage.error('发送消息失败')
        console.error('发送消息失败:', error)
        
        // 更新错误提示消息
        assistantMessage.content = '抱歉，服务器暂时无法响应。请检查网络连接或稍后再试。'
        assistantMessage.isError = true
        assistantMessage.isStreaming = false
        
        // 触发Vue响应式更新
        messages.value = [...messages.value]
      } finally {
        loading.value = false
        await nextTick()
        scrollToBottom()
      }
    }
    

    
    // 复制消息
    const copyMessage = async (content) => {
      try {
        await navigator.clipboard.writeText(content)
        ElMessage.success('复制成功')
      } catch (err) {
        ElMessage.error('复制失败')
        console.error('复制失败:', err)
      }
    }
    
    // 将消息内容转换为Markdown格式
    const convertToMarkdown = (content, timestamp) => {
      let markdown = "";
      markdown += `## 助手\n\n`;
      markdown += `<small>时间: ${formatTime(timestamp)}</small>\n\n`;
      markdown += content ? `> ${content.replace(/\n/g, '\n> ')}\n\n` : '';
      return markdown;
    }
    
    // 处理复制命令
    const handleCopyCommand = async (content, timestamp, command) => {
      try {
        let textToCopy = content;
        if (command === 'copyMarkdown') {
          textToCopy = convertToMarkdown(content, timestamp);
        }
        await navigator.clipboard.writeText(textToCopy);
        ElMessage.success(command === 'copyMarkdown' ? '已复制为Markdown格式' : '复制成功');
      } catch (err) {
        ElMessage.error('复制失败');
        console.error('复制失败:', err);
      }
    }
    
    // 重新生成回答
    const regenerateMessage = async (index) => {
      if (index < 0 || index >= messages.value.length || messages.value[index].role !== 'assistant') {
        return
      }
      
      // 移除当前助手回复
      messages.value.splice(index, 1)
      
      // 找到对应的用户问题
      let userMessageIndex = index - 1
      while (userMessageIndex >= 0 && messages.value[userMessageIndex].role !== 'user') {
        userMessageIndex--
      }
      
      if (userMessageIndex >= 0) {
        const userMessage = messages.value[userMessageIndex]
        
        // 添加加载状态
        loading.value = true
        
        // 创建助手消息占位符
        const newAssistantMessage = {
          role: 'assistant',
          content: '', // 初始为空，将通过流式响应填充
          timestamp: new Date(),
          isStreaming: true
        }
        messages.value.push(newAssistantMessage)
        
        // 滚动到底部
        await nextTick()
        scrollToBottom()
        
        try {
          // 构建历史消息格式，只包含该用户问题之前的消息
          // 注意：后端期望的history格式是直接的消息列表，不需要role字段
          const historyMessages = messages.value.slice(0, userMessageIndex).map(msg => msg.content)
          
          // 准备聊天选项，包括历史消息和会话ID
          const chatOptions = {
            history: historyMessages
          }
          
          // 如果是在历史对话中重新生成回答，添加conversation_id
          if (currentChatIndex.value !== -1 && chatHistories.value[currentChatIndex.value]) {
            // 现在使用正确的conversation_id
            chatOptions.conversation_id = chatHistories.value[currentChatIndex.value].id
            console.log('重新生成回答，传递会话ID:', chatOptions.conversation_id)
          }
          
          // 使用流式响应方式调用后端API
          await llmService.chatStream(
            userMessage.content,
            chatOptions,
            (data) => {
              // 收到数据时的回调
              if (data.content) {
                newAssistantMessage.content += data.content
                messages.value = [...messages.value] // 触发Vue响应式更新
                nextTick().then(() => scrollToBottom());
              }
              
              // 处理UI资源
              if (data.ui_resource) {
                newAssistantMessage.uiResource = data.ui_resource
                messages.value = [...messages.value] // 触发Vue响应式更新
                nextTick().then(() => scrollToBottom());
              }
            },
            () => {
              // 完成时的回调
              newAssistantMessage.isStreaming = false
              // 更新助手消息的时间戳为响应完成的时间
              newAssistantMessage.timestamp = new Date()
              messages.value = [...messages.value] // 触发Vue响应式更新
            },
            (error) => {
              // 出错时的回调
              throw error
            }
          )
          
          // 发送通知（如果启用）
          if (settings.value.notifications && !document.hasFocus()) {
            showNotification('回复已更新', '智能助手已重新生成回复')
          }
          
          // 更新对话历史
          if (currentChatIndex.value >= 0) {
            chatHistories.value[currentChatIndex.value].messages = [...messages.value]
            chatHistories.value[currentChatIndex.value].timestamp = new Date()
            // saveChatHistories() // 屏蔽本地保存，只使用后端会话
            console.log('更新对话内容，仅通过后端API管理会话')
          }
        } catch (error) {
          ElMessage.error('重新生成回答失败')
          console.error('重新生成回答失败:', error)
          
          // 更新错误提示消息
          newAssistantMessage.content = '抱歉，服务器暂时无法响应。请检查网络连接或稍后再试。'
          newAssistantMessage.isError = true
          newAssistantMessage.isStreaming = false
          
          // 触发Vue响应式更新
          messages.value = [...messages.value]
        } finally {
          loading.value = false
          await nextTick()
          scrollToBottom()
        }
      }
    }
    
    // 清空输入
    const clearInput = () => {
      userQuery.value = ''
    }
    
    // 插入图片
    const insertImage = async () => {
      try {
        // 创建文件选择器
        const input = document.createElement('input')
        input.type = 'file'
        input.accept = 'image/*'
        input.style.display = 'none'
        document.body.appendChild(input)
        
        // 触发文件选择
        const filePromise = new Promise((resolve, reject) => {
          input.onchange = (e) => {
            if (e.target.files && e.target.files[0]) {
              resolve(e.target.files[0])
            } else {
              reject(new Error('未选择文件'))
            }
          }
          input.oncancel = reject
        })
        
        input.click()
        const file = await filePromise
        
        loading.value = true
        
        // 使用llmService直接上传图片
        const uploadResponse = await llmService.uploadImage(file)
        
        if (uploadResponse.image_url) {
          // 在输入框中插入图片链接
          userQuery.value += `\n![图片](${uploadResponse.image_url})\n`
          ElMessage.success('图片已添加到输入框')
          
          // 如果有模拟URL的提示，显示给用户
          if (uploadResponse.message) {
            console.log(uploadResponse.message)
          }
        } else {
          ElMessage.error('图片上传失败')
        }
      } catch (error) {
        if (error.message !== '未选择文件') {
          ElMessage.error('图片上传失败')
          console.error('图片上传失败:', error)
        }
      } finally {
        const input = document.querySelector('input[type="file"]')
        if (input) {
          document.body.removeChild(input)
        }
        loading.value = false
      }
    }
    
    // 插入文件
    const insertFile = async () => {
      try {
        // 创建文件选择器
        const input = document.createElement('input')
        input.type = 'file'
        input.style.display = 'none'
        document.body.appendChild(input)
        
        // 触发文件选择
        const filePromise = new Promise((resolve, reject) => {
          input.onchange = (e) => {
            if (e.target.files && e.target.files[0]) {
              resolve(e.target.files[0])
            } else {
              reject(new Error('未选择文件'))
            }
          }
          input.oncancel = reject
        })
        
        input.click()
        const file = await filePromise
        
        // 检查文件大小（限制为10MB）
        if (file.size > 10 * 1024 * 1024) {
          ElMessage.warning('文件大小不能超过10MB')
          return
        }
        
        loading.value = true
        
        // 使用llmService直接上传文件
        const uploadResponse = await llmService.uploadFile(file)
        
        if (uploadResponse.file_url) {
          // 在输入框中插入文件链接
          userQuery.value += `\n[${file.name}](${uploadResponse.file_url})\n`
          ElMessage.success('文件已添加到输入框')
          
          // 如果有模拟URL的提示，显示给用户
          if (uploadResponse.message) {
            console.log(uploadResponse.message)
          }
        } else {
          ElMessage.error('文件上传失败')
        }
      } catch (error) {
        if (error.message !== '未选择文件') {
          ElMessage.error('文件上传失败')
          console.error('文件上传失败:', error)
        }
      } finally {
        const input = document.querySelector('input[type="file"]')
        if (input) {
          document.body.removeChild(input)
        }
        loading.value = false
      }
    }
    
    // 显示历史面板
    const showHistoryPanel = () => {
      // 切换到对话功能
      activateFunction('chat')
      
      // 如果当前侧边栏未展开，则自动展开
      if (!isSidebarExpanded.value) {
        isSidebarExpanded.value = true
      }
    }
    
    // 激活功能
    const activateFunction = (functionName) => {
      activeFunction.value = functionName
      
      // 根据功能切换相应的显示状态
      if (functionName === 'help') {
        showHelp.value = true
        showFeedback.value = false
      } else if (functionName === 'feedback') {
        showFeedback.value = true
        showHelp.value = false
      } else {
        showHelp.value = false
        showFeedback.value = false
      }
    }
    
    // 导出对话为Markdown格式
    const exportChat = () => {
      if (messages.value.length === 0) {
        ElMessage.warning('没有可导出的对话')
        return
      }
      
      // 生成Markdown格式的内容
      let exportContent = `# 对话记录\n\n`
      exportContent += `生成时间: ${dayjs().format('YYYY年MM月DD日 HH:mm:ss')}\n\n`
      exportContent += `---\n\n`
      
      messages.value.forEach(msg => {
        const role = msg.role === 'user' ? '用户' : '助手'
        exportContent += `## ${role}\n\n`
        exportContent += `<small>时间: ${formatTime(msg.timestamp)}</small>\n\n`
        exportContent += msg.content ? `> ${msg.content.replace(/\n/g, '\n> ')}\n\n` : ''
        exportContent += `---\n\n`
      })
      
      const blob = new Blob([exportContent], { type: 'text/markdown;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `对话记录_${dayjs().format('YYYYMMDD_HHmmss')}.md`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
      
      ElMessage.success('对话已导出为Markdown格式')
    }
    
    // 切换侧边栏
    const toggleSidebar = () => {
      isSidebarExpanded.value = !isSidebarExpanded.value
    }
    
    // 显示历史切换
    const showHistoryToggle = () => {
      showChatHistory.value = !showChatHistory.value
    }
    
    // 处理窗口大小变化
    const handleResize = () => {
      isMobile.value = window.innerWidth < 768
      if (isMobile.value) {
        showSidebar.value = false
      }
    }
    
    // 切换深色模式
    const toggleDarkMode = () => {
      if (settings.value.darkMode) {
        document.documentElement.classList.add('dark-mode')
      } else {
        document.documentElement.classList.remove('dark-mode')
      }
    }
    
    // 保存设置
    const saveSettings = () => {
      try {
        localStorage.setItem('chatSettings', JSON.stringify(settings.value))
        ElMessage.success('设置已保存')
        showSettingsDialog.value = false
      } catch (error) {
        ElMessage.error('设置保存失败')
        console.error('设置保存失败:', error)
      }
    }
    
    // 加载设置
    const loadSettings = () => {
      try {
        const saved = localStorage.getItem('chatSettings')
        if (saved) {
          settings.value = { ...settings.value, ...JSON.parse(saved) }
          // 应用深色模式
          if (settings.value.darkMode) {
            toggleDarkMode()
          }
        }
      } catch (error) {
        console.error('加载设置失败:', error)
      }
    }
    
    // 提交反馈
    const submitFeedback = async () => {
      if (!feedbackContent.value.trim()) {
        ElMessage.warning('请填写反馈内容');
        return;
      }
      
      submittingFeedback.value = true;
      try {
        // 这里模拟提交反馈到后端
        console.log('提交反馈:', {
          type: feedbackType.value,
          content: feedbackContent.value,
          contact: feedbackContact.value
        });
        
        // 模拟网络请求延迟
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        ElMessage.success('反馈提交成功！感谢您的宝贵意见。');
        resetFeedback();
      } catch (error) {
        console.error('提交反馈失败:', error);
        ElMessage.error('反馈提交失败，请稍后重试');
      } finally {
        submittingFeedback.value = false;
      }
    }
    
    // 重置反馈表单
    const resetFeedback = () => {
      feedbackType.value = '功能建议';
      feedbackContent.value = '';
      feedbackContact.value = '';
    }
    
    // 退出登录
    const handleLogout = async () => {
      try {
        console.log('用户点击了退出登录按钮');
        
        await ElMessageBox.confirm('确定要退出登录吗？', '退出登录', {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning'
        })
        
        console.log('用户确认退出登录');
        
        // 调用store的logout action，它会负责调用后端API并清除本地存储
        await store.dispatch('logout')
        
        ElMessage.success('退出成功')
        
        // 重定向到登录页
        router.push('/login')
      } catch (error) {
        console.log('用户取消了退出登录操作');
        // 用户取消操作
      }
    }
    
    // 处理用户菜单命令
    const handleUserCommand = (command) => {
      switch (command) {
        case 'settings':
          // 打开设置面板
          showSettingsDialog.value = true
          break
        case 'clearCache':
          ElMessageBox.confirm('确定要清除缓存吗？', '清除缓存', {
            confirmButtonText: '确定',
            cancelButtonText: '取消',
            type: 'warning'
          })
            .then(() => {
              // localStorage.removeItem('chatHistories') // 已屏蔽本地保存，无需清除本地缓存
              chatHistories.value = []
              ElMessage.success('已清除当前会话缓存，所有会话数据将通过后端API管理')
            })
            .catch(() => {})
          break
        case 'logout':
          handleLogout()
          break
      }
    }
    


    // 添加标志避免重复加载对话历史
    const historyLoaded = ref(false);
    
    // 组件挂载时初始化
    onMounted(async () => {
      // 每次组件挂载时重置historyLoaded，确保刷新页面时能重新加载
      historyLoaded.value = false;
      console.log('组件挂载，准备加载对话历史');
      
      // 检查用户是否已登录
      const token = localStorage.getItem('userToken') || sessionStorage.getItem('userToken');
      console.log('当前token状态:', token ? '已存在' : '不存在');
      
      // 只有在登录状态下才加载对话历史
      if (token) {
        // 加载对话历史 - 简化逻辑，依赖axios拦截器的重试机制
        try {
          // 确保只加载一次对话历史
          if (!historyLoaded.value) {
            historyLoaded.value = true;
            console.log('尝试加载对话历史');
            const historyData = await llmService.getChatHistory(50);
            console.log('从llmService获取到的历史数据:', historyData);
            
            // 检查返回数据的有效性
            if (historyData && historyData.conversations && Array.isArray(historyData.conversations)) {
              console.log(`成功获取到${historyData.conversations.length}条对话历史记录`);
              console.log('conversations数组内容:', historyData.conversations);
              
              // 按conversation_id分组，将同一会话的消息归为一组
              const conversationsByGroup = {}
              
              // 处理每条对话记录
              historyData.conversations.forEach((row, index) => {
                try {
                  // 验证必要字段
                  if (!row.conversation_id || !row.user_query || !row.created_at) {
                    console.warn(`跳过无效的对话记录（索引${index}）: 缺少必要字段`)
                    return
                  }
                  
                  // 获取会话ID
                  const conversationId = row.conversation_id
                  
                  // 如果该会话ID还没有对应的条目，创建一个新的
                  if (!conversationsByGroup[conversationId]) {
                    conversationsByGroup[conversationId] = {
                      id: conversationId, // 使用conversation_id作为会话ID
                      title: row.user_query.substring(0, 30) + (row.user_query.length > 30 ? '...' : ''), // 第一条消息作为标题
                      timestamp: new Date(row.created_at),
                      messages: []
                    }
                  }
                  
                  // 更新会话的时间戳为最新的记录时间
                  const recordTimestamp = new Date(row.created_at)
                  if (recordTimestamp > conversationsByGroup[conversationId].timestamp) {
                    conversationsByGroup[conversationId].timestamp = recordTimestamp
                  }
                  
                  // 添加用户消息
                  conversationsByGroup[conversationId].messages.push({
                    role: 'user',
                    content: row.user_query,
                    timestamp: recordTimestamp
                  })
                  
                  // 添加助手回复（如果有）
                  if (row.llm_response) {
                    conversationsByGroup[conversationId].messages.push({
                      role: 'assistant',
                      content: row.llm_response,
                      timestamp: recordTimestamp
                    })
                  }
                } catch (itemError) {
                  console.error(`处理对话记录（索引${index}）时出错:`, itemError)
                }
              })
              
              // 将分组后的对象转换为数组并按时间排序
              chatHistories.value = Object.values(conversationsByGroup).sort((a, b) => 
                b.timestamp - a.timestamp
              )
              console.log(`成功处理为${chatHistories.value.length}个会话组`)
            } else {
              // 如果后端没有历史或返回格式不正确
              console.log('后端没有历史记录或返回格式不正确，使用空数组初始化')
              chatHistories.value = [];
            }
          }
        } catch (error) {
          console.error('从后端加载对话历史失败:', error);
        
        // 添加更详细的错误信息
        if (error.response) {
          console.error('错误响应:', error.response.status, error.response.data);
        } else if (error.request) {
          console.error('没有收到响应:', error.request);
        } else {
          console.error('请求错误:', error.message);
        }
        
        // 显示错误信息并使用空数组
        ElMessage.warning('暂时无法加载对话历史');
        chatHistories.value = [];
      }
    } else {
      console.log('未登录状态，不加载对话历史');
      chatHistories.value = [];
    }
      
      // 加载用户设置
      loadSettings()
      
      // 请求通知权限
      requestNotificationPermission()
      
      // 监听窗口大小变化
      handleResize()
      window.addEventListener('resize', handleResize)
    })
    
    // 组件卸载前清理
    onBeforeUnmount(() => {
      window.removeEventListener('resize', handleResize)
      // 重置对话历史加载标志，确保下次组件挂载时能重新加载
      historyLoaded.value = false;
      console.log('组件卸载，重置历史加载标志');
    })

    return {
      chatMessagesRef,
      userQuery,
      messages,
      loading,
      toolResult,
      chatHistories,
      currentChatIndex,
      isSidebarExpanded,
      showChatHistory,
      activeFunction,
      showHelp,
      showFeedback,
      showAbout,
      username,
      userRole,
      currentChatTitle,
      suggestionTags,
      sendMessage,
      clearMessages,
      formatTime,
      truncateText,
      formatMessageContent,
      newChat,
      loadChatHistory,
      deleteChatHistory,
      handleDeleteCommand,
      attachFile,
      attachImage,
      clearChat,
      handleSuggestion,
      copyMessage,
      handleCopyCommand,
      regenerateMessage,
      clearInput,
      insertImage,
      insertFile,
      showHistoryPanel,
      activateFunction,
      exportChat,
      toggleSidebar,
      showHistoryToggle,
      handleUserCommand,
      handleLogout,
      showSettingsDialog,
      settings,
      toggleDarkMode,
      saveSettings,
      loadSettings,
      showNotification,
      requestNotificationPermission,
      simulateStreamingResponse,
      // 反馈相关
      feedbackType,
      feedbackContent,
      feedbackContact,
      submittingFeedback,
      submitFeedback,
      resetFeedback,

    }
  }
}
</script>

<style scoped>
.chat-page {
  height: 100vh;
  display: flex;
  background: #f5f5f5;
  width: 100%;
  max-width: 1920px;
  overflow: hidden;
  position: relative;
  box-sizing: border-box;
}

/* 重置一些默认样式 */
:deep(.el-button) {
  border-radius: 6px;
}

:deep(.el-input__inner) {
  border-radius: 6px;
}

:deep(.el-input__textarea) {
  border-radius: 6px;
}

/* 左侧导航栏 */
.sidebar {
    width: 120px;
    background: #fff;
    border-right: 1px solid #e0e0e0;
    display: flex;
    flex-direction: column;
    height: 100vh;
    transition: width 0.3s ease;
    overflow: hidden;
    flex-shrink: 0;
    position: relative;
    z-index: 25;
    box-shadow: 2px 0 8px rgba(0, 0, 0, 0.08);
  }

.sidebar.sidebar-expanded {
  width: 120px;
}

.sidebar:not(.sidebar-expanded) {
  width: 64px;
}

.sidebar-header {
    padding: 20px 16px;
    border-bottom: 1px solid #f0f0f0;
    background-color: white;
    position: relative;
    z-index: 26;
  }

.logo-container {
  display: flex;
  align-items: center;
  gap: 12px;
}

.logo-icon {
  font-size: 24px;
  color: #409eff;
}

.logo-text {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.sidebar-menu {
  flex: 1;
  display: flex;
  flex-direction: column;
  padding: 16px;
  overflow: hidden;
}

.menu-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.menu-spacer {
  flex: 1;
}

.menu-group-top {
  margin-bottom: 8px;
}

.menu-group-bottom {
  margin-top: 8px;
}

.function-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 16px 8px;
  margin-bottom: 8px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.3s ease;
  position: relative;
}

.function-item:hover {
  background-color: #f5f7fa;
  transform: translateY(-1px);
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

.function-item.active {
  background-color: #ecf5ff;
  color: #409eff;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.2);
}

.function-item.active .el-icon {
  color: #409eff;
}

.menu-title {
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
  padding: 0 8px;
  text-transform: uppercase;
}

/* 对话历史侧边栏 */
.chat-history-sidebar {
  width: 280px;
  background: #fafafa;
  border-right: 1px solid #e0e0e0;
  display: flex;
  flex-direction: column;
  height: 100vh;
  transition: all 0.3s ease;
  overflow: hidden;
  flex-shrink: 0;
  position: relative;
  z-index: 20;
}

.chat-history-sidebar.sidebar-expanded {
  width: 280px;
}

.chat-history-sidebar:not(.sidebar-expanded) {
  width: 220px;
}

.history-sidebar-header {
  padding: 20px 20px 12px;
  border-bottom: 1px solid #f0f0f0;
  background-color: #fff;
}

.history-content-wrapper {
  flex: 1;
  padding: 16px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
}

.chat-history-sidebar .chat-history-list {
  flex: 1;
  max-height: none;
  margin-bottom: 0;
  margin-top: 12px;
}

.new-chat-btn {
  width: 100%;
  margin-bottom: 12px; /* 减少底部边距 */
  height: 40px;
  font-size: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 0;
}

.new-chat-btn .el-icon {
  margin-right: 0;
  margin-bottom: 4px;
  font-size: 18px;
}

/* 确保所有图标和文字都采用上下结构排版 */
.sidebar .menu-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 12px 8px;
}

.sidebar .menu-item .el-icon {
  margin-right: 0 !important;
  margin-bottom: 4px;
  font-size: 18px;
}

/* 主内容区域 - 调整以适应新的侧边栏结构 */
.main-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
  box-sizing: border-box;
  position: relative;
  transition: margin-left 0.3s ease;
}

.user-menu-wrapper {
  display: flex;
  align-items: center;
  flex-direction: column;
  gap: 8px;
  cursor: pointer;
  padding: 8px;
  border-radius: 6px;
  transition: background-color 0.3s;
}

.chat-history-list {
    max-height: 400px;
    overflow-y: auto;
    margin-bottom: 8px;
    position: relative;
    z-index: 26;
  }

.chat-history-sidebar .history-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.3s;
  position: relative;
  background-color: #fff;
  margin-bottom: 8px;
  border: 1px solid #f0f0f0;
}

.chat-history-sidebar .history-item:hover {
  background-color: #f5f7fa;
  border-color: #e6f7ff;
}

.chat-history-sidebar .history-item.active {
  background-color: #ecf5ff;
  color: #409eff;
  border-color: #d9ecff;
}

.history-item:hover {
  background-color: #f5f7fa;
}

.history-item.active {
  background-color: #ecf5ff;
  color: #409eff;
}

.history-icon {
  display: none;
}

.chat-history-sidebar .history-content {
  flex: 1;
  min-width: 0;
  text-align: left;
  margin-right: 8px;
}

.history-title {
  font-size: 12px;
  color: #303133;
  margin-bottom: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.history-time {
  font-size: 10px;
  color: #909399;
}

.delete-action-wrapper {
  opacity: 0;
  transition: opacity 0.3s;
  flex-shrink: 0;
}

.history-item:hover .delete-action-wrapper {
  opacity: 1;
}

.delete-trigger {
  display: inline-block;
  width: 24px;
  height: 24px;
  line-height: 24px;
  text-align: center;
  border-radius: 4px;
  background-color: #f5f7fa;
  color: #909399;
  cursor: pointer;
  font-size: 14px;
  font-weight: bold;
  transition: all 0.3s;
}

.delete-trigger:hover {
  background-color: #e6f7ff;
  color: #409eff;
}

.empty-history {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
  color: #909399;
}

.empty-icon {
  font-size: 48px;
  margin-bottom: 16px;
  color: #c0c4cc;
}

.menu-items {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.menu-item {
  display: flex;
  align-items: center;
  padding: 12px 8px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.3s;
}

.menu-item:hover {
  background-color: #f5f7fa;
}

.menu-item .el-icon {
  font-size: 16px;
  margin-right: 12px;
  color: #606266;
}

.sidebar-footer {
    padding: 12px 8px;
    border-top: 1px solid #f0f0f0;
    min-height: 72px;
    box-sizing: border-box;
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 26;
    position: relative;
    background-color: white;
    box-shadow: 0 -1px 4px rgba(0, 0, 0, 0.05);
  }

.user-menu-wrapper {
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  padding: 10px 12px;
  border-radius: 8px;
  transition: all 0.3s;
  min-width: 90px;
  justify-content: center;
}

.user-menu-wrapper:hover {
  background-color: #f5f7fa;
  transform: translateY(-1px);
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

/* 功能区块样式 */
.function-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  padding: 16px 8px;
  overflow-y: auto;
}

.user-menu-wrapper {
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  padding: 8px;
  border-radius: 6px;
  transition: background-color 0.3s;
}

.user-menu-wrapper:hover {
  background-color: #f5f7fa;
}

.user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  font-size: 14px;
}

.user-info {
  flex: 1;
  min-width: 0;
}

.username {
  font-size: 14px;
  font-weight: 500;
  color: #303133;
  margin-bottom: 2px;
}

.user-role {
  font-size: 12px;
  color: #909399;
}

.dropdown-arrow {
  font-size: 12px;
  color: #909399;
}

/* 主内容区域 - 包含header、messages和input三部分 */
.main-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
  box-sizing: border-box;
  position: relative;
  padding-bottom: 0; /* 移除底部填充，使用内部结构控制 */
}

.main-header {
  padding: 20px 32px;
  border-bottom: 1px solid #f0f0f0;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.04);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.sidebar-toggle {
  font-size: 18px;
  color: #606266;
}

.current-title {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
  margin: 0;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

/* 对话消息区域 */
  .chat-messages {
    flex: 1;
    overflow-y: auto;
    padding: 32px;
    background: #f5f7fa;
    /* 确保消息区域占据所有可用空间 */
    height: 560px; /* 考虑header高度和chat-input高度 */
    /* 添加平滑滚动效果 */
    scroll-behavior: smooth;
    margin-bottom: 0;
    box-sizing: border-box;
    overflow-x: hidden; /* 隐藏水平滚动条 */
  }

/* 主容器布局 - 适应侧边栏结构 */
.main-container {
  display: flex;
  flex: 1;
  overflow: hidden;
}

/* 响应式布局 */
@media (max-width: 1200px) {
  .chat-history-sidebar {
    width: 240px;
  }
  
  .chat-history-sidebar.sidebar-expanded {
    width: 240px;
  }
  
  .chat-history-sidebar:not(.sidebar-expanded) {
    width: 200px;
  }
}

@media (max-width: 992px) {
  .sidebar {
    width: 80px;
  }
  
  .sidebar.sidebar-expanded {
    width: 80px;
  }
  
  .chat-history-sidebar {
    width: 200px;
  }
  
  .chat-history-sidebar.sidebar-expanded {
    width: 200px;
  }
}

.welcome-message {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100%;
  padding: 20px;
  margin: 0;
  box-sizing: border-box;
}

.welcome-container {
  text-align: center;
  max-width: 600px;
}

.welcome-avatar {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 32px;
  margin: 0 auto 24px;
}

.welcome-container h3 {
  font-size: 24px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 16px;
}

.welcome-container p {
  font-size: 16px;
  color: #606266;
  margin-bottom: 32px;
  line-height: 1.6;
}

.suggestion-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  justify-content: center;
}

.suggestion-tag {
  cursor: pointer;
  font-size: 14px;
  transition: all 0.3s;
}

.suggestion-tag:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.message-item {
  display: flex;
  gap: 16px;
  margin-bottom: 24px;
  animation: fadeInUp 0.3s ease;
  /* 移除负边距，避免消息遮挡 */
  margin-top: 0;
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.message-item.user {
  flex-direction: row-reverse;
}

.message-item.user .message-content {
  background: #409eff;
  color: white;
  border-radius: 16px 16px 4px 16px;
  max-width: calc(100% - 60px);
  min-width: 120px;
  width: fit-content;
  box-shadow: 0 3px 8px rgba(64, 158, 255, 0.2);
  transition: all 0.3s ease;
}

.message-item.user .message-content:hover {
  box-shadow: 0 6px 16px rgba(64, 158, 255, 0.35);
  transform: translateY(-1px);
}

/* 修复用户消息中复制按钮的可见性 */
.message-item.user .message-actions .el-button {
  color: white;
}

.message-item.user .message-actions .el-button:hover {
  color: white;
  opacity: 0.8;
}

.message-item.assistant .message-content {
  background: white;
  color: #303133;
  border-radius: 16px 16px 16px 4px;
  max-width: calc(100% - 60px);
  min-width: 120px;
  width: fit-content;
  box-shadow: 0 3px 8px rgba(0, 0, 0, 0.1);
  transition: all 0.3s ease;
}

.message-item.assistant .message-content:hover {
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.18);
  transform: translateY(-1px);
}

.message-avatar {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  font-weight: 600;
  transition: transform 0.2s ease;
}

.message-avatar:hover {
  transform: scale(1.05);
}

/* 用户头像 - 使用蓝色背景和用户图标 */
.message-item.user .message-avatar {
  background: linear-gradient(135deg, #409eff, #667eea);
  color: white;
}

/* 助手头像 - 使用紫色渐变背景和机器人图标 */
  .message-item.assistant .message-avatar {
    background: linear-gradient(135deg, #722ed1, #9370db);
    color: white;
  }
  
  /* 图标样式，确保在头像中正确显示 */
  .avatar-icon {
    font-size: 20px;
    font-weight: 500;
  }

.message-content {
  flex: 1;
  padding: 14px 20px;
  position: relative;
  overflow: hidden;
}

/* 添加细微的装饰效果 */
.message-item.user .message-content::before {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  width: 40px;
  height: 40px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 50%;
  transform: translate(50%, -50%);
}

.message-item.assistant .message-content::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 40px;
  height: 40px;
  background: rgba(114, 46, 209, 0.05);
  border-radius: 50%;
  transform: translate(-50%, -50%);
}

.message-text {
  font-size: 15px;
  line-height: 1.6;
  margin-bottom: 6px;
  word-wrap: break-word;
  word-break: break-word;
}

/* 美化响应内容样式 */
.response-content {
  background-color: #f5f7fa;
  padding: 12px 16px;
  border-radius: 8px;
  margin-bottom: 12px;
  border-left: 4px solid #409eff;
  line-height: 1.6;
}

/* 工具调用信息样式 */
.tool-calls {
  background-color: #f0f9eb;
  padding: 12px 16px;
  border-radius: 8px;
  margin-top: 8px;
}

.tool-calls h4 {
  margin: 0 0 10px 0;
  color: #67c23a;
  font-size: 14px;
  font-weight: 600;
}

.tool-list {
  margin: 0;
  padding-left: 20px;
}

.tool-list li {
  margin-bottom: 6px;
  font-size: 13px;
  color: #606266;
}

.tool-params {
  color: #909399;
  font-size: 12px;
  margin-left: 16px;
  font-family: 'Courier New', Courier, monospace;
  word-break: break-all;
}

/* 数组参数样式 */
.array-items {
  display: block;
  padding-left: 16px;
  margin: 4px 0;
}

.array-item {
  padding: 2px 4px;
  margin: 2px 0;
  background-color: rgba(0, 0, 0, 0.05);
  border-radius: 3px;
  font-size: 11px;
  border-left: 2px solid #409eff;
}

/* 深色模式下的数组参数样式 */
:global(.dark-mode) .array-item {
  background-color: rgba(255, 255, 255, 0.08);
}





/* 深色模式下的新样式 */
:global(.dark-mode) .response-content {
  background-color: #333842;
  border-left-color: #409eff;
}

:global(.dark-mode) .tool-calls {
  background-color: #2a382a;
}

:global(.dark-mode) .tool-calls h4 {
  color: #85ce61;
}

:global(.dark-mode) .tool-list li {
  color: #dcdfe6;
}

:global(.dark-mode) .tool-params {
  color: #909399;
}

/* 增强消息文本可读性 */
.message-item.user .message-text {
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.1);
}

.message-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  opacity: 0.8;
  transition: opacity 0.3s ease;
}

/* 优化用户消息的时间显示对比度 */
.message-item.user .message-time {
  color: rgba(255, 255, 255, 0.9);
  background: rgba(0, 0, 0, 0.15);
  padding: 2px 8px;
  border-radius: 10px;
}

/* 助手消息的时间显示 */
.message-item.assistant .message-time {
  color: #909399;
}

.message-item:hover .message-actions {
  opacity: 1;
}

.action-buttons {
  display: flex;
  gap: 12px;
}

.action-buttons .el-button {
  transition: all 0.3s ease;
}

.action-buttons .el-button:hover {
  color: #409eff;
  transform: translateY(-1px);
}

.loading-indicator {
  display: flex;
  gap: 16px;
  margin-bottom: 24px;
}

.loading-content {
  background: white;
  padding: 16px 20px;
  border-radius: 12px 12px 12px 0;
  max-width: calc(100% - 60px);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
}

/* 使用帮助页面样式 */
.help-content {
  padding: 20px;
  min-height: calc(100vh - 200px);
  background-color: #fafafa;
}

.help-container {
  max-width: 800px;
  margin: 0 auto;
  background-color: white;
  border-radius: 8px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
  padding: 30px;
}

.help-container h3 {
  color: #333;
  margin-bottom: 20px;
  font-size: 20px;
  border-bottom: 2px solid #409EFF;
  padding-bottom: 10px;
}

.help-section {
  margin-bottom: 25px;
}

.help-section h4 {
  color: #409EFF;
  margin-bottom: 15px;
  font-size: 16px;
}

.help-section ul {
  list-style-type: disc;
  padding-left: 20px;
  line-height: 1.8;
  color: #666;
}

.help-section li {
  margin-bottom: 8px;
}

.command-examples {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.example-tag {
  cursor: pointer;
  transition: all 0.3s ease;
}

.example-tag:hover {
  background-color: #ecf5ff;
  color: #409EFF;
  border-color: #409EFF;
}

/* 意见反馈页面样式 */
.feedback-content {
  padding: 20px;
  min-height: calc(100vh - 200px);
  background-color: #fafafa;
}

.feedback-container {
  max-width: 700px;
  margin: 0 auto;
  background-color: white;
  border-radius: 8px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
  padding: 30px;
}

.feedback-container h3 {
  color: #333;
  margin-bottom: 15px;
  font-size: 20px;
  border-bottom: 2px solid #409EFF;
  padding-bottom: 10px;
}

.feedback-container p {
  color: #666;
  margin-bottom: 25px;
  line-height: 1.6;
}

.feedback-form {
  margin-top: 20px;
}

.feedback-form .el-form-item {
  margin-bottom: 20px;
}

.feedback-form .el-radio-group {
  display: flex;
  gap: 20px;
}

/* 输入区域 - 在main-content下居中显示 */
.chat-input {
  background: white;
  border: 1px solid #e0e0e0;
  padding: 12px 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
  min-height: 48px;
  box-sizing: border-box;
  flex-shrink: 0;
  z-index: 100; /* 提高层级确保始终可见 */
  position: absolute; /* 相对于main-content定位 */
  bottom: 30px; /* 距离main-content底部的距离 */
  left: 50%;
  transform: translateX(-50%); /* 水平居中于main-content */
  width: calc(100% - 20px); /* 考虑左右边距 */
  max-width: 800px; /* 最大宽度 */
  border-radius: 12px; /* 圆角 */
  /* 添加向上的阴影增强悬浮效果 */
  box-shadow: 0 -4px 20px rgba(0, 0, 0, 0.1);
  /* 添加过渡动画 */
  transition: all 0.3s ease;
}

/* 重构输入区域布局 - 将工具和按钮放在输入框下方 */
.main-input {
  margin-bottom: 12px;
}

:deep(.el-textarea__inner) {
  min-height: 32px;
  font-size: 16px;
  resize: none;
  border-radius: 6px;
}

/* 输入区域下方的工具和按钮区域 */
.input-bottom-section {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

/* 左侧工具按钮 */
.input-tools {
  display: flex;
  gap: 6px;
}

.input-tools .el-button {
  padding: 6px 8px;
  font-size: 12px;
}

/* 右侧发送按钮 */
.send-button {
  min-width: 80px;
  height: 32px;
  padding: 0 16px;
  font-size: 14px;
  border-radius: 6px;
}

.input-tips {
  font-size: 11px;
  color: #909399;
  width: 100%;
  margin-top: 6px;
  text-align: left;
}

/* 响应式设计 */
@media (max-width: 1600px) {
  .sidebar {
    width: 250px;
  }
  
  .chat-messages {
    padding: 24px;
  }
  
  .main-header, .chat-input {
    padding: 20px 24px;
  }
}

@media (max-width: 1200px) {
  .sidebar {
    width: 240px;
  }
}

@media (max-width: 1024px) {
  .sidebar {
    width: 240px;
  }
  
  .message-item {
    gap: 12px;
    margin-bottom: 20px;
  }
}

@media (max-width: 768px) {
  .sidebar {
    position: fixed;
    left: 0;
    top: 0;
    z-index: 1000;
    height: 100vh;
    transform: translateX(-100%);
    transition: transform 0.3s ease;
  }
  
  .sidebar.show {
    transform: translateX(0);
  }
  
  .chat-messages {
    padding: 16px;
  }
  
  .main-header, .chat-input {
    padding: 16px;
  }
  
  .message-item {
    gap: 10px;
    margin-bottom: 16px;
  }
  
  .message-content {
    max-width: calc(100% - 50px);
    padding: 12px 16px;
  }
  
  .message-text {
    font-size: 14px;
  }
}
  /* 深色模式样式 */
  :global(.dark-mode) .chat-page {
    background: #1a1a1a;
    color: #e0e0e0;
  }
  
  :global(.dark-mode) .sidebar {
    background: #2d2d2d;
    border-right: 1px solid #404040;
  }
  
  :global(.dark-mode) .sidebar-header {
    background-color: #2d2d2d;
    border-bottom: 1px solid #404040;
  }
  
  :global(.dark-mode) .logo-text {
    color: #e0e0e0;
  }
  
  :global(.dark-mode) .menu-title {
    color: #a0a0a0;
  }
  
  /* 深色模式下的消息样式 */
  :global(.dark-mode) .chat-messages {
    background: #1f1f1f;
  }
  
  :global(.dark-mode) .message-item.assistant .message-content {
    background: #2d2d2d;
    color: #e0e0e0;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
  }
  
  :global(.dark-mode) .message-item.assistant .message-content::before {
    background: rgba(114, 46, 209, 0.1);
  }
  
  :global(.dark-mode) .message-actions {
    color: #808080;
  }
  
  /* 深色模式下的加载指示器 */
  :global(.dark-mode) .loading-content {
    background: #2d2d2d;
    color: #e0e0e0;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
  }
  
  :global(.dark-mode) .history-item:hover {
    background-color: #3a3a3a;
  }
  
  :global(.dark-mode) .history-item.active {
    background-color: #1f4661;
    color: #409eff;
  }
  
  :global(.dark-mode) .main-content {
    background: #1a1a1a;
  }
  
  :global(.dark-mode) .welcome-message {
    background: #2d2d2d;
    border: 1px solid #404040;
  }
  
  :global(.dark-mode) .message-item.user {
    background: #2d2d2d;
  }
  
  :global(.dark-mode) .message-item.assistant {
    background: #1a1a1a;
  }
  
  :global(.dark-mode) .message-text {
    color: #e0e0e0;
  }
  
  :global(.dark-mode) .message-time {
    color: #808080;
  }
  
  /* UI资源容器样式 */
  .ui-resource-container {
    margin-top: 12px;
    border: 1px solid #e0e0e0;
    border-radius: 8px;
    overflow: hidden;
    background: #fafafa;
  }
  
  .ui-resource-content {
    padding: 16px;
    max-height: 400px;
    overflow-y: auto;
  }
  
  /* UI资源中的设备卡片样式 */
  .ui-resource-content .device-card {
    background: white;
    border: 1px solid #e0e0e0;
    border-radius: 6px;
    padding: 12px;
    margin-bottom: 8px;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  }
  
  .ui-resource-content .device-card h4 {
    margin: 0 0 8px 0;
    color: #303133;
    font-size: 14px;
    font-weight: 600;
  }
  
  .ui-resource-content .device-card p {
    margin: 4px 0;
    color: #606266;
    font-size: 12px;
  }
  
  .ui-resource-content .device-card .device-actions {
    display: flex;
    gap: 8px;
    margin-top: 8px;
  }
  
  .ui-resource-content .device-card .device-actions button {
    padding: 4px 8px;
    font-size: 11px;
    border-radius: 4px;
    border: 1px solid #409eff;
    background: white;
    color: #409eff;
    cursor: pointer;
    transition: all 0.3s;
  }
  
  .ui-resource-content .device-card .device-actions button:hover {
    background: #409eff;
    color: white;
  }
  
  /* 深色模式下的UI资源样式 */
  :global(.dark-mode) .ui-resource-container {
    border-color: #404040;
    background: #2d2d2d;
  }
  
  :global(.dark-mode) .ui-resource-content .device-card {
    background: #3a3a3a;
    border-color: #505050;
  }
  
  :global(.dark-mode) .ui-resource-content .device-card h4 {
    color: #e0e0e0;
  }
  
  :global(.dark-mode) .ui-resource-content .device-card p {
    color: #a0a0a0;
  }
  
  /* 下拉菜单分隔线样式 */
  .dropdown-divider {
    height: 1px;
    background-color: #e2e8f0;
    margin: 6px 0;
    width: 100%;
  }
  
  :global(.dark-mode) .dropdown-divider {
    background-color: #404040;
  }
</style>