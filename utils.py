import csv
from datetime import datetime, timedelta
import os
from PyQt5.QtWidgets import QMessageBox
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtGui import QTextDocument
from database import get_connection, calculate_service_hours

def export_monthly_report(year, month, output_path):
    conn = get_connection()
    cursor = conn.cursor()
    
    start_date = f"{year}-{month:02d}-01"
    if month == 12:
        end_date = f"{year+1}-01-01"
    else:
        end_date = f"{year}-{month+1:02d}-01"
    
    cursor.execute('''
        SELECT v.id, v.name, v.phone,
               COUNT(DISTINCT s.id) as shift_count,
               SUM(COALESCE(c.actual_duration, 
                   (strftime('%s', s.end_time) - strftime('%s', s.start_time)) / 3600.0)) as total_hours,
               AVG(e.rating) as avg_rating
        FROM volunteers v
        LEFT JOIN schedules s ON v.id = s.volunteer_id 
            AND s.schedule_date >= ? AND s.schedule_date < ?
            AND s.status != 'cancelled'
        LEFT JOIN checkins c ON s.id = c.schedule_id
        LEFT JOIN evaluations e ON s.id = e.schedule_id
        GROUP BY v.id
        ORDER BY total_hours DESC
    ''', (start_date, end_date))
    
    reports = cursor.fetchall()
    
    with open(output_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['志愿者ID', '姓名', '电话', '值班次数', '服务时长(小时)', '平均评分'])
        for row in reports:
            writer.writerow([
                row['id'], row['name'], row['phone'],
                row['shift_count'] or 0,
                f"{row['total_hours'] or 0:.1f}",
                f"{row['avg_rating'] or 0:.1f}"
            ])
    
    conn.close()
    return len(reports)

