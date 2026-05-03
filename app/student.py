from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import (
    Course, Enrollment, CourseMaterial, VideoProgress,
    Exam, ExamAttempt, Grade, User
)

student = Blueprint('student', __name__)

@student.route('/dashboard')
@login_required
def dashboard():
    enrollments = Enrollment.query.filter_by(
        student_id=current_user.id
    ).all()
    
    courses_data = []
    for enrollment in enrollments:
        course = enrollment.course
        materials = CourseMaterial.query.filter_by(
            course_id=course.id,
            is_required=True
        ).all()
        
        completed_materials = 0
        for material in materials:
            progress = VideoProgress.query.filter_by(
                student_id=current_user.id,
                material_id=material.id
            ).first()
            if progress and progress.is_completed:
                completed_materials += 1
        
        completion_rate = (completed_materials / len(materials) * 100) if materials else 0
        
        courses_data.append({
            'course': course,
            'enrollment': enrollment,
            'completion_rate': completion_rate,
            'total_materials': len(materials),
            'completed_materials': completed_materials
        })
    
    recent_grades = Grade.query.filter_by(
        student_id=current_user.id
    ).order_by(Grade.created_at.desc()).limit(5).all()
    
    available_exams = Exam.query.join(Course).join(Enrollment).filter(
        Enrollment.student_id == current_user.id,
        Exam.is_published == True
    ).all()
    
    return render_template(
        'student/dashboard.html',
        courses_data=courses_data,
        recent_grades=recent_grades,
        available_exams=available_exams
    )

@student.route('/courses')
@login_required
def courses():
    enrollments = Enrollment.query.filter_by(
        student_id=current_user.id
    ).all()
    
    enrolled_course_ids = [e.course_id for e in enrollments]
    
    available_courses = Course.query.filter(
        Course.is_published == True,
        Course.id.notin_(enrolled_course_ids)
    ).all()
    
    return render_template(
        'student/courses.html',
        enrollments=enrollments,
        available_courses=available_courses
    )

@student.route('/course/enroll/<int:course_id>', methods=['POST'])
@login_required
def enroll_course(course_id):
    course = Course.query.get_or_404(course_id)
    
    if not course.is_published:
        flash('该课程未发布', 'danger')
        return redirect(url_for('student.courses'))
    
    existing_enrollment = Enrollment.query.filter_by(
        student_id=current_user.id,
        course_id=course_id
    ).first()
    
    if existing_enrollment:
        flash('您已选修该课程', 'warning')
        return redirect(url_for('student.course_detail', course_id=course_id))
    
    enrollment = Enrollment(
        student_id=current_user.id,
        course_id=course_id
    )
    db.session.add(enrollment)
    db.session.commit()
    
    flash(f'成功选修课程: {course.title}', 'success')
    return redirect(url_for('student.course_detail', course_id=course_id))

@student.route('/course/<int:course_id>')
@login_required
def course_detail(course_id):
    enrollment = Enrollment.query.filter_by(
        student_id=current_user.id,
        course_id=course_id
    ).first_or_404()
    
    course = enrollment.course
    materials = CourseMaterial.query.filter_by(
        course_id=course_id
    ).order_by(CourseMaterial.order_index).all()
    
    materials_data = []
    for material in materials:
        progress = VideoProgress.query.filter_by(
            student_id=current_user.id,
            material_id=material.id
        ).first()
        
        materials_data.append({
            'material': material,
            'progress': progress
        })
    
    exams = Exam.query.filter_by(
        course_id=course_id,
        is_published=True
    ).all()
    
    return render_template(
        'student/course_detail.html',
        course=course,
        enrollment=enrollment,
        materials_data=materials_data,
        exams=exams
    )

@student.route('/material/<int:material_id>/play')
@login_required
def play_material(material_id):
    material = CourseMaterial.query.get_or_404(material_id)
    
    enrollment = Enrollment.query.filter_by(
        student_id=current_user.id,
        course_id=material.course_id
    ).first()
    
    if not enrollment:
        flash('您未选修该课程', 'danger')
        return redirect(url_for('student.courses'))
    
    progress = VideoProgress.query.filter_by(
        student_id=current_user.id,
        material_id=material_id
    ).first()
    
    return render_template(
        'student/player.html',
        material=material,
        progress=progress,
        course=material.course
    )

@student.route('/exams')
@login_required
def exams():
    enrollments = Enrollment.query.filter_by(
        student_id=current_user.id
    ).all()
    
    course_ids = [e.course_id for e in enrollments]
    
    exams = Exam.query.filter(
        Exam.course_id.in_(course_ids),
        Exam.is_published == True
    ).all()
    
    exams_data = []
    for exam in exams:
        attempts = ExamAttempt.query.filter_by(
            student_id=current_user.id,
            exam_id=exam.id
        ).order_by(ExamAttempt.attempt_number.desc()).all()
        
        exams_data.append({
            'exam': exam,
            'attempts': attempts,
            'can_take': len(attempts) < exam.max_attempts or exam.allow_retake
        })
    
    return render_template(
        'student/exams.html',
        exams_data=exams_data
    )

@student.route('/exam/<int:exam_id>')
@login_required
def take_exam(exam_id):
    exam = Exam.query.get_or_404(exam_id)
    
    enrollment = Enrollment.query.filter_by(
        student_id=current_user.id,
        course_id=exam.course_id
    ).first()
    
    if not enrollment:
        flash('您未选修该课程', 'danger')
        return redirect(url_for('student.exams'))
    
    existing_attempts = ExamAttempt.query.filter_by(
        student_id=current_user.id,
        exam_id=exam_id
    ).count()
    
    if existing_attempts >= exam.max_attempts and not exam.allow_retake:
        flash('已达到最大考试次数', 'danger')
        return redirect(url_for('student.exam_results', exam_id=exam_id))
    
    return render_template(
        'student/take_exam.html',
        exam=exam
    )

@student.route('/exam/<int:exam_id>/results')
@login_required
def exam_results(exam_id):
    exam = Exam.query.get_or_404(exam_id)
    
    attempts = ExamAttempt.query.filter_by(
        student_id=current_user.id,
        exam_id=exam_id
    ).order_by(ExamAttempt.attempt_number.desc()).all()
    
    return render_template(
        'student/exam_results.html',
        exam=exam,
        attempts=attempts
    )

@student.route('/grades')
@login_required
def grades():
    grades = Grade.query.filter_by(
        student_id=current_user.id
    ).order_by(Grade.created_at.desc()).all()
    
    return render_template(
        'student/grades.html',
        grades=grades
    )

@student.route('/profile')
@login_required
def profile():
    return render_template(
        'student/profile.html',
        user=current_user
    )
