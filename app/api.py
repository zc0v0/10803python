from datetime import datetime, timedelta
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from app import db
from app.models import (
    User, Course, CourseMaterial, VideoProgress, 
    Exam, ExamAttempt, ExamAnswer, Question,
    UserActivity, CheatingAlert, Grade, Enrollment
)
from config import config
import json

api = Blueprint('api', __name__)
current_config = config['default']

@api.route('/video/progress', methods=['POST'])
@login_required
def update_video_progress():
    data = request.get_json()
    material_id = data.get('material_id')
    current_position = data.get('current_position', 0)
    total_duration = data.get('total_duration', 0)
    is_playing = data.get('is_playing', False)
    window_focused = data.get('window_focused', True)
    
    if not material_id:
        return jsonify({'success': False, 'message': '缺少课件ID'}), 400
    
    material = CourseMaterial.query.get(material_id)
    if not material:
        return jsonify({'success': False, 'message': '课件不存在'}), 404
    
    progress = VideoProgress.query.filter_by(
        student_id=current_user.id,
        material_id=material_id
    ).first()
    
    if not progress:
        progress = VideoProgress(
            student_id=current_user.id,
            material_id=material_id,
            current_position=current_position,
            total_duration=total_duration
        )
        db.session.add(progress)
    
    progress.update_progress(current_position, total_duration)
    
    if total_duration > 0:
        completion_threshold = current_config.VIDEO_PLAYBACK['COMPLETION_THRESHOLD']
        if progress.completion_percentage >= completion_threshold and not progress.is_completed:
            progress.is_completed = True
            progress.completed_at = datetime.utcnow()
    
    activity = UserActivity(
        user_id=current_user.id,
        activity_type='video_playback',
        description=f'观看课件: {material.title}, 进度: {progress.completion_percentage:.1f}%',
        window_focused=window_focused
    )
    db.session.add(activity)
    
    if not window_focused:
        cheating_config = current_config.CHEATING_DETECTION
        recent_alerts = CheatingAlert.query.filter(
            CheatingAlert.student_id == current_user.id,
            CheatingAlert.alert_type == 'screen_switch',
            CheatingAlert.created_at >= datetime.utcnow() - timedelta(
                seconds=cheating_config['ALERT_COOLDOWN']
            )
        ).count()
        
        if recent_alerts < cheating_config['MAX_SCREEN_SWITCHES']:
            alert = CheatingAlert(
                student_id=current_user.id,
                course_id=material.course_id,
                alert_type='screen_switch',
                severity='medium' if recent_alerts >= 1 else 'low',
                description=f'检测到切屏行为 - 课件: {material.title}',
                evidence=json.dumps({
                    'material_id': material_id,
                    'position': current_position,
                    'timestamp': datetime.utcnow().isoformat()
                })
            )
            db.session.add(alert)
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'progress': {
            'current_position': progress.current_position,
            'completion_percentage': progress.completion_percentage,
            'is_completed': progress.is_completed,
            'total_watch_time': progress.total_watch_time
        }
    })

@api.route('/video/progress/<int:material_id>', methods=['GET'])
@login_required
def get_video_progress(material_id):
    progress = VideoProgress.query.filter_by(
        student_id=current_user.id,
        material_id=material_id
    ).first()
    
    if not progress:
        return jsonify({
            'success': True,
            'progress': {
                'current_position': 0,
                'completion_percentage': 0,
                'is_completed': False,
                'total_watch_time': 0
            }
        })
    
    return jsonify({
        'success': True,
        'progress': {
            'current_position': progress.current_position,
            'completion_percentage': progress.completion_percentage,
            'is_completed': progress.is_completed,
            'total_watch_time': progress.total_watch_time,
            'watch_count': progress.watch_count,
            'last_watched_at': progress.last_watched_at.isoformat() if progress.last_watched_at else None
        }
    })

