from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, send_file
from flask_login import login_required, current_user
from app import db
from app.models import (
    User, Course, Enrollment, CourseMaterial, Exam, Question,
    ExamAttempt, Grade, CheatingAlert, Evaluation, VideoProgress
)
from utils.report_generator import ReportGenerator
import json
import io

teacher = Blueprint('teacher', __name__)

@teacher.route('/dashboard')
@login_required
def dashboard():
    if not current_user.is_teacher() and not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    courses = Course.query.filter_by(
        teacher_id=current_user.id
    ).all() if current_user.is_teacher() else Course.query.all()
    
    total_students = 0
    total_exams = 0
    recent_alerts = []
    
    for course in courses:
        total_students += course.get_enrollment_count()
        total_exams += course.exams.count()
    
    recent_alerts = CheatingAlert.query.order_by(
        CheatingAlert.created_at.desc()
    ).limit(10).all()
    
    stats = {
        'total_courses': len(courses),
        'total_students': total_students,
        'total_exams': total_exams,
        'unacknowledged_alerts': CheatingAlert.query.filter_by(
            is_acknowledged=False
        ).count()
    }
    
    return render_template(
        'teacher/dashboard.html',
        stats=stats,
        courses=courses,
        recent_alerts=recent_alerts
    )

@teacher.route('/courses')
@login_required
def courses():
    if not current_user.is_teacher() and not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    courses = Course.query.filter_by(
        teacher_id=current_user.id
    ).all() if current_user.is_teacher() else Course.query.all()
    
    return render_template(
        'teacher/courses.html',
        courses=courses
    )

@teacher.route('/course/create', methods=['GET', 'POST'])
@login_required
def create_course():
    if not current_user.is_teacher() and not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        course_code = request.form.get('course_code')
        category = request.form.get('category')
        difficulty = request.form.get('difficulty', 'beginner')
        is_published = request.form.get('is_published') == 'on'
        
        if Course.query.filter_by(course_code=course_code).first():
            flash('课程代码已存在', 'danger')
            return redirect(url_for('teacher.create_course'))
        
        course = Course(
            title=title,
            description=description,
            course_code=course_code,
            teacher_id=current_user.id,
            category=category,
            difficulty=difficulty,
            is_published=is_published
        )
        db.session.add(course)
        db.session.commit()
        
        flash(f'课程 "{title}" 创建成功', 'success')
        return redirect(url_for('teacher.course_detail', course_id=course.id))
    
    return render_template('teacher/course_form.html', course=None)

