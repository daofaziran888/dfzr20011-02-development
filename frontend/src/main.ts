import { createApp } from 'vue'

import App from './App.vue'
import router from './router'
import './styles/global.css'
import { setupAutoSync } from './utils/offline-queue'

const app = createApp(App)
app.use(router)
app.mount('#app')

// 注册 PWA Service Worker
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => {
    // 静默失败，非关键功能
  })
}

// 启动离线自动同步
setupAutoSync()