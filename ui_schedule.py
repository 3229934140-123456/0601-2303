import sys
from datetime import datetime, timedelta
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QSplitter, QCalendarWidget, QTableWidget, QTableWidgetItem,
                             QHeaderView, QLabel, QPushButton, QComboBox, QDialog,
                             QFormLayout, QDateEdit, QTimeEdit, QLineEdit, QMessageBox,
                             QListWidget, QListWidgetItem, QAbstractItemView, QMenu,
                             QAction, QToolBar, QStatusBar, QGroupBox, QTextEdit)
from PyQt5.QtCore import Qt, QDate, QTime, QMimeData, pyqtSignal
from PyQt5.QtGui import QColor, QBrush, QFont, QTextCharFormat, QDrag
import sqlite3
from database import (get_connection, check_schedule_conflict, check_availability,
                      get_missing_positions, init_database)
from utils import send_reminder, get_status_text


class DraggableListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setSelectionMode(QAbstractItemView.SingleSelection)

    def startDrag(self, supportedActions):
        item = self.currentItem()
        if item:
            volunteer_id = item.data(Qt.UserRole)
            volunteer_name = item.text()
            
            drag = QDrag(self)
            mime_data = QMimeData()
            mime_data.setText(f"volunteer:{volunteer_id}:{volunteer_name}")
            drag.setMimeData(mime_data)
            drag.exec_(Qt.CopyAction)


