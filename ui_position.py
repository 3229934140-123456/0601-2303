import sys
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTableWidget, QTableWidgetItem, QDialog, QLineEdit,
                             QComboBox, QSpinBox, QMessageBox, QHeaderView, QGroupBox,
                             QTextEdit, QDateEdit, QFrame)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor, QFont
from database import get_connection, init_database
import os

POSITION_TYPES = ['讲解', '检票', '秩序维护', '活动协助']


class PositionDialog(QDialog):
    def __init__(self, parent=None, position_id=None):
        super().__init__(parent)
        self.position_id = position_id
        self.setWindowTitle('新增岗位' if position_id is None else '编辑岗位')
        self.resize(450, 400)
        self.skills = []
        self.init_ui()
        self.load_skills()
        if position_id:
            self.load_position_data()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)

        form_group = QGroupBox('岗位信息')
        form_layout = QVBoxLayout()
        form_layout.setSpacing(10)

        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel('岗位名称：'))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText('请输入岗位名称')
        name_layout.addWidget(self.name_edit)
        form_layout.addLayout(name_layout)

        type_layout = QHBoxLayout()
        type_layout.addWidget(QLabel('岗位类型：'))
        self.type_combo = QComboBox()
        self.type_combo.addItems(POSITION_TYPES)
        type_layout.addWidget(self.type_combo)
        form_layout.addLayout(type_layout)

        skill_layout = QHBoxLayout()
        skill_layout.addWidget(QLabel('所需技能：'))
        self.skill_combo = QComboBox()
        skill_layout.addWidget(self.skill_combo)
        form_layout.addLayout(skill_layout)

        num_layout = QHBoxLayout()
        num_layout.addWidget(QLabel('最少人数：'))
        self.min_spin = QSpinBox()
        self.min_spin.setRange(1, 50)
        self.min_spin.setValue(1)
        num_layout.addWidget(self.min_spin)
        num_layout.addSpacing(20)
        num_layout.addWidget(QLabel('最多人数：'))
        self.max_spin = QSpinBox()
        self.max_spin.setRange(1, 100)
        self.max_spin.setValue(5)
        num_layout.addWidget(self.max_spin)
        num_layout.addStretch()
        form_layout.addLayout(num_layout)

        status_layout = QHBoxLayout()
        status_layout.addWidget(QLabel('岗位状态：'))
        self.status_combo = QComboBox()
        self.status_combo.addItems(['激活', '停用'])
        status_layout.addWidget(self.status_combo)
        form_layout.addLayout(status_layout)

        desc_layout = QVBoxLayout()
        desc_layout.addWidget(QLabel('岗位描述：'))
        self.desc_edit = QTextEdit()
        self.desc_edit.setPlaceholderText('请输入岗位描述信息...')
        self.desc_edit.setMaximumHeight(80)
        desc_layout.addWidget(self.desc_edit)
        form_layout.addLayout(desc_layout)

        form_group.setLayout(form_layout)
        layout.addWidget(form_group)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.ok_btn = QPushButton('确定')
        self.ok_btn.setMinimumWidth(80)
        self.cancel_btn = QPushButton('取消')
        self.cancel_btn.setMinimumWidth(80)
        btn_layout.addWidget(self.ok_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

        self.setLayout(layout)

        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)

        self.min_spin.valueChanged.connect(self._adjust_max_min)

    def _adjust_max_min(self):
        if self.max_spin.value() < self.min_spin.value():
            self.max_spin.setValue(self.min_spin.value())

    def load_skills(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, name FROM skills ORDER BY id')
        self.skills = cursor.fetchall()
        conn.close()
        self.skill_combo.clear()
        self.skill_combo.addItem('无', None)
        for skill in self.skills:
            self.skill_combo.addItem(skill['name'], skill['id'])

    def load_position_data(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM positions WHERE id = ?', (self.position_id,))
        pos = cursor.fetchone()
        conn.close()
        if pos:
            self.name_edit.setText(pos['name'])
            idx = self.type_combo.findText(pos['type'])
            if idx >= 0:
                self.type_combo.setCurrentIndex(idx)
            skill_idx = self.skill_combo.findData(pos['required_skill_id'])
            if skill_idx >= 0:
                self.skill_combo.setCurrentIndex(skill_idx)
            self.min_spin.setValue(pos['min_volunteers'])
            self.max_spin.setValue(pos['max_volunteers'])
            status_idx = 0 if pos['status'] == 'active' else 1
            self.status_combo.setCurrentIndex(status_idx)
            if pos['description']:
                self.desc_edit.setPlainText(pos['description'])

    def get_data(self):
        return {
            'name': self.name_edit.text().strip(),
            'type': self.type_combo.currentText(),
            'required_skill_id': self.skill_combo.currentData(),
            'min_volunteers': self.min_spin.value(),
            'max_volunteers': self.max_spin.value(),
            'status': 'active' if self.status_combo.currentIndex() == 0 else 'inactive',
            'description': self.desc_edit.toPlainText().strip()
        }

    def accept(self):
        data = self.get_data()
        if not data['name']:
            QMessageBox.warning(self, '提示', '请输入岗位名称！')
            return
        if data['max_volunteers'] < data['min_volunteers']:
            QMessageBox.warning(self, '提示', '最多人数不能少于最少人数！')
            return
        super().accept()


class PositionWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('岗位需求管理')
        self.resize(1000, 600)
        self.current_date = QDate.currentDate()
        self.init_ui()
        self.load_data()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(10)

        top_layout = QHBoxLayout()
        title_label = QLabel('岗位需求管理')
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        top_layout.addWidget(title_label)
        top_layout.addStretch()

        date_layout = QHBoxLayout()
        date_layout.addWidget(QLabel('查询日期：'))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat('yyyy-MM-dd')
        self.date_edit.setDate(self.current_date)
        self.date_edit.dateChanged.connect(self.load_data)
        date_layout.addWidget(self.date_edit)
        date_layout.addSpacing(10)
        self.refresh_btn = QPushButton('刷新')
        self.refresh_btn.clicked.connect(self.load_data)
        date_layout.addWidget(self.refresh_btn)
        top_layout.addLayout(date_layout)

        main_layout.addLayout(top_layout)

        self.table = QTableWidget()
        headers = ['岗位名称', '类型', '所需技能', '最少人数', '最多人数',
                   '已排班', '缺口', '状态', '操作']
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)
        main_layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.add_btn = QPushButton('新增岗位')
        self.add_btn.setMinimumWidth(100)
        self.add_btn.clicked.connect(self.add_position)
        self.edit_btn = QPushButton('编辑岗位')
        self.edit_btn.setMinimumWidth(100)
        self.edit_btn.clicked.connect(self.edit_position)
        self.delete_btn = QPushButton('删除岗位')
        self.delete_btn.setMinimumWidth(100)
        self.delete_btn.clicked.connect(self.delete_position)
        self.toggle_btn = QPushButton('切换状态')
        self.toggle_btn.setMinimumWidth(100)
        self.toggle_btn.clicked.connect(self.toggle_status)
        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.edit_btn)
        btn_layout.addWidget(self.delete_btn)
        btn_layout.addWidget(self.toggle_btn)
        main_layout.addLayout(btn_layout)

        self.setLayout(main_layout)

    def load_data(self):
        self.table.setRowCount(0)
        target_date = self.date_edit.date().toString('yyyy-MM-dd')

        conn = get_connection()
        conn.create_function('DATE', 1, lambda x: x)
        cursor = conn.cursor()

        cursor.execute('''
            SELECT p.*, s.name as skill_name,
                   (SELECT COUNT(*) FROM schedules sch 
                    WHERE sch.position_id = p.id 
                    AND sch.schedule_date = ? 
                    AND sch.status != 'cancelled') as scheduled_count
            FROM positions p
            LEFT JOIN skills s ON p.required_skill_id = s.id
            ORDER BY p.id
        ''', (target_date,))

        positions = cursor.fetchall()
        conn.close()

        for row in positions:
            row_idx = self.table.rowCount()
            self.table.insertRow(row_idx)

            name_item = QTableWidgetItem(row['name'])
            name_item.setData(Qt.UserRole, row['id'])
            self.table.setItem(row_idx, 0, name_item)

            type_item = QTableWidgetItem(row['type'])
            self.table.setItem(row_idx, 1, type_item)

            skill_name = row['skill_name'] if row['skill_name'] else '无'
            skill_item = QTableWidgetItem(skill_name)
            self.table.setItem(row_idx, 2, skill_item)

            min_item = QTableWidgetItem(str(row['min_volunteers']))
            min_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row_idx, 3, min_item)

            max_item = QTableWidgetItem(str(row['max_volunteers']))
            max_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row_idx, 4, max_item)

            scheduled_count = row['scheduled_count']
            scheduled_item = QTableWidgetItem(str(scheduled_count))
            scheduled_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row_idx, 5, scheduled_item)

            gap = row['min_volunteers'] - scheduled_count
            if gap > 0:
                gap_item = QTableWidgetItem(str(gap))
                gap_item.setTextAlignment(Qt.AlignCenter)
                gap_item.setForeground(QColor(255, 0, 0))
            else:
                gap_item = QTableWidgetItem('0')
                gap_item.setTextAlignment(Qt.AlignCenter)
                gap_item.setForeground(QColor(0, 150, 0))
            self.table.setItem(row_idx, 6, gap_item)

            status_text = '激活' if row['status'] == 'active' else '停用'
            status_item = QTableWidgetItem(status_text)
            status_item.setTextAlignment(Qt.AlignCenter)
            if row['status'] == 'active':
                status_item.setForeground(QColor(0, 150, 0))
            else:
                status_item.setForeground(QColor(150, 150, 150))
            self.table.setItem(row_idx, 7, status_item)

            action_item = QTableWidgetItem('')
            self.table.setItem(row_idx, 8, action_item)

            if gap > 0 and row['status'] == 'active':
                for col in range(9):
                    item = self.table.item(row_idx, col)
                    if item:
                        item.setBackground(QColor(255, 240, 240))

    def get_selected_position_id(self):
        current_row = self.table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, '提示', '请先选择一个岗位！')
            return None
        item = self.table.item(current_row, 0)
        return item.data(Qt.UserRole) if item else None

    def add_position(self):
        dialog = PositionDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO positions (name, type, description, required_skill_id,
                                           min_volunteers, max_volunteers, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (data['name'], data['type'], data['description'],
                       data['required_skill_id'], data['min_volunteers'],
                       data['max_volunteers'], data['status']))
                conn.commit()
                QMessageBox.information(self, '成功', '岗位新增成功！')
            except Exception as e:
                conn.rollback()
                QMessageBox.warning(self, '错误', f'新增失败：{str(e)}')
            finally:
                conn.close()
            self.load_data()

    def edit_position(self):
        position_id = self.get_selected_position_id()
        if position_id is None:
            return
        dialog = PositionDialog(self, position_id)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    UPDATE positions SET name=?, type=?, description=?, required_skill_id=?,
                                        min_volunteers=?, max_volunteers=?, status=?
                    WHERE id=?
                ''', (data['name'], data['type'], data['description'],
                       data['required_skill_id'], data['min_volunteers'],
                       data['max_volunteers'], data['status'], position_id))
                conn.commit()
                QMessageBox.information(self, '成功', '岗位更新成功！')
            except Exception as e:
                conn.rollback()
                QMessageBox.warning(self, '错误', f'更新失败：{str(e)}')
            finally:
                conn.close()
            self.load_data()

    def delete_position(self):
        position_id = self.get_selected_position_id()
        if position_id is None:
            return
        reply = QMessageBox.question(self, '确认删除', '确定要删除该岗位吗？\n删除后相关排班数据也将被删除！',
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('DELETE FROM positions WHERE id = ?', (position_id,))
                conn.commit()
                QMessageBox.information(self, '成功', '岗位删除成功！')
            except Exception as e:
                conn.rollback()
                QMessageBox.warning(self, '错误', f'删除失败：{str(e)}')
            finally:
                conn.close()
            self.load_data()

    def toggle_status(self):
        position_id = self.get_selected_position_id()
        if position_id is None:
            return

        current_row = self.table.currentRow()
        current_status_item = self.table.item(current_row, 7).text()
        new_status = 'inactive' if current_status_item == '激活' else 'active'
        new_status_text = '停用' if current_status_item == '激活' else '激活'

        reply = QMessageBox.question(self, '确认操作', f'确定要将该岗位状态切换为【{new_status_text}】吗？',
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('UPDATE positions SET status = ? WHERE id = ?',
                               (new_status, position_id))
                conn.commit()
                QMessageBox.information(self, '成功', f'状态已切换为【{new_status_text}】！')
            except Exception as e:
                conn.rollback()
                QMessageBox.warning(self, '错误', f'操作失败：{str(e)}')
            finally:
                conn.close()
            self.load_data()


if __name__ == '__main__':
    if not os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'volunteer_scheduler.db')):
        init_database()
    app = QApplication(sys.argv)
    window = PositionWindow()
    window.show()
    sys.exit(app.exec_())
