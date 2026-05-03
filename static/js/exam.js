class ExamManager {
    constructor(options = {}) {
        this.examId = options.examId;
        this.attemptId = options.attemptId;
        this.duration = options.duration || 60;
        this.questions = options.questions || [];
        this.currentQuestionIndex = 0;
        this.answers = {};
        this.questionStartTimes = {};
        this.activityMonitor = null;
        this.timerInterval = null;
        this.remainingTime = this.duration * 60;
        this.isSubmitted = false;
        this.warningShown = false;
        
        this.apiEndpoints = {
            startExam: `/api/exam/start/${this.examId}`,
            submitAnswer: '/api/exam/answer',
            submitExam: `/api/exam/submit/${this.attemptId}`,
            heartbeat: '/api/activity/heartbeat'
        };
        
        this.callbacks = {
            onTimeWarning: options.onTimeWarning || null,
            onTimeUp: options.onTimeUp || null,
            onFocusLost: options.onFocusLost || null,
            onFocusGained: options.onFocusGained || null,
            onSubmit: options.onSubmit || null
        };
        
        this.init();
    }
    
    init() {
        this.bindEvents();
        this.startTimer();
        this.startActivityMonitoring();
        this.showQuestion(0);
        this.warnAboutFullscreen();
    }
    
    bindEvents() {
        $('.question-option').on('change', (e) => {
            const questionId = $(e.target).closest('.question-card').data('question-id');
            this.saveAnswer(questionId);
        });
        
        $('.next-question').on('click', () => {
            this.nextQuestion();
        });
        
        $('.prev-question').on('click', () => {
            this.prevQuestion();
        });
        
        $('.question-nav-item').on('click', (e) => {
            const index = $(e.target).data('index');
            this.showQuestion(index);
        });
        
        $('.submit-exam').on('click', () => {
            this.confirmSubmit();
        });
        
        $(window).on('beforeunload', (e) => {
            if (!this.isSubmitted) {
                e.preventDefault();
                e.returnValue = '您确定要离开考试页面吗？未提交的答案将丢失。';
                return e.returnValue;
            }
        });
        
        $(window).on('resize', () => {
            this.checkWindowSize();
        });
        
        $(document).on('keydown', (e) => {
            if (this.isCopyPasteEvent(e)) {
                this.handleCopyPasteAttempt();
                e.preventDefault();
                return false;
            }
            
            if (e.key === 'F12' || (e.ctrlKey && e.shiftKey && e.key === 'I')) {
                this.handleDevToolsAttempt();
                e.preventDefault();
                return false;
            }
        });
        
        $(document).on('contextmenu', (e) => {
            e.preventDefault();
            this.handleRightClick();
            return false;
        });
    }
    
    startActivityMonitoring() {
        this.activityMonitor = new ActivityMonitor({
            heartbeatInterval: 3000,
            examAttemptId: this.attemptId,
            pageName: 'exam_' + this.examId,
            onFocusLost: () => this.handleFocusLost(),
            onFocusGained: () => this.handleFocusGained()
        });
    }
    
    startTimer() {
        this.updateTimerDisplay();
        
        this.timerInterval = setInterval(() => {
            this.remainingTime--;
            this.updateTimerDisplay();
            
            if (this.remainingTime <= 300 && !this.warningShown) {
                this.showTimeWarning();
                this.warningShown = true;
            }
            
            if (this.remainingTime <= 0) {
                this.handleTimeUp();
            }
        }, 1000);
    }
    
    stopTimer() {
        if (this.timerInterval) {
            clearInterval(this.timerInterval);
            this.timerInterval = null;
        }
    }
    
    updateTimerDisplay() {
        const minutes = Math.floor(this.remainingTime / 60);
        const seconds = this.remainingTime % 60;
        
        const timerDisplay = $('.timer-display');
        timerDisplay.text(`${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`);
        
        timerDisplay.removeClass('warning danger');
        if (this.remainingTime <= 60) {
            timerDisplay.addClass('danger');
        } else if (this.remainingTime <= 300) {
            timerDisplay.addClass('warning');
        }
    }
    
    showQuestion(index) {
        if (index < 0 || index >= this.questions.length) return;
        
        const currentQuestionId = this.getCurrentQuestionId();
        if (currentQuestionId) {
            this.recordQuestionTime(currentQuestionId);
        }
        
        this.currentQuestionIndex = index;
        
        $('.question-card').addClass('d-none');
        $(`.question-card[data-index="${index}"]`).removeClass('d-none');
        
        $('.question-nav-item').removeClass('active');
        $(`.question-nav-item[data-index="${index}"]`).addClass('active');
        
        const question = this.questions[index];
        this.questionStartTimes[question.id] = Date.now();
        
        this.updateNavigationButtons();
    }
    
    nextQuestion() {
        if (this.currentQuestionIndex < this.questions.length - 1) {
            this.showQuestion(this.currentQuestionIndex + 1);
        }
    }
    
    prevQuestion() {
        if (this.currentQuestionIndex > 0) {
            this.showQuestion(this.currentQuestionIndex - 1);
        }
    }
    
    updateNavigationButtons() {
        $('.prev-question').prop('disabled', this.currentQuestionIndex === 0);
        
        if (this.currentQuestionIndex === this.questions.length - 1) {
            $('.next-question').addClass('d-none');
            $('.submit-exam').removeClass('d-none');
        } else {
            $('.next-question').removeClass('d-none');
            $('.submit-exam').addClass('d-none');
        }
    }
    
    getCurrentQuestionId() {
        if (this.currentQuestionIndex >= 0 && this.currentQuestionIndex < this.questions.length) {
            return this.questions[this.currentQuestionIndex].id;
        }
        return null;
    }
    
    saveAnswer(questionId) {
        const questionCard = $(`.question-card[data-question-id="${questionId}"]`);
        const questionType = questionCard.data('question-type');
        
        let answer = null;
        
        if (questionType === 'multiple_choice' || questionType === 'true_false') {
            answer = questionCard.find('input[type="radio"]:checked').val();
        } else if (questionType === 'multiple_select') {
            answer = questionCard.find('input[type="checkbox"]:checked').map(function() {
                return $(this).val();
            }).get();
        } else if (questionType === 'text') {
            answer = questionCard.find('textarea').val();
        }
        
        this.answers[questionId] = answer;
        
        const navItem = $(`.question-nav-item[data-question-id="${questionId}"]`);
        if (answer !== null && answer !== '' && (Array.isArray(answer) ? answer.length > 0 : true)) {
            navItem.addClass('answered');
        }
        
        const timeSpent = this.recordQuestionTime(questionId);
        this.submitAnswerToServer(questionId, answer, timeSpent);
    }
    
    recordQuestionTime(questionId) {
        if (this.questionStartTimes[questionId]) {
            const timeSpent = (Date.now() - this.questionStartTimes[questionId]) / 1000;
            return timeSpent;
        }
        return 0;
    }
    
    submitAnswerToServer(questionId, answer, timeSpent) {
        const data = {
            attempt_id: this.attemptId,
            question_id: questionId,
            answer: answer,
            time_spent: timeSpent,
            window_focused: this.activityMonitor ? this.activityMonitor.isActive() : document.hasFocus()
        };
        
        $.ajax({
            url: this.apiEndpoints.submitAnswer,
            method: 'POST',
            contentType: 'application/json',
            data: JSON.stringify(data),
            success: (response) => {
                console.debug('Answer submitted successfully');
            },
            error: (xhr, status, error) => {
                console.error('Failed to submit answer:', error);
            }
        });
    }
    
    confirmSubmit() {
        const unanswered = this.getUnansweredCount();
        
        let message = '您确定要提交考试吗？';
        if (unanswered > 0) {
            message = `您还有 ${unanswered} 道题目未作答。确定要提交吗？`;
        }
        
        if (confirm(message)) {
            this.submitExam();
        }
    }
    
    getUnansweredCount() {
        let count = 0;
        for (const question of this.questions) {
            const answer = this.answers[question.id];
            if (answer === null || answer === undefined || answer === '' || 
                (Array.isArray(answer) && answer.length === 0)) {
                count++;
            }
        }
        return count;
    }
    
    submitExam() {
        if (this.isSubmitted) return;
        
        this.isSubmitted = true;
        this.stopTimer();
        if (this.activityMonitor) {
            this.activityMonitor.stopHeartbeat();
        }
        
        $(window).off('beforeunload');
        
        showToast('正在提交考试...', 'info');
        
        $.ajax({
            url: this.apiEndpoints.submitExam,
            method: 'POST',
            contentType: 'application/json',
            data: JSON.stringify({}),
            success: (response) => {
                if (response.success) {
                    showToast('考试提交成功！', 'success');
                    
                    if (this.callbacks.onSubmit) {
                        this.callbacks.onSubmit(response.result);
                    }
                    
                    setTimeout(() => {
                        window.location.href = `/student/exam/${this.examId}/results`;
                    }, 1500);
                }
            },
            error: (xhr, status, error) => {
                console.error('Failed to submit exam:', error);
                showToast('提交失败，请重试', 'error');
                this.isSubmitted = false;
            }
        });
    }
    
    handleTimeUp() {
        this.stopTimer();
        showToast('考试时间到，正在自动提交...', 'warning');
        
        if (this.callbacks.onTimeUp) {
            this.callbacks.onTimeUp();
        }
        
        this.submitExam();
    }
    
    showTimeWarning() {
        showToast('⚠️ 考试剩余时间不足5分钟！', 'warning');
        
        if (this.callbacks.onTimeWarning) {
            this.callbacks.onTimeWarning();
        }
    }
    
    handleFocusLost() {
        this.showWarning('⚠️ 检测到离开考试页面！请保持在考试界面。');
        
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
    
    handleCopyPasteAttempt() {
        this.showWarning('⚠️ 检测到复制粘贴操作！考试期间禁止复制粘贴。');
    }
    
    handleDevToolsAttempt() {
        this.showWarning('⚠️ 检测到开发者工具尝试！请勿尝试作弊。');
    }
    
    handleRightClick() {
        this.showWarning('⚠️ 考试期间禁止右键操作。');
    }
    
    isCopyPasteEvent(e) {
        return (e.ctrlKey || e.metaKey) && 
               (e.key === 'c' || e.key === 'v' || e.key === 'x' || e.key === 'a');
    }
    
    checkWindowSize() {
        const minWidth = 800;
        const minHeight = 600;
        
        if (window.innerWidth < minWidth || window.innerHeight < minHeight) {
            this.showWarning('⚠️ 窗口尺寸过小，请保持合适的窗口大小。');
        }
    }
    
    warnAboutFullscreen() {
        showToast('💡 提示：考试期间请保持在当前页面，切屏行为将被记录。', 'info');
    }
    
    showWarning(message) {
        let warningDiv = $('.exam-warning');
        if (warningDiv.length === 0) {
            warningDiv = $('<div class="exam-warning"></div>');
            $('body').prepend(warningDiv);
        }
        
        warningDiv.text(message);
        warningDiv.addClass('visible');
        
        setTimeout(() => {
            warningDiv.removeClass('visible');
        }, 5000);
    }
    
    hideWarning() {
        $('.exam-warning').removeClass('visible');
    }
    
    destroy() {
        this.stopTimer();
        if (this.activityMonitor) {
            this.activityMonitor.stopHeartbeat();
        }
        $(window).off();
        $(document).off();
    }
}

$(document).ready(function() {
    const examContainer = $('.exam-container');
    if (examContainer.length > 0) {
        const examId = examContainer.data('exam-id');
        const attemptId = examContainer.data('attempt-id');
        const duration = examContainer.data('duration');
        
        if (examId && attemptId) {
            const questions = window.examQuestions || [];
            
            const examManager = new ExamManager({
                examId: examId,
                attemptId: attemptId,
                duration: duration,
                questions: questions,
                onTimeWarning: () => {
                    console.log('Time warning triggered');
                },
                onTimeUp: () => {
                    console.log('Time up');
                },
                onFocusLost: () => {
                    console.log('Focus lost - cheating behavior detected');
                },
                onSubmit: (result) => {
                    console.log('Exam submitted:', result);
                }
            });
        }
    }
    
    $('.start-exam-btn').on('click', function(e) {
        e.preventDefault();
        const examId = $(this).data('exam-id');
        
        if (confirm('确定要开始考试吗？考试开始后将无法暂停。\n\n⚠️ 注意：考试期间禁止切屏、复制粘贴等行为，所有操作将被监控。')) {
            $.ajax({
                url: `/api/exam/start/${examId}`,
                method: 'POST',
                contentType: 'application/json',
                success: (response) => {
                    if (response.success) {
                        window.examQuestions = response.questions;
                        
                        showToast('考试开始！', 'success');
                        
                        setTimeout(() => {
                            window.location.reload();
                        }, 500);
                    } else {
                        showToast(response.message || '无法开始考试', 'error');
                    }
                },
                error: (xhr, status, error) => {
                    showToast('开始考试失败，请重试', 'error');
                }
            });
        }
    });
});
