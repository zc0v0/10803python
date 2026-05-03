class VideoPlayer {
    constructor(options = {}) {
        this.videoElement = options.videoElement || 'video-player';
        this.materialId = options.materialId;
        this.progressUpdateInterval = options.progressUpdateInterval || 5000;
        this.apiEndpoint = options.apiEndpoint || '/api/video/progress';
        
        this.video = document.getElementById(this.videoElement);
        this.progressTimer = null;
        this.activityMonitor = null;
        this.currentPosition = 0;
        this.totalDuration = 0;
        this.isPlaying = false;
        this.lastProgressUpdate = 0;
        
        this.callbacks = {
            onProgress: options.onProgress || null,
            onComplete: options.onComplete || null,
            onFocusLost: options.onFocusLost || null,
            onFocusGained: options.onFocusGained || null
        };
        
        this.init();
    }
    
    init() {
        if (!this.video) {
            console.error('Video element not found');
            return;
        }
        
        this.bindVideoEvents();
        this.bindWindowEvents();
        this.loadProgress();
        this.startProgressTracking();
        
        this.activityMonitor = new ActivityMonitor({
            heartbeatInterval: 5000,
            examAttemptId: null,
            pageName: 'video_player_' + this.materialId,
            onFocusLost: () => this.handleFocusLost(),
            onFocusGained: () => this.handleFocusGained()
        });
    }
    
    bindVideoEvents() {
        $(this.video).on('loadedmetadata', () => {
            this.totalDuration = this.video.duration;
            this.updateProgressUI();
        });
        
        $(this.video).on('timeupdate', () => {
            this.currentPosition = this.video.currentTime;
            this.updateProgressUI();
        });
        
        $(this.video).on('play', () => {
            this.isPlaying = true;
        });
        
        $(this.video).on('pause', () => {
            this.isPlaying = false;
            this.sendProgressUpdate();
        });
        
        $(this.video).on('ended', () => {
            this.isPlaying = false;
            this.handleVideoComplete();
        });
        
        $(this.video).on('seeked', () => {
            this.sendProgressUpdate();
        });
    }
    
    bindWindowEvents() {
        $(window).on('beforeunload', () => {
            this.sendProgressUpdate();
            if (this.activityMonitor) {
                this.activityMonitor.stopHeartbeat();
            }
        });
        
        $(window).on('blur', () => {
            if (this.isPlaying) {
                this.showWarning('检测到窗口失去焦点，请保持在视频播放页面');
            }
        });
    }
    
    loadProgress() {
        $.ajax({
            url: `/api/video/progress/${this.materialId}`,
            method: 'GET',
            success: (response) => {
                if (response.success && response.progress) {
                    const progress = response.progress;
                    this.currentPosition = progress.current_position || 0;
                    
                    if (this.video && this.currentPosition > 0) {
                        this.video.currentTime = this.currentPosition;
                    }
                    
                    if (progress.is_completed) {
                        this.showCompletionMessage();
                    }
                    
                    this.updateProgressUI();
                }
            },
            error: (xhr, status, error) => {
                console.error('Failed to load progress:', error);
            }
        });
    }
    
    startProgressTracking() {
        this.progressTimer = setInterval(() => {
            if (this.isPlaying) {
                const now = Date.now();
                if (now - this.lastProgressUpdate >= this.progressUpdateInterval) {
                    this.sendProgressUpdate();
                    this.lastProgressUpdate = now;
                }
            }
        }, 1000);
    }
    
    stopProgressTracking() {
        if (this.progressTimer) {
            clearInterval(this.progressTimer);
            this.progressTimer = null;
        }
    }
    
    sendProgressUpdate() {
        if (!this.materialId) return;
        
        const data = {
            material_id: this.materialId,
            current_position: this.currentPosition,
            total_duration: this.totalDuration || this.video.duration,
            is_playing: this.isPlaying,
            window_focused: this.activityMonitor ? this.activityMonitor.isActive() : document.hasFocus()
        };
        
        $.ajax({
            url: this.apiEndpoint,
            method: 'POST',
            contentType: 'application/json',
            data: JSON.stringify(data),
            success: (response) => {
                if (response.success && response.progress) {
                    if (response.progress.is_completed && this.callbacks.onComplete) {
                        this.callbacks.onComplete(response.progress);
                    }
                    if (this.callbacks.onProgress) {
                        this.callbacks.onProgress(response.progress);
                    }
                }
            },
            error: (xhr, status, error) => {
                console.error('Failed to update progress:', error);
            }
        });
    }
    
    updateProgressUI() {
        const progressPercent = this.totalDuration > 0 
            ? (this.currentPosition / this.totalDuration * 100) 
            : 0;
        
        const progressBar = $('.video-progress-bar');
        if (progressBar.length > 0) {
            progressBar.css('width', `${progressPercent}%`);
        }
        
        const timeDisplay = $('.time-display');
        if (timeDisplay.length > 0) {
            timeDisplay.text(`${formatDuration(this.currentPosition)} / ${formatDuration(this.totalDuration)}`);
        }
        
        const progressText = $('.progress-percent');
        if (progressText.length > 0) {
            progressText.text(`${progressPercent.toFixed(1)}%`);
        }
    }
    
    handleFocusLost() {
        this.showWarning('⚠️ 检测到离开视频页面，请保持在播放界面');
        
        if (this.callbacks.onFocusLost) {
            this.callbacks.onFocusLost();
        }
    }
    
    handleFocusGained() {
        this.hideWarning();
        
        if (this.callbacks.onFocusGained) {
            this.callbacks.onFocusGained();
        }
    }
    
    handleVideoComplete() {
        this.sendProgressUpdate();
        this.showCompletionMessage();
        
        if (this.callbacks.onComplete) {
            this.callbacks.onComplete({
                completion_percentage: 100,
                is_completed: true
            });
        }
    }
    
    showWarning(message) {
        let warningDiv = $('.video-warning');
        if (warningDiv.length === 0) {
            warningDiv = $('<div class="video-warning alert alert-warning alert-dismissible fade show" role="alert"></div>');
            $('body').prepend(warningDiv);
        }
        
        warningDiv.html(`
            <strong>注意!</strong> ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `);
        
        warningDiv.addClass('show');
        
        setTimeout(() => {
            warningDiv.alert('close');
        }, 5000);
    }
    
    hideWarning() {
        $('.video-warning').alert('close');
    }
    
    showCompletionMessage() {
        showToast('🎉 恭喜！您已完成本课件的学习！', 'success');
        
        const completionBadge = $('.completion-badge');
        if (completionBadge.length > 0) {
            completionBadge.removeClass('d-none');
        }
    }
    
    play() {
        if (this.video) {
            this.video.play();
        }
    }
    
    pause() {
        if (this.video) {
            this.video.pause();
        }
    }
    
    seek(seconds) {
        if (this.video) {
            this.video.currentTime = seconds;
        }
    }
    
    destroy() {
        this.stopProgressTracking();
        if (this.activityMonitor) {
            this.activityMonitor.stopHeartbeat();
        }
        if (this.video) {
            $(this.video).off();
        }
    }
}

