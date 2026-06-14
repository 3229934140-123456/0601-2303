import sys
from datetime import datetime, date
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QFormLayout, QLineEdit, QComboBox, QDateEdit, QPushButton, QLabel,
    QMessageBox, QHeaderView, QGroupBox, QSpinBox, QSplitter,
    QFileDialog, QDialog, QDialogButtonBox
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont, QColor
from database import get_connection, calculate_service_hours
from utils import (
    get_excellent_volunteers,
    export_monthly_report,
    export_schedule_to_csv,
    get_upcoming_schedule_warnings,
    archive_activity,
    generate_certificate
)


CERTIFICATE_TYPES = [
    ('service', '志愿服务证书'),
    ('excellent', '优秀志愿者证书'),
    ('training', '培训结业证书'),
    ('honor', '荣誉证书')
]

STATUS_MAP = {'active': '在职', 'inactive': '离职', 'suspended': '暂停'}


class ReportWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.load_overview_data()
        self.load_monthly_stats()
        self.load_position_stats()
        self.load_volunteer_ranking()
        self.load_activities()
        self.load_volunteers_for_cert()

    def init_ui(self):
        self.setWindowTitle('统计报表中心')
        self.resize(1400, 900)

        main_layout = QVBoxLayout(self)

        overview_group = QGroupBox('数据概览')
        overview_layout = QHBoxLayout()

        self.total_volunteers_card = self.create_stat_card('总志愿者数', '-', '#3498db')
        self.active_volunteers_card = self.create_stat_card('活跃志愿者数', '-', '#2ecc71')
        self.monthly_shifts_card = self.create_stat_card('本月排班数', '-', '#e67e22')
        self.total_hours_card = self.create_stat_card('累计服务时长', '- 小时', '#9b59b6')

        overview_layout.addWidget(self.total_volunteers_card)
        overview_layout.addWidget(self.active_volunteers_card)
        overview_layout.addWidget(self.monthly_shifts_card)
        overview_layout.addWidget(self.total_hours_card)
        overview_group.setLayout(overview_layout)
        main_layout.addWidget(overview_group)

        splitter = QSplitter(Qt.Horizontal)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)

        excellent_group = QGroupBox('优秀志愿者筛选')
        excellent_layout = QFormLayout()

        filter_row = QHBoxLayout()
        self.min_hours_spin = QSpinBox()
        self.min_hours_spin.setRange(0, 1000)
        self.min_hours_spin.setValue(50)
        self.min_hours_spin.setSuffix(' 小时')
        filter_row.addWidget(QLabel('最小时长：'))
        filter_row.addWidget(self.min_hours_spin)

        self.min_rating_spin = QSpinBox()
        self.min_rating_spin.setRange(0, 5)
        self.min_rating_spin.setValue(4)
        self.min_rating_spin.setSingleStep(1)
        self.min_rating_spin.setSuffix(' 分')
        filter_row.addWidget(QLabel('最低评分：'))
        filter_row.addWidget(self.min_rating_spin)

        self.filter_excellent_btn = QPushButton('筛选')
        self.filter_excellent_btn.clicked.connect(self.filter_excellent_volunteers)
        filter_row.addWidget(self.filter_excellent_btn)
        filter_row.addStretch()

        excellent_layout.addRow(filter_row)

        self.excellent_table = QTableWidget(0, 6)
        self.excellent_table.setHorizontalHeaderLabels([
            '姓名', '加入日期', '服务时长(小时)', '排班次数', '平均评分', '操作'
        ])
        self.excellent_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.excellent_table.verticalHeader().setVisible(False)
        self.excellent_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.excellent_table.setSelectionBehavior(QTableWidget.SelectRows)
        excellent_layout.addRow(self.excellent_table)

        excellent_group.setLayout(excellent_layout)
        left_layout.addWidget(excellent_group)

        export_group = QGroupBox('数据导出')
        export_layout = QHBoxLayout()

        self.export_month_btn = QPushButton('导出月度报表')
        self.export_month_btn.clicked.connect(self.export_monthly_report_dialog)
        export_layout.addWidget(self.export_month_btn)

        self.export_schedule_btn = QPushButton('导出排班表')
        self.export_schedule_btn.clicked.connect(self.export_schedule_dialog)
        export_layout.addWidget(self.export_schedule_btn)

        self.warning_btn = QPushButton('查看缺岗预警')
        self.warning_btn.clicked.connect(self.show_warnings)
        export_layout.addWidget(self.warning_btn)

        export_layout.addStretch()
        export_group.setLayout(export_layout)
        left_layout.addWidget(export_group)

        splitter.addWidget(left_widget)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)

        stats_splitter = QSplitter(Qt.Vertical)

        monthly_group = QGroupBox('月度服务统计')
        monthly_layout = QVBoxLayout()
        self.monthly_table = QTableWidget(0, 4)
        self.monthly_table.setHorizontalHeaderLabels([
            '月份', '总服务时长(小时)', '排班次数', '平均评分'
        ])
        self.monthly_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.monthly_table.verticalHeader().setVisible(False)
        self.monthly_table.setEditTriggers(QTableWidget.NoEditTriggers)
        monthly_layout.addWidget(self.monthly_table)
        monthly_group.setLayout(monthly_layout)
        stats_splitter.addWidget(monthly_group)

        position_group = QGroupBox('岗位服务统计')
        position_layout = QVBoxLayout()
        self.position_table = QTableWidget(0, 3)
        self.position_table.setHorizontalHeaderLabels([
            '岗位名称', '服务时长(小时)', '排班次数'
        ])
        self.position_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.position_table.verticalHeader().setVisible(False)
        self.position_table.setEditTriggers(QTableWidget.NoEditTriggers)
        position_layout.addWidget(self.position_table)
        position_group.setLayout(position_layout)
        stats_splitter.addWidget(position_group)

        ranking_group = QGroupBox('志愿者排名（按服务时长）')
        ranking_layout = QVBoxLayout()
        self.ranking_table = QTableWidget(0, 4)
        self.ranking_table.setHorizontalHeaderLabels([
            '排名', '姓名', '服务时长(小时)', '状态'
        ])
        self.ranking_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.ranking_table.verticalHeader().setVisible(False)
        self.ranking_table.setEditTriggers(QTableWidget.NoEditTriggers)
        ranking_layout.addWidget(self.ranking_table)
        ranking_group.setLayout(ranking_layout)
        stats_splitter.addWidget(ranking_group)

        right_layout.addWidget(stats_splitter)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        main_layout.addWidget(splitter, 1)

        bottom_splitter = QSplitter(Qt.Horizontal)

        activity_group = QGroupBox('活动记录归档')
        activity_layout = QVBoxLayout()
        self.activity_table = QTableWidget(0, 6)
        self.activity_table.setHorizontalHeaderLabels([
            '活动名称', '开始日期', '结束日期', '地点', '状态', '操作'
        ])
        self.activity_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.activity_table.verticalHeader().setVisible(False)
        self.activity_table.setEditTriggers(QTableWidget.NoEditTriggers)
        activity_layout.addWidget(self.activity_table)

        activity_btn_layout = QHBoxLayout()
        self.refresh_activity_btn = QPushButton('刷新活动列表')
        self.refresh_activity_btn.clicked.connect(self.load_activities)
        activity_btn_layout.addWidget(self.refresh_activity_btn)
        activity_btn_layout.addStretch()
        activity_layout.addLayout(activity_btn_layout)

        activity_group.setLayout(activity_layout)
        bottom_splitter.addWidget(activity_group)

        cert_group = QGroupBox('生成证书材料')
        cert_layout = QFormLayout()

        self.cert_volunteer_combo = QComboBox()
        cert_layout.addRow('选择志愿者：', self.cert_volunteer_combo)

        self.cert_type_combo = QComboBox()
        for val, text in CERTIFICATE_TYPES:
            self.cert_type_combo.addItem(text, val)
        cert_layout.addRow('证书类型：', self.cert_type_combo)

        self.generate_cert_btn = QPushButton('生成PDF证书')
        self.generate_cert_btn.clicked.connect(self.generate_certificate_dialog)
        cert_layout.addRow('', self.generate_cert_btn)

        self.cert_preview = QLabel('证书预览将在此显示')
        self.cert_preview.setAlignment(Qt.AlignCenter)
        self.cert_preview.setMinimumHeight(200)
        self.cert_preview.setStyleSheet('''
            QLabel {
                border: 2px dashed #ccc;
                border-radius: 8px;
                padding: 20px;
                color: #999;
            }
        ''')
        cert_layout.addRow(self.cert_preview)

        cert_group.setLayout(cert_layout)
        bottom_splitter.addWidget(cert_group)

        bottom_splitter.setStretchFactor(0, 2)
        bottom_splitter.setStretchFactor(1, 1)
        main_layout.addWidget(bottom_splitter)

    def create_stat_card(self, title, value, color):
        card = QGroupBox()
        card.setStyleSheet(f'''
            QGroupBox {{
                background-color: {color};
                color: white;
                border-radius: 8px;
                border: none;
                padding: 10px;
            }}
        ''')
        layout = QVBoxLayout(card)
        layout.setContentsMargins(15, 10, 15, 10)

        title_label = QLabel(title)
        title_font = QFont()
        title_font.setPointSize(10)
        title_label.setFont(title_font)
        title_label.setStyleSheet('color: rgba(255, 255, 255, 0.9);')

        value_label = QLabel(value)
        value_font = QFont()
        value_font.setPointSize(24)
        value_font.setBold(True)
        value_label.setFont(value_font)
        value_label.setStyleSheet('color: white;')

        layout.addWidget(title_label)
        layout.addWidget(value_label)
        layout.addStretch()

        return card

    def update_stat_card(self, card, value):
        layout = card.layout()
        if layout and layout.count() >= 2:
            value_label = layout.itemAt(1).widget()
            if isinstance(value_label, QLabel):
                old_text = value_label.text()
                suffix = ''
                if '小时' in old_text:
                    suffix = ' 小时'
                value_label.setText(f'{value}{suffix}')

    def load_overview_data(self):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('SELECT COUNT(*) as count FROM volunteers')
        total = cursor.fetchone()['count']
        self.update_stat_card(self.total_volunteers_card, total)

        cursor.execute("SELECT COUNT(*) as count FROM volunteers WHERE status = 'active'")
        active = cursor.fetchone()['count']
        self.update_stat_card(self.active_volunteers_card, active)

        today = date.today()
        month_start = f'{today.year}-{today.month:02d}-01'
        cursor.execute('''
            SELECT COUNT(*) as count FROM schedules
            WHERE schedule_date >= ? AND status != 'cancelled'
        ''', (month_start,))
        monthly_shifts = cursor.fetchone()['count']
        self.update_stat_card(self.monthly_shifts_card, monthly_shifts)

        cursor.execute('''
            SELECT SUM(COALESCE(c.actual_duration,
                (strftime('%s', s.end_time) - strftime('%s', s.start_time)) / 3600.0)) as total_hours
            FROM schedules s
            LEFT JOIN checkins c ON s.id = c.schedule_id
            WHERE s.status IN ('completed', 'checked_in')
        ''')
        total_hours = cursor.fetchone()['total_hours'] or 0
        self.update_stat_card(self.total_hours_card, f'{total_hours:.1f}')

        conn.close()

    def filter_excellent_volunteers(self):
        min_hours = self.min_hours_spin.value()
        min_rating = self.min_rating_spin.value()

        volunteers = get_excellent_volunteers(
            min_hours=min_hours,
            min_rating=min_rating
        )

        self.excellent_table.setRowCount(0)
        for vol in volunteers:
            row = self.excellent_table.rowCount()
            self.excellent_table.insertRow(row)

            self.excellent_table.setItem(row, 0, QTableWidgetItem(vol['name']))
            self.excellent_table.setItem(row, 1, QTableWidgetItem(vol['join_date'] or '-'))
            self.excellent_table.setItem(row, 2, QTableWidgetItem(f"{vol['total_hours'] or 0:.1f}"))
            self.excellent_table.setItem(row, 3, QTableWidgetItem(str(vol['shift_count'] or 0)))
            self.excellent_table.setItem(row, 4, QTableWidgetItem(f"{vol['avg_rating'] or 0:.1f}"))

            cert_btn = QPushButton('生成证书')
            cert_btn.clicked.connect(lambda _, v=vol: self.generate_cert_for_volunteer(v['id'], v['name']))
            self.excellent_table.setCellWidget(row, 5, cert_btn)

        QMessageBox.information(self, '提示', f'共筛选出 {len(volunteers)} 名优秀志愿者')

    def generate_cert_for_volunteer(self, volunteer_id, volunteer_name):
        dialog = CertificateDialog(self, volunteer_id, volunteer_name)
        if dialog.exec_() == QDialog.Accepted:
            QMessageBox.information(self, '成功', '证书生成成功！')

    def load_monthly_stats(self):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT
                strftime('%Y-%m', s.schedule_date) as month,
                SUM(COALESCE(c.actual_duration,
                    (strftime('%s', s.end_time) - strftime('%s', s.start_time)) / 3600.0)) as total_hours,
                COUNT(DISTINCT s.id) as shift_count,
                AVG(e.rating) as avg_rating
            FROM schedules s
            LEFT JOIN checkins c ON s.id = c.schedule_id
            LEFT JOIN evaluations e ON s.id = e.schedule_id
            WHERE s.status != 'cancelled'
            GROUP BY month
            ORDER BY month DESC
            LIMIT 12
        ''')

        stats = cursor.fetchall()
        self.monthly_table.setRowCount(0)

        for stat in stats:
            row = self.monthly_table.rowCount()
            self.monthly_table.insertRow(row)

            self.monthly_table.setItem(row, 0, QTableWidgetItem(stat['month']))
            self.monthly_table.setItem(row, 1, QTableWidgetItem(f"{stat['total_hours'] or 0:.1f}"))
            self.monthly_table.setItem(row, 2, QTableWidgetItem(str(stat['shift_count'] or 0)))
            self.monthly_table.setItem(row, 3, QTableWidgetItem(f"{stat['avg_rating'] or 0:.1f}"))

        conn.close()

    def load_position_stats(self):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT
                p.name as position_name,
                SUM(COALESCE(c.actual_duration,
                    (strftime('%s', s.end_time) - strftime('%s', s.start_time)) / 3600.0)) as total_hours,
                COUNT(DISTINCT s.id) as shift_count
            FROM positions p
            LEFT JOIN schedules s ON p.id = s.position_id AND s.status != 'cancelled'
            LEFT JOIN checkins c ON s.id = c.schedule_id
            WHERE p.status = 'active'
            GROUP BY p.id
            ORDER BY total_hours DESC
        ''')

        stats = cursor.fetchall()
        self.position_table.setRowCount(0)

        for stat in stats:
            row = self.position_table.rowCount()
            self.position_table.insertRow(row)

            self.position_table.setItem(row, 0, QTableWidgetItem(stat['position_name']))
            self.position_table.setItem(row, 1, QTableWidgetItem(f"{stat['total_hours'] or 0:.1f}"))
            self.position_table.setItem(row, 2, QTableWidgetItem(str(stat['shift_count'] or 0)))

        conn.close()

    def load_volunteer_ranking(self):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT
                v.id, v.name, v.status,
                SUM(COALESCE(c.actual_duration,
                    (strftime('%s', s.end_time) - strftime('%s', s.start_time)) / 3600.0)) as total_hours
            FROM volunteers v
            LEFT JOIN schedules s ON v.id = s.volunteer_id AND s.status != 'cancelled'
            LEFT JOIN checkins c ON s.id = c.schedule_id
            GROUP BY v.id
            ORDER BY total_hours DESC
            LIMIT 20
        ''')

        volunteers = cursor.fetchall()
        self.ranking_table.setRowCount(0)

        for rank, vol in enumerate(volunteers, 1):
            row = self.ranking_table.rowCount()
            self.ranking_table.insertRow(row)

            rank_item = QTableWidgetItem(f'第 {rank} 名')
            rank_item.setTextAlignment(Qt.AlignCenter)
            if rank == 1:
                rank_item.setForeground(QColor('#d4af37'))
            elif rank == 2:
                rank_item.setForeground(QColor('#a0a0a0'))
            elif rank == 3:
                rank_item.setForeground(QColor('#cd7f32'))
            rank_font = rank_item.font()
            rank_font.setBold(True)
            rank_item.setFont(rank_font)
            self.ranking_table.setItem(row, 0, rank_item)

            self.ranking_table.setItem(row, 1, QTableWidgetItem(vol['name']))
            hours_item = QTableWidgetItem(f"{vol['total_hours'] or 0:.1f}")
            hours_item.setTextAlignment(Qt.AlignCenter)
            self.ranking_table.setItem(row, 2, hours_item)
            self.ranking_table.setItem(row, 3, QTableWidgetItem(STATUS_MAP.get(vol['status'], vol['status'])))

        conn.close()

    def export_monthly_report_dialog(self):
        dialog = ExportMonthDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            year, month = dialog.get_data()
            file_path, _ = QFileDialog.getSaveFileName(
                self, '保存月度报表',
                f'月度报表_{year}年{month}月.csv',
                'CSV文件 (*.csv)'
            )
            if file_path:
                try:
                    count = export_monthly_report(year, month, file_path)
                    QMessageBox.information(self, '成功', f'已导出 {count} 条记录到：\n{file_path}')
                except Exception as e:
                    QMessageBox.critical(self, '错误', f'导出失败：{str(e)}')

    def export_schedule_dialog(self):
        dialog = ExportScheduleDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            start_date, end_date = dialog.get_data()
            file_path, _ = QFileDialog.getSaveFileName(
                self, '保存排班表',
                f'排班表_{start_date}_至_{end_date}.csv',
                'CSV文件 (*.csv)'
            )
            if file_path:
                try:
                    count = export_schedule_to_csv(start_date, end_date, file_path)
                    QMessageBox.information(self, '成功', f'已导出 {count} 条记录到：\n{file_path}')
                except Exception as e:
                    QMessageBox.critical(self, '错误', f'导出失败：{str(e)}')

    def show_warnings(self):
        warnings = get_upcoming_schedule_warnings(days_ahead=3)
        dialog = WarningDialog(self, warnings)
        dialog.exec_()

    def load_activities(self):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT id, name, description, start_date, end_date, location, status, archived
            FROM activities
            WHERE archived = 0
            ORDER BY start_date DESC
        ''')

        activities = cursor.fetchall()
        self.activity_table.setRowCount(0)

        for act in activities:
            row = self.activity_table.rowCount()
            self.activity_table.insertRow(row)

            name_item = QTableWidgetItem(act['name'])
            name_item.setData(Qt.UserRole, act['id'])
            self.activity_table.setItem(row, 0, name_item)
            self.activity_table.setItem(row, 1, QTableWidgetItem(act['start_date'] or '-'))
            self.activity_table.setItem(row, 2, QTableWidgetItem(act['end_date'] or '-'))
            self.activity_table.setItem(row, 3, QTableWidgetItem(act['location'] or '-'))
            self.activity_table.setItem(row, 4, QTableWidgetItem(act['status'] or '-'))

            archive_btn = QPushButton('归档')
            archive_btn.clicked.connect(lambda _, a=act: self.archive_activity_item(a['id'], a['name']))
            self.activity_table.setCellWidget(row, 5, archive_btn)

        conn.close()

    def archive_activity_item(self, activity_id, activity_name):
        reply = QMessageBox.question(
            self, '确认归档',
            f'确定要归档活动「{activity_name}」吗？\n归档后活动将不再显示在活动列表中。'
        )
        if reply == QMessageBox.Yes:
            try:
                archive_activity(activity_id)
                QMessageBox.information(self, '成功', '活动已归档')
                self.load_activities()
            except Exception as e:
                QMessageBox.critical(self, '错误', f'归档失败：{str(e)}')

    def load_volunteers_for_cert(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, name FROM volunteers ORDER BY name')
        volunteers = cursor.fetchall()
        conn.close()

        self.cert_volunteer_combo.clear()
        for vol in volunteers:
            self.cert_volunteer_combo.addItem(vol['name'], vol['id'])

    def generate_certificate_dialog(self):
        volunteer_id = self.cert_volunteer_combo.currentData()
        volunteer_name = self.cert_volunteer_combo.currentText()
        cert_type = self.cert_type_combo.currentData()

        if not volunteer_id:
            QMessageBox.warning(self, '提示', '请先选择志愿者')
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, '保存证书',
            f'{volunteer_name}_{CERTIFICATE_TYPES[self.cert_type_combo.currentIndex()][1]}.pdf',
            'PDF文件 (*.pdf)'
        )

        if file_path:
            try:
                result = generate_certificate(volunteer_id, cert_type, file_path)
                if result:
                    self.cert_preview.setText(f'证书已生成：\n{file_path}')
                    self.cert_preview.setStyleSheet('''
                        QLabel {
                            border: 2px solid #2ecc71;
                            border-radius: 8px;
                            padding: 20px;
                            color: #2ecc71;
                            background-color: rgba(46, 204, 113, 0.1);
                        }
                    ''')
                    QMessageBox.information(self, '成功', f'{result["title"]} 生成成功！')
                else:
                    QMessageBox.warning(self, '提示', '未找到志愿者信息')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'生成证书失败：{str(e)}')


class ExportMonthDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('选择月份')
        self.resize(300, 150)
        self.init_ui()

    def init_ui(self):
        layout = QFormLayout()

        today = QDate.currentDate()
        self.year_spin = QSpinBox()
        self.year_spin.setRange(2000, 2100)
        self.year_spin.setValue(today.year())
        layout.addRow('年份：', self.year_spin)

        self.month_spin = QSpinBox()
        self.month_spin.setRange(1, 12)
        self.month_spin.setValue(today.month())
        layout.addRow('月份：', self.month_spin)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.setLayout(layout)

    def get_data(self):
        return self.year_spin.value(), self.month_spin.value()


class ExportScheduleDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('选择日期范围')
        self.resize(350, 180)
        self.init_ui()

    def init_ui(self):
        layout = QFormLayout()

        today = QDate.currentDate()
        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat('yyyy-MM-dd')
        self.start_date.setDate(today.addMonths(-1))
        layout.addRow('开始日期：', self.start_date)

        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDisplayFormat('yyyy-MM-dd')
        self.end_date.setDate(today)
        layout.addRow('结束日期：', self.end_date)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.setLayout(layout)

    def get_data(self):
        return (
            self.start_date.date().toString('yyyy-MM-dd'),
            self.end_date.date().toString('yyyy-MM-dd')
        )


