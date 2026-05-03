function showToast(message, type = 'info') {
    const toastContainer = $('.toast-container');
    if (toastContainer.length === 0) {
        $('body').append('<div class="toast-container"></div>');
    }
    
    const toastId = 'toast_' + Date.now();
    const toastHtml = `
        <div id="${toastId}" class="toast ${type} show" role="alert">
            <div class="toast-body">
                ${message}
            </div>
        </div>
    `;
    
    $('.toast-container').append(toastHtml);
    
    setTimeout(() => {
        $(`#${toastId}`).fadeOut(300, function() {
            $(this).remove();
        });
    }, 3000);
}

function formatDuration(seconds) {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    
    if (hours > 0) {
        return `${hours}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    }
    return `${minutes}:${secs.toString().padStart(2, '0')}`;
}

function parseTime(timeStr) {
    const parts = timeStr.split(':');
    if (parts.length === 3) {
        return parseInt(parts[0]) * 3600 + parseInt(parts[1]) * 60 + parseInt(parts[2]);
    } else if (parts.length === 2) {
        return parseInt(parts[0]) * 60 + parseInt(parts[1]);
    }
    return parseInt(timeStr);
}

class ActivityMonitor {
    constructor(options = {}) {
        this.heartbeatInterval = options.heartbeatInterval || 5000;
        this.apiEndpoint = options.apiEndpoint || '/api/activity/heartbeat';
        this.examAttemptId = options.examAttemptId || null;
        this.pageName = options.pageName || window.location.pathname;
        this.isWindowFocused = true;
        this.lastActivityTime = Date.now();
        this.heartbeatTimer = null;
        this.callbacks = {
            onFocusLost: options.onFocusLost || null,
            onFocusGained: options.onFocusGained || null,
            onInactivity: options.onInactivity || null
        };
        
        this.init();
    }
    
    init() {
        this.bindEvents();
        this.startHeartbeat();
    }
    
    bindEvents() {
        $(window).on('focus', () => {
            this.isWindowFocused = true;
            this.lastActivityTime = Date.now();
            if (this.callbacks.onFocusGained) {
                this.callbacks.onFocusGained();
            }
        });
        
        $(window).on('blur', () => {
            this.isWindowFocused = false;
            if (this.callbacks.onFocusLost) {
                this.callbacks.onFocusLost();
            }
        });
        
        $(document).on('mousemove keydown click scroll', () => {
            this.lastActivityTime = Date.now();
        });
        
        $(document).on('visibilitychange', () => {
            if (document.hidden) {
                this.isWindowFocused = false;
                if (this.callbacks.onFocusLost) {
                    this.callbacks.onFocusLost();
                }
            } else {
                this.isWindowFocused = true;
                this.lastActivityTime = Date.now();
                if (this.callbacks.onFocusGained) {
                    this.callbacks.onFocusGained();
                }
            }
        });
        
        $(document).on('mouseleave', () => {
            this.isWindowFocused = false;
            if (this.callbacks.onFocusLost) {
                this.callbacks.onFocusLost();
            }
        });
        
        $(document).on('mouseenter', () => {
            this.isWindowFocused = true;
            this.lastActivityTime = Date.now();
            if (this.callbacks.onFocusGained) {
                this.callbacks.onFocusGained();
            }
        });
    }
    
    startHeartbeat() {
        this.sendHeartbeat();
        this.heartbeatTimer = setInterval(() => {
            this.sendHeartbeat();
        }, this.heartbeatInterval);
    }
    
    stopHeartbeat() {
        if (this.heartbeatTimer) {
            clearInterval(this.heartbeatTimer);
            this.heartbeatTimer = null;
        }
    }
    
    sendHeartbeat() {
        const data = {
            page: this.pageName,
            window_focused: this.isWindowFocused,
            exam_attempt_id: this.examAttemptId
        };
        
        $.ajax({
            url: this.apiEndpoint,
            method: 'POST',
            contentType: 'application/json',
            data: JSON.stringify(data),
            success: (response) => {
                console.debug('Heartbeat sent successfully');
            },
            error: (xhr, status, error) => {
                console.error('Heartbeat failed:', error);
            }
        });
    }
    
    isActive() {
        return this.isWindowFocused;
    }
    
    getInactivityTime() {
        return (Date.now() - this.lastActivityTime) / 1000;
    }
}

class AlertNotifier {
    constructor() {
        this.checkInterval = 10000;
        this.lastCheckTime = new Date().toISOString();
        this.checkTimer = null;
    }
    
    start() {
        this.checkAlerts();
        this.checkTimer = setInterval(() => {
            this.checkAlerts();
        }, this.checkInterval);
    }
    
    stop() {
        if (this.checkTimer) {
            clearInterval(this.checkTimer);
            this.checkTimer = null;
        }
    }
    
    checkAlerts() {
        $.ajax({
            url: '/api/alerts/recent',
            method: 'GET',
            data: {
                since: this.lastCheckTime,
                limit: 10
            },
            success: (response) => {
                if (response.success && response.alerts.length > 0) {
                    this.lastCheckTime = new Date().toISOString();
                    response.alerts.forEach(alert => {
                        this.showAlertNotification(alert);
                    });
                }
            },
            error: (xhr, status, error) => {
                console.error('Failed to check alerts:', error);
            }
        });
    }
    
    showAlertNotification(alert) {
        const severityClass = {
            'high': 'error',
            'medium': 'warning',
            'low': 'info'
        }[alert.severity] || 'info';
        
        const message = `
            <strong>作弊告警!</strong><br>
            学生: ${alert.student_name || alert.student_username}<br>
            类型: ${alert.alert_type}<br>
            ${alert.description}
        `;
        
        showToast(message, severityClass);
        
        this.playAlertSound();
    }
    
    playAlertSound() {
        try {
            const audioContext = new (window.AudioContext || window.webkitAudioContext)();
            const oscillator = audioContext.createOscillator();
            const gainNode = audioContext.createGain();
            
            oscillator.connect(gainNode);
            gainNode.connect(audioContext.destination);
            
            oscillator.frequency.value = 800;
            oscillator.type = 'sine';
            
            gainNode.gain.setValueAtTime(0.3, audioContext.currentTime);
            gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.5);
            
            oscillator.start(audioContext.currentTime);
            oscillator.stop(audioContext.currentTime + 0.5);
        } catch (e) {
            console.log('Audio not supported');
        }
    }
}

$(document).ready(function() {
    $('[data-bs-toggle="tooltip"]').tooltip();
    $('[data-bs-toggle="popover"]').popover();
    
    $('form').on('submit', function() {
        const submitBtn = $(this).find('button[type="submit"]');
        submitBtn.prop('disabled', true);
        submitBtn.html('<span class="loading-spinner me-2"></span>处理中...');
    });
    
    $('.confirm-delete').on('click', function(e) {
        e.preventDefault();
        const form = $(this).closest('form');
        const message = $(this).data('message') || '确定要删除吗？';
        
        if (confirm(message)) {
            form.submit();
        }
    });
    
    $('.number-input').on('input', function() {
        this.value = this.value.replace(/[^0-9.]/g, '');
    });
    
    $('.date-input').on('change', function() {
        const date = new Date(this.value);
        if (date > new Date()) {
            showToast('日期不能是未来时间', 'warning');
            this.value = '';
        }
    });
});