$(document).ready(function() {
    const videoElement = $('#video-player');
    if (videoElement.length > 0) {
        const materialId = videoElement.data('material-id');
        
        if (materialId) {
            const player = new VideoPlayer({
                videoElement: 'video-player',
                materialId: materialId,
                onProgress: (progress) => {
                    console.log('Progress updated:', progress);
                },
                onComplete: (progress) => {
                    console.log('Video completed:', progress);
                }
            });
        }
    }
    
    $('.back-to-course').on('click', function(e) {
        e.preventDefault();
        const video = $('#video-player')[0];
        if (video && !video.paused) {
            video.pause();
        }
        
        setTimeout(() => {
            window.location.href = $(this).attr('href');
        }, 500);
    });
    
    $('.fullscreen-btn').on('click', function() {
        const video = $('#video-player')[0];
        if (video) {
            if (video.requestFullscreen) {
                video.requestFullscreen();
            } else if (video.webkitRequestFullscreen) {
                video.webkitRequestFullscreen();
            } else if (video.msRequestFullscreen) {
                video.msRequestFullscreen();
            }
        }
    });
    
    $('.speed-control').on('change', function() {
        const video = $('#video-player')[0];
        if (video) {
            video.playbackRate = parseFloat($(this).val());
            showToast(`播放速度: ${$(this).val()}x`, 'info');
        }
    });
});