class WarningDialog(QDialog):
    def __init__(self, parent=None, warnings=None):
        super().__init__(parent)
        self.setWindowTitle('缺岗预警')
        self.resize(600, 400)
        self.warnings = warnings or []
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        info_label = QLabel(f'未来3天共有 {len(self.warnings)} 个缺岗预警：')
        info_label.setStyleSheet('font-weight: bold; color: #e74c3c;')
        layout.addWidget(info_label)

        self.warning_table = QTableWidget(0, 5)
        self.warning_table.setHorizontalHeaderLabels([
            '日期', '岗位名称', '已排班人数', '需要人数', '缺岗人数'
        ])
        self.warning_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.warning_table.verticalHeader().setVisible(False)
        self.warning_table.setEditTriggers(QTableWidget.NoEditTriggers)

        for w in self.warnings:
            row = self.warning_table.rowCount()
            self.warning_table.insertRow(row)

            self.warning_table.setItem(row, 0, QTableWidgetItem(w['date']))
            self.warning_table.setItem(row, 1, QTableWidgetItem(w['position_name']))
            self.warning_table.setItem(row, 2, QTableWidgetItem(str(w['scheduled'])))
            self.warning_table.setItem(row, 3, QTableWidgetItem(str(w['required'])))

            missing_item = QTableWidgetItem(str(w['missing']))
            missing_item.setForeground(QColor('#e74c3c'))
            missing_font = missing_item.font()
            missing_font.setBold(True)
            missing_item.setFont(missing_font)
            missing_item.setTextAlignment(Qt.AlignCenter)
            self.warning_table.setItem(row, 4, missing_item)

        layout.addWidget(self.warning_table)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

        self.setLayout(layout)