@api.route('/exam/start/<int:exam_id>', methods=['POST'])
@login_required
def start_exam(exam_id):
    exam = Exam.query.get(exam_id)
    if not exam:
        return jsonify({'success': False, 'message': '考试不存在'}), 404
    
    if not exam.is_published:
        return jsonify({'success': False, 'message': '考试未发布'}), 403
    
    if exam.start_time and datetime.utcnow() < exam.start_time:
        return jsonify({'success': False, 'message': '考试尚未开始'}), 403
    
    if exam.end_time and datetime.utcnow() > exam.end_time:
        return jsonify({'success': False, 'message': '考试已结束'}), 403
    
    enrollment = Enrollment.query.filter_by(
        student_id=current_user.id,
        course_id=exam.course_id
    ).first()
    if not enrollment:
        return jsonify({'success': False, 'message': '未选修该课程'}), 403
    
    existing_attempts = ExamAttempt.query.filter_by(
        student_id=current_user.id,
        exam_id=exam_id
    ).count()
    
    if existing_attempts >= exam.max_attempts and not exam.allow_retake:
        return jsonify({'success': False, 'message': '已达到最大考试次数'}), 403
    
    attempt = ExamAttempt(
        student_id=current_user.id,
        exam_id=exam_id,
        attempt_number=existing_attempts + 1
    )
    db.session.add(attempt)
    
    activity = UserActivity(
        user_id=current_user.id,
        exam_attempt_id=attempt.id,
        activity_type='exam_start',
        description=f'开始考试: {exam.title}',
        window_focused=True
    )
    db.session.add(activity)
    
    db.session.commit()
    
    questions = exam.questions.order_by(Question.order_index).all()
    if exam.shuffle_questions:
        import random
        random.shuffle(questions)
    
    questions_data = []
    for q in questions:
        options = json.loads(q.options) if q.options else []
        questions_data.append({
            'id': q.id,
            'type': q.question_type,
            'content': q.content,
            'options': options,
            'points': q.points
        })
    
    return jsonify({
        'success': True,
        'attempt_id': attempt.id,
        'exam': {
            'id': exam.id,
            'title': exam.title,
            'duration': exam.duration,
            'total_points': exam.total_points,
            'passing_score': exam.passing_score
        },
        'questions': questions_data,
        'started_at': attempt.started_at.isoformat()
    })

@api.route('/exam/answer', methods=['POST'])
@login_required
def submit_answer():
    data = request.get_json()
    attempt_id = data.get('attempt_id')
    question_id = data.get('question_id')
    answer = data.get('answer')
    time_spent = data.get('time_spent', 0)
    window_focused = data.get('window_focused', True)
    
    if not all([attempt_id, question_id]):
        return jsonify({'success': False, 'message': '缺少必要参数'}), 400
    
    attempt = ExamAttempt.query.get(attempt_id)
    if not attempt or attempt.student_id != current_user.id:
        return jsonify({'success': False, 'message': '考试记录不存在'}), 404
    
    if attempt.is_submitted:
        return jsonify({'success': False, 'message': '考试已提交'}), 400
    
    question = Question.query.get(question_id)
    if not question:
        return jsonify({'success': False, 'message': '题目不存在'}), 404
    
    exam_answer = ExamAnswer.query.filter_by(
        attempt_id=attempt_id,
        question_id=question_id
    ).first()
    
    if not exam_answer:
        exam_answer = ExamAnswer(
            attempt_id=attempt_id,
            question_id=question_id
        )
        db.session.add(exam_answer)
    
    exam_answer.student_answer = json.dumps(answer) if isinstance(answer, (list, dict)) else str(answer)
    exam_answer.time_spent = time_spent
    
    cheating_config = current_config.CHEATING_DETECTION
    if time_spent > 0 and time_spent < cheating_config['ANOMALY_ANSWER_TIME']:
        alert = CheatingAlert(
            student_id=current_user.id,
            exam_attempt_id=attempt_id,
            alert_type='fast_answer',
            severity='low',
            description=f'答题时间异常 - 题目 {question_id} 用时 {time_spent:.2f}秒',
            evidence=json.dumps({
                'question_id': question_id,
                'time_spent': time_spent,
                'threshold': cheating_config['ANOMALY_ANSWER_TIME']
            })
        )
        db.session.add(alert)
        attempt.cheating_score += 0.5
    
    if not window_focused:
        recent_alerts = CheatingAlert.query.filter(
            CheatingAlert.student_id == current_user.id,
            CheatingAlert.exam_attempt_id == attempt_id,
            CheatingAlert.alert_type == 'screen_switch',
            CheatingAlert.created_at >= datetime.utcnow() - timedelta(
                seconds=cheating_config['ALERT_COOLDOWN']
            )
        ).count()
        
        if recent_alerts < cheating_config['MAX_SCREEN_SWITCHES']:
            alert = CheatingAlert(
                student_id=current_user.id,
                exam_attempt_id=attempt_id,
                alert_type='screen_switch',
                severity='medium' if recent_alerts >= 1 else 'low',
                description=f'考试期间切屏 - 第 {recent_alerts + 1} 次',
                evidence=json.dumps({
                    'attempt_id': attempt_id,
                    'question_id': question_id,
                    'timestamp': datetime.utcnow().isoformat()
                })
            )
            db.session.add(alert)
            attempt.cheating_score += 1.0
    
    activity = UserActivity(
        user_id=current_user.id,
        exam_attempt_id=attempt_id,
        activity_type='answer_submit',
        description=f'提交答案 - 题目 {question_id}',
        window_focused=window_focused
    )
    db.session.add(activity)
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '答案已保存'
    })

