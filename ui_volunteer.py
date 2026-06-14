import sys
from datetime import datetime
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QFormLayout, QLineEdit, QComboBox, QDateEdit, QPushButton, QLabel,
    QDialog, QDialogButtonBox, QMessageBox, QHeaderView, QGroupBox,
    QTextEdit, QListWidget, QListWidgetItem, QSpinBox, QTimeEdit,
    QSplitter, QHBoxLayout, QCheckBox
)
from PyQt5.QtCore import Qt, QDate, QTime
from PyQt5.QtGui import QIcon
from database import get_connection, calculate_service_hours


WEEKDAYS = ['星期一', '星期二', '星期三', '星期四', '星期五', '星期六', '星期日']
PROFICIENCIES = [('beginner', '初级'), ('intermediate', '中级'), ('advanced', '高级')]
STATUS_MAP = {'active': '在职', 'inactive': '离职', 'suspended': '暂停'}
GENDER_MAP = {'male': '男', 'female': '女', 'other': '其他'}


class VolunteerDialog(QDialog):
    def __init__(self, parent=None, volunteer_id=None):
        super().__init__(parent)
        self.volunteer_id = volunteer_id
        self.setWindowTitle('志愿者信息' if volunteer_id else '新增志愿者')
        self.resize(450, 500)
        self.init_ui()
        if volunteer_id:
            self.load_volunteer_data()

    def init_ui(self):
        layout = QFormLayout()

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText('请输入姓名')
        layout.addRow('姓名：', self.name_edit)

        self.gender_combo = QComboBox()
        self.gender_combo.addItem('男', 'male')
        self.gender_combo.addItem('女', 'female')
        self.gender_combo.addItem('其他', 'other')
        layout.addRow('性别：', self.gender_combo)

        self.phone_edit = QLineEdit()
        self.phone_edit.setPlaceholderText('请输入联系电话')
        layout.addRow('电话：', self.phone_edit)

        self.email_edit = QLineEdit()
        self.email_edit.setPlaceholderText('请输入邮箱地址')
        layout.addRow('邮箱：', self.email_edit)

        self.id_card_edit = QLineEdit()
        self.id_card_edit.setPlaceholderText('请输入身份证号')
        layout.addRow('身份证号：', self.id_card_edit)

        self.join_date_edit = QDateEdit()
        self.join_date_edit.setCalendarPopup(True)
        self.join_date_edit.setDisplayFormat('yyyy-MM-dd')
        self.join_date_edit.setDate(QDate.currentDate())
        layout.addRow('加入日期：', self.join_date_edit)

        self.status_combo = QComboBox()
        self.status_combo.addItem('在职', 'active')
        self.status_combo.addItem('离职', 'inactive')
        self.status_combo.addItem('暂停', 'suspended')
        layout.addRow('状态：', self.status_combo)

        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText('备注信息')
        self.notes_edit.setFixedHeight(80)
        layout.addRow('备注：', self.notes_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.setLayout(layout)

    def load_volunteer_data(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM volunteers WHERE id = ?', (self.volunteer_id,))
        vol = cursor.fetchone()
        conn.close()

        if vol:
            self.name_edit.setText(vol['name'] or '')
            gender_idx = self.gender_combo.findData(vol['gender'])
            if gender_idx >= 0:
                self.gender_combo.setCurrentIndex(gender_idx)
            self.phone_edit.setText(vol['phone'] or '')
            self.email_edit.setText(vol['email'] or '')
            self.id_card_edit.setText(vol['id_card'] or '')
            if vol['join_date']:
                self.join_date_edit.setDate(QDate.fromString(vol['join_date'], 'yyyy-MM-dd'))
            status_idx = self.status_combo.findData(vol['status'])
            if status_idx >= 0:
                self.status_combo.setCurrentIndex(status_idx)
            self.notes_edit.setPlainText(vol['notes'] or '')

    def get_data(self):
        return {
            'name': self.name_edit.text().strip(),
            'gender': self.gender_combo.currentData(),
            'phone': self.phone_edit.text().strip(),
            'email': self.email_edit.text().strip(),
            'id_card': self.id_card_edit.text().strip(),
            'join_date': self.join_date_edit.date().toString('yyyy-MM-dd'),
            'status': self.status_combo.currentData(),
            'notes': self.notes_edit.toPlainText().strip()
        }

    def accept(self):
        data = self.get_data()
        if not data['name']:
            QMessageBox.warning(self, '提示', '请输入姓名')
            return
        if not data['phone']:
            QMessageBox.warning(self, '提示', '请输入联系电话')
            return
        super().accept()


class SkillDialog(QDialog):
    def __init__(self, parent=None, volunteer_id=None):
        super().__init__(parent)
        self.volunteer_id = volunteer_id
        self.setWindowTitle('技能管理')
        self.resize(500, 450)
        self.init_ui()
        self.load_data()

    def init_ui(self):
        layout = QVBoxLayout()

        info_label = QLabel('为志愿者设置技能及熟练程度：')
        layout.addWidget(info_label)

        self.skill_list = QListWidget()
        layout.addWidget(self.skill_list)

        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton('添加技能')
        self.add_btn.clicked.connect(self.add_skill)
        self.remove_btn = QPushButton('删除技能')
        self.remove_btn.clicked.connect(self.remove_skill)
        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.remove_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.save_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.setLayout(layout)

    def load_data(self):
        self.skill_list.clear()
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT vs.id, s.id as skill_id, s.name, s.category, vs.proficiency
            FROM volunteer_skills vs
            JOIN skills s ON vs.skill_id = s.id
            WHERE vs.volunteer_id = ?
            ORDER BY s.category, s.name
        ''', (self.volunteer_id,))
        volunteer_skills = cursor.fetchall()

        for vs in volunteer_skills:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, {
                'id': vs['id'],
                'skill_id': vs['skill_id'],
                'name': vs['name'],
                'category': vs['category'],
                'proficiency': vs['proficiency']
            })

            widget = QWidget()
            h_layout = QHBoxLayout(widget)
            h_layout.setContentsMargins(5, 2, 5, 2)

            label = QLabel(f"[{vs['category']}] {vs['name']}")
            h_layout.addWidget(label)
            h_layout.addStretch()

            prof_combo = QComboBox()
            for val, text in PROFICIENCIES:
                prof_combo.addItem(text, val)
            prof_idx = prof_combo.findData(vs['proficiency'])
            if prof_idx >= 0:
                prof_combo.setCurrentIndex(prof_idx)
            prof_combo.currentIndexChanged.connect(lambda idx, item=item, combo=prof_combo: 
                self.update_proficiency(item, combo))
            h_layout.addWidget(prof_combo)

            item.setSizeHint(widget.sizeHint())
            self.skill_list.addItem(item)
            self.skill_list.setItemWidget(item, widget)

        conn.close()

    def update_proficiency(self, item, combo):
        data = item.data(Qt.UserRole)
        data['proficiency'] = combo.currentData()
        item.setData(Qt.UserRole, data)

    def add_skill(self):
        dialog = AddSkillDialog(self, self.volunteer_id)
        if dialog.exec_() == QDialog.Accepted:
            self.load_data()

    def remove_skill(self):
        current_item = self.skill_list.currentItem()
        if not current_item:
            QMessageBox.warning(self, '提示', '请选择要删除的技能')
            return

        data = current_item.data(Qt.UserRole)
        reply = QMessageBox.question(self, '确认', f'确定要删除技能「{data["name"]}」吗？')
        if reply == QMessageBox.Yes:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('DELETE FROM volunteer_skills WHERE id = ?', (data['id'],))
                conn.commit()
                self.load_data()
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除失败：{str(e)}')
            finally:
                conn.close()

    def save_and_accept(self):
        conn = get_connection()
        cursor = conn.cursor()
        try:
            for i in range(self.skill_list.count()):
                item = self.skill_list.item(i)
                data = item.data(Qt.UserRole)
                cursor.execute('''
                    UPDATE volunteer_skills SET proficiency = ? WHERE id = ?
                ''', (data['proficiency'], data['id']))
            conn.commit()
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, '错误', f'保存失败：{str(e)}')
        finally:
            conn.close()


class AddSkillDialog(QDialog):
    def __init__(self, parent=None, volunteer_id=None):
        super().__init__(parent)
        self.volunteer_id = volunteer_id
        self.setWindowTitle('添加技能')
        self.resize(350, 200)
        self.init_ui()
        self.load_available_skills()

    def init_ui(self):
        layout = QFormLayout()

        self.skill_combo = QComboBox()
        layout.addRow('选择技能：', self.skill_combo)

        self.prof_combo = QComboBox()
        for val, text in PROFICIENCIES:
            self.prof_combo.addItem(text, val)
        self.prof_combo.setCurrentIndex(1)
        layout.addRow('熟练程度：', self.prof_combo)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.add_skill)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.setLayout(layout)

    def load_available_skills(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT s.id, s.name, s.category FROM skills s
            WHERE s.id NOT IN (
                SELECT skill_id FROM volunteer_skills WHERE volunteer_id = ?
            )
            ORDER BY s.category, s.name
        ''', (self.volunteer_id,))
        skills = cursor.fetchall()
        conn.close()

        if not skills:
            QMessageBox.information(self, '提示', '没有可添加的技能')
            self.reject()
            return

        for s in skills:
            self.skill_combo.addItem(f"[{s['category']}] {s['name']}", s['id'])

    def add_skill(self):
        skill_id = self.skill_combo.currentData()
        proficiency = self.prof_combo.currentData()

        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO volunteer_skills (volunteer_id, skill_id, proficiency)
                VALUES (?, ?, ?)
            ''', (self.volunteer_id, skill_id, proficiency))
            conn.commit()
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, '错误', f'添加失败：{str(e)}')
        finally:
            conn.close()


class TimeSlotDialog(QDialog):
    def __init__(self, parent=None, volunteer_id=None):
        super().__init__(parent)
        self.volunteer_id = volunteer_id
        self.setWindowTitle('可服务时段管理')
        self.resize(550, 450)
        self.init_ui()
        self.load_data()

    def init_ui(self):
        layout = QVBoxLayout()

        info_label = QLabel('设置志愿者每周可服务的时间段：')
        layout.addWidget(info_label)

        self.time_table = QTableWidget(0, 4)
        self.time_table.setHorizontalHeaderLabels(['星期', '开始时间', '结束时间', '操作'])
        self.time_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.time_table.verticalHeader().setVisible(False)
        self.time_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.time_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.time_table)

        add_group = QGroupBox('添加时段')
        add_layout = QFormLayout()

        self.day_combo = QComboBox()
        for i, day in enumerate(WEEKDAYS):
            self.day_combo.addItem(day, i + 1)
        add_layout.addRow('星期：', self.day_combo)

        time_row = QHBoxLayout()
        self.start_time = QTimeEdit()
        self.start_time.setDisplayFormat('HH:mm')
        self.start_time.setTime(QTime(9, 0))
        self.end_time = QTimeEdit()
        self.end_time.setDisplayFormat('HH:mm')
        self.end_time.setTime(QTime(12, 0))
        time_row.addWidget(QLabel('从：'))
        time_row.addWidget(self.start_time)
        time_row.addWidget(QLabel('到：'))
        time_row.addWidget(self.end_time)
        add_layout.addRow('时间：', time_row)

        self.add_btn = QPushButton('添加')
        self.add_btn.clicked.connect(self.add_time_slot)
        add_layout.addRow('', self.add_btn)

        add_group.setLayout(add_layout)
        layout.addWidget(add_group)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.accept)
        layout.addWidget(buttons)

        self.setLayout(layout)

    def load_data(self):
        self.time_table.setRowCount(0)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, day_of_week, start_time, end_time
            FROM available_times
            WHERE volunteer_id = ?
            ORDER BY day_of_week, start_time
        ''', (self.volunteer_id,))
        slots = cursor.fetchall()
        conn.close()

        for slot in slots:
            row = self.time_table.rowCount()
            self.time_table.insertRow(row)

            day_item = QTableWidgetItem(WEEKDAYS[slot['day_of_week'] - 1])
            day_item.setData(Qt.UserRole, slot['id'])
            self.time_table.setItem(row, 0, day_item)
            self.time_table.setItem(row, 1, QTableWidgetItem(slot['start_time']))
            self.time_table.setItem(row, 2, QTableWidgetItem(slot['end_time']))

            delete_btn = QPushButton('删除')
            delete_btn.clicked.connect(lambda _, s=slot: self.delete_time_slot(s['id']))
            self.time_table.setCellWidget(row, 3, delete_btn)

    def add_time_slot(self):
        day = self.day_combo.currentData()
        start = self.start_time.time().toString('HH:mm')
        end = self.end_time.time().toString('HH:mm')

        if self.start_time.time() >= self.end_time.time():
            QMessageBox.warning(self, '提示', '开始时间必须早于结束时间')
            return

        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO available_times (volunteer_id, day_of_week, start_time, end_time)
                VALUES (?, ?, ?, ?)
            ''', (self.volunteer_id, day, start, end))
            conn.commit()
            self.load_data()
        except Exception as e:
            QMessageBox.critical(self, '错误', f'添加失败：{str(e)}')
        finally:
            conn.close()

    def delete_time_slot(self, slot_id):
        reply = QMessageBox.question(self, '确认', '确定要删除该时段吗？')
        if reply == QMessageBox.Yes:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('DELETE FROM available_times WHERE id = ?', (slot_id,))
                conn.commit()
                self.load_data()
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除失败：{str(e)}')
            finally:
                conn.close()


class VolunteerWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.current_volunteer_id = None
        self.init_ui()
        self.load_volunteers()

    def init_ui(self):
        self.setWindowTitle('志愿者档案管理')
        self.resize(1200, 700)

        main_layout = QHBoxLayout(self)
        splitter = QSplitter(Qt.Horizontal)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)

        search_group = QGroupBox('搜索筛选')
        search_layout = QHBoxLayout()

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText('输入姓名、电话搜索...')
        self.search_edit.textChanged.connect(self.filter_volunteers)
        search_layout.addWidget(self.search_edit)

        self.status_filter = QComboBox()
        self.status_filter.addItem('全部状态', 'all')
        for val, text in STATUS_MAP.items():
            self.status_filter.addItem(text, val)
        self.status_filter.currentIndexChanged.connect(self.filter_volunteers)
        search_layout.addWidget(self.status_filter)

        search_group.setLayout(search_layout)
        left_layout.addWidget(search_group)

        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton('新增')
        self.add_btn.clicked.connect(self.add_volunteer)
        self.edit_btn = QPushButton('编辑')
        self.edit_btn.clicked.connect(self.edit_volunteer)
        self.delete_btn = QPushButton('删除')
        self.delete_btn.clicked.connect(self.delete_volunteer)
        self.refresh_btn = QPushButton('刷新')
        self.refresh_btn.clicked.connect(self.load_volunteers)
        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.edit_btn)
        btn_layout.addWidget(self.delete_btn)
        btn_layout.addWidget(self.refresh_btn)
        left_layout.addLayout(btn_layout)

        self.volunteer_table = QTableWidget(0, 6)
        self.volunteer_table.setHorizontalHeaderLabels([
            '姓名', '性别', '电话', '邮箱', '加入日期', '状态'
        ])
        self.volunteer_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.volunteer_table.verticalHeader().setVisible(False)
        self.volunteer_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.volunteer_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.volunteer_table.setSelectionMode(QTableWidget.SingleSelection)
        self.volunteer_table.itemSelectionChanged.connect(self.on_volunteer_selected)
        left_layout.addWidget(self.volunteer_table)

        splitter.addWidget(left_widget)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)

        detail_group = QGroupBox('志愿者详情')
        detail_layout = QFormLayout()

        self.detail_name = QLabel('-')
        self.detail_gender = QLabel('-')
        self.detail_phone = QLabel('-')
        self.detail_email = QLabel('-')
        self.detail_id_card = QLabel('-')
        self.detail_join_date = QLabel('-')
        self.detail_status = QLabel('-')
        self.detail_hours = QLabel('-')

        detail_layout.addRow('姓名：', self.detail_name)
        detail_layout.addRow('性别：', self.detail_gender)
        detail_layout.addRow('电话：', self.detail_phone)
        detail_layout.addRow('邮箱：', self.detail_email)
        detail_layout.addRow('身份证号：', self.detail_id_card)
        detail_layout.addRow('加入日期：', self.detail_join_date)
        detail_layout.addRow('状态：', self.detail_status)
        detail_layout.addRow('累计服务时长：', self.detail_hours)

        self.detail_notes = QTextEdit()
        self.detail_notes.setReadOnly(True)
        self.detail_notes.setFixedHeight(60)
        detail_layout.addRow('备注：', self.detail_notes)

        detail_group.setLayout(detail_layout)
        right_layout.addWidget(detail_group)

        skill_group = QGroupBox('技能')
        skill_layout = QVBoxLayout()
        self.skill_list = QListWidget()
        skill_layout.addWidget(self.skill_list)

        skill_btn_layout = QHBoxLayout()
        self.manage_skill_btn = QPushButton('管理技能')
        self.manage_skill_btn.clicked.connect(self.manage_skills)
        skill_btn_layout.addWidget(self.manage_skill_btn)
        skill_btn_layout.addStretch()
        skill_layout.addLayout(skill_btn_layout)

        skill_group.setLayout(skill_layout)
        right_layout.addWidget(skill_group)

        time_group = QGroupBox('可服务时段')
        time_layout = QVBoxLayout()
        self.time_list = QListWidget()
        time_layout.addWidget(self.time_list)

        time_btn_layout = QHBoxLayout()
        self.manage_time_btn = QPushButton('管理时段')
        self.manage_time_btn.clicked.connect(self.manage_time_slots)
        time_btn_layout.addWidget(self.manage_time_btn)
        time_btn_layout.addStretch()
        time_layout.addLayout(time_btn_layout)

        time_group.setLayout(time_layout)
        right_layout.addWidget(time_group)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        main_layout.addWidget(splitter)

    def load_volunteers(self):
        self.volunteer_table.setRowCount(0)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, name, gender, phone, email, join_date, status
            FROM volunteers
            ORDER BY join_date DESC, id DESC
        ''')
        volunteers = cursor.fetchall()
        conn.close()

        for vol in volunteers:
            row = self.volunteer_table.rowCount()
            self.volunteer_table.insertRow(row)

            id_item = QTableWidgetItem(vol['name'])
            id_item.setData(Qt.UserRole, vol['id'])
            self.volunteer_table.setItem(row, 0, id_item)
            self.volunteer_table.setItem(row, 1, QTableWidgetItem(GENDER_MAP.get(vol['gender'], vol['gender'] or '-')))
            self.volunteer_table.setItem(row, 2, QTableWidgetItem(vol['phone'] or '-'))
            self.volunteer_table.setItem(row, 3, QTableWidgetItem(vol['email'] or '-'))
            self.volunteer_table.setItem(row, 4, QTableWidgetItem(vol['join_date'] or '-'))
            self.volunteer_table.setItem(row, 5, QTableWidgetItem(STATUS_MAP.get(vol['status'], vol['status'] or '-')))

        self.update_buttons()
        self.search_edit.clear()
        self.status_filter.setCurrentIndex(0)

    def filter_volunteers(self):
        keyword = self.search_edit.text().strip().lower()
        status_filter = self.status_filter.currentData()

        for row in range(self.volunteer_table.rowCount()):
            match = True
            if keyword:
                name = self.volunteer_table.item(row, 0).text().lower()
                phone = self.volunteer_table.item(row, 2).text().lower()
                if keyword not in name and keyword not in phone:
                    match = False
            if status_filter != 'all':
                status_item = self.volunteer_table.item(row, 5)
                if status_item:
                    status_val = None
                    for k, v in STATUS_MAP.items():
                        if v == status_item.text():
                            status_val = k
                            break
                    if status_val != status_filter:
                        match = False

            self.volunteer_table.setRowHidden(row, not match)

    def on_volunteer_selected(self):
        current_row = self.volunteer_table.currentRow()
        if current_row < 0:
            self.current_volunteer_id = None
            self.clear_detail()
            self.update_buttons()
            return

        item = self.volunteer_table.item(current_row, 0)
        self.current_volunteer_id = item.data(Qt.UserRole)
        self.load_volunteer_detail()
        self.update_buttons()

    def load_volunteer_detail(self):
        if not self.current_volunteer_id:
            return

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('SELECT * FROM volunteers WHERE id = ?', (self.current_volunteer_id,))
        vol = cursor.fetchone()

        if vol:
            self.detail_name.setText(vol['name'] or '-')
            self.detail_gender.setText(GENDER_MAP.get(vol['gender'], vol['gender'] or '-'))
            self.detail_phone.setText(vol['phone'] or '-')
            self.detail_email.setText(vol['email'] or '-')
            self.detail_id_card.setText(vol['id_card'] or '-')
            self.detail_join_date.setText(vol['join_date'] or '-')
            self.detail_status.setText(STATUS_MAP.get(vol['status'], vol['status'] or '-'))
            self.detail_notes.setPlainText(vol['notes'] or '-')

            hours = calculate_service_hours(self.current_volunteer_id)
            self.detail_hours.setText(f'{hours:.1f} 小时')

        self.skill_list.clear()
        cursor.execute('''
            SELECT s.name, s.category, vs.proficiency
            FROM volunteer_skills vs
            JOIN skills s ON vs.skill_id = s.id
            WHERE vs.volunteer_id = ?
            ORDER BY s.category, s.name
        ''', (self.current_volunteer_id,))
        skills = cursor.fetchall()
        for s in skills:
            prof_text = dict(PROFICIENCIES).get(s['proficiency'], s['proficiency'])
            self.skill_list.addItem(f"[{s['category']}] {s['name']} - {prof_text}")

        if not skills:
            self.skill_list.addItem('暂无技能')

        self.time_list.clear()
        cursor.execute('''
            SELECT day_of_week, start_time, end_time
            FROM available_times
            WHERE volunteer_id = ?
            ORDER BY day_of_week, start_time
        ''', (self.current_volunteer_id,))
        slots = cursor.fetchall()
        for slot in slots:
            self.time_list.addItem(
                f"{WEEKDAYS[slot['day_of_week'] - 1]} {slot['start_time']} - {slot['end_time']}"
            )

        if not slots:
            self.time_list.addItem('暂无可服务时段')

        conn.close()

    def clear_detail(self):
        self.detail_name.setText('-')
        self.detail_gender.setText('-')
        self.detail_phone.setText('-')
        self.detail_email.setText('-')
        self.detail_id_card.setText('-')
        self.detail_join_date.setText('-')
        self.detail_status.setText('-')
        self.detail_hours.setText('-')
        self.detail_notes.setPlainText('')
        self.skill_list.clear()
        self.time_list.clear()

    def update_buttons(self):
        has_selection = self.current_volunteer_id is not None
        self.edit_btn.setEnabled(has_selection)
        self.delete_btn.setEnabled(has_selection)
        self.manage_skill_btn.setEnabled(has_selection)
        self.manage_time_btn.setEnabled(has_selection)

    def add_volunteer(self):
        dialog = VolunteerDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO volunteers (name, gender, phone, email, id_card, join_date, status, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (data['name'], data['gender'], data['phone'], data['email'],
                      data['id_card'], data['join_date'], data['status'], data['notes']))
                conn.commit()
                self.load_volunteers()
                QMessageBox.information(self, '成功', '志愿者添加成功')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'添加失败：{str(e)}')
            finally:
                conn.close()

    def edit_volunteer(self):
        if not self.current_volunteer_id:
            return
        dialog = VolunteerDialog(self, self.current_volunteer_id)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    UPDATE volunteers SET name=?, gender=?, phone=?, email=?, 
                    id_card=?, join_date=?, status=?, notes=? WHERE id=?
                ''', (data['name'], data['gender'], data['phone'], data['email'],
                      data['id_card'], data['join_date'], data['status'], data['notes'],
                      self.current_volunteer_id))
                conn.commit()
                self.load_volunteers()
                self.select_volunteer_by_id(self.current_volunteer_id)
                QMessageBox.information(self, '成功', '志愿者信息更新成功')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'更新失败：{str(e)}')
            finally:
                conn.close()

    def delete_volunteer(self):
        if not self.current_volunteer_id:
            return
        reply = QMessageBox.question(self, '确认', '确定要删除该志愿者吗？\n删除后相关数据将无法恢复。')
        if reply == QMessageBox.Yes:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('DELETE FROM volunteers WHERE id = ?', (self.current_volunteer_id,))
                conn.commit()
                self.current_volunteer_id = None
                self.load_volunteers()
                self.clear_detail()
                QMessageBox.information(self, '成功', '志愿者删除成功')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除失败：{str(e)}')
            finally:
                conn.close()

    def select_volunteer_by_id(self, volunteer_id):
        for row in range(self.volunteer_table.rowCount()):
            item = self.volunteer_table.item(row, 0)
            if item and item.data(Qt.UserRole) == volunteer_id:
                self.volunteer_table.selectRow(row)
                return

    def manage_skills(self):
        if not self.current_volunteer_id:
            return
        dialog = SkillDialog(self, self.current_volunteer_id)
        if dialog.exec_() == QDialog.Accepted:
            self.load_volunteer_detail()

    def manage_time_slots(self):
        if not self.current_volunteer_id:
            return
        dialog = TimeSlotDialog(self, self.current_volunteer_id)
        dialog.exec_()
        self.load_volunteer_detail()


if __name__ == '__main__':
    from PyQt5.QtWidgets import QApplication
    from database import init_database

    init_database()
    app = QApplication(sys.argv)
    window = VolunteerWindow()
    window.show()
    sys.exit(app.exec_())