@teacher.route('/course/<int:course_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_course(course_id):
    course = Course.query.get_or_404(course_id)
    
    if not (current_user.is_admin() or course.teacher_id == current_user.id):
        flash('无权限编辑此课程', 'danger')
        return redirect(url_for('teacher.courses'))
    
    if request.method == 'POST':
        course.title = request.form.get('title', course.title)
        course.description = request.form.get('description', course.description)
        course.category = request.form.get('category', course.category)
        course.difficulty = request.form.get('difficulty', course.difficulty)
        course.is_published = request.form.get('is_published') == 'on'
        course.updated_at = datetime.utcnow()
        
        db.session.commit()
        flash('课程信息已更新', 'success')
        return redirect(url_for('teacher.course_detail', course_id=course.id))
    
    return render_template('teacher/course_form.html', course=course)

@teacher.route('/course/<int:course_id>')
@login_required
def course_detail(course_id):
    course = Course.query.get_or_404(course_id)
    
    if not (current_user.is_admin() or course.teacher_id == current_user.id):
        flash('无权限查看此课程', 'danger')
        return redirect(url_for('teacher.courses'))
    
    materials = CourseMaterial.query.filter_by(
        course_id=course_id
    ).order_by(CourseMaterial.order_index).all()
    
    enrollments = Enrollment.query.filter_by(
        course_id=course_id
    ).all()
    
    exams = Exam.query.filter_by(
        course_id=course_id
    ).all()
    
    students_data = []
    for enrollment in enrollments:
        student = enrollment.student
        completed_materials = VideoProgress.query.filter(
            VideoProgress.student_id == student.id,
            VideoProgress.material_id.in_([m.id for m in materials]),
            VideoProgress.is_completed == True
        ).count()
        
        completion_rate = (completed_materials / len(materials) * 100) if materials else 0
        
        students_data.append({
            'student': student,
            'enrollment': enrollment,
            'completion_rate': completion_rate,
            'completed_materials': completed_materials
        })
    
    return render_template(
        'teacher/course_detail.html',
        course=course,
        materials=materials,
        students_data=students_data,
        exams=exams
    )

@teacher.route('/course/<int:course_id>/material/add', methods=['GET', 'POST'])
@login_required
def add_material(course_id):
    course = Course.query.get_or_404(course_id)
    
    if not (current_user.is_admin() or course.teacher_id == current_user.id):
        flash('无权限', 'danger')
        return redirect(url_for('teacher.courses'))
    
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        material_type = request.form.get('material_type')
        file_path = request.form.get('file_path')
        url = request.form.get('url')
        duration = request.form.get('duration', 0, type=int)
        order_index = request.form.get('order_index', 0, type=int)
        is_required = request.form.get('is_required') == 'on'
        
        material = CourseMaterial(
            course_id=course_id,
            title=title,
            description=description,
            material_type=material_type,
            file_path=file_path,
            url=url,
            duration=duration,
            order_index=order_index,
            is_required=is_required
        )
        db.session.add(material)
        db.session.commit()
        
        flash('课件添加成功', 'success')
        return redirect(url_for('teacher.course_detail', course_id=course_id))
    
    return render_template(
        'teacher/material_form.html',
        course=course,
        material=None
    )

@teacher.route('/exams')
@login_required
def exams():
    if not current_user.is_teacher() and not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    courses = Course.query.filter_by(
        teacher_id=current_user.id
    ).all() if current_user.is_teacher() else Course.query.all()
    
    course_ids = [c.id for c in courses]
    exams = Exam.query.filter(Exam.course_id.in_(course_ids)).all()
    
    return render_template(
        'teacher/exams.html',
        exams=exams,
        courses=courses
    )

@teacher.route('/exam/create', methods=['GET', 'POST'])
@login_required
def create_exam():
    if not current_user.is_teacher() and not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    courses = Course.query.filter_by(
        teacher_id=current_user.id
    ).all() if current_user.is_teacher() else Course.query.all()
    
    if request.method == 'POST':
        course_id = request.form.get('course_id', type=int)
        title = request.form.get('title')
        description = request.form.get('description')
        exam_type = request.form.get('exam_type', 'quiz')
        duration = request.form.get('duration', 60, type=int)
        total_points = request.form.get('total_points', 100.0, type=float)
        passing_score = request.form.get('passing_score', 60.0, type=float)
        shuffle_questions = request.form.get('shuffle_questions') == 'on'
        allow_retake = request.form.get('allow_retake') == 'on'
        max_attempts = request.form.get('max_attempts', 1, type=int)
        is_published = request.form.get('is_published') == 'on'
        
        exam = Exam(
            course_id=course_id,
            title=title,
            description=description,
            exam_type=exam_type,
            duration=duration,
            total_points=total_points,
            passing_score=passing_score,
            shuffle_questions=shuffle_questions,
            allow_retake=allow_retake,
            max_attempts=max_attempts,
            is_published=is_published
        )
        db.session.add(exam)
        db.session.commit()
        
        flash('考试创建成功，请添加题目', 'success')
        return redirect(url_for('teacher.exam_detail', exam_id=exam.id))
    
    return render_template(
        'teacher/exam_form.html',
        exam=None,
        courses=courses
    )

@teacher.route('/exam/<int:exam_id>')
@login_required
def exam_detail(exam_id):
    exam = Exam.query.get_or_404(exam_id)
    course = exam.course
    
    if not (current_user.is_admin() or course.teacher_id == current_user.id):
        flash('无权限', 'danger')
        return redirect(url_for('teacher.exams'))
    
    questions = exam.questions.order_by(Question.order_index).all()
    attempts = ExamAttempt.query.filter_by(exam_id=exam_id).all()
    
    stats = {
        'total_attempts': len(attempts),
        'passed_count': sum(1 for a in attempts if a.is_passed),
        'average_score': sum(a.score for a in attempts if a.score is not None) / len(attempts) if attempts else 0
    }
    
    return render_template(
        'teacher/exam_detail.html',
        exam=exam,
        course=course,
        questions=questions,
        attempts=attempts,
        stats=stats
    )

@teacher.route('/exam/<int:exam_id>/question/add', methods=['GET', 'POST'])
@login_required
def add_question(exam_id):
    exam = Exam.query.get_or_404(exam_id)
    course = exam.course
    
    if not (current_user.is_admin() or course.teacher_id == current_user.id):
        flash('无权限', 'danger')
        return redirect(url_for('teacher.exams'))
    
    if request.method == 'POST':
        question_type = request.form.get('question_type')
        content = request.form.get('content')
        explanation = request.form.get('explanation')
        points = request.form.get('points', 1.0, type=float)
        order_index = request.form.get('order_index', 0, type=int)
        
        options = []
        correct_answer = None
        
        if question_type in ['multiple_choice', 'multiple_select', 'true_false']:
            option_count = request.form.get('option_count', 4, type=int)
            for i in range(1, option_count + 1):
                option_text = request.form.get(f'option_{i}')
                if option_text:
                    is_correct = request.form.get(f'correct_{i}') == 'on'
                    options.append({
                        'id': i,
                        'text': option_text
                    })
                    if is_correct:
                        if question_type == 'multiple_select':
                            if correct_answer is None:
                                correct_answer = []
                            correct_answer.append(i)
                        else:
                            correct_answer = i
        
        if question_type == 'true_false':
            correct_answer = request.form.get('correct_true_false')
        
        question = Question(
            exam_id=exam_id,
            question_type=question_type,
            content=content,
            explanation=explanation,
            options=json.dumps(options) if options else None,
            correct_answer=json.dumps(correct_answer) if isinstance(correct_answer, list) else str(correct_answer) if correct_answer else None,
            points=points,
            order_index=order_index
        )
        db.session.add(question)
        db.session.commit()
        
        flash('题目添加成功', 'success')
        return redirect(url_for('teacher.exam_detail', exam_id=exam_id))
    
    return render_template(
        'teacher/question_form.html',
        exam=exam,
        question=None
    )

@teacher.route('/alerts')
@login_required
def alerts():
    if not current_user.is_teacher() and not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    alerts = CheatingAlert.query.order_by(
        CheatingAlert.created_at.desc()
    ).all()
    
    return render_template(
        'teacher/alerts.html',
        alerts=alerts
    )

@teacher.route('/alert/<int:alert_id>/acknowledge', methods=['POST'])
@login_required
def acknowledge_alert(alert_id):
    if not current_user.is_teacher() and not current_user.is_admin():
        return jsonify({'success': False, 'message': '无权限'}), 403
    
    alert = CheatingAlert.query.get_or_404(alert_id)
    
    action_taken = request.form.get('action_taken', '')
    
    alert.is_acknowledged = True
    alert.acknowledged_by = current_user.id
    alert.acknowledged_at = datetime.utcnow()
    alert.action_taken = action_taken
    
    db.session.commit()
    
    flash('告警已确认', 'success')
    return redirect(url_for('teacher.alerts'))

@teacher.route('/reports')
@login_required
def reports():
    if not current_user.is_teacher() and not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    courses = Course.query.filter_by(
        teacher_id=current_user.id
    ).all() if current_user.is_teacher() else Course.query.all()
    
    return render_template(
        'teacher/reports.html',
        courses=courses
    )

@teacher.route('/report/learning/<int:course_id>', methods=['GET', 'POST'])
@login_required
def learning_report(course_id):
    course = Course.query.get_or_404(course_id)
    
    if not (current_user.is_admin() or course.teacher_id == current_user.id):
        flash('无权限', 'danger')
        return redirect(url_for('teacher.reports'))
    
    if request.method == 'POST':
        report_format = request.form.get('format', 'excel')
        generator = ReportGenerator()
        
        try:
            output = generator.generate_learning_report(course_id, report_format)
            
            if report_format == 'excel':
                return send_file(
                    output,
                    as_attachment=True,
                    download_name=f'learning_report_{course.course_code}.xlsx',
                    mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                )
            else:
                return send_file(
                    output,
                    as_attachment=True,
                    download_name=f'learning_report_{course.course_code}.csv',
                    mimetype='text/csv'
                )
        except Exception as e:
            flash(f'生成报告失败: {str(e)}', 'danger')
    
    enrollments = Enrollment.query.filter_by(course_id=course_id).all()
    students_data = []
    
    for enrollment in enrollments:
        student = enrollment.student
        materials = CourseMaterial.query.filter_by(
            course_id=course_id,
            is_required=True
        ).all()
        
        completed_materials = VideoProgress.query.filter(
            VideoProgress.student_id == student.id,
            VideoProgress.material_id.in_([m.id for m in materials]),
            VideoProgress.is_completed == True
        ).count()
        
        completion_rate = (completed_materials / len(materials) * 100) if materials else 0
        
        grades = Grade.query.filter_by(
            student_id=student.id,
            course_id=course_id
        ).all()
        
        students_data.append({
            'student': student,
            'enrollment': enrollment,
            'completion_rate': completion_rate,
            'completed_materials': completed_materials,
            'total_materials': len(materials),
            'grades': grades
        })
    
    return render_template(
        'teacher/learning_report.html',
        course=course,
        students_data=students_data
    )

@teacher.route('/report/grade/<int:course_id>', methods=['GET', 'POST'])
@login_required
def grade_report(course_id):
    course = Course.query.get_or_404(course_id)
    
    if not (current_user.is_admin() or course.teacher_id == current_user.id):
        flash('无权限', 'danger')
        return redirect(url_for('teacher.reports'))
    
    if request.method == 'POST':
        report_format = request.form.get('format', 'excel')
        generator = ReportGenerator()
        
        try:
            output = generator.generate_grade_report(course_id, report_format)
            
            if report_format == 'excel':
                return send_file(
                    output,
                    as_attachment=True,
                    download_name=f'grade_report_{course.course_code}.xlsx',
                    mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                )
            else:
                return send_file(
                    output,
                    as_attachment=True,
                    download_name=f'grade_report_{course.course_code}.csv',
                    mimetype='text/csv'
                )
        except Exception as e:
            flash(f'生成报告失败: {str(e)}', 'danger')
    
    grades = Grade.query.filter_by(course_id=course_id).all()
    exams = Exam.query.filter_by(course_id=course_id).all()
    
    stats = {
        'total_students': len(set(g.student_id for g in grades)),
        'average_score': sum(g.score for g in grades) / len(grades) if grades else 0,
        'pass_rate': sum(1 for g in grades if g.score >= 60) / len(grades) * 100 if grades else 0
    }
    
    return render_template(
        'teacher/grade_report.html',
        course=course,
        grades=grades,
        exams=exams,
        stats=stats
    )

@teacher.route('/evaluation/<int:student_id>/<int:course_id>', methods=['GET', 'POST'])
@login_required
def evaluate_student(student_id, course_id):
    if not current_user.is_teacher() and not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    student = User.query.get_or_404(student_id)
    course = Course.query.get_or_404(course_id)
    
    existing_evaluation = Evaluation.query.filter_by(
        evaluator_id=current_user.id,
        evaluated_id=student_id,
        course_id=course_id
    ).first()
    
    if request.method == 'POST':
        score = request.form.get('score', type=float)
        comment = request.form.get('comment')
        strengths = request.form.get('strengths')
        areas_for_improvement = request.form.get('areas_for_improvement')
        is_private = request.form.get('is_private') == 'on'
        
        if existing_evaluation:
            existing_evaluation.score = score
            existing_evaluation.comment = comment
            existing_evaluation.strengths = strengths
            existing_evaluation.areas_for_improvement = areas_for_improvement
            existing_evaluation.is_private = is_private
            existing_evaluation.updated_at = datetime.utcnow()
        else:
            evaluation = Evaluation(
                evaluator_id=current_user.id,
                evaluated_id=student_id,
                course_id=course_id,
                evaluation_type='teacher_evaluation',
                score=score,
                comment=comment,
                strengths=strengths,
                areas_for_improvement=areas_for_improvement,
                is_private=is_private
            )
            db.session.add(evaluation)
        
        db.session.commit()
        flash('评教已保存', 'success')
        return redirect(url_for('teacher.course_detail', course_id=course_id))
    
    return render_template(
        'teacher/evaluation_form.html',
        student=student,
        course=course,
        evaluation=existing_evaluation
    )

@teacher.route('/grade/<int:student_id>/<int:course_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_grade(student_id, course_id):
    if not current_user.is_teacher() and not current_user.is_admin():
        flash('无权限访问', 'danger')
        return redirect(url_for('main.index'))
    
    student = User.query.get_or_404(student_id)
    course = Course.query.get_or_404(course_id)
    
    grade = Grade.query.filter_by(
        student_id=student_id,
        course_id=course_id
    ).first()
    
    if request.method == 'POST':
        score = request.form.get('score', type=float)
        max_score = request.form.get('max_score', 100.0, type=float)
        comments = request.form.get('comments')
        
        if grade:
            grade.score = score
            grade.max_score = max_score
            grade.comments = comments
            grade.graded_by = current_user.id
            grade.calculate_grade_letter()
        else:
            grade = Grade(
                student_id=student_id,
                course_id=course_id,
                score=score,
                max_score=max_score,
                comments=comments,
                graded_by=current_user.id
            )
            grade.calculate_grade_letter()
            db.session.add(grade)
        
        db.session.commit()
        flash('成绩已更新', 'success')
        return redirect(url_for('teacher.course_detail', course_id=course_id))
    
    return render_template(
        'teacher/grade_form.html',
        student=student,
        course=course,
        grade=grade
    )
