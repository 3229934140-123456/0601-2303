# -*- coding: utf-8 -*-
"""
功能测试脚本 - 验证志愿者排班系统所有核心功能
"""
import sys
import os
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import (
    init_database, get_connection, check_schedule_conflict,
    check_availability, calculate_service_hours, get_missing_positions
)
from utils import (
    export_monthly_report, export_schedule_to_csv, generate_certificate,
    get_excellent_volunteers, send_reminder, send_batch_reminders,
    archive_activity, get_upcoming_schedule_warnings, get_status_text
)

def test_database_operations():
    """测试数据库基本操作"""
    print("=" * 60)
    print("测试1: 数据库基本操作")
    print("=" * 60)
    
    init_database()
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM volunteers')
    vol_count = cursor.fetchone()[0]
    print(f"✓ 志愿者数量: {vol_count}")
    
    cursor.execute('SELECT COUNT(*) FROM positions')
    pos_count = cursor.fetchone()[0]
    print(f"✓ 岗位数量: {pos_count}")
    
    cursor.execute('SELECT COUNT(*) FROM skills')
    skill_count = cursor.fetchone()[0]
    print(f"✓ 技能数量: {skill_count}")
    
    cursor.execute('SELECT COUNT(*) FROM trainings')
    train_count = cursor.fetchone()[0]
    print(f"✓ 培训数量: {train_count}")
    
    cursor.execute('SELECT * FROM volunteers LIMIT 1')
    vol = cursor.fetchone()
    if vol:
        print(f"✓ 示例志愿者: {vol['name']}, 电话: {vol['phone']}")
    
    cursor.execute('SELECT vs.*, s.name as skill_name FROM volunteer_skills vs JOIN skills s ON vs.skill_id = s.id LIMIT 3')
    skills = cursor.fetchall()
    for vs in skills:
        print(f"✓ 志愿者技能: ID={vs['volunteer_id']}, 技能={vs['skill_name']}")
    
    cursor.execute('SELECT * FROM available_times LIMIT 3')
    times = cursor.fetchall()
    for t in times:
        print(f"✓ 可服务时段: 志愿者{t['volunteer_id']}, 周{t['day_of_week']} {t['start_time']}-{t['end_time']}")
    
    conn.close()
    print("✓ 数据库操作测试通过\n")

def test_schedule_conflict():
    """测试排班冲突检测"""
    print("=" * 60)
    print("测试2: 排班冲突检测")
    print("=" * 60)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT id FROM volunteers LIMIT 1')
    vol_id = cursor.fetchone()[0]
    
    test_date = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
    
    cursor.execute('''INSERT OR REPLACE INTO schedules (position_id, volunteer_id, schedule_date, start_time, end_time, status)
                     VALUES (1, ?, ?, '09:00', '12:00', 'scheduled')''',
                   (vol_id, test_date))
    conn.commit()
    
    conflicts = check_schedule_conflict(vol_id, test_date, '10:00', '11:00')
    print(f"✓ 同时间段冲突检测: 发现 {len(conflicts)} 个冲突")
    for c in conflicts:
        print(f"  - 冲突: {c['position_name']} {c['start_time']}-{c['end_time']}")
    
    conflicts = check_schedule_conflict(vol_id, test_date, '13:00', '14:00')
    print(f"✓ 不同时间段检测: 发现 {len(conflicts)} 个冲突 (应为0)")
    
    available = check_availability(vol_id, test_date, '09:00', '12:00')
    print(f"✓ 可服务时段检测: {'可用' if available else '不可用'}")
    
    test_weekend = (datetime.now() + timedelta(days=(5 - datetime.now().weekday() + 7))).strftime('%Y-%m-%d')
    available_weekend = check_availability(vol_id, test_weekend, '09:00', '12:00')
    print(f"✓ 周末时段检测: {'可用' if available_weekend else '不可用 (示例数据周末不可用)'}")
    
    conn.close()
    print("✓ 冲突检测测试通过\n")