@api.route('/exam/submit/<int:attempt_id>', methods=['POST'])
@login_required
def submit_exam(attempt_id):
    attempt = ExamAttempt.query.get(attempt_id)
    if not attempt or attempt.student_id != current_user.id:
        return jsonify({'success': False, 'message': '考试记录不存在'}), 404
    
    if attempt.is_submitted:
        return jsonify({'success': False, 'message': '考试已提交'}), 400
    
    attempt.is_submitted = True
    attempt.submitted_at = datetime.utcnow()
    
    if attempt.started_at:
        attempt.time_taken = int((attempt.submitted_at - attempt.started_at).total_seconds())
    
    for answer in attempt.answers.all():
        question = answer.question
        student_answer = answer.student_answer
        
        try:
            parsed_answer = json.loads(student_answer)
        except:
            parsed_answer = student_answer
        
        try:
            correct_answer = json.loads(question.correct_answer)
        except:
            correct_answer = question.correct_answer
        
        if question.question_type == 'multiple_choice':
            answer.is_correct = parsed_answer == correct_answer
        elif question.question_type == 'multiple_select':
            if isinstance(parsed_answer, list) and isinstance(correct_answer, list):
                answer.is_correct = set(parsed_answer) == set(correct_answer)
            else:
                answer.is_correct = False
        elif question.question_type == 'true_false':
            answer.is_correct = str(parsed_answer).lower() == str(correct_answer).lower()
        else:
            answer.is_correct = None
        
        if answer.is_correct:
            answer.points_earned = question.points
        else:
            answer.points_earned = 0
    
    attempt.calculate_score()
    
    grade = Grade(
        student_id=current_user.id,
        course_id=attempt.exam.course_id,
        exam_attempt_id=attempt_id,
        score=attempt.score,
        max_score=attempt.exam.total_points
    )
    grade.calculate_grade_letter()
    db.session.add(grade)
    
    activity = UserActivity(
        user_id=current_user.id,
        exam_attempt_id=attempt_id,
        activity_type='exam_submit',
        description=f'提交考试: {attempt.exam.title}, 得分: {attempt.score}'
    )
    db.session.add(activity)
    
    if attempt.cheating_score >= 3:
        alert = CheatingAlert(
            student_id=current_user.id,
            exam_attempt_id=attempt_id,
            alert_type='high_risk',
            severity='high',
            description=f'高作弊风险 - 累计风险分: {attempt.cheating_score}',
            evidence=json.dumps({
                'cheating_score': attempt.cheating_score,
                'alert_count': attempt.alerts.count()
            })
        )
        db.session.add(alert)
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'result': {
            'score': attempt.score,
            'max_score': attempt.exam.total_points,
            'is_passed': attempt.is_passed,
            'grade_letter': grade.grade_letter,
            'time_taken': attempt.time_taken,
            'cheating_score': attempt.cheating_score
        }
    })

