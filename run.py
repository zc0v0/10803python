import os
from app import create_app, db
from app.models import User, Course, CourseMaterial, Exam, Question, Enrollment
from datetime import datetime

app = create_app('development')

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Course': Course,
        'CourseMaterial': CourseMaterial,
        'Exam': Exam,
        'Question': Question,
        'Enrollment': Enrollment
    }

@app.cli.command('init-db')
def init_db():
    db.create_all()
    print('数据库初始化完成！')

@app.cli.command('seed-data')
def seed_data():
    if User.query.filter_by(username='admin').first():
        print('测试数据已存在，跳过...')
        return
    
    admin = User(
        username='admin',
        email='admin@example.com',
        name='系统管理员',
        role='admin'
    )
    admin.set_password('admin123')
    db.session.add(admin)
    
    teacher = User(
        username='teacher',
        email='teacher@example.com',
        name='张老师',
        role='teacher',
        department='计算机科学与技术学院'
    )
    teacher.set_password('teacher123')
    db.session.add(teacher)
    
    student1 = User(
        username='student1',
        email='student1@example.com',
        name='张三',
        role='student',
        student_id='2024001',
        department='计算机科学与技术学院',
        class_name='计科2401班'
    )
    student1.set_password('student123')
    db.session.add(student1)
    
    student2 = User(
        username='student2',
        email='student2@example.com',
        name='李四',
        role='student',
        student_id='2024002',
        department='计算机科学与技术学院',
        class_name='计科2401班'
    )
    student2.set_password('student123')
    db.session.add(student2)
    
    course = Course(
        title='Python程序设计',
        description='本课程系统讲解Python编程语言的基础知识和高级特性，包括数据类型、控制结构、函数、模块、面向对象编程等内容。',
        course_code='CS101',
        teacher_id=2,
        category='编程开发',
        difficulty='beginner',
        is_published=True
    )
    db.session.add(course)
    
    course2 = Course(
        title='数据结构与算法',
        description='本课程介绍常用数据结构（数组、链表、栈、队列、树、图）和经典算法（排序、搜索、动态规划等）。',
        course_code='CS201',
        teacher_id=2,
        category='编程开发',
        difficulty='intermediate',
        is_published=True
    )
    db.session.add(course2)
    
    db.session.commit()
    
    material1 = CourseMaterial(
        course_id=1,
        title='第一章：Python基础入门',
        description='学习Python的安装、配置和第一个程序',
        material_type='video',
        url='https://example.com/video/lesson1.mp4',
        duration=1800,
        order_index=1,
        is_required=True
    )
    db.session.add(material1)
    
    material2 = CourseMaterial(
        course_id=1,
        title='第二章：变量与数据类型',
        description='学习Python的变量声明、基本数据类型和类型转换',
        material_type='video',
        url='https://example.com/video/lesson2.mp4',
        duration=2400,
        order_index=2,
        is_required=True
    )
    db.session.add(material2)
    
    material3 = CourseMaterial(
        course_id=1,
        title='第三章：控制结构',
        description='学习条件判断、循环结构等控制语句',
        material_type='video',
        url='https://example.com/video/lesson3.mp4',
        duration=2100,
        order_index=3,
        is_required=True
    )
    db.session.add(material3)
    
    db.session.commit()
    
    exam1 = Exam(
        course_id=1,
        title='Python基础测验',
        description='测试Python基础知识的掌握情况',
        exam_type='quiz',
        duration=30,
        total_points=100.0,
        passing_score=60.0,
        shuffle_questions=True,
        allow_retake=True,
        max_attempts=3,
        is_published=True
    )
    db.session.add(exam1)
    
    db.session.commit()
    
    q1 = Question(
        exam_id=1,
        question_type='multiple_choice',
        content='Python中用于定义函数的关键字是？',
        options='[{"id":1,"text":"function"},{"id":2,"text":"def"},{"id":3,"text":"fn"},{"id":4,"text":"func"}]',
        correct_answer='2',
        points=10.0,
        order_index=1
    )
    db.session.add(q1)
    
    q2 = Question(
        exam_id=1,
        question_type='multiple_choice',
        content='以下哪个不是Python的内置数据类型？',
        options='[{"id":1,"text":"list"},{"id":2,"text":"dict"},{"id":3,"text":"array"},{"id":4,"text":"tuple"}]',
        correct_answer='3',
        points=10.0,
        order_index=2
    )
    db.session.add(q2)
    
    q3 = Question(
        exam_id=1,
        question_type='true_false',
        content='Python是一种强类型、动态类型的编程语言。',
        options='[{"id":1,"text":"正确"},{"id":2,"text":"错误"}]',
        correct_answer='1',
        points=5.0,
        order_index=3
    )
    db.session.add(q3)
    
    q4 = Question(
        exam_id=1,
        question_type='multiple_select',
        content='以下哪些是Python的循环结构？（多选）',
        options='[{"id":1,"text":"for循环"},{"id":2,"text":"while循环"},{"id":3,"text":"do-while循环"},{"id":4,"text":"foreach循环"}]',
        correct_answer='[1, 2]',
        points=15.0,
        order_index=4
    )
    db.session.add(q4)
    
    db.session.commit()
    
    enrollment1 = Enrollment(
        student_id=3,
        course_id=1,
        enrolled_at=datetime.utcnow()
    )
    db.session.add(enrollment1)
    
    enrollment2 = Enrollment(
        student_id=4,
        course_id=1,
        enrolled_at=datetime.utcnow()
    )
    db.session.add(enrollment2)
    
    enrollment3 = Enrollment(
        student_id=3,
        course_id=2,
        enrolled_at=datetime.utcnow()
    )
    db.session.add(enrollment3)
    
    db.session.commit()
    
    print('')
    print('='*60)
    print('测试数据已成功创建！')
    print('='*60)
    print('')
    print('管理员账户：')
    print('  用户名: admin')
    print('  密码: admin123')
    print('')
    print('教师账户：')
    print('  用户名: teacher')
    print('  密码: teacher123')
    print('')
    print('学生账户：')
    print('  用户名: student1 / student2')
    print('  密码: student123')
    print('')
    print('已创建课程：')
    print('  1. Python程序设计 (CS101)')
    print('  2. 数据结构与算法 (CS201)')
    print('')
    print('已创建考试：')
    print('  - Python基础测验 (包含4道题目)')
    print('')
    print('='*60)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    
    print('')
    print('='*60)
    print('在线教育点播与防作弊考评系统')
    print('='*60)
    print('')
    print('系统功能：')
    print('  ✓ 课件点播与完播率追踪')
    print('  ✓ 防作弊检测（切屏、挂机、异常答题）')
    print('  ✓ 秒级监考告警系统')
    print('  ✓ 学情追踪与成绩统计报表导出')
    print('  ✓ 教师打分与评教功能')
    print('')
    print('防作弊特性：')
    print('  • 鼠标离开窗口即视为切屏')
    print('  • 检测窗口焦点变化')
    print('  • 禁止复制粘贴操作')
    print('  • 禁止右键菜单')
    print('  • 禁止开发者工具')
    print('  • 答题时间异常检测')
    print('  • 活动心跳监控')
    print('')
    print('启动命令：')
    print('  flask init-db    - 初始化数据库')
    print('  flask seed-data  - 填充测试数据')
    print('  flask run        - 启动开发服务器')
    print('')
    print('访问地址：http://localhost:5000')
    print('')
    print('='*60)
    
    app.run(debug=True, host='0.0.0.0', port=5000)
