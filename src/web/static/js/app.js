/**
 * Common JavaScript utilities for the configuration editor.
 */

// Global API base URL
const API_BASE = '/api';

// Display a toast notification (using Bootstrap toasts)
function showToast(message, type = 'info', delay = 5000) {
    const toastContainer = document.getElementById('toast-container');
    if (!toastContainer) {
        // Create toast container if it doesn't exist
        const container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'position-fixed bottom-0 end-0 p-3';
        container.style.zIndex = '1050';
        document.body.appendChild(container);
    }

    const toastId = 'toast-' + Date.now();
    const toastHtml = `
        <div id="${toastId}" class="toast align-items-center text-bg-${type} border-0" role="alert">
            <div class="d-flex">
                <div class="toast-body">
                    ${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        </div>
    `;
    document.getElementById('toast-container').insertAdjacentHTML('beforeend', toastHtml);

    const toastEl = document.getElementById(toastId);
    const toast = new bootstrap.Toast(toastEl, { delay });
    toast.show();

    // Remove element after hide
    toastEl.addEventListener('hidden.bs.toast', () => {
        toastEl.remove();
    });
}

// Generic function to fetch JSON from API
async function fetchJSON(url, options = {}) {
    const response = await fetch(url, {
        headers: {
            'Content-Type': 'application/json',
            ...options.headers
        },
        ...options
    });

    if (!response.ok) {
        const error = await response.json().catch(() => ({ error: `HTTP ${response.status}` }));
        throw new Error(error.error || `HTTP ${response.status}`);
    }

    return await response.json();
}

// Save configuration via API
async function saveConfig(configName, data) {
    try {
        const result = await fetchJSON(`${API_BASE}/config/${configName}`, {
            method: 'POST',
            body: JSON.stringify(data)
        });
        showToast(result.message || '配置保存成功', 'success');
        return result;
    } catch (error) {
        showToast(`保存失败: ${error.message}`, 'danger');
        throw error;
    }
}

// Load configuration via API
async function loadConfig(configName) {
    try {
        const data = await fetchJSON(`${API_BASE}/config/${configName}`);
        return data;
    } catch (error) {
        showToast(`加载失败: ${error.message}`, 'danger');
        throw error;
    }
}

// Delete account
async function deleteAccount(accountId, accountName) {
    if (!confirm(`确定要删除账户 "${accountName}" (ID: ${accountId}) 吗？此操作无法撤销。`)) {
        return;
    }

    try {
        const result = await fetchJSON(`${API_BASE}/accounts/${accountId}`, {
            method: 'DELETE'
        });
        showToast(result.message, 'success');
        // Reload the page after a short delay
        setTimeout(() => location.reload(), 1500);
    } catch (error) {
        showToast(`删除失败: ${error.message}`, 'danger');
    }
}

// Helper to format JSON for display
function formatJSON(obj) {
    return JSON.stringify(obj, null, 2);
}

// Initialize tooltips
document.addEventListener('DOMContentLoaded', function() {
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Auto‑dismiss alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert:not(.alert-permanent)');
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 5000);
    });

    // Confirm before leaving unsaved forms
    const unsavedForms = document.querySelectorAll('form[data-unsaved-warning]');
    let isDirty = false;
    unsavedForms.forEach(form => {
        form.addEventListener('change', () => isDirty = true);
        form.addEventListener('submit', () => isDirty = false);
    });

    window.addEventListener('beforeunload', (event) => {
        if (isDirty) {
            event.preventDefault();
            event.returnValue = '您有未保存的更改。确定要离开吗？';
        }
    });
});

// Export utilities for use in other scripts
window.ConfigEditor = {
    showToast,
    fetchJSON,
    saveConfig,
    loadConfig,
    deleteAccount,
    formatJSON
};

// ============================================================================
// 诊断功能模块
// ============================================================================