@api.route('/alerts/recent', methods=['GET'])
@login_required
def get_recent_alerts():
    if not (current_user.is_teacher() or current_user.is_admin()):
        return jsonify({'success': False, 'message': '无权限'}), 403
    
    limit = request.args.get('limit', 50, type=int)
    since = request.args.get('since')
    
    query = CheatingAlert.query.order_by(CheatingAlert.created_at.desc())
    
    if since:
        try:
            since_time = datetime.fromisoformat(since)
            query = query.filter(CheatingAlert.created_at >= since_time)
        except:
            pass
    
    alerts = query.limit(limit).all()
    
    alerts_data = []
    for alert in alerts:
        student = User.query.get(alert.student_id)
        alerts_data.append({
            'id': alert.id,
            'student_id': alert.student_id,
            'student_name': student.name if student else None,
            'student_username': student.username if student else None,
            'alert_type': alert.alert_type,
            'severity': alert.severity,
            'description': alert.description,
            'is_acknowledged': alert.is_acknowledged,
            'created_at': alert.created_at.isoformat()
        })
    
    return jsonify({
        'success': True,
        'alerts': alerts_data
    })

@api.route('/alerts/<int:alert_id>/acknowledge', methods=['POST'])
@login_required
def acknowledge_alert(alert_id):
    if not (current_user.is_teacher() or current_user.is_admin()):
        return jsonify({'success': False, 'message': '无权限'}), 403
    
    alert = CheatingAlert.query.get(alert_id)
    if not alert:
        return jsonify({'success': False, 'message': '告警不存在'}), 404
    
    data = request.get_json() or {}
    action_taken = data.get('action_taken', '')
    
    alert.is_acknowledged = True
    alert.acknowledged_by = current_user.id
    alert.acknowledged_at = datetime.utcnow()
    alert.action_taken = action_taken
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '告警已确认'
    })

@api.route('/activity/heartbeat', methods=['POST'])
@login_required
def activity_heartbeat():
    data = request.get_json()
    page = data.get('page', '')
    window_focused = data.get('window_focused', True)
    exam_attempt_id = data.get('exam_attempt_id')
    
    activity = UserActivity(
        user_id=current_user.id,
        exam_attempt_id=exam_attempt_id,
        activity_type='heartbeat',
        description=f'页面活跃 - {page}',
        window_focused=window_focused
    )
    db.session.add(activity)
    
    cheating_config = current_config.CHEATING_DETECTION
    
    if not window_focused and exam_attempt_id:
        recent_alerts = CheatingAlert.query.filter(
            CheatingAlert.student_id == current_user.id,
            CheatingAlert.exam_attempt_id == exam_attempt_id,
            CheatingAlert.alert_type == 'screen_switch',
            CheatingAlert.created_at >= datetime.utcnow() - timedelta(
                seconds=cheating_config['ALERT_COOLDOWN']
            )
        ).count()
        
        if recent_alerts < cheating_config['MAX_SCREEN_SWITCHES']:
            alert = CheatingAlert(
                student_id=current_user.id,
                exam_attempt_id=exam_attempt_id,
                alert_type='screen_switch',
                severity='medium' if recent_alerts >= 1 else 'low',
                description=f'检测到切屏 (心跳检测) - 第 {recent_alerts + 1} 次',
                evidence=json.dumps({
                    'attempt_id': exam_attempt_id,
                    'timestamp': datetime.utcnow().isoformat()
                })
            )
            db.session.add(alert)
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'timestamp': datetime.utcnow().isoformat()
    })

@api.route('/course/<int:course_id>/completion', methods=['GET'])
@login_required
def get_course_completion(course_id):
    enrollment = Enrollment.query.filter_by(
        student_id=current_user.id,
        course_id=course_id
    ).first()
    
    if not enrollment:
        return jsonify({'success': False, 'message': '未选修该课程'}), 404
    
    materials = CourseMaterial.query.filter_by(
        course_id=course_id,
        is_required=True
    ).all()
    
    total_materials = len(materials)
    completed_materials = 0
    
    for material in materials:
        progress = VideoProgress.query.filter_by(
            student_id=current_user.id,
            material_id=material.id
        ).first()
        
        if progress and progress.is_completed:
            completed_materials += 1
    
    completion_rate = (completed_materials / total_materials * 100) if total_materials > 0 else 0
    
    enrollment.progress = completion_rate
    db.session.commit()
    
    return jsonify({
        'success': True,
        'completion': {
            'total_materials': total_materials,
            'completed_materials': completed_materials,
            'completion_rate': completion_rate,
            'is_enrolled': True,
            'enrolled_at': enrollment.enrolled_at.isoformat() if enrollment.enrolled_at else None
        }
    })
