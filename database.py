import sqlite3
from datetime import datetime, timedelta
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'volunteer_scheduler.db')

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_database():
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.executescript('''
        CREATE TABLE IF NOT EXISTS volunteers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            gender TEXT,
            phone TEXT UNIQUE,
            email TEXT,
            id_card TEXT UNIQUE,
            join_date DATE,
            status TEXT DEFAULT 'active',
            avatar BLOB,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            category TEXT,
            description TEXT
        );

        CREATE TABLE IF NOT EXISTS volunteer_skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            volunteer_id INTEGER NOT NULL,
            skill_id INTEGER NOT NULL,
            proficiency TEXT DEFAULT 'intermediate',
            FOREIGN KEY (volunteer_id) REFERENCES volunteers(id) ON DELETE CASCADE,
            FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE,
            UNIQUE(volunteer_id, skill_id)
        );

        CREATE TABLE IF NOT EXISTS available_times (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            volunteer_id INTEGER NOT NULL,
            day_of_week INTEGER NOT NULL,
            start_time TIME NOT NULL,
            end_time TIME NOT NULL,
            FOREIGN KEY (volunteer_id) REFERENCES volunteers(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            description TEXT,
            required_skill_id INTEGER,
            min_volunteers INTEGER DEFAULT 1,
            max_volunteers INTEGER DEFAULT 5,
            status TEXT DEFAULT 'active',
            FOREIGN KEY (required_skill_id) REFERENCES skills(id)
        );

        CREATE TABLE IF NOT EXISTS schedules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            position_id INTEGER NOT NULL,
            volunteer_id INTEGER NOT NULL,
            schedule_date DATE NOT NULL,
            start_time TIME NOT NULL,
            end_time TIME NOT NULL,
            status TEXT DEFAULT 'scheduled',
            reminder_sent INTEGER DEFAULT 0,
            notes TEXT,
            FOREIGN KEY (position_id) REFERENCES positions(id) ON DELETE CASCADE,
            FOREIGN KEY (volunteer_id) REFERENCES volunteers(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS checkins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            schedule_id INTEGER NOT NULL,
            checkin_time TIMESTAMP,
            checkout_time TIMESTAMP,
            actual_duration REAL,
            status TEXT DEFAULT 'pending',
            location TEXT,
            notes TEXT,
            FOREIGN KEY (schedule_id) REFERENCES schedules(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS trainings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            type TEXT,
            description TEXT,
            training_date DATE,
            duration_hours REAL DEFAULT 2,
            trainer TEXT,
            location TEXT,
            status TEXT DEFAULT 'planned'
        );

        CREATE TABLE IF NOT EXISTS training_completions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            training_id INTEGER NOT NULL,
            volunteer_id INTEGER NOT NULL,
            completion_date DATE,
            score REAL,
            certificate_issued INTEGER DEFAULT 0,
            notes TEXT,
            FOREIGN KEY (training_id) REFERENCES trainings(id) ON DELETE CASCADE,
            FOREIGN KEY (volunteer_id) REFERENCES volunteers(id) ON DELETE CASCADE,
            UNIQUE(training_id, volunteer_id)
        );

        CREATE TABLE IF NOT EXISTS evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            schedule_id INTEGER NOT NULL,
            rating INTEGER NOT NULL,
            feedback TEXT,
            evaluator_name TEXT,
            evaluator_contact TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (schedule_id) REFERENCES schedules(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS substitutions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original_schedule_id INTEGER NOT NULL,
            original_volunteer_id INTEGER NOT NULL,
            substitute_volunteer_id INTEGER NOT NULL,
            request_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            approval_status TEXT DEFAULT 'pending',
            approved_by TEXT,
            approval_date TIMESTAMP,
            notes TEXT,
            FOREIGN KEY (original_schedule_id) REFERENCES schedules(id) ON DELETE CASCADE,
            FOREIGN KEY (original_volunteer_id) REFERENCES volunteers(id),
            FOREIGN KEY (substitute_volunteer_id) REFERENCES volunteers(id)
        );

        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            start_date DATE,
            end_date DATE,
            location TEXT,
            status TEXT DEFAULT 'active',
            archived INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS certificates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            volunteer_id INTEGER NOT NULL,
            certificate_type TEXT NOT NULL,
            issue_date DATE NOT NULL,
            service_hours REAL DEFAULT 0,
            content TEXT,
            generated_by TEXT,
            FOREIGN KEY (volunteer_id) REFERENCES volunteers(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_schedules_date ON schedules(schedule_date);
        CREATE INDEX IF NOT EXISTS idx_schedules_volunteer ON schedules(volunteer_id);
        CREATE INDEX IF NOT EXISTS idx_checkins_schedule ON checkins(schedule_id);
        CREATE INDEX IF NOT EXISTS idx_evaluations_schedule ON evaluations(schedule_id);
    ''')
    
    _insert_default_skills(cursor)
    _insert_default_positions(cursor)
    _insert_sample_data(cursor)
    
    conn.commit()
    conn.close()