def export_schedule_to_csv(start_date, end_date, output_path):
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT s.schedule_date, s.start_time, s.end_time,
               p.name as position_name, p.type as position_type,
               v.name as volunteer_name, v.phone,
               s.status
        FROM schedules s
        JOIN positions p ON s.position_id = p.id
        JOIN volunteers v ON s.volunteer_id = v.id
        WHERE s.schedule_date >= ? AND s.schedule_date <= ?
        ORDER BY s.schedule_date, s.start_time
    ''', (start_date, end_date))
    
    schedules = cursor.fetchall()
    
    with open(output_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['日期', '开始时间', '结束时间', '岗位', '岗位类型', '志愿者', '联系电话', '状态'])
        for row in schedules:
            writer.writerow([
                row['schedule_date'], row['start_time'], row['end_time'],
                row['position_name'], row['position_type'],
                row['volunteer_name'], row['phone'],
                get_status_text(row['status'])
            ])
    
    conn.close()
    return len(schedules)

def generate_certificate(volunteer_id, cert_type, output_pdf_path=None):
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM volunteers WHERE id = ?', (volunteer_id,))
    volunteer = cursor.fetchone()
    
    if not volunteer:
        return None
    
    total_hours = calculate_service_hours(volunteer_id)
    
    cursor.execute('''INSERT INTO certificates (volunteer_id, certificate_type, issue_date, service_hours, content)
                     VALUES (?, ?, ?, ?, ?)''',
                   (volunteer_id, cert_type, datetime.now().strftime('%Y-%m-%d'),
                    total_hours, ''))
    conn.commit()
    cert_id = cursor.lastrowid
    
    if cert_type == 'service':
        title = '志愿服务证书'
        content = f'''
        <div style="text-align: center; font-family: 'Microsoft YaHei', sans-serif; padding: 40px;">
            <h1 style="color: #1a5fb4; font-size: 36px;">志愿服务证书</h1>
            <div style="margin: 40px 0; font-size: 24px;">
                <p>兹证明 <strong>{volunteer['name']}</strong></p>
                <p>在数字文化馆志愿服务活动中表现优异</p>
                <p>累计服务时长：<strong>{total_hours:.1f} 小时</strong></p>
            </div>
            <div style="margin-top: 60px;">
                <p>特发此证，以资鼓励</p>
                <p style="margin-top: 40px;">数字文化馆 社教部</p>
                <p>{datetime.now().strftime('%Y年%m月%d日')}</p>
            </div>
        </div>
        '''
    elif cert_type == 'excellent':
        title = '优秀志愿者证书'
        content = f'''
        <div style="text-align: center; font-family: 'Microsoft YaHei', sans-serif; padding: 40px;">
            <h1 style="color: #d4af37; font-size: 36px;">优秀志愿者证书</h1>
            <div style="margin: 40px 0; font-size: 24px;">
                <p>兹授予 <strong>{volunteer['name']}</strong></p>
                <p>"优秀志愿者"荣誉称号</p>
                <p>感谢您对数字文化馆志愿服务工作的贡献</p>
            </div>
            <div style="margin-top: 60px;">
                <p>特发此证，以资鼓励</p>
                <p style="margin-top: 40px;">数字文化馆 社教部</p>
                <p>{datetime.now().strftime('%Y年%m月%d日')}</p>
            </div>
        </div>
        '''
    elif cert_type == 'training':
        title = '培训结业证书'
        content = f'''
        <div style="text-align: center; font-family: 'Microsoft YaHei', sans-serif; padding: 40px;">
            <h1 style="color: #2e8b57; font-size: 36px;">培训结业证书</h1>
            <div style="margin: 40px 0; font-size: 24px;">
                <p>兹证明 <strong>{volunteer['name']}</strong></p>
                <p>已完成志愿者培训课程</p>
                <p>成绩合格，特发此证</p>
            </div>
            <div style="margin-top: 60px;">
                <p style="margin-top: 40px;">数字文化馆 培训中心</p>
                <p>{datetime.now().strftime('%Y年%m月%d日')}</p>
            </div>
        </div>
        '''
    else:
        title = '荣誉证书'
        content = f'''
        <div style="text-align: center; font-family: 'Microsoft YaHei', sans-serif; padding: 40px;">
            <h1 style="color: #8b4513; font-size: 36px;">荣誉证书</h1>
            <div style="margin: 40px 0; font-size: 24px;">
                <p>兹证明 <strong>{volunteer['name']}</strong></p>
                <p>在数字文化馆志愿服务中表现突出</p>
            </div>
            <div style="margin-top: 60px;">
                <p>特发此证，以资鼓励</p>
                <p style="margin-top: 40px;">数字文化馆 社教部</p>
                <p>{datetime.now().strftime('%Y年%m月%d日')}</p>
            </div>
        </div>
        '''
    
    if output_pdf_path:
        document = QTextDocument()
        document.setHtml(content)
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(output_pdf_path)
        document.print_(printer)
    
    conn.close()
    return {'cert_id': cert_id, 'title': title, 'content': content, 'volunteer': dict(volunteer)}

def get_excellent_volunteers(start_date=None, end_date=None, min_hours=50, min_rating=4.5):
    conn = get_connection()
    cursor = conn.cursor()
    
    query = '''
        SELECT v.id, v.name, v.join_date,
               SUM(COALESCE(c.actual_duration, 
                   (strftime('%s', s.end_time) - strftime('%s', s.start_time)) / 3600.0)) as total_hours,
               COUNT(DISTINCT s.id) as shift_count,
               AVG(e.rating) as avg_rating
        FROM volunteers v
        LEFT JOIN schedules s ON v.id = s.volunteer_id AND s.status != 'cancelled'
        LEFT JOIN checkins c ON s.id = c.schedule_id
        LEFT JOIN evaluations e ON s.id = e.schedule_id
        WHERE v.status = 'active'
    '''
    
    params = []
    if start_date:
        query += ' AND s.schedule_date >= ?'
        params.append(start_date)
    if end_date:
        query += ' AND s.schedule_date <= ?'
        params.append(end_date)
    
    query += '''
        GROUP BY v.id
        HAVING total_hours >= ? AND avg_rating >= ?
        ORDER BY total_hours DESC
    '''
    params.extend([min_hours, min_rating])
    
    cursor.execute(query, params)
    volunteers = cursor.fetchall()
    conn.close()
    
    return [dict(v) for v in volunteers]

def get_status_text(status):
    status_map = {
        'scheduled': '已排班',
        'checked_in': '已签到',
        'completed': '已完成',
        'cancelled': '已取消',
        'no_show': '未到岗'
    }
    return status_map.get(status, status)

def send_reminder(schedule_id, reminder_type='sms'):
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''SELECT s.*, v.name, v.phone, p.name as position_name
                     FROM schedules s
                     JOIN volunteers v ON s.volunteer_id = v.id
                     JOIN positions p ON s.position_id = p.id
                     WHERE s.id = ?''', (schedule_id,))
    schedule = cursor.fetchone()
    
    if not schedule:
        return False
    
    message = f"【数字文化馆】{schedule['name']}您好，提醒您：{schedule['schedule_date']} {schedule['start_time']}-{schedule['end_time']} 有{schedule['position_name']}值班，请准时到岗。"
    
    print(f"发送提醒给 {schedule['phone']}: {message}")
    
    cursor.execute('UPDATE schedules SET reminder_sent = 1 WHERE id = ?', (schedule_id,))
    conn.commit()
    conn.close()
    
    return True

def send_batch_reminders(target_date):
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''SELECT s.id FROM schedules s
                     WHERE s.schedule_date = ? AND s.status = 'scheduled' AND reminder_sent = 0''',
                   (target_date,))
    schedule_ids = cursor.fetchall()
    conn.close()
    
    count = 0
    for row in schedule_ids:
        if send_reminder(row['id']):
            count += 1
    
    return count

def archive_activity(activity_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE activities SET archived = 1, status = ? WHERE id = ?',
                   ('archived', activity_id))
    conn.commit()
    conn.close()
    return True

def get_upcoming_schedule_warnings(days_ahead=3):
    conn = get_connection()
    cursor = conn.cursor()
    
    today = datetime.now().date()
    end_date = today + timedelta(days=days_ahead)
    
    warnings = []
    current = today
    while current <= end_date:
        date_str = current.strftime('%Y-%m-%d')
        cursor.execute('''
            SELECT p.id, p.name, p.min_volunteers,
                   COUNT(s.id) as scheduled_count
            FROM positions p
            LEFT JOIN schedules s ON p.id = s.position_id 
                AND s.schedule_date = ? AND s.status != 'cancelled'
            WHERE p.status = 'active'
            GROUP BY p.id
            HAVING scheduled_count < p.min_volunteers
        ''', (date_str,))
        
        missing = cursor.fetchall()
        for m in missing:
            warnings.append({
                'date': date_str,
                'position_id': m['id'],
                'position_name': m['name'],
                'scheduled': m['scheduled_count'],
                'required': m['min_volunteers'],
                'missing': m['min_volunteers'] - m['scheduled_count']
            })
        
        current += timedelta(days=1)
    
    conn.close()
    return warnings