const DiagnosticManager = {
    // 诊断步骤定义（与后端一致）
    steps: [
        { id: 'config_validation', name: '配置文件完整性验证', description: '验证所有必需配置文件的存在性和格式正确性' },
        { id: 'outlook_com_test', name: 'Outlook COM连接测试', description: '尝试初始化Outlook COM对象，验证连接是否成功' },
        { id: 'outlook_mailbox_access', name: 'Outlook邮箱访问测试', description: '通过MAPI命名空间访问默认邮箱文件夹' },
        { id: 'email_sending_test', name: '邮件发送能力测试', description: '发送测试邮件到配置的邮箱地址（自己给自己发信）' },
        { id: 'deepseek_api_test', name: 'DeepSeek API连通性测试', description: '调用DeepSeek API健康检查端点' },
        { id: 'mcp_server_test', name: 'MCP服务器连通性测试', description: '连接MCP内存服务器，验证可用性' },
        { id: 'auto_reply_logic_test', name: '自动回复逻辑测试', description: '模拟邮件，通过人设引擎生成回复' },
        { id: 'system_resources_check', name: '系统资源检查', description: '检查日志文件、数据库连接、磁盘空间' }
    ],

    currentTaskId: null,
    pollInterval: null,
    isRunning: false,

    // 初始化模态框和事件监听
    init() {
        const runBtn = document.getElementById('btn-run-diagnostic');
        if (runBtn) {
            runBtn.addEventListener('click', () => this.showModal());
        }

        const startBtn = document.getElementById('btn-start-diagnostic');
        if (startBtn) {
            startBtn.addEventListener('click', () => this.startDiagnostic());
        }

        const cancelBtn = document.getElementById('btn-cancel-diagnostic');
        if (cancelBtn) {
            cancelBtn.addEventListener('click', () => this.cancelDiagnostic());
        }

        this.renderStepsList();
    },

    // 显示诊断模态框
    showModal() {
        // 重置UI状态
        this.resetUI();
        const modal = new bootstrap.Modal(document.getElementById('diagnosticModal'));
        modal.show();
    },

    // 重置UI到初始状态
    resetUI() {
        document.getElementById('diagnostic-progress-bar').style.width = '0%';
        document.getElementById('diagnostic-progress-text').textContent = '0%';
        document.getElementById('diagnostic-log').textContent = '等待诊断开始...';
        document.getElementById('btn-start-diagnostic').disabled = false;
        document.getElementById('btn-cancel-diagnostic').disabled = true;
        document.getElementById('diagnostic-guidance').style.display = 'none';

        // 重置步骤状态
        this.steps.forEach(step => {
            const el = document.getElementById(`step-${step.id}`);
            if (el) {
                el.querySelector('.badge').className = 'badge bg-secondary';
                el.querySelector('.badge').textContent = '等待';
            }
        });
    },

    // 渲染步骤列表
    renderStepsList() {
        const list = document.getElementById('diagnostic-steps-list');
        list.innerHTML = '';
        this.steps.forEach(step => {
            const item = document.createElement('div');
            item.id = `step-${step.id}`;
            item.className = 'list-group-item d-flex justify-content-between align-items-center';
            item.innerHTML = `
                <div>
                    <strong>${step.name}</strong><br>
                    <small class="text-muted">${step.description}</small>
                </div>
                <span class="badge bg-secondary">等待</span>
            `;
            list.appendChild(item);
        });
    },

    // 更新步骤状态
    updateStepStatus(stepId, status, message = '') {
        const el = document.getElementById(`step-${stepId}`);
        if (!el) return;

        const badge = el.querySelector('.badge');
        badge.textContent = status;

        // 根据状态设置颜色
        const statusMap = {
            'pending': 'secondary',
            'running': 'primary',
            'success': 'success',
            'failed': 'danger',
            'skipped': 'warning'
        };
        badge.className = `badge bg-${statusMap[status] || 'secondary'}`;

        // 记录日志
        if (message) {
            this.log(`${stepId}: ${message}`);
        }
    },

    // 记录日志
    log(message) {
        const logEl = document.getElementById('diagnostic-log');
        const timestamp = new Date().toLocaleTimeString('zh-CN', { hour12: false });
        logEl.textContent += `\n[${timestamp}] ${message}`;
        logEl.scrollTop = logEl.scrollHeight;
    },

    // 更新总体进度
    updateProgress(progress) {
        const progressBar = document.getElementById('diagnostic-progress-bar');
        const progressText = document.getElementById('diagnostic-progress-text');
        progressBar.style.width = `${progress}%`;
        progressText.textContent = `${progress}%`;
    },

    // 开始诊断
    async startDiagnostic() {
        if (this.isRunning) {
            ConfigEditor.showToast('诊断已在运行中', 'warning');
            return;
        }

        this.resetUI();
        this.isRunning = true;
        this.log('正在启动诊断...');
        document.getElementById('btn-start-diagnostic').disabled = true;
        document.getElementById('btn-cancel-diagnostic').disabled = false;

        try {
            const response = await ConfigEditor.fetchJSON('/api/diagnostics/run', {
                method: 'POST',
                body: JSON.stringify({ options: {} })
            });
            this.currentTaskId = response.task_id;
            this.log(`诊断任务已创建，任务ID: ${this.currentTaskId}`);
            this.pollInterval = setInterval(() => this.pollStatus(), 1000);
        } catch (error) {
            this.log(`启动诊断失败: ${error.message}`);
            ConfigEditor.showToast(`启动失败: ${error.message}`, 'danger');
            this.isRunning = false;
            document.getElementById('btn-start-diagnostic').disabled = false;
            document.getElementById('btn-cancel-diagnostic').disabled = true;
        }
    },

    // 轮询状态
    async pollStatus() {
        if (!this.currentTaskId) return;

        try {
            const status = await ConfigEditor.fetchJSON(`/api/diagnostics/status/${this.currentTaskId}?details=true`);
            this.updateUI(status);

            if (status.status === 'completed' || status.status === 'failed' || status.status === 'cancelled') {
                this.stopPolling();
                this.isRunning = false;
                document.getElementById('btn-cancel-diagnostic').disabled = true;
                document.getElementById('btn-start-diagnostic').disabled = false;

                // 获取最终结果
                if (status.status === 'completed') {
                    const results = await ConfigEditor.fetchJSON(`/api/diagnostics/results/${this.currentTaskId}`);
                    this.showResults(results);
                } else if (status.status === 'failed') {
                    this.log(`诊断失败: ${status.error || '未知错误'}`);
                    ConfigEditor.showToast('诊断失败', 'danger');
                } else if (status.status === 'cancelled') {
                    this.log('诊断已取消');
                    ConfigEditor.showToast('诊断已取消', 'info');
                }
            }
        } catch (error) {
            this.log(`轮询状态失败: ${error.message}`);
            // 继续轮询，可能只是临时网络问题
        }
    },

    // 根据状态数据更新UI
    updateUI(status) {
        // 更新总体进度
        this.updateProgress(status.progress || 0);

        // 更新每个步骤的状态
        if (status.step_results) {
            Object.entries(status.step_results).forEach(([stepId, stepStatus]) => {
                this.updateStepStatus(stepId, stepStatus.status, stepStatus.result?.message || '');
            });
        }

        // 更新日志
        if (status.logs) {
            status.logs.forEach(log => this.log(log));
        }
    },

    // 显示诊断结果
    showResults(results) {
        this.log('诊断完成！');
        ConfigEditor.showToast('诊断完成', 'success');

        // 显示错误指引（如果有错误）
        const guidance = results.guidance || {};
        const hasGuidance = Object.keys(guidance).length > 0;
        if (hasGuidance) {
            const guidanceEl = document.getElementById('diagnostic-guidance');
            const contentEl = document.getElementById('guidance-content');
            contentEl.innerHTML = '';
            Object.entries(guidance).forEach(([stepId, guidanceText]) => {
                const step = this.steps.find(s => s.id === stepId);
                const stepName = step ? step.name : stepId;
                contentEl.innerHTML += `<p><strong>${stepName}:</strong> ${guidanceText}</p>`;
            });
            guidanceEl.style.display = 'block';
        }
    },

    // 停止轮询
    stopPolling() {
        if (this.pollInterval) {
            clearInterval(this.pollInterval);
            this.pollInterval = null;
        }
    },

    // 取消诊断
    async cancelDiagnostic() {
        if (!this.currentTaskId || !this.isRunning) {
            return;
        }

        if (!confirm('确定要取消正在进行的诊断吗？')) {
            return;
        }

        try {
            await ConfigEditor.fetchJSON(`/api/diagnostics/cancel/${this.currentTaskId}`, {
                method: 'POST'
            });
            this.log('正在取消诊断...');
        } catch (error) {
            this.log(`取消请求失败: ${error.message}`);
        }
    }
};

// 在DOM加载后初始化诊断管理器
document.addEventListener('DOMContentLoaded', () => {
    DiagnosticManager.init();
});

// 将诊断管理器暴露给全局
window.DiagnosticManager = DiagnosticManager;