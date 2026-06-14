import sys
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QTableWidget, QTableWidgetItem, QHeaderView, QLabel, QPushButton,
                             QDateEdit, QDateTimeEdit, QDialog, QFormLayout,
                             QMessageBox, QAbstractItemView, QGroupBox, QStatusBar, QSplitter)
from PyQt5.QtCore import Qt, QDate, QDateTime
from PyQt5.QtGui import QColor, QBrush, QFont
from database import get_connection, init_database


class ManualCheckinDialog(QDialog):
    def __init__(self, parent=None, schedule_id=None, checkin_type='checkin'):
        super().__init__(parent)
        self.schedule_id = schedule_id
        self.checkin_type = checkin_type
        
        if checkin_type == 'checkin':
            self.setWindowTitle("手动补录签到时间")
        else:
            self.setWindowTitle("手动补录签退时间")
        
        self.resize(400, 200)
        
        self.volunteer_label = QLabel()
        self.position_label = QLabel()
        self.time_edit = QDateTimeEdit()
        self.time_edit.setCalendarPopup(True)
        self.time_edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        self.time_edit.setDateTime(QDateTime.currentDateTime())
        
        self.button_box = QHBoxLayout()
        self.ok_btn = QPushButton("确定")
        self.cancel_btn = QPushButton("取消")
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)
        self.button_box.addWidget(self.ok_btn)
        self.button_box.addWidget(self.cancel_btn)
        
        form_layout = QFormLayout()
        form_layout.addRow("志愿者:", self.volunteer_label)
        form_layout.addRow("岗位:", self.position_label)
        if checkin_type == 'checkin':
            form_layout.addRow("签到时间:", self.time_edit)
        else:
            form_layout.addRow("签退时间:", self.time_edit)
        
        main_layout = QVBoxLayout()
        main_layout.addLayout(form_layout)
        main_layout.addLayout(self.button_box)
        self.setLayout(main_layout)
        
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
            self.volunteer_label.setText(schedule['volunteer_name'])
            self.position_label.setText(schedule['position_name'])
    
    def get_data(self):
        return {
            'time': self.time_edit.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        }


class CheckinWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("签到管理")
        self.resize(1200, 700)
        
        self.selected_date = QDate.currentDate()
        self.init_ui()
        self.load_checkin_data()
        self.update_statistics()
    
    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        top_bar = QHBoxLayout()
        
        date_group = QGroupBox("日期选择")
        date_layout = QHBoxLayout(date_group)
        date_layout.addWidget(QLabel("选择日期:"))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setDate(self.selected_date)
        self.date_edit.dateChanged.connect(self.on_date_changed)
        date_layout.addWidget(self.date_edit)
        
        self.today_btn = QPushButton("今日")
        self.today_btn.clicked.connect(self.go_to_today)
        date_layout.addWidget(self.today_btn)
        top_bar.addWidget(date_group)
        
        top_bar.addStretch()
        
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.clicked.connect(self.refresh_all)
        top_bar.addWidget(self.refresh_btn)
        
        main_layout.addLayout(top_bar)
        
        splitter = QSplitter(Qt.Vertical)
        
        table_group = QGroupBox("签到列表")
        table_layout = QVBoxLayout(table_group)
        
        self.checkin_table = QTableWidget()
        self.checkin_table.setColumnCount(10)
        self.checkin_table.setHorizontalHeaderLabels(
            ["排班ID", "志愿者", "岗位", "排班时间", "签到时间", 
             "签退时间", "计划时长(h)", "实际时长(h)", "状态", "备注"]
        )
        self.checkin_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.checkin_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.checkin_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.checkin_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.checkin_table.doubleClicked.connect(self.on_table_double_clicked)
        table_layout.addWidget(self.checkin_table)
        
        splitter.addWidget(table_group)
        
        bottom_widget = QWidget()
        bottom_layout = QHBoxLayout(bottom_widget)
        
        action_group = QGroupBox("签到操作")
        action_layout = QVBoxLayout(action_group)
        
        self.checkin_btn = QPushButton("现场签到")
        self.checkin_btn.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        self.checkin_btn.setStyleSheet("background-color: #4CAF50; color: white; padding: 8px;")
        self.checkin_btn.clicked.connect(self.do_checkin)
        action_layout.addWidget(self.checkin_btn)
        
        self.checkout_btn = QPushButton("现场签退")
        self.checkout_btn.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        self.checkout_btn.setStyleSheet("background-color: #2196F3; color: white; padding: 8px;")
        self.checkout_btn.clicked.connect(self.do_checkout)
        action_layout.addWidget(self.checkout_btn)
        
        self.no_show_btn = QPushButton("标记未到岗")
        self.no_show_btn.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        self.no_show_btn.setStyleSheet("background-color: #f44336; color: white; padding: 8px;")
        self.no_show_btn.clicked.connect(self.mark_no_show)
        action_layout.addWidget(self.no_show_btn)
        
        bottom_layout.addWidget(action_group)
        
        manual_group = QGroupBox("手动补录")
        manual_layout = QVBoxLayout(manual_group)
        
        self.manual_checkin_btn = QPushButton("补录签到时间")
        self.manual_checkin_btn.clicked.connect(self.manual_checkin)
        manual_layout.addWidget(self.manual_checkin_btn)
        
        self.manual_checkout_btn = QPushButton("补录签退时间")
        self.manual_checkout_btn.clicked.connect(self.manual_checkout)
        manual_layout.addWidget(self.manual_checkout_btn)
        
        self.reset_status_btn = QPushButton("重置状态")
        self.reset_status_btn.clicked.connect(self.reset_status)
        manual_layout.addWidget(self.reset_status_btn)
        
        bottom_layout.addWidget(manual_group)
        
        stats_group = QGroupBox("签到统计")
        stats_layout = QFormLayout(stats_group)
        
        self.total_label = QLabel("0")
        self.pending_label = QLabel("0")
        self.checked_in_label = QLabel("0")
        self.completed_label = QLabel("0")
        self.no_show_label = QLabel("0")
        self.rate_label = QLabel("0%")
        self.avg_duration_label = QLabel("0.0 h")
        
        self.total_label.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        self.rate_label.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        self.avg_duration_label.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        
        stats_layout.addRow("总排班数:", self.total_label)
        stats_layout.addRow("待签到:", self.pending_label)
        stats_layout.addRow("已签到:", self.checked_in_label)
        stats_layout.addRow("已完成:", self.completed_label)
        stats_layout.addRow("未到岗:", self.no_show_label)
        stats_layout.addRow("签到率:", self.rate_label)
        stats_layout.addRow("平均时长:", self.avg_duration_label)
        
        bottom_layout.addWidget(stats_group)
        bottom_layout.addStretch()
        
        splitter.addWidget(bottom_widget)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        
        main_layout.addWidget(splitter)
        
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
    
    def on_date_changed(self, date):
        self.selected_date = date
        self.load_checkin_data()
        self.update_statistics()
    
    def go_to_today(self):
        self.date_edit.setDate(QDate.currentDate())
    
    def load_checkin_data(self):
        date_str = self.selected_date.toString("yyyy-MM-dd")
        
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT s.id, s.volunteer_id, s.position_id, s.schedule_date, 
                   s.start_time, s.end_time, s.status as schedule_status,
                   v.name as volunteer_name, p.name as position_name,
                   c.id as checkin_id, c.checkin_time, c.checkout_time,
                   c.actual_duration, c.status as checkin_status, c.notes
            FROM schedules s
            JOIN volunteers v ON s.volunteer_id = v.id
            JOIN positions p ON s.position_id = p.id
            LEFT JOIN checkins c ON s.id = c.schedule_id
            WHERE s.schedule_date = ? AND s.status != 'cancelled'
            ORDER BY s.start_time, p.name
        ''', (date_str,))
        
        records = cursor.fetchall()
        conn.close()
        
        self.checkin_table.setRowCount(0)
        
        for rec in records:
            row = self.checkin_table.rowCount()
            self.checkin_table.insertRow(row)
            
            schedule_time = f"{rec['start_time']} - {rec['end_time']}"
            
            start_dt = datetime.strptime(f"{date_str} {rec['start_time']}", "%Y-%m-%d %H:%M")
            end_dt = datetime.strptime(f"{date_str} {rec['end_time']}", "%Y-%m-%d %H:%M")
            planned_duration = (end_dt - start_dt).total_seconds() / 3600.0
            
            effective_status = self.get_effective_status(rec)
            status_text = self.get_checkin_status_text(effective_status)
            
            self.checkin_table.setItem(row, 0, QTableWidgetItem(str(rec['id'])))
            self.checkin_table.setItem(row, 1, QTableWidgetItem(rec['volunteer_name']))
            self.checkin_table.setItem(row, 2, QTableWidgetItem(rec['position_name']))
            self.checkin_table.setItem(row, 3, QTableWidgetItem(schedule_time))
            self.checkin_table.setItem(row, 4, QTableWidgetItem(rec['checkin_time'] or ""))
            self.checkin_table.setItem(row, 5, QTableWidgetItem(rec['checkout_time'] or ""))
            self.checkin_table.setItem(row, 6, QTableWidgetItem(f"{planned_duration:.1f}"))
            self.checkin_table.setItem(row, 7, QTableWidgetItem(f"{rec['actual_duration']:.1f}" if rec['actual_duration'] else ""))
            
            status_item = QTableWidgetItem(status_text)
            self.set_status_color(status_item, effective_status)
            self.checkin_table.setItem(row, 8, status_item)
            
            self.checkin_table.setItem(row, 9, QTableWidgetItem(rec['notes'] or ""))
            
            for col in range(10):
                self.checkin_table.item(row, col).setData(Qt.UserRole, {
                    'schedule_id': rec['id'],
                    'checkin_id': rec['checkin_id'],
                    'status': effective_status,
                    'volunteer_name': rec['volunteer_name'],
                    'position_name': rec['position_name']
                })
        
        self.status_bar.showMessage(f"共加载 {len(records)} 条签到记录", 3000)
    
    def get_effective_status(self, rec):
        if rec['schedule_status'] == 'no_show':
            return 'no_show'
        if rec['checkin_status']:
            return rec['checkin_status']
        if rec['schedule_status'] == 'completed':
            return 'completed'
        if rec['schedule_status'] == 'checked_in':
            return 'checked_in'
        return 'pending'
    
    def get_checkin_status_text(self, status):
        status_map = {
            'pending': '待签到',
            'checked_in': '已签到',
            'completed': '已完成',
            'no_show': '未到岗'
        }
        return status_map.get(status, status)
    
    def set_status_color(self, item, status):
        color_map = {
            'pending': QColor(128, 128, 128),
            'checked_in': QColor(76, 175, 80),
            'completed': QColor(33, 150, 243),
            'no_show': QColor(244, 67, 54)
        }
        if status in color_map:
            item.setForeground(QBrush(color_map[status]))
            item.setFont(QFont("Microsoft YaHei", 9, QFont.Bold))
    
    def get_selected_schedule(self):
        current_row = self.checkin_table.currentRow()
        if current_row < 0:
            return None
        item = self.checkin_table.item(current_row, 0)
        if not item:
            return None
        return self.checkin_table.item(current_row, 0).data(Qt.UserRole)
    
    def do_checkin(self):
        selected = self.get_selected_schedule()
        if not selected:
            QMessageBox.warning(self, "提示", "请先选择一条排班记录")
            return
        
        status = selected.get('status')
        if status == 'checked_in':
            QMessageBox.warning(self, "提示", "该志愿者已签到，请勿重复签到")
            return
        if status == 'completed':
            QMessageBox.warning(self, "提示", "该排班已完成，无法签到")
            return
        if status == 'no_show':
            reply = QMessageBox.question(self, "确认", 
                                       "该记录已标记为未到岗，是否要签到并覆盖状态？",
                                       QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.No:
                return
        
        schedule_id = selected['schedule_id']
        checkin_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        conn = get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT id FROM checkins WHERE schedule_id = ?', (schedule_id,))
            existing = cursor.fetchone()
            
            if existing:
                cursor.execute('''UPDATE checkins 
                                 SET checkin_time = ?, status = 'checked_in'
                                 WHERE id = ?''', (checkin_time, existing['id']))
            else:
                cursor.execute('''INSERT INTO checkins 
                                 (schedule_id, checkin_time, status)
                                 VALUES (?, ?, 'checked_in')''', (schedule_id, checkin_time))
            
            cursor.execute("UPDATE schedules SET status = 'checked_in' WHERE id = ?", (schedule_id,))
            
            conn.commit()
            QMessageBox.information(self, "成功", f"{selected['volunteer_name']} 签到成功！\n时间：{checkin_time}")
            self.refresh_all()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "错误", f"签到失败：{str(e)}")
        finally:
            conn.close()
    
    def do_checkout(self):
        selected = self.get_selected_schedule()
        if not selected:
            QMessageBox.warning(self, "提示", "请先选择一条已签到的记录")
            return
        
        status = selected.get('status')
        if status != 'checked_in':
            QMessageBox.warning(self, "提示", "只有已签到的记录才能签退")
            return
        
        schedule_id = selected['schedule_id']
        checkout_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        conn = get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''SELECT c.checkin_time, s.start_time, s.end_time, s.schedule_date
                             FROM checkins c
                             JOIN schedules s ON c.schedule_id = s.id
                             WHERE c.schedule_id = ?''', (schedule_id,))
            checkin_data = cursor.fetchone()
            
            if not checkin_data or not checkin_data['checkin_time']:
                QMessageBox.warning(self, "错误", "未找到签到时间，无法签退")
                return
            
            checkin_dt = datetime.strptime(checkin_data['checkin_time'], "%Y-%m-%d %H:%M:%S")
            checkout_dt = datetime.strptime(checkout_time, "%Y-%m-%d %H:%M:%S")
            
            actual_duration = (checkout_dt - checkin_dt).total_seconds() / 3600.0
            actual_duration = round(actual_duration, 2)
            
            cursor.execute('''UPDATE checkins 
                             SET checkout_time = ?, actual_duration = ?, status = 'completed'
                             WHERE schedule_id = ?''', 
                          (checkout_time, actual_duration, schedule_id))
            
            cursor.execute("UPDATE schedules SET status = 'completed' WHERE id = ?", (schedule_id,))
            
            conn.commit()
            QMessageBox.information(self, "成功", 
                                  f"{selected['volunteer_name']} 签退成功！\n"
                                  f"签退时间：{checkout_time}\n"
                                  f"实际时长：{actual_duration:.1f} 小时")
            self.refresh_all()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "错误", f"签退失败：{str(e)}")
        finally:
            conn.close()
    
    def mark_no_show(self):
        selected = self.get_selected_schedule()
        if not selected:
            QMessageBox.warning(self, "提示", "请先选择一条排班记录")
            return
        
        status = selected.get('status')
        if status == 'no_show':
            QMessageBox.warning(self, "提示", "该记录已标记为未到岗")
            return
        if status == 'completed':
            QMessageBox.warning(self, "提示", "该排班已完成，无法标记为未到岗")
            return
        if status == 'checked_in':
            reply = QMessageBox.question(self, "确认", 
                                       "该志愿者已签到，确定要标记为未到岗吗？",
                                       QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.No:
                return
        
        reply = QMessageBox.question(self, "确认标记", 
                                   f"确定要将 {selected['volunteer_name']} 标记为未到岗吗？",
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.No:
            return
        
        schedule_id = selected['schedule_id']
        
        conn = get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT id FROM checkins WHERE schedule_id = ?', (schedule_id,))
            existing = cursor.fetchone()
            
            if existing:
                cursor.execute('''UPDATE checkins 
                                 SET status = 'no_show'
                                 WHERE id = ?''', (existing['id'],))
            else:
                cursor.execute('''INSERT INTO checkins 
                                 (schedule_id, status)
                                 VALUES (?, 'no_show')''', (schedule_id,))
            
            cursor.execute("UPDATE schedules SET status = 'no_show' WHERE id = ?", (schedule_id,))
            
            conn.commit()
            QMessageBox.information(self, "成功", "已标记为未到岗")
            self.refresh_all()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "错误", f"操作失败：{str(e)}")
        finally:
            conn.close()
    
    def manual_checkin(self):
        selected = self.get_selected_schedule()
        if not selected:
            QMessageBox.warning(self, "提示", "请先选择一条排班记录")
            return
        
        schedule_id = selected['schedule_id']
        dialog = ManualCheckinDialog(self, schedule_id=schedule_id, checkin_type='checkin')
        
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            checkin_time = data['time']
            
            conn = get_connection()
            cursor = conn.cursor()
            
            try:
                cursor.execute('SELECT id FROM checkins WHERE schedule_id = ?', (schedule_id,))
                existing = cursor.fetchone()
                
                if existing:
                    cursor.execute('''UPDATE checkins 
                                     SET checkin_time = ?, status = 'checked_in'
                                     WHERE id = ?''', (checkin_time, existing['id']))
                else:
                    cursor.execute('''INSERT INTO checkins 
                                     (schedule_id, checkin_time, status)
                                     VALUES (?, ?, 'checked_in')''', (schedule_id, checkin_time))
                
                cursor.execute("UPDATE schedules SET status = 'checked_in' WHERE id = ?", (schedule_id,))
                
                conn.commit()
                QMessageBox.information(self, "成功", f"补录签到时间成功：{checkin_time}")
                self.refresh_all()
            except Exception as e:
                conn.rollback()
                QMessageBox.critical(self, "错误", f"操作失败：{str(e)}")
            finally:
                conn.close()
    
    def manual_checkout(self):
        selected = self.get_selected_schedule()
        if not selected:
            QMessageBox.warning(self, "提示", "请先选择一条已签到的记录")
            return
        
        status = selected.get('status')
        if status not in ['checked_in', 'completed']:
            QMessageBox.warning(self, "提示", "只有已签到或已完成的记录才能补录签退时间")
            return
        
        schedule_id = selected['schedule_id']
        
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT checkin_time FROM checkins WHERE schedule_id = ?', (schedule_id,))
        checkin_data = cursor.fetchone()
        conn.close()
        
        if not checkin_data or not checkin_data['checkin_time']:
            QMessageBox.warning(self, "错误", "未找到签到时间，请先补录签到时间")
            return
        
        dialog = ManualCheckinDialog(self, schedule_id=schedule_id, checkin_type='checkout')
        
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            checkout_time = data['time']
            
            conn = get_connection()
            cursor = conn.cursor()
            
            try:
                checkin_dt = datetime.strptime(checkin_data['checkin_time'], "%Y-%m-%d %H:%M:%S")
                checkout_dt = datetime.strptime(checkout_time, "%Y-%m-%d %H:%M:%S")
                
                if checkout_dt <= checkin_dt:
                    QMessageBox.warning(self, "错误", "签退时间必须晚于签到时间")
                    return
                
                actual_duration = (checkout_dt - checkin_dt).total_seconds() / 3600.0
                actual_duration = round(actual_duration, 2)
                
                cursor.execute('''UPDATE checkins 
                                 SET checkout_time = ?, actual_duration = ?, status = 'completed'
                                 WHERE schedule_id = ?''', 
                              (checkout_time, actual_duration, schedule_id))
                
                cursor.execute("UPDATE schedules SET status = 'completed' WHERE id = ?", (schedule_id,))
                
                conn.commit()
                QMessageBox.information(self, "成功", 
                                      f"补录签退时间成功：{checkout_time}\n"
                                      f"实际时长：{actual_duration:.1f} 小时")
                self.refresh_all()
            except Exception as e:
                conn.rollback()
                QMessageBox.critical(self, "错误", f"操作失败：{str(e)}")
            finally:
                conn.close()
    
    def reset_status(self):
        selected = self.get_selected_schedule()
        if not selected:
            QMessageBox.warning(self, "提示", "请先选择一条排班记录")
            return
        
        reply = QMessageBox.question(self, "确认重置", 
                                   f"确定要重置 {selected['volunteer_name']} 的签到状态吗？\n"
                                   "这将清除签到和签退时间。",
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.No:
            return
        
        schedule_id = selected['schedule_id']
        
        conn = get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('DELETE FROM checkins WHERE schedule_id = ?', (schedule_id,))
            cursor.execute("UPDATE schedules SET status = 'scheduled' WHERE id = ?", (schedule_id,))
            
            conn.commit()
            QMessageBox.information(self, "成功", "状态已重置为待签到")
            self.refresh_all()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "错误", f"操作失败：{str(e)}")
        finally:
            conn.close()
    
    def on_table_double_clicked(self, index):
        row = index.row()
        item = self.checkin_table.item(row, 0)
        if not item:
            return
        data = item.data(Qt.UserRole)
        status = data.get('status')
        
        if status == 'pending':
            self.do_checkin()
        elif status == 'checked_in':
            self.do_checkout()
        else:
            QMessageBox.information(self, "提示", 
                                  f"当前状态：{self.get_checkin_status_text(status)}\n"
                                  "请使用下方按钮进行操作")
    
    def update_statistics(self):
        date_str = self.selected_date.toString("yyyy-MM-dd")
        
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                COUNT(DISTINCT s.id) as total,
                SUM(CASE WHEN COALESCE(c.status, s.status) = 'pending' THEN 1 ELSE 0 END) as pending,
                SUM(CASE WHEN COALESCE(c.status, s.status) = 'checked_in' THEN 1 ELSE 0 END) as checked_in,
                SUM(CASE WHEN COALESCE(c.status, s.status) = 'completed' THEN 1 ELSE 0 END) as completed,
                SUM(CASE WHEN COALESCE(c.status, s.status) = 'no_show' THEN 1 ELSE 0 END) as no_show,
                AVG(c.actual_duration) as avg_duration
            FROM schedules s
            LEFT JOIN checkins c ON s.id = c.schedule_id
            WHERE s.schedule_date = ? AND s.status != 'cancelled'
        ''', (date_str,))
        
        stats = cursor.fetchone()
        conn.close()
        
        total = stats['total'] or 0
        pending = stats['pending'] or 0
        checked_in = stats['checked_in'] or 0
        completed = stats['completed'] or 0
        no_show = stats['no_show'] or 0
        avg_duration = stats['avg_duration'] or 0
        
        effective_total = total - no_show
        if effective_total > 0:
            rate = ((checked_in + completed) / effective_total) * 100
        else:
            rate = 0
        
        self.total_label.setText(str(total))
        self.pending_label.setText(str(pending))
        self.checked_in_label.setText(str(checked_in))
        self.completed_label.setText(str(completed))
        self.no_show_label.setText(str(no_show))
        self.rate_label.setText(f"{rate:.1f}%")
        self.avg_duration_label.setText(f"{avg_duration:.1f} h")
        
        if rate >= 90:
            self.rate_label.setStyleSheet("color: #4CAF50;")
        elif rate >= 70:
            self.rate_label.setStyleSheet("color: #FF9800;")
        else:
            self.rate_label.setStyleSheet("color: #f44336;")
    
    def refresh_all(self):
        self.load_checkin_data()
        self.update_statistics()


if __name__ == "__main__":
    init_database()
    app = QApplication(sys.argv)
    window = CheckinWindow()
    window.show()
    sys.exit(app.exec_())
