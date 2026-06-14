import sys
from datetime import datetime
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QFormLayout, QLineEdit, QComboBox, QDateEdit, QPushButton, QLabel,
    QDialog, QDialogButtonBox, QMessageBox, QHeaderView, QGroupBox,
    QTextEdit, QTabWidget, QDoubleSpinBox, QSplitter, QListWidget,
    QListWidgetItem, QProgressBar, QFileDialog
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor, QBrush
from database import get_connection, init_database
from utils import generate_certificate


TRAINING_TYPES = [
    ('onboarding', '入职培训'),
    ('skill', '技能培训'),
    ('safety', '安全培训'),
    ('other', '其他')
]

TRAINING_STATUSES = [
    ('planned', '计划中'),
    ('in_progress', '进行中'),
    ('completed', '已完成'),
    ('cancelled', '已取消')
]

STATUS_COLORS = {
    'planned': '#f0ad4e',
    'in_progress': '#5bc0de',
    'completed': '#5cb85c',
    'cancelled': '#d9534f'
}


class TrainingDialog(QDialog):
    def __init__(self, parent=None, training_id=None):
        super().__init__(parent)
        self.training_id = training_id
        self.setWindowTitle('编辑培训计划' if training_id else '新增培训计划')
        self.resize(450, 450)
        self.init_ui()
        if training_id:
            self.load_training_data()

    def init_ui(self):
        layout = QFormLayout()

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText('请输入培训标题')
        layout.addRow('培训标题：', self.title_edit)

        self.type_combo = QComboBox()
        for val, text in TRAINING_TYPES:
            self.type_combo.addItem(text, val)
        layout.addRow('培训类型：', self.type_combo)

        self.description_edit = QTextEdit()
        self.description_edit.setPlaceholderText('请输入培训描述')
        self.description_edit.setFixedHeight(80)
        layout.addRow('培训描述：', self.description_edit)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat('yyyy-MM-dd')
        self.date_edit.setDate(QDate.currentDate())
        layout.addRow('培训日期：', self.date_edit)

        self.duration_spin = QDoubleSpinBox()
        self.duration_spin.setRange(0.5, 40)
        self.duration_spin.setSingleStep(0.5)
        self.duration_spin.setValue(2.0)
        self.duration_spin.setSuffix(' 小时')
        layout.addRow('培训时长：', self.duration_spin)

        self.trainer_edit = QLineEdit()
        self.trainer_edit.setPlaceholderText('请输入讲师姓名')
        layout.addRow('培训讲师：', self.trainer_edit)

        self.location_edit = QLineEdit()
        self.location_edit.setPlaceholderText('请输入培训地点')
        layout.addRow('培训地点：', self.location_edit)

        self.status_combo = QComboBox()
        for val, text in TRAINING_STATUSES:
            self.status_combo.addItem(text, val)
        layout.addRow('培训状态：', self.status_combo)

        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText('备注信息')
        self.notes_edit.setFixedHeight(60)
        layout.addRow('备注：', self.notes_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.setLayout(layout)

    def load_training_data(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM trainings WHERE id = ?', (self.training_id,))
        training = cursor.fetchone()
        conn.close()

        if training:
            self.title_edit.setText(training['title'] or '')
            type_idx = self.type_combo.findData(training['type'])
            if type_idx >= 0:
                self.type_combo.setCurrentIndex(type_idx)
            self.description_edit.setPlainText(training['description'] or '')
            if training['training_date']:
                self.date_edit.setDate(QDate.fromString(training['training_date'], 'yyyy-MM-dd'))
            self.duration_spin.setValue(training['duration_hours'] or 2.0)
            self.trainer_edit.setText(training['trainer'] or '')
            self.location_edit.setText(training['location'] or '')
            status_idx = self.status_combo.findData(training['status'])
            if status_idx >= 0:
                self.status_combo.setCurrentIndex(status_idx)
            self.notes_edit.setPlainText(training['notes'] or '')

    def get_data(self):
        return {
            'title': self.title_edit.text().strip(),
            'type': self.type_combo.currentData(),
            'description': self.description_edit.toPlainText().strip(),
            'training_date': self.date_edit.date().toString('yyyy-MM-dd'),
            'duration_hours': self.duration_spin.value(),
            'trainer': self.trainer_edit.text().strip(),
            'location': self.location_edit.text().strip(),
            'status': self.status_combo.currentData(),
            'notes': self.notes_edit.toPlainText().strip()
        }

    def accept(self):
        data = self.get_data()
        if not data['title']:
            QMessageBox.warning(self, '提示', '请输入培训标题')
            return
        super().accept()


class CompletionDialog(QDialog):
    def __init__(self, parent=None, training_id=None, completion_id=None):
        super().__init__(parent)
        self.training_id = training_id
        self.completion_id = completion_id
        self.setWindowTitle('登记培训完成情况')
        self.resize(400, 300)
        self.init_ui()
        self.load_volunteers()
        if completion_id:
            self.load_completion_data()

    def init_ui(self):
        layout = QFormLayout()

        self.volunteer_combo = QComboBox()
        layout.addRow('选择志愿者：', self.volunteer_combo)

        self.completion_date_edit = QDateEdit()
        self.completion_date_edit.setCalendarPopup(True)
        self.completion_date_edit.setDisplayFormat('yyyy-MM-dd')
        self.completion_date_edit.setDate(QDate.currentDate())
        layout.addRow('完成日期：', self.completion_date_edit)

        self.score_spin = QDoubleSpinBox()
        self.score_spin.setRange(0, 100)
        self.score_spin.setSingleStep(0.5)
        self.score_spin.setValue(80.0)
        self.score_spin.setSuffix(' 分')
        layout.addRow('培训成绩：', self.score_spin)

        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText('备注信息')
        self.notes_edit.setFixedHeight(60)
        layout.addRow('备注：', self.notes_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.setLayout(layout)

    def load_volunteers(self):
        self.volunteer_combo.clear()
        conn = get_connection()
        cursor = conn.cursor()

        if self.completion_id:
            cursor.execute('''
                SELECT v.id, v.name FROM volunteers v
                JOIN training_completions tc ON v.id = tc.volunteer_id
                WHERE tc.id = ?
            ''', (self.completion_id,))
            vol = cursor.fetchone()
            if vol:
                self.volunteer_combo.addItem(vol['name'], vol['id'])
                self.volunteer_combo.setEnabled(False)
        else:
            cursor.execute('''
                SELECT v.id, v.name FROM volunteers v
                WHERE v.status = 'active' AND v.id NOT IN (
                    SELECT volunteer_id FROM training_completions WHERE training_id = ?
                )
                ORDER BY v.name
            ''', (self.training_id,))
            volunteers = cursor.fetchall()
            if not volunteers:
                QMessageBox.information(self, '提示', '没有可登记的志愿者')
                conn.close()
                self.reject()
                return
            for vol in volunteers:
                self.volunteer_combo.addItem(vol['name'], vol['id'])

        conn.close()

    def load_completion_data(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM training_completions WHERE id = ?', (self.completion_id,))
        completion = cursor.fetchone()
        conn.close()

        if completion:
            if completion['completion_date']:
                self.completion_date_edit.setDate(
                    QDate.fromString(completion['completion_date'], 'yyyy-MM-dd'))
            self.score_spin.setValue(completion['score'] or 0)
            self.notes_edit.setPlainText(completion['notes'] or '')

    def get_data(self):
        return {
            'training_id': self.training_id,
            'volunteer_id': self.volunteer_combo.currentData(),
            'completion_date': self.completion_date_edit.date().toString('yyyy-MM-dd'),
            'score': self.score_spin.value(),
            'notes': self.notes_edit.toPlainText().strip()
        }

    def accept(self):
        if not self.volunteer_combo.currentData():
            QMessageBox.warning(self, '提示', '请选择志愿者')
            return
        super().accept()


class VolunteerTrainingHistoryDialog(QDialog):
    def __init__(self, parent=None, volunteer_id=None):
        super().__init__(parent)
        self.volunteer_id = volunteer_id
        self.setWindowTitle('志愿者培训记录')
        self.resize(700, 500)
        self.init_ui()
        self.load_data()

    def init_ui(self):
        layout = QVBoxLayout()

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT name FROM volunteers WHERE id = ?', (self.volunteer_id,))
        vol = cursor.fetchone()
        conn.close()

        if vol:
            info_label = QLabel(f'志愿者：{vol["name"]} 的培训记录')
            info_label.setStyleSheet('font-size: 14px; font-weight: bold;')
            layout.addWidget(info_label)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            '培训标题', '培训类型', '培训日期', '完成日期', '成绩', '证书状态'
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.accept)
        layout.addWidget(buttons)

        self.setLayout(layout)

    def load_data(self):
        self.table.setRowCount(0)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT t.title, t.type, t.training_date, 
                   tc.completion_date, tc.score, tc.certificate_issued
            FROM training_completions tc
            JOIN trainings t ON tc.training_id = t.id
            WHERE tc.volunteer_id = ?
            ORDER BY tc.completion_date DESC
        ''', (self.volunteer_id,))
        records = cursor.fetchall()
        conn.close()

        type_map = dict(TRAINING_TYPES)

        for rec in records:
            row = self.table.rowCount()
            self.table.insertRow(row)

            self.table.setItem(row, 0, QTableWidgetItem(rec['title'] or '-'))
            self.table.setItem(row, 1, QTableWidgetItem(type_map.get(rec['type'], rec['type'] or '-')))
            self.table.setItem(row, 2, QTableWidgetItem(rec['training_date'] or '-'))
            self.table.setItem(row, 3, QTableWidgetItem(rec['completion_date'] or '-'))
            self.table.setItem(row, 4, QTableWidgetItem(f"{rec['score'] or 0:.1f}"))
            cert_status = '已颁发' if rec['certificate_issued'] else '未颁发'
            cert_item = QTableWidgetItem(cert_status)
            if rec['certificate_issued']:
                cert_item.setForeground(Qt.darkGreen)
            self.table.setItem(row, 5, cert_item)


class TrainingWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.current_training_id = None
        self.init_ui()
        self.load_trainings()
        self.load_statistics()

    def init_ui(self):
        self.setWindowTitle('培训记录管理')
        self.resize(1100, 700)

        main_layout = QVBoxLayout(self)

        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)

        self.create_training_list_tab()
        self.create_completion_tab()
        self.create_training_completions_tab()
        self.create_volunteer_history_tab()
        self.create_statistics_tab()

    def create_training_list_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton('新增培训')
        self.add_btn.clicked.connect(self.add_training)
        self.edit_btn = QPushButton('编辑培训')
        self.edit_btn.clicked.connect(self.edit_training)
        self.delete_btn = QPushButton('删除培训')
        self.delete_btn.clicked.connect(self.delete_training)
        self.refresh_btn = QPushButton('刷新')
        self.refresh_btn.clicked.connect(self.refresh_all)

        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.edit_btn)
        btn_layout.addWidget(self.delete_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(self.refresh_btn)
        layout.addLayout(btn_layout)

        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel('类型筛选：'))
        self.type_filter = QComboBox()
        self.type_filter.addItem('全部类型', 'all')
        for val, text in TRAINING_TYPES:
            self.type_filter.addItem(text, val)
        self.type_filter.currentIndexChanged.connect(self.filter_trainings)
        filter_layout.addWidget(self.type_filter)

        filter_layout.addWidget(QLabel('状态筛选：'))
        self.status_filter = QComboBox()
        self.status_filter.addItem('全部状态', 'all')
        for val, text in TRAINING_STATUSES:
            self.status_filter.addItem(text, val)
        self.status_filter.currentIndexChanged.connect(self.filter_trainings)
        filter_layout.addWidget(self.status_filter)

        filter_layout.addStretch()
        filter_layout.addWidget(QLabel('搜索：'))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText('输入标题、讲师搜索...')
        self.search_edit.textChanged.connect(self.filter_trainings)
        self.search_edit.setFixedWidth(200)
        filter_layout.addWidget(self.search_edit)
        layout.addLayout(filter_layout)

        self.training_table = QTableWidget(0, 8)
        self.training_table.setHorizontalHeaderLabels([
            'ID', '培训标题', '培训类型', '培训日期', '时长(小时)',
            '培训讲师', '培训地点', '培训状态'
        ])
        self.training_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.training_table.setColumnHidden(0, True)
        self.training_table.verticalHeader().setVisible(False)
        self.training_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.training_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.training_table.setSelectionMode(QTableWidget.SingleSelection)
        self.training_table.itemSelectionChanged.connect(self.on_training_selected)
        layout.addWidget(self.training_table)

        self.tab_widget.addTab(tab, '培训计划列表')

    def create_completion_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        select_group = QGroupBox('选择培训')
        select_layout = QHBoxLayout(select_group)
        select_layout.addWidget(QLabel('培训：'))
        self.training_combo = QComboBox()
        self.training_combo.currentIndexChanged.connect(self.on_combo_training_changed)
        self.training_combo.setMinimumWidth(300)
        select_layout.addWidget(self.training_combo)
        select_layout.addStretch()
        layout.addWidget(select_group)

        splitter = QSplitter(Qt.Horizontal)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)

        btn_row = QHBoxLayout()
        self.add_completion_btn = QPushButton('登记完成')
        self.add_completion_btn.clicked.connect(self.add_completion)
        self.delete_completion_btn = QPushButton('删除记录')
        self.delete_completion_btn.clicked.connect(self.delete_completion)
        self.issue_cert_btn = QPushButton('颁发证书')
        self.issue_cert_btn.clicked.connect(self.issue_certificate)
        btn_row.addWidget(self.add_completion_btn)
        btn_row.addWidget(self.delete_completion_btn)
        btn_row.addWidget(self.issue_cert_btn)
        btn_row.addStretch()
        left_layout.addLayout(btn_row)

        self.completion_table = QTableWidget(0, 6)
        self.completion_table.setHorizontalHeaderLabels([
            'ID', '志愿者姓名', '完成日期', '成绩', '证书状态', '备注'
        ])
        self.completion_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.completion_table.setColumnHidden(0, True)
        self.completion_table.verticalHeader().setVisible(False)
        self.completion_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.completion_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.completion_table.setSelectionMode(QTableWidget.SingleSelection)
        left_layout.addWidget(self.completion_table)

        splitter.addWidget(left_widget)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)

        info_group = QGroupBox('培训详情')
        info_layout = QFormLayout(info_group)
        self.detail_title = QLabel('-')
        self.detail_type = QLabel('-')
        self.detail_date = QLabel('-')
        self.detail_duration = QLabel('-')
        self.detail_trainer = QLabel('-')
        self.detail_location = QLabel('-')
        self.detail_status = QLabel('-')
        self.detail_description = QTextEdit()
        self.detail_description.setReadOnly(True)
        self.detail_description.setFixedHeight(80)

        info_layout.addRow('培训标题：', self.detail_title)
        info_layout.addRow('培训类型：', self.detail_type)
        info_layout.addRow('培训日期：', self.detail_date)
        info_layout.addRow('培训时长：', self.detail_duration)
        info_layout.addRow('培训讲师：', self.detail_trainer)
        info_layout.addRow('培训地点：', self.detail_location)
        info_layout.addRow('培训状态：', self.detail_status)
        info_layout.addRow('培训描述：', self.detail_description)
        right_layout.addWidget(info_group)

        stats_group = QGroupBox('完成统计')
        stats_layout = QFormLayout(stats_group)
        self.stat_total = QLabel('-')
        self.stat_completed = QLabel('-')
        self.stat_rate = QLabel('-')
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        stats_layout.addRow('志愿者总数：', self.stat_total)
        stats_layout.addRow('已完成人数：', self.stat_completed)
        stats_layout.addRow('完成率：', self.stat_rate)
        stats_layout.addRow('', self.progress_bar)
        right_layout.addWidget(stats_group)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        layout.addWidget(splitter)

        self.tab_widget.addTab(tab, '完成情况登记')

    def create_training_completions_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        top_layout = QHBoxLayout()
        top_layout.addWidget(QLabel('选择培训：'))
        self.view_training_combo = QComboBox()
        self.view_training_combo.currentIndexChanged.connect(self.load_training_completions)
        self.view_training_combo.setMinimumWidth(300)
        top_layout.addWidget(self.view_training_combo)
        top_layout.addStretch()

        self.export_btn = QPushButton('导出名单')
        self.export_btn.clicked.connect(self.export_completions)
        top_layout.addWidget(self.export_btn)
        layout.addLayout(top_layout)

        self.completions_table = QTableWidget(0, 7)
        self.completions_table.setHorizontalHeaderLabels([
            'ID', '志愿者姓名', '联系电话', '完成日期', '成绩', '证书状态', '备注'
        ])
        self.completions_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.completions_table.setColumnHidden(0, True)
        self.completions_table.verticalHeader().setVisible(False)
        self.completions_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.completions_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.completions_table)

        self.tab_widget.addTab(tab, '查看完成志愿者')

    def create_volunteer_history_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        top_layout = QHBoxLayout()
        top_layout.addWidget(QLabel('选择志愿者：'))
        self.volunteer_combo = QComboBox()
        self.volunteer_combo.setMinimumWidth(300)
        top_layout.addWidget(self.volunteer_combo)

        self.view_history_btn = QPushButton('查看培训记录')
        self.view_history_btn.clicked.connect(self.view_volunteer_history)
        top_layout.addWidget(self.view_history_btn)
        top_layout.addStretch()
        layout.addLayout(top_layout)

        self.volunteer_history_table = QTableWidget(0, 6)
        self.volunteer_history_table.setHorizontalHeaderLabels([
            '培训标题', '培训类型', '培训日期', '完成日期', '成绩', '证书状态'
        ])
        self.volunteer_history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.volunteer_history_table.verticalHeader().setVisible(False)
        self.volunteer_history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.volunteer_history_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.volunteer_history_table)

        self.tab_widget.addTab(tab, '志愿者培训记录')

        self.load_volunteers_for_history()

    def create_statistics_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        overall_group = QGroupBox('整体统计')
        overall_layout = QHBoxLayout(overall_group)

        self.stat_trainings = self.create_stat_card('培训总数', '-')
        self.stat_volunteers = self.create_stat_card('志愿者总数', '-')
        self.stat_total_completions = self.create_stat_card('总完成人次', '-')
        self.stat_overall_rate = self.create_stat_card('整体完成率', '-')

        overall_layout.addWidget(self.stat_trainings)
        overall_layout.addWidget(self.stat_volunteers)
        overall_layout.addWidget(self.stat_total_completions)
        overall_layout.addWidget(self.stat_overall_rate)
        layout.addWidget(overall_group)

        type_group = QGroupBox('按培训类型统计')
        type_layout = QVBoxLayout(type_group)
        self.type_stats_table = QTableWidget(0, 5)
        self.type_stats_table.setHorizontalHeaderLabels([
            '培训类型', '培训数量', '完成人次', '参与志愿者数', '完成率'
        ])
        self.type_stats_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.type_stats_table.verticalHeader().setVisible(False)
        self.type_stats_table.setEditTriggers(QTableWidget.NoEditTriggers)
        type_layout.addWidget(self.type_stats_table)
        layout.addWidget(type_group)

        status_group = QGroupBox('培训状态分布')
        status_layout = QVBoxLayout(status_group)
        self.status_stats_table = QTableWidget(0, 3)
        self.status_stats_table.setHorizontalHeaderLabels([
            '培训状态', '数量', '占比'
        ])
        self.status_stats_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.status_stats_table.verticalHeader().setVisible(False)
        self.status_stats_table.setEditTriggers(QTableWidget.NoEditTriggers)
        status_layout.addWidget(self.status_stats_table)
        layout.addWidget(status_group)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.refresh_stats_btn = QPushButton('刷新统计')
        self.refresh_stats_btn.clicked.connect(self.load_statistics)
        btn_layout.addWidget(self.refresh_stats_btn)
        layout.addLayout(btn_layout)

        self.tab_widget.addTab(tab, '培训统计')

    def create_stat_card(self, title, value):
        widget = QGroupBox(title)
        layout = QVBoxLayout(widget)
        label = QLabel(value)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet('font-size: 24px; font-weight: bold; color: #2c3e50;')
        layout.addWidget(label)
        return widget

    def load_trainings(self):
        self.training_table.setRowCount(0)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, title, type, training_date, duration_hours,
                   trainer, location, status
            FROM trainings
            ORDER BY training_date DESC, id DESC
        ''')
        trainings = cursor.fetchall()
        conn.close()

        type_map = dict(TRAINING_TYPES)
        status_map = dict(TRAINING_STATUSES)

        for t in trainings:
            row = self.training_table.rowCount()
            self.training_table.insertRow(row)

            id_item = QTableWidgetItem(str(t['id']))
            id_item.setData(Qt.UserRole, t['id'])
            self.training_table.setItem(row, 0, id_item)
            self.training_table.setItem(row, 1, QTableWidgetItem(t['title'] or '-'))
            self.training_table.setItem(row, 2, QTableWidgetItem(type_map.get(t['type'], t['type'] or '-')))
            self.training_table.setItem(row, 3, QTableWidgetItem(t['training_date'] or '-'))
            self.training_table.setItem(row, 4, QTableWidgetItem(f"{t['duration_hours'] or 0:.1f}"))
            self.training_table.setItem(row, 5, QTableWidgetItem(t['trainer'] or '-'))
            self.training_table.setItem(row, 6, QTableWidgetItem(t['location'] or '-'))

            status_item = QTableWidgetItem(status_map.get(t['status'], t['status'] or '-'))
            color = STATUS_COLORS.get(t['status'], '#333')
            status_item.setForeground(QBrush(Qt.white))
            status_item.setBackground(QBrush(QColor(color)))
            status_item.setTextAlignment(Qt.AlignCenter)
            self.training_table.setItem(row, 7, status_item)

        self.update_buttons()
        self.load_training_combos()

    def load_training_combos(self):
        current_training_id = self.training_combo.currentData()
        current_view_id = self.view_training_combo.currentData()

        self.training_combo.clear()
        self.view_training_combo.clear()

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, title FROM trainings ORDER BY training_date DESC')
        trainings = cursor.fetchall()
        conn.close()

        for t in trainings:
            self.training_combo.addItem(t['title'], t['id'])
            self.view_training_combo.addItem(t['title'], t['id'])

        if current_training_id:
            idx = self.training_combo.findData(current_training_id)
            if idx >= 0:
                self.training_combo.setCurrentIndex(idx)
        if current_view_id:
            idx = self.view_training_combo.findData(current_view_id)
            if idx >= 0:
                self.view_training_combo.setCurrentIndex(idx)

    def load_volunteers_for_history(self):
        self.volunteer_combo.clear()
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, name FROM volunteers WHERE status = "active" ORDER BY name')
        volunteers = cursor.fetchall()
        conn.close()

        for v in volunteers:
            self.volunteer_combo.addItem(v['name'], v['id'])

    def filter_trainings(self):
        type_filter = self.type_filter.currentData()
        status_filter = self.status_filter.currentData()
        keyword = self.search_edit.text().strip().lower()

        type_map = dict(TRAINING_TYPES)
        status_map = dict(TRAINING_STATUSES)

        for row in range(self.training_table.rowCount()):
            match = True

            if type_filter != 'all':
                type_item = self.training_table.item(row, 2)
                type_text = type_item.text()
                if type_text != type_map.get(type_filter, ''):
                    match = False

            if match and status_filter != 'all':
                status_item = self.training_table.item(row, 7)
                status_text = status_item.text()
                if status_text != status_map.get(status_filter, ''):
                    match = False

            if match and keyword:
                title = self.training_table.item(row, 1).text().lower()
                trainer = self.training_table.item(row, 5).text().lower()
                if keyword not in title and keyword not in trainer:
                    match = False

            self.training_table.setRowHidden(row, not match)

    def on_training_selected(self):
        current_row = self.training_table.currentRow()
        if current_row < 0:
            self.current_training_id = None
            self.update_buttons()
            return

        item = self.training_table.item(current_row, 0)
        self.current_training_id = item.data(Qt.UserRole)

        idx = self.training_combo.findData(self.current_training_id)
        if idx >= 0:
            self.training_combo.setCurrentIndex(idx)

        idx = self.view_training_combo.findData(self.current_training_id)
        if idx >= 0:
            self.view_training_combo.setCurrentIndex(idx)

        self.update_buttons()

    def on_combo_training_changed(self):
        training_id = self.training_combo.currentData()
        if training_id:
            self.current_training_id = training_id
            self.load_training_detail()
            self.load_completions()
            self.load_completion_stats()

    def load_training_detail(self):
        training_id = self.training_combo.currentData()
        if not training_id:
            return

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM trainings WHERE id = ?', (training_id,))
        training = cursor.fetchone()
        conn.close()

        if training:
            type_map = dict(TRAINING_TYPES)
            status_map = dict(TRAINING_STATUSES)

            self.detail_title.setText(training['title'] or '-')
            self.detail_type.setText(type_map.get(training['type'], training['type'] or '-'))
            self.detail_date.setText(training['training_date'] or '-')
            self.detail_duration.setText(f"{training['duration_hours'] or 0:.1f} 小时")
            self.detail_trainer.setText(training['trainer'] or '-')
            self.detail_location.setText(training['location'] or '-')
            self.detail_status.setText(status_map.get(training['status'], training['status'] or '-'))
            self.detail_description.setPlainText(training['description'] or '-')

    def load_completions(self):
        self.completion_table.setRowCount(0)
        training_id = self.training_combo.currentData()
        if not training_id:
            return

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT tc.id, v.name, tc.completion_date, tc.score, tc.certificate_issued, tc.notes
            FROM training_completions tc
            JOIN volunteers v ON tc.volunteer_id = v.id
            WHERE tc.training_id = ?
            ORDER BY tc.completion_date DESC
        ''', (training_id,))
        completions = cursor.fetchall()
        conn.close()

        for c in completions:
            row = self.completion_table.rowCount()
            self.completion_table.insertRow(row)

            id_item = QTableWidgetItem(str(c['id']))
            id_item.setData(Qt.UserRole, c['id'])
            self.completion_table.setItem(row, 0, id_item)
            self.completion_table.setItem(row, 1, QTableWidgetItem(c['name'] or '-'))
            self.completion_table.setItem(row, 2, QTableWidgetItem(c['completion_date'] or '-'))
            self.completion_table.setItem(row, 3, QTableWidgetItem(f"{c['score'] or 0:.1f}"))

            cert_status = '已颁发' if c['certificate_issued'] else '未颁发'
            cert_item = QTableWidgetItem(cert_status)
            if c['certificate_issued']:
                cert_item.setForeground(Qt.darkGreen)
            self.completion_table.setItem(row, 4, cert_item)
            self.completion_table.setItem(row, 5, QTableWidgetItem(c['notes'] or '-'))

    def load_completion_stats(self):
        training_id = self.training_combo.currentData()
        if not training_id:
            self.stat_total.setText('-')
            self.stat_completed.setText('-')
            self.stat_rate.setText('-')
            self.progress_bar.setValue(0)
            return

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) as total FROM volunteers WHERE status = "active"')
        total = cursor.fetchone()['total']

        cursor.execute('''
            SELECT COUNT(*) as completed FROM training_completions
            WHERE training_id = ?
        ''', (training_id,))
        completed = cursor.fetchone()['completed']
        conn.close()

        rate = (completed / total * 100) if total > 0 else 0

        self.stat_total.setText(str(total))
        self.stat_completed.setText(str(completed))
        self.stat_rate.setText(f"{rate:.1f}%")
        self.progress_bar.setValue(int(rate))

    def load_training_completions(self):
        self.completions_table.setRowCount(0)
        training_id = self.view_training_combo.currentData()
        if not training_id:
            return

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT tc.id, v.name, v.phone, tc.completion_date, tc.score, tc.certificate_issued, tc.notes
            FROM training_completions tc
            JOIN volunteers v ON tc.volunteer_id = v.id
            WHERE tc.training_id = ?
            ORDER BY tc.completion_date DESC
        ''', (training_id,))
        completions = cursor.fetchall()
        conn.close()

        for c in completions:
            row = self.completions_table.rowCount()
            self.completions_table.insertRow(row)

            id_item = QTableWidgetItem(str(c['id']))
            id_item.setData(Qt.UserRole, c['id'])
            self.completions_table.setItem(row, 0, id_item)
            self.completions_table.setItem(row, 1, QTableWidgetItem(c['name'] or '-'))
            self.completions_table.setItem(row, 2, QTableWidgetItem(c['phone'] or '-'))
            self.completions_table.setItem(row, 3, QTableWidgetItem(c['completion_date'] or '-'))
            self.completions_table.setItem(row, 4, QTableWidgetItem(f"{c['score'] or 0:.1f}"))

            cert_status = '已颁发' if c['certificate_issued'] else '未颁发'
            cert_item = QTableWidgetItem(cert_status)
            if c['certificate_issued']:
                cert_item.setForeground(Qt.darkGreen)
            self.completions_table.setItem(row, 5, cert_item)
            self.completions_table.setItem(row, 6, QTableWidgetItem(c['notes'] or '-'))

    def view_volunteer_history(self):
        volunteer_id = self.volunteer_combo.currentData()
        if not volunteer_id:
            QMessageBox.warning(self, '提示', '请选择志愿者')
            return

        self.volunteer_history_table.setRowCount(0)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT t.title, t.type, t.training_date,
                   tc.completion_date, tc.score, tc.certificate_issued
            FROM training_completions tc
            JOIN trainings t ON tc.training_id = t.id
            WHERE tc.volunteer_id = ?
            ORDER BY tc.completion_date DESC
        ''', (volunteer_id,))
        records = cursor.fetchall()
        conn.close()

        type_map = dict(TRAINING_TYPES)

        for rec in records:
            row = self.volunteer_history_table.rowCount()
            self.volunteer_history_table.insertRow(row)

            self.volunteer_history_table.setItem(row, 0, QTableWidgetItem(rec['title'] or '-'))
            self.volunteer_history_table.setItem(row, 1, QTableWidgetItem(
                type_map.get(rec['type'], rec['type'] or '-')))
            self.volunteer_history_table.setItem(row, 2, QTableWidgetItem(rec['training_date'] or '-'))
            self.volunteer_history_table.setItem(row, 3, QTableWidgetItem(rec['completion_date'] or '-'))
            self.volunteer_history_table.setItem(row, 4, QTableWidgetItem(f"{rec['score'] or 0:.1f}"))

            cert_status = '已颁发' if rec['certificate_issued'] else '未颁发'
            cert_item = QTableWidgetItem(cert_status)
            if rec['certificate_issued']:
                cert_item.setForeground(Qt.darkGreen)
            self.volunteer_history_table.setItem(row, 5, cert_item)

    def load_statistics(self):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('SELECT COUNT(*) as count FROM trainings')
        total_trainings = cursor.fetchone()['count']

        cursor.execute('SELECT COUNT(*) as count FROM volunteers WHERE status = "active"')
        total_volunteers = cursor.fetchone()['count']

        cursor.execute('SELECT COUNT(*) as count FROM training_completions')
        total_completions = cursor.fetchone()['count']

        cursor.execute('''
            SELECT COUNT(DISTINCT volunteer_id) as count FROM training_completions
        ''')
        completed_volunteers = cursor.fetchone()['count']

        overall_rate = (completed_volunteers / total_volunteers * 100) if total_volunteers > 0 else 0

        self.update_stat_card(self.stat_trainings, str(total_trainings))
        self.update_stat_card(self.stat_volunteers, str(total_volunteers))
        self.update_stat_card(self.stat_total_completions, str(total_completions))
        self.update_stat_card(self.stat_overall_rate, f"{overall_rate:.1f}%")

        self.type_stats_table.setRowCount(0)
        type_map = dict(TRAINING_TYPES)
        for type_val, type_text in TRAINING_TYPES:
            cursor.execute('SELECT COUNT(*) as count FROM trainings WHERE type = ?', (type_val,))
            t_count = cursor.fetchone()['count']

            cursor.execute('''
                SELECT COUNT(*) as count FROM training_completions tc
                JOIN trainings t ON tc.training_id = t.id
                WHERE t.type = ?
            ''', (type_val,))
            c_count = cursor.fetchone()['count']

            cursor.execute('''
                SELECT COUNT(DISTINCT tc.volunteer_id) as count FROM training_completions tc
                JOIN trainings t ON tc.training_id = t.id
                WHERE t.type = ?
            ''', (type_val,))
            v_count = cursor.fetchone()['count']

            rate = (c_count / t_count * 100) if t_count > 0 else 0

            row = self.type_stats_table.rowCount()
            self.type_stats_table.insertRow(row)
            self.type_stats_table.setItem(row, 0, QTableWidgetItem(type_text))
            self.type_stats_table.setItem(row, 1, QTableWidgetItem(str(t_count)))
            self.type_stats_table.setItem(row, 2, QTableWidgetItem(str(c_count)))
            self.type_stats_table.setItem(row, 3, QTableWidgetItem(str(v_count)))
            self.type_stats_table.setItem(row, 4, QTableWidgetItem(f"{rate:.1f}%"))

        self.status_stats_table.setRowCount(0)
        status_map = dict(TRAINING_STATUSES)
        for status_val, status_text in TRAINING_STATUSES:
            cursor.execute('SELECT COUNT(*) as count FROM trainings WHERE status = ?', (status_val,))
            s_count = cursor.fetchone()['count']
            rate = (s_count / total_trainings * 100) if total_trainings > 0 else 0

            row = self.status_stats_table.rowCount()
            self.status_stats_table.insertRow(row)
            status_item = QTableWidgetItem(status_text)
            status_item.setBackground(QBrush(QColor(STATUS_COLORS.get(status_val, '#fff'))))
            status_item.setForeground(QBrush(Qt.white))
            status_item.setTextAlignment(Qt.AlignCenter)
            self.status_stats_table.setItem(row, 0, status_item)
            self.status_stats_table.setItem(row, 1, QTableWidgetItem(str(s_count)))
            self.status_stats_table.setItem(row, 2, QTableWidgetItem(f"{rate:.1f}%"))

        conn.close()

    def update_stat_card(self, widget, value):
        label = widget.findChild(QLabel)
        if label:
            label.setText(value)

    def update_buttons(self):
        has_selection = self.current_training_id is not None
        self.edit_btn.setEnabled(has_selection)
        self.delete_btn.setEnabled(has_selection)
        self.add_completion_btn.setEnabled(has_selection)

    def add_training(self):
        dialog = TrainingDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO trainings (title, type, description, training_date,
                                          duration_hours, trainer, location, status, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (data['title'], data['type'], data['description'],
                      data['training_date'], data['duration_hours'],
                      data['trainer'], data['location'], data['status'], data['notes']))
                conn.commit()
                self.load_trainings()
                self.load_statistics()
                QMessageBox.information(self, '成功', '培训计划添加成功')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'添加失败：{str(e)}')
            finally:
                conn.close()

    def edit_training(self):
        if not self.current_training_id:
            return
        dialog = TrainingDialog(self, self.current_training_id)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    UPDATE trainings SET title=?, type=?, description=?, training_date=?,
                    duration_hours=?, trainer=?, location=?, status=?, notes=? WHERE id=?
                ''', (data['title'], data['type'], data['description'],
                      data['training_date'], data['duration_hours'],
                      data['trainer'], data['location'], data['status'],
                      data['notes'], self.current_training_id))
                conn.commit()
                self.load_trainings()
                self.load_training_detail()
                self.load_statistics()
                QMessageBox.information(self, '成功', '培训计划更新成功')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'更新失败：{str(e)}')
            finally:
                conn.close()

    def delete_training(self):
        if not self.current_training_id:
            return
        reply = QMessageBox.question(self, '确认',
                                     '确定要删除该培训计划吗？\n删除后相关完成记录也将被删除。')
        if reply == QMessageBox.Yes:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('DELETE FROM trainings WHERE id = ?', (self.current_training_id,))
                conn.commit()
                self.current_training_id = None
                self.load_trainings()
                self.load_training_detail()
                self.load_completions()
                self.load_statistics()
                QMessageBox.information(self, '成功', '培训计划删除成功')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除失败：{str(e)}')
            finally:
                conn.close()

    def add_completion(self):
        training_id = self.training_combo.currentData()
        if not training_id:
            QMessageBox.warning(self, '提示', '请先选择培训')
            return
        dialog = CompletionDialog(self, training_id)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO training_completions (training_id, volunteer_id,
                                                     completion_date, score, notes)
                    VALUES (?, ?, ?, ?, ?)
                ''', (data['training_id'], data['volunteer_id'],
                      data['completion_date'], data['score'], data['notes']))
                conn.commit()
                self.load_completions()
                self.load_completion_stats()
                self.load_training_completions()
                self.load_statistics()
                QMessageBox.information(self, '成功', '完成情况登记成功')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'登记失败：{str(e)}')
            finally:
                conn.close()

    def delete_completion(self):
        current_row = self.completion_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, '提示', '请选择要删除的记录')
            return

        item = self.completion_table.item(current_row, 0)
        completion_id = item.data(Qt.UserRole)

        reply = QMessageBox.question(self, '确认', '确定要删除该完成记录吗？')
        if reply == QMessageBox.Yes:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('DELETE FROM training_completions WHERE id = ?', (completion_id,))
                conn.commit()
                self.load_completions()
                self.load_completion_stats()
                self.load_training_completions()
                self.load_statistics()
                QMessageBox.information(self, '成功', '记录删除成功')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除失败：{str(e)}')
            finally:
                conn.close()

    def issue_certificate(self):
        current_row = self.completion_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, '提示', '请选择要颁发证书的志愿者')
            return

        item = self.completion_table.item(current_row, 0)
        completion_id = item.data(Qt.UserRole)

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT tc.volunteer_id, tc.certificate_issued, t.title
            FROM training_completions tc
            JOIN trainings t ON tc.training_id = t.id
            WHERE tc.id = ?
        ''', (completion_id,))
        data = cursor.fetchone()
        conn.close()

        if not data:
            return

        if data['certificate_issued']:
            QMessageBox.information(self, '提示', '该志愿者已颁发过证书')
            return

        reply = QMessageBox.question(self, '确认',
                                     f'确定要为该志愿者颁发「{data["title"]}」培训证书吗？')
        if reply == QMessageBox.Yes:
            output_path, _ = QFileDialog.getSaveFileName(
                self, '保存证书', f'培训证书_{data["title"]}.pdf', 'PDF文件 (*.pdf)')

            if output_path:
                result = generate_certificate(data['volunteer_id'], 'training', output_path)
                if result:
                    conn = get_connection()
                    cursor = conn.cursor()
                    try:
                        cursor.execute('''
                            UPDATE training_completions SET certificate_issued = 1 WHERE id = ?
                        ''', (completion_id,))
                        conn.commit()
                        self.load_completions()
                        self.load_training_completions()
                        QMessageBox.information(self, '成功',
                                                f'证书已成功颁发！\n保存路径：{output_path}')
                    except Exception as e:
                        QMessageBox.critical(self, '错误', f'更新证书状态失败：{str(e)}')
                    finally:
                        conn.close()
                else:
                    QMessageBox.critical(self, '错误', '证书生成失败')

    def export_completions(self):
        training_id = self.view_training_combo.currentData()
        if not training_id:
            QMessageBox.warning(self, '提示', '请先选择培训')
            return

        output_path, _ = QFileDialog.getSaveFileName(
            self, '导出完成名单', '培训完成名单.csv', 'CSV文件 (*.csv)')

        if not output_path:
            return

        import csv
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT v.name, v.phone, v.email, tc.completion_date, tc.score, tc.certificate_issued
            FROM training_completions tc
            JOIN volunteers v ON tc.volunteer_id = v.id
            WHERE tc.training_id = ?
            ORDER BY tc.completion_date DESC
        ''', (training_id,))
        records = cursor.fetchall()

        cursor.execute('SELECT title FROM trainings WHERE id = ?', (training_id,))
        training = cursor.fetchone()
        conn.close()

        try:
            with open(output_path, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow([f'{training["title"]} - 完成志愿者名单'])
                writer.writerow(['姓名', '联系电话', '邮箱', '完成日期', '成绩', '证书状态'])
                for rec in records:
                    writer.writerow([
                        rec['name'] or '-',
                        rec['phone'] or '-',
                        rec['email'] or '-',
                        rec['completion_date'] or '-',
                        f"{rec['score'] or 0:.1f}",
                        '已颁发' if rec['certificate_issued'] else '未颁发'
                    ])
            QMessageBox.information(self, '成功', f'导出成功！\n共导出 {len(records)} 条记录')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'导出失败：{str(e)}')

    def refresh_all(self):
        self.load_trainings()
        self.load_statistics()
        self.load_completions()
        self.load_completion_stats()
        self.load_training_completions()
        self.load_volunteers_for_history()


if __name__ == '__main__':
    from PyQt5.QtWidgets import QApplication

    init_database()
    app = QApplication(sys.argv)
    window = TrainingWindow()
    window.show()
    sys.exit(app.exec_())
