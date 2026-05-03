from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='student')
    
    name = db.Column(db.String(80))
    student_id = db.Column(db.String(50), unique=True)
    department = db.Column(db.String(100))
    class_name = db.Column(db.String(50))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    courses_enrolled = db.relationship('Enrollment', back_populates='student', lazy='dynamic')
    courses_taught = db.relationship('Course', back_populates='teacher', lazy='dynamic')
    exam_attempts = db.relationship('ExamAttempt', back_populates='student', lazy='dynamic')
    video_progresses = db.relationship('VideoProgress', back_populates='student', lazy='dynamic')
    activities = db.relationship('UserActivity', back_populates='user', lazy='dynamic')
    cheating_alerts = db.relationship('CheatingAlert', back_populates='student', lazy='dynamic')
    grades = db.relationship('Grade', back_populates='student', lazy='dynamic')
    evaluations_given = db.relationship('Evaluation', foreign_keys='Evaluation.evaluator_id', back_populates='evaluator', lazy='dynamic')
    evaluations_received = db.relationship('Evaluation', foreign_keys='Evaluation.evaluated_id', back_populates='evaluated', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_teacher(self):
        return self.role == 'teacher'
    
    def is_admin(self):
        return self.role == 'admin'
    
    def is_student(self):
        return self.role == 'student'
    
    def __repr__(self):
        return f'<User {self.username}>'

class Course(db.Model):
    __tablename__ = 'courses'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    course_code = db.Column(db.String(50), unique=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    category = db.Column(db.String(100))
    difficulty = db.Column(db.String(20), default='beginner')
    duration = db.Column(db.Integer, default=0)
    
    is_published = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    teacher = db.relationship('User', back_populates='courses_taught')
    materials = db.relationship('CourseMaterial', back_populates='course', lazy='dynamic', cascade='all, delete-orphan')
    enrollments = db.relationship('Enrollment', back_populates='course', lazy='dynamic', cascade='all, delete-orphan')
    exams = db.relationship('Exam', back_populates='course', lazy='dynamic', cascade='all, delete-orphan')
    
    def get_enrollment_count(self):
        return self.enrollments.count()
    
    def get_completed_count(self):
        return self.enrollments.filter_by(completed=True).count()
    
    def get_average_grade(self):
        grades = Grade.query.filter_by(course_id=self.id).all()
        if not grades:
            return None
        return sum(g.score for g in grades) / len(grades)
    
    def __repr__(self):
        return f'<Course {self.title}>'

class Enrollment(db.Model):
    __tablename__ = 'enrollments'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime)
    
    progress = db.Column(db.Float, default=0.0)
    
    student = db.relationship('User', back_populates='courses_enrolled')
    course = db.relationship('Course', back_populates='enrollments')
    
    __table_args__ = (db.UniqueConstraint('student_id', 'course_id'),)
    
    def __repr__(self):
        return f'<Enrollment Student:{self.student_id} Course:{self.course_id}>'

class CourseMaterial(db.Model):
    __tablename__ = 'course_materials'
    
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    material_type = db.Column(db.String(50), nullable=False)
    file_path = db.Column(db.String(500))
    url = db.Column(db.String(500))
    
    duration = db.Column(db.Integer, default=0)
    order_index = db.Column(db.Integer, default=0)
    is_required = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    course = db.relationship('Course', back_populates='materials')
    video_progresses = db.relationship('VideoProgress', back_populates='material', lazy='dynamic', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<CourseMaterial {self.title}>'

class VideoProgress(db.Model):
    __tablename__ = 'video_progress'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    material_id = db.Column(db.Integer, db.ForeignKey('course_materials.id'), nullable=False)
    
    current_position = db.Column(db.Float, default=0.0)
    total_duration = db.Column(db.Float, default=0.0)
    completion_percentage = db.Column(db.Float, default=0.0)
    
    watch_count = db.Column(db.Integer, default=0)
    total_watch_time = db.Column(db.Float, default=0.0)
    
    is_completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime)
    
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_watched_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    student = db.relationship('User', back_populates='video_progresses')
    material = db.relationship('CourseMaterial', back_populates='video_progresses')
    
    __table_args__ = (db.UniqueConstraint('student_id', 'material_id'),)
    
    def update_progress(self, current_position, total_duration):
        self.current_position = current_position
        self.total_duration = total_duration
        
        if total_duration > 0:
            new_percentage = (current_position / total_duration) * 100
            if new_percentage > self.completion_percentage:
                self.completion_percentage = new_percentage
        
        self.last_watched_at = datetime.utcnow()
        self.total_watch_time += 5
    
    def __repr__(self):
        return f'<VideoProgress Student:{self.student_id} Material:{self.material_id} {self.completion_percentage}%>'

class Exam(db.Model):
    __tablename__ = 'exams'
    
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    exam_type = db.Column(db.String(50), default='quiz')
    duration = db.Column(db.Integer, default=60)
    total_points = db.Column(db.Float, default=100.0)
    passing_score = db.Column(db.Float, default=60.0)
    
    shuffle_questions = db.Column(db.Boolean, default=False)
    allow_retake = db.Column(db.Boolean, default=False)
    max_attempts = db.Column(db.Integer, default=1)
    
    is_published = db.Column(db.Boolean, default=False)
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    course = db.relationship('Course', back_populates='exams')
    questions = db.relationship('Question', back_populates='exam', lazy='dynamic', cascade='all, delete-orphan')
    attempts = db.relationship('ExamAttempt', back_populates='exam', lazy='dynamic', cascade='all, delete-orphan')
    
    def get_question_count(self):
        return self.questions.count()
    
    def is_active(self):
        now = datetime.utcnow()
        if self.start_time and self.end_time:
            return self.start_time <= now <= self.end_time
        return self.is_published
    
    def __repr__(self):
        return f'<Exam {self.title}>'

class Question(db.Model):
    __tablename__ = 'questions'
    
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=False)
    
    question_type = db.Column(db.String(50), nullable=False)
    content = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text)
    
    options = db.Column(db.Text)
    correct_answer = db.Column(db.Text)
    
    points = db.Column(db.Float, default=1.0)
    order_index = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    exam = db.relationship('Exam', back_populates='questions')
    answers = db.relationship('ExamAnswer', back_populates='question', lazy='dynamic', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Question {self.id} Type:{self.question_type}>'

class ExamAttempt(db.Model):
    __tablename__ = 'exam_attempts'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=False)
    
    attempt_number = db.Column(db.Integer, default=1)
    
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime)
    time_taken = db.Column(db.Integer)
    
    score = db.Column(db.Float)
    is_passed = db.Column(db.Boolean, default=False)
    is_submitted = db.Column(db.Boolean, default=False)
    
    cheating_score = db.Column(db.Float, default=0.0)
    cheating_flags = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    student = db.relationship('User', back_populates='exam_attempts')
    exam = db.relationship('Exam', back_populates='attempts')
    answers = db.relationship('ExamAnswer', back_populates='attempt', lazy='dynamic', cascade='all, delete-orphan')
    activities = db.relationship('UserActivity', back_populates='exam_attempt', lazy='dynamic')
    alerts = db.relationship('CheatingAlert', back_populates='exam_attempt', lazy='dynamic')
    
    __table_args__ = (db.UniqueConstraint('student_id', 'exam_id', 'attempt_number'),)
    
    def calculate_score(self):
        total_points = 0.0
        earned_points = 0.0
        
        for answer in self.answers.all():
            total_points += answer.question.points
            if answer.is_correct:
                earned_points += answer.question.points
        
        if total_points > 0:
            self.score = (earned_points / total_points) * self.exam.total_points
            self.is_passed = self.score >= self.exam.passing_score
        
        return self.score
    
    def __repr__(self):
        return f'<ExamAttempt Student:{self.student_id} Exam:{self.exam_id} Score:{self.score}>'