class DropCalendarWidget(QCalendarWidget):
    schedule_dropped = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setGridVisible(True)
        self.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)

    def dragEnterEvent(self, event):
        if event.mimeData().hasText() and event.mimeData().text().startswith("volunteer:"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasText() and event.mimeData().text().startswith("volunteer:"):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasText() and event.mimeData().text().startswith("volunteer:"):
            parts = event.mimeData().text().split(":")
            volunteer_id = parts[1]
            volunteer_name = parts[2]
            
            pos = event.pos()
            date = self.dateAt(pos)
            if date.isValid():
                self.schedule_dropped.emit(volunteer_id, date.toString("yyyy-MM-dd"))
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


class ScheduleDialog(QDialog):
    def __init__(self, parent=None, schedule_id=None, default_date=None):
        super().__init__(parent)
        self.setWindowTitle("排班管理")
        self.resize(400, 300)
        self.schedule_id = schedule_id
        
        self.position_combo = QComboBox()
        self.volunteer_combo = QComboBox()
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.start_time_edit = QTimeEdit()
        self.start_time_edit.setDisplayFormat("HH:mm")
        self.start_time_edit.setTime(QTime(9, 0))
        self.end_time_edit = QTimeEdit()
        self.end_time_edit.setDisplayFormat("HH:mm")
        self.end_time_edit.setTime(QTime(12, 0))
        self.notes_edit = QTextEdit()
        self.notes_edit.setFixedHeight(60)
        
        if default_date:
            self.date_edit.setDate(QDate.fromString(default_date, "yyyy-MM-dd"))
        
        self.button_box = QHBoxLayout()
        self.ok_btn = QPushButton("确定")
        self.cancel_btn = QPushButton("取消")
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)
        self.button_box.addWidget(self.ok_btn)
        self.button_box.addWidget(self.cancel_btn)
        
        form_layout = QFormLayout()
        form_layout.addRow("岗位:", self.position_combo)
        form_layout.addRow("志愿者:", self.volunteer_combo)
        form_layout.addRow("日期:", self.date_edit)
        form_layout.addRow("开始时间:", self.start_time_edit)
        form_layout.addRow("结束时间:", self.end_time_edit)
        form_layout.addRow("备注:", self.notes_edit)
        
        main_layout = QVBoxLayout()
        main_layout.addLayout(form_layout)
        main_layout.addLayout(self.button_box)
        self.setLayout(main_layout)
        
        self.load_positions()
        self.load_volunteers()
        
        if schedule_id:
            self.load_schedule_data()

    def load_positions(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM positions WHERE status = 'active'")
        positions = cursor.fetchall()
        for pos in positions:
            self.position_combo.addItem(pos['name'], pos['id'])
        conn.close()

    def load_volunteers(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM volunteers WHERE status = 'active' ORDER BY name")
        volunteers = cursor.fetchall()
        for vol in volunteers:
            self.volunteer_combo.addItem(vol['name'], vol['id'])
        conn.close()

    def load_schedule_data(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''SELECT s.* FROM schedules s WHERE s.id = ?''', (self.schedule_id,))
        schedule = cursor.fetchone()
        conn.close()
        
        if schedule:
            self.position_combo.setCurrentIndex(
                self.position_combo.findData(schedule['position_id']))
            self.volunteer_combo.setCurrentIndex(
                self.volunteer_combo.findData(schedule['volunteer_id']))
            self.date_edit.setDate(QDate.fromString(schedule['schedule_date'], "yyyy-MM-dd"))
            self.start_time_edit.setTime(QTime.fromString(schedule['start_time'], "HH:mm"))
            self.end_time_edit.setTime(QTime.fromString(schedule['end_time'], "HH:mm"))
            self.notes_edit.setPlainText(schedule['notes'] or "")

    def get_data(self):
        return {
            'position_id': self.position_combo.currentData(),
            'volunteer_id': self.volunteer_combo.currentData(),
            'schedule_date': self.date_edit.date().toString("yyyy-MM-dd"),
            'start_time': self.start_time_edit.time().toString("HH:mm"),
            'end_time': self.end_time_edit.time().toString("HH:mm"),
            'notes': self.notes_edit.toPlainText()
        }


class SubstitutionDialog(QDialog):
    def __init__(self, parent=None, schedule_id=None):
        super().__init__(parent)
        self.setWindowTitle("临时替换登记")
        self.resize(400, 250)
        self.schedule_id = schedule_id
        
        self.original_label = QLabel()
        self.substitute_combo = QComboBox()
        self.notes_edit = QTextEdit()
        self.notes_edit.setFixedHeight(60)
        
        self.button_box = QHBoxLayout()
        self.ok_btn = QPushButton("确定")
        self.cancel_btn = QPushButton("取消")
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)
        self.button_box.addWidget(self.ok_btn)
        self.button_box.addWidget(self.cancel_btn)
        
        form_layout = QFormLayout()
        form_layout.addRow("原排班:", self.original_label)
        form_layout.addRow("替换志愿者:", self.substitute_combo)
        form_layout.addRow("替换原因:", self.notes_edit)
        
        main_layout = QVBoxLayout()
        main_layout.addLayout(form_layout)
        main_layout.addLayout(self.button_box)
        self.setLayout(main_layout)
        
        self.load_substitutes()
        self.load_schedule_info()

    def load_schedule_info(self):
        if not self.schedule_id:
            return
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''SELECT s.*, v.name as volunteer_name, p.name as position_name
                         FROM schedules s
                         JOIN volunteers v ON s.volunteer_id = v.id
                         JOIN positions p ON s.position_id = p.id
                         WHERE s.id = ?''', (self.schedule_id,))
        schedule = cursor.fetchone()
        conn.close()
        
        if schedule:
            self.original_label.setText(
                f"{schedule['volunteer_name']} - {schedule['position_name']} "
                f"({schedule['schedule_date']} {schedule['start_time']}-{schedule['end_time']})"
            )
            self.original_volunteer_id = schedule['volunteer_id']

    def load_substitutes(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM volunteers WHERE status = 'active' ORDER BY name")
        volunteers = cursor.fetchall()
        for vol in volunteers:
            self.substitute_combo.addItem(vol['name'], vol['id'])
        conn.close()

    def get_data(self):
        return {
            'substitute_volunteer_id': self.substitute_combo.currentData(),
            'notes': self.notes_edit.toPlainText()
        }


class ScheduleWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("排班日历管理")
        self.resize(1200, 700)
        
        self.current_date = QDate.currentDate()
        self.selected_date = QDate.currentDate()
        
        self.init_ui()
        self.load_volunteers()
        self.update_calendar()
        self.load_day_schedule()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        
        splitter = QSplitter(Qt.Horizontal)
        
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        
        volunteer_group = QGroupBox("志愿者列表")
        volunteer_layout = QVBoxLayout(volunteer_group)
        self.volunteer_list = DraggableListWidget()
        volunteer_layout.addWidget(self.volunteer_list)
        left_layout.addWidget(volunteer_group)
        
        btn_layout = QVBoxLayout()
        self.add_btn = QPushButton("新增排班")
        self.add_btn.clicked.connect(self.add_schedule)
        self.edit_btn = QPushButton("编辑排班")
        self.edit_btn.clicked.connect(self.edit_schedule)
        self.delete_btn = QPushButton("删除排班")
        self.delete_btn.clicked.connect(self.delete_schedule)
        self.reminder_btn = QPushButton("发送提醒")
        self.reminder_btn.clicked.connect(self.send_schedule_reminder)
        self.substitute_btn = QPushButton("临时替换")
        self.substitute_btn.clicked.connect(self.add_substitution)
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.clicked.connect(self.refresh_all)
        
        for btn in [self.add_btn, self.edit_btn, self.delete_btn, 
                    self.reminder_btn, self.substitute_btn, self.refresh_btn]:
            btn_layout.addWidget(btn)
        btn_layout.addStretch()
        left_layout.addLayout(btn_layout)
        
        splitter.addWidget(left_widget)
        
        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        
        calendar_group = QGroupBox("日历视图")
        calendar_layout = QVBoxLayout(calendar_group)
        
        month_layout = QHBoxLayout()
        self.prev_month_btn = QPushButton("<< 上月")
        self.prev_month_btn.clicked.connect(self.prev_month)
        self.next_month_btn = QPushButton("下月 >>")
        self.next_month_btn.clicked.connect(self.next_month)
        self.month_label = QLabel()
        self.month_label.setAlignment(Qt.AlignCenter)
        self.month_label.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        month_layout.addWidget(self.prev_month_btn)
        month_layout.addWidget(self.month_label)
        month_layout.addWidget(self.next_month_btn)
        calendar_layout.addLayout(month_layout)
        
        self.calendar = DropCalendarWidget()
        self.calendar.clicked.connect(self.on_date_clicked)
        self.calendar.schedule_dropped.connect(self.on_schedule_dropped)
        calendar_layout.addWidget(self.calendar)
        
        legend_layout = QHBoxLayout()
        legend_layout.addWidget(QLabel("图例:"))
        red_label = QLabel("■")
        red_label.setStyleSheet("color: red;")
        legend_layout.addWidget(red_label)
        legend_layout.addWidget(QLabel("缺岗"))
        legend_layout.addStretch()
        calendar_layout.addLayout(legend_layout)
        
        center_layout.addWidget(calendar_group)
        
        detail_group = QGroupBox("当日排班详情")
        detail_layout = QVBoxLayout(detail_group)
        self.date_label = QLabel()
        self.date_label.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        detail_layout.addWidget(self.date_label)
        
        self.schedule_table = QTableWidget()
        self.schedule_table.setColumnCount(6)
        self.schedule_table.setHorizontalHeaderLabels(
            ["ID", "岗位", "志愿者", "时间段", "状态", "备注"]
        )
        self.schedule_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.schedule_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.schedule_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.schedule_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.schedule_table.customContextMenuRequested.connect(self.show_context_menu)
        self.schedule_table.doubleClicked.connect(self.edit_schedule)
        detail_layout.addWidget(self.schedule_table)
        
        center_layout.addWidget(detail_group)
        
        splitter.addWidget(center_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        
        main_layout.addWidget(splitter)
        
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        self.update_month_label()

    def load_volunteers(self):
        self.volunteer_list.clear()
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''SELECT v.id, v.name, COUNT(s.id) as shift_count
                         FROM volunteers v
                         LEFT JOIN schedules s ON v.id = s.volunteer_id 
                             AND s.schedule_date LIKE ? AND s.status != 'cancelled'
                         WHERE v.status = 'active'
                         GROUP BY v.id
                         ORDER BY v.name''', 
                       (f"{self.current_date.year()}-{self.current_date.month():02d}%",))
        volunteers = cursor.fetchall()
        conn.close()
        
        for vol in volunteers:
            item = QListWidgetItem(f"{vol['name']} (本月{vol['shift_count'] or 0}班)")
            item.setData(Qt.UserRole, vol['id'])
            self.volunteer_list.addItem(item)

    def update_calendar(self):
        self.calendar.setMinimumDate(QDate(2020, 1, 1))
        self.calendar.setMaximumDate(QDate(2030, 12, 31))
        self.calendar.setCurrentPage(self.current_date.year(), self.current_date.month())
        self.highlight_missing_dates()

    def highlight_missing_dates(self):
        year = self.current_date.year()
        month = self.current_date.month()
        
        conn = get_connection()
        cursor = conn.cursor()
        
        first_day = QDate(year, month, 1)
        last_day = QDate(year, month, first_day.daysInMonth())
        
        current = first_day
        while current <= last_day:
            date_str = current.toString("yyyy-MM-dd")
            missing = get_missing_positions(date_str)
            
            format = QTextCharFormat()
            if missing:
                format.setBackground(QBrush(QColor(255, 200, 200)))
                format.setForeground(QBrush(Qt.red))
            self.calendar.setDateTextFormat(current, format)
            
            current = current.addDays(1)
        
        conn.close()

    def update_month_label(self):
        self.month_label.setText(
            f"{self.current_date.year()}年{self.current_date.month()}月"
        )

    def prev_month(self):
        self.current_date = self.current_date.addMonths(-1)
        self.calendar.setCurrentPage(self.current_date.year(), self.current_date.month())
        self.update_month_label()
        self.highlight_missing_dates()
        self.load_volunteers()

    def next_month(self):
        self.current_date = self.current_date.addMonths(1)
        self.calendar.setCurrentPage(self.current_date.year(), self.current_date.month())
        self.update_month_label()
        self.highlight_missing_dates()
        self.load_volunteers()

    def on_date_clicked(self, date):
        self.selected_date = date
        self.load_day_schedule()

    def load_day_schedule(self):
        date_str = self.selected_date.toString("yyyy-MM-dd")
        self.date_label.setText(f"日期：{date_str}")
        
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''SELECT p.id, p.name, p.type, p.min_volunteers, p.max_volunteers
                         FROM positions p WHERE p.status = 'active' ORDER BY p.id''')
        positions = cursor.fetchall()
        
        cursor.execute('''SELECT s.id, s.position_id, s.volunteer_id, s.start_time, 
                         s.end_time, s.status, s.notes, s.reminder_sent,
                         v.name as volunteer_name, p.name as position_name
                         FROM schedules s
                         JOIN volunteers v ON s.volunteer_id = v.id
                         JOIN positions p ON s.position_id = p.id
                         WHERE s.schedule_date = ? AND s.status != 'cancelled'
                         ORDER BY p.id, s.start_time''', (date_str,))
        schedules = cursor.fetchall()
        conn.close()
        
        self.schedule_table.setRowCount(0)
        
        for pos in positions:
            pos_schedules = [s for s in schedules if s['position_id'] == pos['id']]
            
            header_row = self.schedule_table.rowCount()
            self.schedule_table.insertRow(header_row)
            
            header_item = QTableWidgetItem(f"▶ {pos['name']} ({pos['type']})")
            header_item.setBackground(QBrush(QColor(230, 230, 255)))
            header_item.setFont(QFont("Microsoft YaHei", 9, QFont.Bold))
            header_item.setData(Qt.UserRole, ('header', pos['id']))
            self.schedule_table.setItem(header_row, 1, header_item)
            
            count_text = f"已排{len(pos_schedules)}/{pos['min_volunteers']}-{pos['max_volunteers']}人"
            count_item = QTableWidgetItem(count_text)
            count_item.setBackground(QBrush(QColor(230, 230, 255)))
            count_item.setTextAlignment(Qt.AlignCenter)
            if len(pos_schedules) < pos['min_volunteers']:
                count_item.setForeground(QBrush(Qt.red))
            self.schedule_table.setItem(header_row, 2, count_item)
            
            for col in range(6):
                if col not in [1, 2]:
                    item = QTableWidgetItem("")
                    item.setBackground(QBrush(QColor(230, 230, 255)))
                    self.schedule_table.setItem(header_row, col, item)
            
            for sched in pos_schedules:
                row = self.schedule_table.rowCount()
                self.schedule_table.insertRow(row)
                
                self.schedule_table.setItem(row, 0, QTableWidgetItem(str(sched['id'])))
                self.schedule_table.setItem(row, 1, QTableWidgetItem(f"    {sched['position_name']}"))
                
                volunteer_text = sched['volunteer_name']
                if sched['reminder_sent']:
                    volunteer_text += " ✓"
                self.schedule_table.setItem(row, 2, QTableWidgetItem(volunteer_text))
                
                time_text = f"{sched['start_time']} - {sched['end_time']}"
                self.schedule_table.setItem(row, 3, QTableWidgetItem(time_text))
                
                status_item = QTableWidgetItem(get_status_text(sched['status']))
                if sched['status'] == 'scheduled':
                    status_item.setForeground(QBrush(Qt.blue))
                elif sched['status'] == 'completed':
                    status_item.setForeground(QBrush(Qt.darkGreen))
                elif sched['status'] == 'cancelled':
                    status_item.setForeground(QBrush(Qt.gray))
                self.schedule_table.setItem(row, 4, status_item)
                
                self.schedule_table.setItem(row, 5, QTableWidgetItem(sched['notes'] or ""))
                
                for col in range(6):
                    self.schedule_table.item(row, col).setData(
                        Qt.UserRole, ('schedule', sched['id'])
                    )
        
        missing = get_missing_positions(date_str)
        if missing:
            missing_text = "缺岗预警：" + "、".join(
                [f"{m['name']}(缺{m['min_volunteers'] - m['scheduled_count']}人)" for m in missing]
            )
            self.status_bar.showMessage(missing_text, 5000)
        else:
            self.status_bar.showMessage("当日排班已满员", 5000)

    def on_schedule_dropped(self, volunteer_id, date_str):
        dialog = ScheduleDialog(self, default_date=date_str)
        dialog.volunteer_combo.setCurrentIndex(
            dialog.volunteer_combo.findData(int(volunteer_id))
        )
        
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            if self.check_conflicts(data):
                self.save_schedule(data)

    def check_conflicts(self, data, exclude_schedule_id=None):
        conflicts = check_schedule_conflict(
            data['volunteer_id'], data['schedule_date'],
            data['start_time'], data['end_time'], exclude_schedule_id
        )
        
        if conflicts:
            conflict_info = "\n".join([
                f"冲突：{c['position_name']} {c['start_time']}-{c['end_time']}"
                for c in conflicts
            ])
            QMessageBox.warning(self, "排班冲突", 
                              f"该志愿者在此时间段已有排班：\n\n{conflict_info}")
            return False
        
        available = check_availability(
            data['volunteer_id'], data['schedule_date'],
            data['start_time'], data['end_time']
        )
        
        if not available:
            reply = QMessageBox.question(self, "时间不匹配",
                                       "该志愿者此时间段不在可用时间内，是否继续排班？",
                                       QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.No:
                return False
        
        return True

    def save_schedule(self, data):
        conn = get_connection()
        cursor = conn.cursor()
        
        try:
            if self.schedule_id:
                cursor.execute('''UPDATE schedules SET position_id = ?, volunteer_id = ?,
                                 schedule_date = ?, start_time = ?, end_time = ?, notes = ?
                                 WHERE id = ?''',
                              (data['position_id'], data['volunteer_id'],
                               data['schedule_date'], data['start_time'], data['end_time'],
                               data['notes'], self.schedule_id))
            else:
                cursor.execute('''INSERT INTO schedules (position_id, volunteer_id,
                                 schedule_date, start_time, end_time, notes, status)
                                 VALUES (?, ?, ?, ?, ?, ?, 'scheduled')''',
                              (data['position_id'], data['volunteer_id'],
                               data['schedule_date'], data['start_time'], data['end_time'],
                               data['notes']))
            
            conn.commit()
            QMessageBox.information(self, "成功", "排班保存成功！")
            self.refresh_all()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "错误", f"保存失败：{str(e)}")
        finally:
            conn.close()

    def add_schedule(self):
        self.schedule_id = None
        dialog = ScheduleDialog(self, default_date=self.selected_date.toString("yyyy-MM-dd"))
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            if self.check_conflicts(data):
                self.save_schedule(data)

    def edit_schedule(self):
        schedule_id = self.get_selected_schedule_id()
        if not schedule_id:
            QMessageBox.warning(self, "提示", "请先选择要编辑的排班记录")
            return
        
        self.schedule_id = schedule_id
        dialog = ScheduleDialog(self, schedule_id=schedule_id)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            if self.check_conflicts(data, exclude_schedule_id=schedule_id):
                self.save_schedule(data)

    def delete_schedule(self):
        schedule_id = self.get_selected_schedule_id()
        if not schedule_id:
            QMessageBox.warning(self, "提示", "请先选择要删除的排班记录")
            return
        
        reply = QMessageBox.question(self, "确认删除", 
                                   "确定要删除该排班记录吗？",
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute("UPDATE schedules SET status = 'cancelled' WHERE id = ?", 
                              (schedule_id,))
                conn.commit()
                QMessageBox.information(self, "成功", "排班已取消")
                self.refresh_all()
            except Exception as e:
                conn.rollback()
                QMessageBox.critical(self, "错误", f"操作失败：{str(e)}")
            finally:
                conn.close()

    def get_selected_schedule_id(self):
        current_row = self.schedule_table.currentRow()
        if current_row >= 0:
            item = self.schedule_table.item(current_row, 0)
            if item and item.text().isdigit():
                return int(item.text())
        return None

    def show_context_menu(self, pos):
        menu = QMenu(self)
        
        edit_action = QAction("编辑", self)
        edit_action.triggered.connect(self.edit_schedule)
        menu.addAction(edit_action)
        
        delete_action = QAction("删除", self)
        delete_action.triggered.connect(self.delete_schedule)
        menu.addAction(delete_action)
        
        menu.addSeparator()
        
        reminder_action = QAction("发送提醒", self)
        reminder_action.triggered.connect(self.send_schedule_reminder)
        menu.addAction(reminder_action)
        
        substitute_action = QAction("临时替换", self)
        substitute_action.triggered.connect(self.add_substitution)
        menu.addAction(substitute_action)
        
        menu.exec_(self.schedule_table.viewport().mapToGlobal(pos))

    def send_schedule_reminder(self):
        schedule_id = self.get_selected_schedule_id()
        if not schedule_id:
            QMessageBox.warning(self, "提示", "请先选择要发送提醒的排班记录")
            return
        
        if send_reminder(schedule_id):
            QMessageBox.information(self, "成功", "提醒发送成功！")
            self.load_day_schedule()
        else:
            QMessageBox.warning(self, "失败", "提醒发送失败，请检查排班信息")

    def add_substitution(self):
        schedule_id = self.get_selected_schedule_id()
        if not schedule_id:
            QMessageBox.warning(self, "提示", "请先选择要替换的排班记录")
            return
        
        dialog = SubstitutionDialog(self, schedule_id=schedule_id)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            
            conn = get_connection()
            cursor = conn.cursor()
            
            try:
                cursor.execute('''INSERT INTO substitutions 
                                 (original_schedule_id, original_volunteer_id, 
                                  substitute_volunteer_id, notes, approval_status)
                                 VALUES (?, ?, ?, ?, 'approved')''',
                              (schedule_id, dialog.original_volunteer_id,
                               data['substitute_volunteer_id'], data['notes']))
                
                cursor.execute('''UPDATE schedules SET volunteer_id = ? WHERE id = ?''',
                              (data['substitute_volunteer_id'], schedule_id))
                
                conn.commit()
                QMessageBox.information(self, "成功", "临时替换登记成功！")
                self.refresh_all()
            except Exception as e:
                conn.rollback()
                QMessageBox.critical(self, "错误", f"操作失败：{str(e)}")
            finally:
                conn.close()

    def refresh_all(self):
        self.load_volunteers()
        self.highlight_missing_dates()
        self.load_day_schedule()


if __name__ == "__main__":
    init_database()
    app = QApplication(sys.argv)
    window = ScheduleWindow()
    window.show()
    sys.exit(app.exec_())