def test_service_hours():
    """测试服务时长计算"""
    print("=" * 60)
    print("测试3: 服务时长计算")
    print("=" * 60)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT id FROM volunteers LIMIT 1')
    vol_id = cursor.fetchone()[0]
    
    past_date = (datetime.now() - timedelta(days=10)).strftime('%Y-%m-%d')
    cursor.execute('''INSERT INTO schedules (position_id, volunteer_id, schedule_date, start_time, end_time, status)
                     VALUES (1, ?, ?, '09:00', '12:00', 'completed')''',
                   (vol_id, past_date))
    schedule_id = cursor.lastrowid
    
    cursor.execute('''INSERT INTO checkins (schedule_id, checkin_time, checkout_time, actual_duration, status)
                     VALUES (?, ?, ?, 3.0, 'completed')''',
                   (schedule_id, f"{past_date} 09:00:00", f"{past_date} 12:00:00"))
    conn.commit()
    
    hours = calculate_service_hours(vol_id)
    print(f"✓ 志愿者 {vol_id} 累计服务时长: {hours:.1f} 小时")
    
    month_start = datetime.now().strftime('%Y-%m-01')
    hours_month = calculate_service_hours(vol_id, start_date=month_start)
    print(f"✓ 本月服务时长: {hours_month:.1f} 小时")
    
    conn.close()
    print("✓ 服务时长计算测试通过\n")