class ExamAnswer(db.Model):
    __tablename__ = 'exam_answers'
    
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey('exam_attempts.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False)
    
    student_answer = db.Column(db.Text)
    is_correct = db.Column(db.Boolean)
    points_earned = db.Column(db.Float, default=0.0)
    
    time_spent = db.Column(db.Float, default=0.0)
    answered_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    attempt = db.relationship('ExamAttempt', back_populates='answers')
    question = db.relationship('Question', back_populates='answers')
    
    __table_args__ = (db.UniqueConstraint('attempt_id', 'question_id'),)
    
    def __repr__(self):
        return f'<ExamAnswer Attempt:{self.attempt_id} Question:{self.question_id}>'

class UserActivity(db.Model):
    __tablename__ = 'user_activities'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    exam_attempt_id = db.Column(db.Integer, db.ForeignKey('exam_attempts.id'))
    
    activity_type = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    
    page_url = db.Column(db.String(500))
    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(500))
    
    window_focused = db.Column(db.Boolean, default=True)
    screen_width = db.Column(db.Integer)
    screen_height = db.Column(db.Integer)
    
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    user = db.relationship('User', back_populates='activities')
    exam_attempt = db.relationship('ExamAttempt', back_populates='activities')
    
    def __repr__(self):
        return f'<UserActivity User:{self.user_id} Type:{self.activity_type} {self.timestamp}>'

