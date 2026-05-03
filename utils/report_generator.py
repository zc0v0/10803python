import io
import json
from datetime import datetime
from typing import Optional

import pandas as pd
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

from app import db
from app.models import (
    User, Course, Enrollment, CourseMaterial, VideoProgress,
    Exam, ExamAttempt, Grade, CheatingAlert
)


class ReportGenerator:
    
    def __init__(self):
        self.header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        self.header_font = Font(bold=True, color="FFFFFF", size=11)
        self.center_alignment = Alignment(horizontal="center", vertical="center")
        self.thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
    
    def generate_learning_report(self, course_id: int, output_format: str = 'excel') -> io.BytesIO:
        course = Course.query.get(course_id)
        if not course:
            raise ValueError(f"Course with id {course_id} not found")
        
        enrollments = Enrollment.query.filter_by(course_id=course_id).all()
        materials = CourseMaterial.query.filter_by(course_id=course_id, is_required=True).all()
        
        report_data = []
        for enrollment in enrollments:
            student = enrollment.student
            
            completed_materials = VideoProgress.query.filter(
                VideoProgress.student_id == student.id,
                VideoProgress.material_id.in_([m.id for m in materials]),
                VideoProgress.is_completed == True
            ).count()
            
            total_watch_time = db.session.query(
                db.func.sum(VideoProgress.total_watch_time)
            ).filter(
                VideoProgress.student_id == student.id,
                VideoProgress.material_id.in_([m.id for m in materials])
            ).scalar() or 0
            
            completion_rate = (completed_materials / len(materials) * 100) if materials else 0
            
            grades = Grade.query.filter_by(
                student_id=student.id,
                course_id=course_id
            ).all()
            
            avg_grade = sum(g.score for g in grades) / len(grades) if grades else None
            
            cheating_alerts = CheatingAlert.query.filter_by(
                student_id=student.id,
                course_id=course_id
            ).count()
            
            report_data.append({
                '学号': student.student_id or '',
                '姓名': student.name or student.username,
                '用户名': student.username,
                '院系': student.department or '',
                '班级': student.class_name or '',
                '选课时间': enrollment.enrolled_at.strftime('%Y-%m-%d %H:%M') if enrollment.enrolled_at else '',
                '已完成课件': completed_materials,
                '总课件数': len(materials),
                '完成率(%)': round(completion_rate, 2),
                '总观看时长(分钟)': round(total_watch_time / 60, 2),
                '平均成绩': round(avg_grade, 2) if avg_grade else '-',
                '作弊告警次数': cheating_alerts,
                '是否完成': '是' if enrollment.completed else '否'
            })
        
        df = pd.DataFrame(report_data)
        
        if output_format == 'excel':
            output = io.BytesIO()
            
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='学情追踪', index=False)
                
                worksheet = writer.sheets['学情追踪']
                
                for cell in worksheet[1]:
                    cell.font = self.header_font
                    cell.fill = self.header_fill
                    cell.alignment = self.center_alignment
                    cell.border = self.thin_border
                
                for col_idx, col_name in enumerate(df.columns, 1):
                    max_length = max(
                        len(str(col_name)),
                        df[col_name].astype(str).str.len().max() if len(df) > 0 else 0
                    )
                    worksheet.column_dimensions[get_column_letter(col_idx)].width = max_length + 2
                
                summary_row = len(df) + 3
                worksheet[f'A{summary_row}'] = '统计摘要'
                worksheet[f'A{summary_row}'].font = Font(bold=True, size=12)
                
                if len(df) > 0:
                    avg_completion = df['完成率(%)'].mean()
                    avg_watch_time = df['总观看时长(分钟)'].mean()
                    total_alerts = df['作弊告警次数'].sum()
                    
                    worksheet[f'A{summary_row + 1}'] = '平均完成率:'
                    worksheet[f'B{summary_row + 1}'] = f'{avg_completion:.2f}%'
                    worksheet[f'A{summary_row + 2}'] = '平均观看时长:'
                    worksheet[f'B{summary_row + 2}'] = f'{avg_watch_time:.2f}分钟'
                    worksheet[f'A{summary_row + 3}'] = '总告警次数:'
                    worksheet[f'B{summary_row + 3}'] = str(total_alerts)
            
            output.seek(0)
            return output
        
        else:
            output = io.StringIO()
            df.to_csv(output, index=False, encoding='utf-8-sig')
            output.seek(0)
            
            binary_output = io.BytesIO(output.getvalue().encode('utf-8-sig'))
            return binary_output
    
    def generate_grade_report(self, course_id: int, output_format: str = 'excel') -> io.BytesIO:
        course = Course.query.get(course_id)
        if not course:
            raise ValueError(f"Course with id {course_id} not found")
        
        exams = Exam.query.filter_by(course_id=course_id).all()
        grades = Grade.query.filter_by(course_id=course_id).all()
        
        exam_ids = [exam.id for exam in exams]
        attempts = ExamAttempt.query.filter(
            ExamAttempt.exam_id.in_(exam_ids),
            ExamAttempt.is_submitted == True
        ).all()
        
        student_grades = {}
        
        for grade in grades:
            student_id = grade.student_id
            if student_id not in student_grades:
                student = User.query.get(student_id)
                student_grades[student_id] = {
                    'student': student,
                    'grades': {},
                    'exam_scores': {}
                }
            student_grades[student_id]['final_grade'] = grade
        
        for attempt in attempts:
            student_id = attempt.student_id
            exam_id = attempt.exam_id
            if student_id not in student_grades:
                student = User.query.get(student_id)
                student_grades[student_id] = {
                    'student': student,
                    'grades': {},
                    'exam_scores': {}
                }
            student_grades[student_id]['exam_scores'][exam_id] = attempt
        
        report_data = []
        for student_id, data in student_grades.items():
            student = data['student']
            row = {
                '学号': student.student_id or '',
                '姓名': student.name or student.username,
                '用户名': student.username,
                '院系': student.department or '',
                '班级': student.class_name or ''
            }
            
            total_score = 0
            total_points = 0
            
            for exam in exams:
                attempt = data['exam_scores'].get(exam.id)
                if attempt:
                    row[f'{exam.title}得分'] = attempt.score
                    row[f'{exam.title}满分'] = exam.total_points
                    row[f'{exam.title}是否通过'] = '是' if attempt.is_passed else '否'
                    row[f'{exam.title}用时(秒)'] = attempt.time_taken
                    row[f'{exam.title}作弊分'] = attempt.cheating_score
                    
                    if attempt.score is not None:
                        total_score += attempt.score
                        total_points += exam.total_points
                else:
                    row[f'{exam.title}得分'] = '-'
                    row[f'{exam.title}满分'] = exam.total_points
                    row[f'{exam.title}是否通过'] = '未参加'
                    row[f'{exam.title}用时(秒)'] = '-'
                    row[f'{exam.title}作弊分'] = '-'
            
            if total_points > 0:
                row['总得分'] = round(total_score, 2)
                row['总分'] = total_points
                row['综合得分(%)'] = round((total_score / total_points) * 100, 2)
            else:
                row['总得分'] = '-'
                row['总分'] = '-'
                row['综合得分(%)'] = '-'
            
            if 'final_grade' in data:
                final_grade = data['final_grade']
                row['最终成绩'] = final_grade.score
                row['成绩等级'] = final_grade.grade_letter or '-'
                row['教师评语'] = final_grade.comments or ''
            else:
                row['最终成绩'] = '-'
                row['成绩等级'] = '-'
                row['教师评语'] = ''
            
            report_data.append(row)
        
        df = pd.DataFrame(report_data)
        
        if output_format == 'excel':
            output = io.BytesIO()
            
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='成绩统计', index=False)
                
                worksheet = writer.sheets['成绩统计']
                
                for cell in worksheet[1]:
                    cell.font = self.header_font
                    cell.fill = self.header_fill
                    cell.alignment = self.center_alignment
                    cell.border = self.thin_border
                
                for col_idx, col_name in enumerate(df.columns, 1):
                    max_length = max(
                        len(str(col_name)),
                        df[col_name].astype(str).str.len().max() if len(df) > 0 else 0
                    )
                    worksheet.column_dimensions[get_column_letter(col_idx)].width = min(max_length + 2, 30)
                
                summary_row = len(df) + 3
                worksheet[f'A{summary_row}'] = '成绩统计摘要'
                worksheet[f'A{summary_row}'].font = Font(bold=True, size=12)
                
                if len(df) > 0 and '综合得分(%)' in df.columns:
                    numeric_scores = pd.to_numeric(df['综合得分(%)'], errors='coerce').dropna()
                    
                    if len(numeric_scores) > 0:
                        avg_score = numeric_scores.mean()
                        max_score = numeric_scores.max()
                        min_score = numeric_scores.min()
                        pass_count = len(numeric_scores[numeric_scores >= 60])
                        pass_rate = (pass_count / len(numeric_scores)) * 100
                        
                        worksheet[f'A{summary_row + 1}'] = '平均分:'
                        worksheet[f'B{summary_row + 1}'] = f'{avg_score:.2f}%'
                        worksheet[f'A{summary_row + 2}'] = '最高分:'
                        worksheet[f'B{summary_row + 2}'] = f'{max_score:.2f}%'
                        worksheet[f'A{summary_row + 3}'] = '最低分:'
                        worksheet[f'B{summary_row + 3}'] = f'{min_score:.2f}%'
                        worksheet[f'A{summary_row + 4}'] = '及格率:'
                        worksheet[f'B{summary_row + 4}'] = f'{pass_rate:.2f}%'
                        worksheet[f'A{summary_row + 5}'] = '参考人数:'
                        worksheet[f'B{summary_row + 5}'] = str(len(numeric_scores))
            
            output.seek(0)
            return output
        
        else:
            output = io.StringIO()
            df.to_csv(output, index=False, encoding='utf-8-sig')
            output.seek(0)
            
            binary_output = io.BytesIO(output.getvalue().encode('utf-8-sig'))
            return binary_output
    
    def generate_cheating_report(self, course_id: Optional[int] = None, 
                                   start_date: Optional[datetime] = None,
                                   end_date: Optional[datetime] = None,
                                   output_format: str = 'excel') -> io.BytesIO:
        query = CheatingAlert.query
        
        if course_id:
            query = query.filter_by(course_id=course_id)
        
        if start_date:
            query = query.filter(CheatingAlert.created_at >= start_date)
        
        if end_date:
            query = query.filter(CheatingAlert.created_at <= end_date)
        
        alerts = query.order_by(CheatingAlert.created_at.desc()).all()
        
        report_data = []
        for alert in alerts:
            student = User.query.get(alert.student_id)
            course = Course.query.get(alert.course_id) if alert.course_id else None
            
            report_data.append({
                '告警时间': alert.created_at.strftime('%Y-%m-%d %H:%M:%S') if alert.created_at else '',
                '学号': student.student_id or '' if student else '',
                '姓名': student.name or student.username if student else '',
                '课程': course.title if course else '-',
                '告警类型': alert.alert_type,
                '严重程度': alert.severity,
                '描述': alert.description,
                '是否已确认': '是' if alert.is_acknowledged else '否',
                '确认人': '',
                '处理措施': alert.action_taken or ''
            })
        
        df = pd.DataFrame(report_data)
        
        if output_format == 'excel':
            output = io.BytesIO()
            
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='作弊告警', index=False)
                
                worksheet = writer.sheets['作弊告警']
                
                for cell in worksheet[1]:
                    cell.font = self.header_font
                    cell.fill = self.header_fill
                    cell.alignment = self.center_alignment
                    cell.border = self.thin_border
                
                for col_idx, col_name in enumerate(df.columns, 1):
                    max_length = max(
                        len(str(col_name)),
                        df[col_name].astype(str).str.len().max() if len(df) > 0 else 0
                    )
                    worksheet.column_dimensions[get_column_letter(col_idx)].width = min(max_length + 2, 40)
                
                for row_idx, row in enumerate(df.iterrows(), 2):
                    severity = row[1].get('严重程度', '')
                    if severity == 'high':
                        fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
                    elif severity == 'medium':
                        fill = PatternFill(start_color="FFE699", end_color="FFE699", fill_type="solid")
                    elif severity == 'low':
                        fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
                    else:
                        fill = None
                    
                    if fill:
                        for cell in worksheet[row_idx]:
                            cell.fill = fill
                
                summary_row = len(df) + 3
                worksheet[f'A{summary_row}'] = '告警统计摘要'
                worksheet[f'A{summary_row}'].font = Font(bold=True, size=12)
                
                if len(df) > 0:
                    high_count = len(df[df['严重程度'] == 'high'])
                    medium_count = len(df[df['严重程度'] == 'medium'])
                    low_count = len(df[df['严重程度'] == 'low'])
                    acknowledged = len(df[df['是否已确认'] == '是'])
                    
                    worksheet[f'A{summary_row + 1}'] = '高严重告警:'
                    worksheet[f'B{summary_row + 1}'] = str(high_count)
                    worksheet[f'A{summary_row + 2}'] = '中严重告警:'
                    worksheet[f'B{summary_row + 2}'] = str(medium_count)
                    worksheet[f'A{summary_row + 3}'] = '低严重告警:'
                    worksheet[f'B{summary_row + 3}'] = str(low_count)
                    worksheet[f'A{summary_row + 4}'] = '已确认告警:'
                    worksheet[f'B{summary_row + 4}'] = str(acknowledged)
                    worksheet[f'A{summary_row + 5}'] = '总告警数:'
                    worksheet[f'B{summary_row + 5}'] = str(len(df))
            
            output.seek(0)
            return output
        
        else:
            output = io.StringIO()
            df.to_csv(output, index=False, encoding='utf-8-sig')
            output.seek(0)
            
            binary_output = io.BytesIO(output.getvalue().encode('utf-8-sig'))
            return binary_output