def _insert_default_skills(cursor):
    default_skills = [
        ('讲解', '服务技能', '能够熟练进行展馆讲解'),
        ('检票', '服务技能', '能够熟练进行票务查验'),
        ('秩序维护', '服务技能', '能够维持现场秩序'),
        ('活动协助', '服务技能', '能够协助开展各类活动'),
        ('摄影', '辅助技能', '能够进行活动摄影'),
        ('外语翻译', '语言技能', '能够进行外语翻译'),
        ('电脑操作', '技术技能', '熟练操作电脑系统'),
        ('应急处理', '安全技能', '具备应急处理能力'),
    ]
    for name, category, desc in default_skills:
        cursor.execute('INSERT OR IGNORE INTO skills (name, category, description) VALUES (?, ?, ?)',
                      (name, category, desc))

def _insert_default_positions(cursor):
    default_positions = [
        ('讲解员', '讲解', '负责展馆展品讲解工作', 1, 1, 3),
        ('检票员', '检票', '负责入口票务查验', 2, 2, 4),
        ('秩序员', '秩序维护', '负责现场秩序维护', 3, 1, 2),
        ('活动协助员', '活动协助', '协助开展各类教育活动', 4, 2, 6),
    ]
    for name, pos_type, desc, skill_id, min_v, max_v in default_positions:
        cursor.execute('''INSERT OR IGNORE INTO positions (name, type, description, required_skill_id, 
                       min_volunteers, max_volunteers) VALUES (?, ?, ?, ?, ?, ?)''',
                      (name, pos_type, desc, skill_id, min_v, max_v))

def _insert_sample_data(cursor):
    sample_volunteers = [
        ('张三', '男', '13800138001', 'zhangsan@example.com', '110101199001011234', '2024-01-15'),
        ('李四', '女', '13800138002', 'lisi@example.com', '110101199002022345', '2024-02-20'),
        ('王五', '男', '13800138003', 'wangwu@example.com', '110101199003033456', '2024-03-10'),
        ('赵六', '女', '13800138004', 'zhaoliu@example.com', '110101199004044567', '2024-04-05'),
        ('钱七', '男', '13800138005', 'qianqi@example.com', '110101199005055678', '2024-05-12'),
    ]
    
    cursor.execute('SELECT COUNT(*) FROM volunteers')
    if cursor.fetchone()[0] == 0:
        for vol in sample_volunteers:
            cursor.execute('''INSERT INTO volunteers (name, gender, phone, email, id_card, join_date)
                           VALUES (?, ?, ?, ?, ?, ?)''', vol)
        
        for vid in range(1, 6):
            cursor.execute('INSERT INTO volunteer_skills (volunteer_id, skill_id) VALUES (?, ?)', (vid, vid % 4 + 1))
            for day in range(1, 6):
                cursor.execute('''INSERT INTO available_times (volunteer_id, day_of_week, start_time, end_time)
                               VALUES (?, ?, ?, ?)''', (vid, day, '09:00', '12:00'))
                cursor.execute('''INSERT INTO available_times (volunteer_id, day_of_week, start_time, end_time)
                               VALUES (?, ?, ?, ?)''', (vid, day, '14:00', '17:00'))
        
        cursor.execute('SELECT COUNT(*) FROM trainings')
        if cursor.fetchone()[0] == 0:
            sample_trainings = [
                ('新志愿者入职培训', '入职培训', '基础服务规范培训', '2024-06-01', 4, '李主任', '多功能厅'),
                ('讲解技巧提升', '技能培训', '讲解技巧和沟通能力', '2024-06-15', 3, '王老师', '培训室A'),
                ('应急安全培训', '安全培训', '突发情况应急处理', '2024-07-01', 2, '张教练', '安全演练场'),
            ]
            for t in sample_trainings:
                cursor.execute('''INSERT INTO trainings (title, type, description, training_date, duration_hours, trainer, location, status)
                               VALUES (?, ?, ?, ?, ?, ?, ?, 'completed')''', t)

