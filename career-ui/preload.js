const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('api', {
  // Display
  getJobs: (includeDismissed) => ipcRenderer.invoke('jobs:getAll', includeDismissed),
  getJobById: (rowid) => ipcRenderer.invoke('jobs:getById', rowid),
  getStats: () => ipcRenderer.invoke('stats:get'),
  getProfile: () => ipcRenderer.invoke('profile:get'),

  // Mutations
  applyJob: (rowid) => ipcRenderer.invoke('jobs:apply', rowid),
  dismissJob: (rowid) => ipcRenderer.invoke('jobs:dismiss', rowid),
  openJob: (rowid) => ipcRenderer.invoke('jobs:open', rowid),
  saveProfile: (data) => ipcRenderer.invoke('profile:save', data),

  // Long-running ops
  runFetch: () => ipcRenderer.invoke('fetch:run'),
  runScore: () => ipcRenderer.invoke('score:run'),

  // Push events from main process
  onFetchProgress: (cb) => ipcRenderer.on('fetch:progress', (_, line) => cb(line)),
  onFetchDone: (cb) => ipcRenderer.on('fetch:done', (_, result) => cb(result)),
  onScoreProgress: (cb) => ipcRenderer.on('score:progress', (_, line) => cb(line)),
  onScoreDone: (cb) => ipcRenderer.on('score:done', (_, result) => cb(result)),
  onEnvWarning: (cb) => ipcRenderer.on('env:warning', (_, missing) => cb(missing)),
})