class CheatingAlert(db.Model):
    __tablename__ = 'cheating_alerts'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    exam_attempt_id = db.Column(db.Integer, db.ForeignKey('exam_attempts.id'))
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    
    alert_type = db.Column(db.String(50), nullable=False)
    severity = db.Column(db.String(20), default='medium')
    
    description = db.Column(db.Text)
    evidence = db.Column(db.Text)
    
    is_acknowledged = db.Column(db.Boolean, default=False)
    acknowledged_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    acknowledged_at = db.Column(db.DateTime)
    
    action_taken = db.Column(db.String(200))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    student = db.relationship('User', back_populates='cheating_alerts')
    exam_attempt = db.relationship('ExamAttempt', back_populates='alerts')
    
    def __repr__(self):
        return f'<CheatingAlert Student:{self.student_id} Type:{self.alert_type} Severity:{self.severity}>'

class Grade(db.Model):
    __tablename__ = 'grades'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    exam_attempt_id = db.Column(db.Integer, db.ForeignKey('exam_attempts.id'))
    
    score = db.Column(db.Float, nullable=False)
    max_score = db.Column(db.Float, default=100.0)
    grade_letter = db.Column(db.String(5))
    
    comments = db.Column(db.Text)
    graded_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    student = db.relationship('User', back_populates='grades')
    
    __table_args__ = (db.UniqueConstraint('student_id', 'course_id', 'exam_attempt_id'),)
    
    def calculate_grade_letter(self):
        percentage = (self.score / self.max_score) * 100 if self.max_score > 0 else 0
        
        if percentage >= 90:
            self.grade_letter = 'A'
        elif percentage >= 80:
            self.grade_letter = 'B'
        elif percentage >= 70:
            self.grade_letter = 'C'
        elif percentage >= 60:
            self.grade_letter = 'D'
        else:
            self.grade_letter = 'F'
        
        return self.grade_letter
    
    def __repr__(self):
        return f'<Grade Student:{self.student_id} Course:{self.course_id} Score:{self.score}>'

class Evaluation(db.Model):
    __tablename__ = 'evaluations'
    
    id = db.Column(db.Integer, primary_key=True)
    evaluator_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    evaluated_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    exam_attempt_id = db.Column(db.Integer, db.ForeignKey('exam_attempts.id'))
    
    evaluation_type = db.Column(db.String(50), nullable=False)
    
    score = db.Column(db.Float)
    comment = db.Column(db.Text)
    
    strengths = db.Column(db.Text)
    areas_for_improvement = db.Column(db.Text)
    
    is_private = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    evaluator = db.relationship('User', foreign_keys=[evaluator_id], back_populates='evaluations_given')
    evaluated = db.relationship('User', foreign_keys=[evaluated_id], back_populates='evaluations_received')
    
    def __repr__(self):
        return f'<Evaluation Evaluator:{self.evaluator_id} Evaluated:{self.evaluated_id} Type:{self.evaluation_type}>'