class CertificateDialog(QDialog):
    def __init__(self, parent=None, volunteer_id=None, volunteer_name=''):
        super().__init__(parent)
        self.volunteer_id = volunteer_id
        self.volunteer_name = volunteer_name
        self.setWindowTitle('生成证书')
        self.resize(400, 250)
        self.init_ui()

    def init_ui(self):
        layout = QFormLayout()

        name_label = QLabel(self.volunteer_name)
        name_label.setStyleSheet('font-weight: bold; font-size: 14px;')
        layout.addRow('志愿者：', name_label)

        self.cert_type_combo = QComboBox()
        for val, text in CERTIFICATE_TYPES:
            self.cert_type_combo.addItem(text, val)
        layout.addRow('证书类型：', self.cert_type_combo)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.generate_cert)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.setLayout(layout)

    def generate_cert(self):
        cert_type = self.cert_type_combo.currentData()
        cert_name = self.cert_type_combo.currentText()

        file_path, _ = QFileDialog.getSaveFileName(
            self, '保存证书',
            f'{self.volunteer_name}_{cert_name}.pdf',
            'PDF文件 (*.pdf)'
        )

        if file_path:
            try:
                result = generate_certificate(self.volunteer_id, cert_type, file_path)
                if result:
                    QMessageBox.information(self, '成功', f'{cert_name} 生成成功！')
                    self.accept()
                else:
                    QMessageBox.warning(self, '提示', '未找到志愿者信息')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'生成证书失败：{str(e)}')


if __name__ == '__main__':
    from PyQt5.QtWidgets import QApplication
    from database import init_database

    init_database()
    app = QApplication(sys.argv)
    window = ReportWindow()
    window.show()
    sys.exit(app.exec_())