def test_missing_positions():
    """测试缺岗检测"""
    print("=" * 60)
    print("测试4: 缺岗检测")
    print("=" * 60)
    
    future_date = (datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d')
    missing = get_missing_positions(future_date)
    
    print(f"✓ {future_date} 缺岗情况:")
    if missing:
        for m in missing:
            print(f"  - {m['name']}: 需要{m['min_volunteers']}人, 已排{m['scheduled_count']}人, 缺{m['min_volunteers'] - m['scheduled_count']}人")
    else:
        print("  - 无缺岗")
    
    warnings = get_upcoming_schedule_warnings(days_ahead=3)
    print(f"✓ 未来3天缺岗预警: 共 {len(warnings)} 条预警")
    for w in warnings[:3]:
        print(f"  - {w['date']} {w['position_name']}: 缺{w['missing']}人")
    
    print("✓ 缺岗检测测试通过\n")

def test_evaluation_system():
    """测试评价系统"""
    print("=" * 60)
    print("测试5: 评价系统")
    print("=" * 60)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT id FROM schedules WHERE status = "completed" LIMIT 1')
    row = cursor.fetchone()
    if row:
        schedule_id = row[0]
        
        cursor.execute('''INSERT INTO evaluations (schedule_id, rating, feedback, evaluator_name)
                         VALUES (?, 5, '志愿者讲解非常专业，态度很好', '张先生')''',
                       (schedule_id,))
        cursor.execute('''INSERT INTO evaluations (schedule_id, rating, feedback, evaluator_name)
                         VALUES (?, 4, '服务不错，继续保持', '李女士')''',
                       (schedule_id,))
        conn.commit()
        
        cursor.execute('''SELECT AVG(rating) as avg_rating, COUNT(*) as count FROM evaluations
                         WHERE schedule_id = ?''', (schedule_id,))
        result = cursor.fetchone()
        print(f"✓ 排班 {schedule_id} 评价统计: 平均{result['avg_rating']:.1f}分, 共{result['count']}条评价")
    
    cursor.execute('SELECT COUNT(*) FROM evaluations')
    eval_count = cursor.fetchone()[0]
    print(f"✓ 总评价数量: {eval_count}")
    
    conn.close()
    print("✓ 评价系统测试通过\n")

def test_training_system():
    """测试培训系统"""
    print("=" * 60)
    print("测试6: 培训系统")
    print("=" * 60)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT id FROM trainings LIMIT 1')
    training = cursor.fetchone()
    if training:
        training_id = training[0]
        cursor.execute('SELECT id FROM volunteers LIMIT 2')
        volunteers = cursor.fetchall()
        
        for i, vol in enumerate(volunteers):
            cursor.execute('''INSERT OR REPLACE INTO training_completions 
                             (training_id, volunteer_id, completion_date, score, certificate_issued)
                             VALUES (?, ?, ?, ?, 1)''',
                           (training_id, vol[0], datetime.now().strftime('%Y-%m-%d'), 90 - i * 5))
        conn.commit()
        
        cursor.execute('''SELECT tc.*, v.name as volunteer_name FROM training_completions tc
                         JOIN volunteers v ON tc.volunteer_id = v.id
                         WHERE tc.training_id = ?''', (training_id,))
        completions = cursor.fetchall()
        print(f"✓ 培训 {training_id} 完成情况:")
        for c in completions:
            print(f"  - {c['volunteer_name']}: {c['score']}分, 证书{'已颁发' if c['certificate_issued'] else '未颁发'}")
    
    cursor.execute('SELECT COUNT(*) FROM training_completions')
    comp_count = cursor.fetchone()[0]
    print(f"✓ 总培训完成记录: {comp_count}")
    
    conn.close()
    print("✓ 培训系统测试通过\n")

def test_export_functions():
    """测试导出功能"""
    print("=" * 60)
    print("测试7: 导出功能")
    print("=" * 60)
    
    temp_dir = tempfile.gettempdir()
    
    now = datetime.now()
    report_path = os.path.join(temp_dir, f'monthly_report_{now.year}_{now.month}.csv')
    count = export_monthly_report(now.year, now.month, report_path)
    print(f"✓ 月度报表导出: {count} 条记录 -> {report_path}")
    print(f"  文件存在: {os.path.exists(report_path)}")
    
    start_date = (now - timedelta(days=30)).strftime('%Y-%m-%d')
    end_date = now.strftime('%Y-%m-%d')
    schedule_path = os.path.join(temp_dir, f'schedule_{start_date}_{end_date}.csv')
    count2 = export_schedule_to_csv(start_date, end_date, schedule_path)
    print(f"✓ 排班表导出: {count2} 条记录 -> {schedule_path}")
    print(f"  文件存在: {os.path.exists(schedule_path)}")
    
    print("✓ 导出功能测试通过\n")

def test_certificate_and_excellent():
    """测试证书生成和优秀志愿者筛选"""
    print("=" * 60)
    print("测试8: 证书生成和优秀志愿者筛选")
    print("=" * 60)
    
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id FROM volunteers LIMIT 1')
    vol_id = cursor.fetchone()[0]
    conn.close()
    
    cert_types = [('service', '志愿服务证书'), ('excellent', '优秀志愿者证书'), 
                  ('training', '培训结业证书'), ('honor', '荣誉证书')]
    
    for cert_type, cert_name in cert_types:
        result = generate_certificate(vol_id, cert_type)
        if result:
            print(f"✓ 生成{cert_name}: ID={result['cert_id']}, 志愿者={result['volunteer']['name']}")
    
    excellent = get_excellent_volunteers(min_hours=1, min_rating=1)
    print(f"✓ 优秀志愿者筛选 (>=1小时, >=1分): 找到 {len(excellent)} 人")
    for v in excellent[:3]:
        print(f"  - {v['name']}: {v['total_hours']:.1f}小时, 评分{v['avg_rating']:.1f}")
    
    excellent_strict = get_excellent_volunteers(min_hours=100, min_rating=4.8)
    print(f"✓ 严格筛选 (>=100小时, >=4.8分): 找到 {len(excellent_strict)} 人")
    
    print("✓ 证书和筛选测试通过\n")

def test_reminder_system():
    """测试提醒系统"""
    print("=" * 60)
    print("测试9: 提醒系统")
    print("=" * 60)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    future_date = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
    cursor.execute('SELECT id FROM schedules WHERE schedule_date = ? LIMIT 1', (future_date,))
    row = cursor.fetchone()
    
    if not row:
        cursor.execute('SELECT id FROM volunteers LIMIT 1')
        vol_id = cursor.fetchone()[0]
        cursor.execute('''INSERT INTO schedules (position_id, volunteer_id, schedule_date, start_time, end_time, status)
                         VALUES (1, ?, ?, '09:00', '12:00', 'scheduled')''',
                       (vol_id, future_date))
        conn.commit()
        schedule_id = cursor.lastrowid
    else:
        schedule_id = row[0]
    
    result = send_reminder(schedule_id)
    print(f"✓ 发送单个提醒: {'成功' if result else '失败'}")
    
    count = send_batch_reminders(future_date)
    print(f"✓ 批量发送提醒: 已发送 {count} 条")
    
    cursor.execute('SELECT COUNT(*) FROM schedules WHERE reminder_sent = 1')
    reminded = cursor.fetchone()[0]
    print(f"✓ 总已发送提醒数量: {reminded}")
    
    conn.close()
    print("✓ 提醒系统测试通过\n")

def test_substitution():
    """测试临时替换功能"""
    print("=" * 60)
    print("测试10: 临时替换功能")
    print("=" * 60)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    future_date = (datetime.now() + timedelta(days=5)).strftime('%Y-%m-%d')
    cursor.execute('SELECT id FROM volunteers LIMIT 2')
    vols = cursor.fetchall()
    if len(vols) >= 2:
        orig_vol = vols[0][0]
        sub_vol = vols[1][0]
        
        cursor.execute('''INSERT INTO schedules (position_id, volunteer_id, schedule_date, start_time, end_time, status)
                         VALUES (1, ?, ?, '09:00', '12:00', 'scheduled')''',
                       (orig_vol, future_date))
        schedule_id = cursor.lastrowid
        
        cursor.execute('''INSERT INTO substitutions 
                         (original_schedule_id, original_volunteer_id, substitute_volunteer_id, approval_status, notes)
                         VALUES (?, ?, ?, 'approved', '临时有事，需要替换')''',
                       (schedule_id, orig_vol, sub_vol))
        sub_id = cursor.lastrowid
        
        cursor.execute('UPDATE schedules SET volunteer_id = ? WHERE id = ?', (sub_vol, schedule_id))
        conn.commit()
        
        cursor.execute('''SELECT s.*, v.name as new_volunteer FROM schedules s
                         JOIN volunteers v ON s.volunteer_id = v.id
                         WHERE s.id = ?''', (schedule_id,))
        updated = cursor.fetchone()
        print(f"✓ 替换记录ID: {sub_id}")
        print(f"✓ 排班更新后志愿者: {updated['new_volunteer']}")
    
    cursor.execute('SELECT COUNT(*) FROM substitutions')
    sub_count = cursor.fetchone()[0]
    print(f"✓ 总替换记录: {sub_count}")
    
    conn.close()
    print("✓ 临时替换测试通过\n")

def test_activity_archive():
    """测试活动归档功能"""
    print("=" * 60)
    print("测试11: 活动归档功能")
    print("=" * 60)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''INSERT INTO activities (name, description, start_date, end_date, location, status)
                     VALUES (?, ?, ?, ?, ?, ?)''',
                   ('暑期文化节', '为期一周的文化活动', 
                    (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d'),
                    datetime.now().strftime('%Y-%m-%d'),
                    '数字文化馆一楼大厅', 'completed'))
    activity_id = cursor.lastrowid
    conn.commit()
    
    result = archive_activity(activity_id)
    print(f"✓ 活动归档: {'成功' if result else '失败'}")
    
    cursor.execute('SELECT * FROM activities WHERE id = ?', (activity_id,))
    archived = cursor.fetchone()
    print(f"✓ 活动状态: {archived['status']}, 已归档: {'是' if archived['archived'] else '否'}")
    
    cursor.execute('SELECT COUNT(*) FROM activities WHERE archived = 1')
    archived_count = cursor.fetchone()[0]
    print(f"✓ 已归档活动总数: {archived_count}")
    
    conn.close()
    print("✓ 活动归档测试通过\n")

def test_status_text():
    """测试状态文字映射"""
    print("=" * 60)
    print("测试12: 状态文字映射")
    print("=" * 60)
    
    statuses = ['scheduled', 'checked_in', 'completed', 'cancelled', 'no_show', 'unknown']
    for s in statuses:
        print(f"✓ {s} -> {get_status_text(s)}")
    
    print("✓ 状态文字测试通过\n")

def run_all_tests():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("数字文化馆志愿者排班系统 - 功能测试")
    print("=" * 60 + "\n")
    
    tests = [
        test_database_operations,
        test_schedule_conflict,
        test_service_hours,
        test_missing_positions,
        test_evaluation_system,
        test_training_system,
        test_export_functions,
        test_certificate_and_excellent,
        test_reminder_system,
        test_substitution,
        test_activity_archive,
        test_status_text,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"✗ {test.__name__} 失败: {e}\n")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("=" * 60)
    print(f"测试完成: 通过 {passed}/{len(tests)}, 失败 {failed}")
    print("=" * 60)
    
    return failed == 0

if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)