def check_schedule_conflict(volunteer_id, schedule_date, start_time, end_time, exclude_schedule_id=None):
    conn = get_connection()
    cursor = conn.cursor()
    
    query = '''SELECT s.*, p.name as position_name FROM schedules s
               JOIN positions p ON s.position_id = p.id
               WHERE s.volunteer_id = ? AND s.schedule_date = ? AND s.status != 'cancelled'
               AND ((s.start_time < ? AND s.end_time > ?)
                    OR (s.start_time < ? AND s.end_time > ?)
                    OR (s.start_time >= ? AND s.end_time <= ?))'''
    
    params = [volunteer_id, schedule_date, end_time, start_time, end_time, start_time, start_time, end_time]
    
    if exclude_schedule_id:
        query += ' AND s.id != ?'
        params.append(exclude_schedule_id)
    
    cursor.execute(query, params)
    conflicts = cursor.fetchall()
    conn.close()
    return [dict(conflict) for conflict in conflicts]

def check_availability(volunteer_id, schedule_date, start_time, end_time):
    conn = get_connection()
    cursor = conn.cursor()
    
    day_of_week = datetime.strptime(schedule_date, '%Y-%m-%d').weekday() + 1
    
    cursor.execute('''SELECT * FROM available_times WHERE volunteer_id = ? AND day_of_week = ?
                   AND start_time <= ? AND end_time >= ?''',
                   (volunteer_id, day_of_week, start_time, end_time))
    
    available = cursor.fetchone()
    conn.close()
    return available is not None

def calculate_service_hours(volunteer_id, start_date=None, end_date=None):
    conn = get_connection()
    cursor = conn.cursor()
    
    query = '''SELECT SUM(COALESCE(c.actual_duration, 
                  (strftime('%s', s.end_time) - strftime('%s', s.start_time)) / 3600.0)) as total_hours
               FROM schedules s
               LEFT JOIN checkins c ON s.id = c.schedule_id
               WHERE s.volunteer_id = ? AND s.status IN ('completed', 'checked_in')'''
    
    params = [volunteer_id]
    
    if start_date:
        query += ' AND s.schedule_date >= ?'
        params.append(start_date)
    if end_date:
        query += ' AND s.schedule_date <= ?'
        params.append(end_date)
    
    cursor.execute(query, params)
    result = cursor.fetchone()
    conn.close()
    return result['total_hours'] or 0

def get_missing_positions(target_date):
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT p.id, p.name, p.type, p.min_volunteers,
               COUNT(s.id) as scheduled_count
        FROM positions p
        LEFT JOIN schedules s ON p.id = s.position_id AND s.schedule_date = ? AND s.status != 'cancelled'
        WHERE p.status = 'active'
        GROUP BY p.id
        HAVING scheduled_count < p.min_volunteers
    ''', (target_date,))
    
    missing = cursor.fetchall()
    conn.close()
    return [dict(m) for m in missing]
