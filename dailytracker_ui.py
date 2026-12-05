import sys
import csv
from datetime import timedelta
from PyQt5.QtWidgets import (QApplication,QWidget,QHBoxLayout,QFrame,QStackedWidget,
                             QVBoxLayout,QLabel,QListWidget,QPushButton,
                             QLineEdit,QCalendarWidget,QGridLayout,QToolButton,
                             QProgressBar,QTextEdit,QTableWidget,QHeaderView,QFileDialog,
                             QTableWidgetItem,QCheckBox,QListWidgetItem,QInputDialog,QMessageBox,
                             QComboBox,QToolTip,QScrollArea)
from PyQt5.QtGui import QIcon,QTextCharFormat,QColor,QPainter,QPen
from PyQt5.QtCore import Qt,QSize,QDate,QEvent,QTimer,QTime,QPropertyAnimation,QRect,QEasingCurve,QRectF,QPointF
from workers import(DBConnectWorker,addHabitWorker,getHabitWorker,
                    deleteHabitWorker,saveNoteWorker,getNoteWorker,
                    markCompleteWorker,getCompletionsWorker,getCompleteDaysWorker,
                    updateOrderWorker,updateHabitWorker,getLogsWorker,
                    StreakPageWorker,WarmupWorker,StatsPageWorker)
from themes import get_dark_stylesheet,get_light_stylesheet,DARK,LIGHT
from backend import Database
import os
import calendar
import datetime as dt
BASE_DIR=getattr(sys,"_MEIPASS",os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE_DIR)
class RoundedBar(QWidget):
    def __init__(self, value, maximum, fill="#3B82F6", track="#363636"):
        super().__init__()
        self.value, self.maximum = value, max(maximum, 1)
        self.fill, self.track = QColor(fill), QColor(track)
        self.setFixedHeight(14)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        w, h = self.width(), self.height()
        p.setBrush(self.track)
        p.drawRoundedRect(QRectF(0, 0, w, h), h/2, h/2)
        p.setBrush(self.fill)
        p.drawRoundedRect(QRectF(0, 0, max(w*self.value/self.maximum, h), h), h/2, h/2)
class HeatmapCalendar(QWidget):
    """Month grid of rounded squares, coloured by each day's completion rate."""
    DAYS=("Mon","Tue","Wed","Thu","Fri","Sat","Sun")
    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setMinimumHeight(230)
        self.ym=None
        self.cells=[]
        self.pal=None
        self.today=None
        self._rects=[]
    def setData(self,ym,cells,pal,today):
        self.ym,self.cells,self.pal,self.today=ym,cells,pal,today
        self.update()
    def _color(self,cell):
        if cell is None:                                  # no data: future day or before the first habit
            c=QColor(self.pal["HOVER"])
            c.setAlpha(110)
            return c
        pct=cell[0]*100/cell[1]
        key="HEAT_HIGH" if pct>=80 else "HEAT_MID" if pct>=50 else "HEAT_LOW"
        return QColor(self.pal[key])
    def paintEvent(self,e):
        if not self.ym or not self.pal:
            return
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height()
        head,foot,gap=22,26,6
        offset=dt.date(self.ym[0],self.ym[1],1).weekday()
        rows=(offset+len(self.cells)+6)//7
        cell=min((w-gap*6)/7,(h-head-foot-gap*(rows-1))/rows)
        cell=max(cell,10)
        x0=(w-(cell*7+gap*6))/2
        font=p.font()
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor(self.pal["TEXT2"]))
        for i,name in enumerate(self.DAYS):
            p.drawText(QRectF(x0+i*(cell+gap),0,cell,head),Qt.AlignCenter,name)
        self._rects=[]
        for i,c in enumerate(self.cells):
            idx=offset+i
            r=QRectF(x0+(idx%7)*(cell+gap),head+(idx//7)*(cell+gap),cell,cell)
            self._rects.append((r,i+1,c))
            p.setPen(Qt.NoPen)
            p.setBrush(self._color(c))
            p.drawRoundedRect(r,cell*0.22,cell*0.22)
            if self.today==dt.date(self.ym[0],self.ym[1],i+1):          # ring around today
                p.setPen(QPen(QColor(self.pal["BLUE"]),2))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r.adjusted(-1,-1,1,1),cell*0.26,cell*0.26)
        items=(("Low",self._color((1,4))),("Good",self._color((3,4))),("Excellent",self._color((1,1))))
        fm=p.fontMetrics()
        widths=[16+fm.horizontalAdvance(t) for t,_ in items]
        x=(w-(sum(widths)+18*(len(items)-1)))/2
        y=h-foot/2
        for (t,col),wd in zip(items,widths):
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawEllipse(QPointF(x+5,y),5,5)
            p.setPen(QColor(self.pal["TEXT2"]))
            p.drawText(QRectF(x+16,y-9,wd,18),Qt.AlignLeft|Qt.AlignVCenter,t)
            x+=wd+18
    def mouseMoveEvent(self,e):
        pos=QPointF(e.pos())
        for r,day,c in self._rects:
            if r.contains(pos):
                name=calendar.month_abbr[self.ym[1]]
                if c is None:
                    tip=f"{day} {name}: no data"
                else:
                    tip=f"{day} {name}: {round(c[0]*100/c[1])}%  ({c[0]}/{c[1]} habits)"
                QToolTip.showText(e.globalPos(),tip,self)
                return
        QToolTip.hideText()
    def leaveEvent(self,e):
        QToolTip.hideText()
class DailyTracker(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Daily Tracker")
        self.resize(1500, 900)
        self.setWindowIcon(QIcon("./icons/tracker.png"))
        self.db=Database()
        self.month_completions:set={}
        self.db_ready=False
        self.is_dark_theme=True
        self.streak_dirty=True
        self.sp_dirty=True
        self.sp_result=None
        self.sp_year=QDate.currentDate().year()
        self.streak_result=None
        self.cal_month=(QDate.currentDate().year(),QDate.currentDate().month())
        self.sp_month=(QDate.currentDate().year(),QDate.currentDate().month())
        self.completed_dates=[]
        self.last_day=QDate.currentDate()
        self.initUI()
        self.clock_timer=QTimer(self)
        self.clock_timer.timeout.connect(self.updateClock)
        self.clock_timer.start(1000)
        self.updateClock()
        self.styleCalendarHeader()
        self.dimAdjacentMonths()
        self.DBThread=DBConnectWorker(self.db)
        self.DBThread.connected.connect(self.on_db_connected)
        self.DBThread.start()
        self.DBThread.finished.connect(self.DBThread.deleteLater) 
        QTimer.singleShot(300,self.startWarmup)
        QApplication.instance().installEventFilter(self)
    def eventFilter(self, object, event):
        if event.type() == QEvent.MouseButtonPress:
            clicked_Widget=QApplication.widgetAt(event.globalPos())
            if clicked_Widget is not None and self.habit_list.isAncestorOf(clicked_Widget):
                self.habit_list.clearSelection()
                self.habit_list.setCurrentItem(None)
            elif (clicked_Widget is self.delete_habit or 
            self.delete_habit.isAncestorOf(clicked_Widget)):
                pass 
            elif clicked_Widget is not self.habit_list:
                self.habit_list.clearSelection()
                self.habit_list.setCurrentItem(None)
        return super().eventFilter(object,event)
    def on_db_connected(self,success,error):
        if success:
            saved_theme=self.db.get_setting("theme","dark")
            self.is_dark_theme=(saved_theme=="dark")
            self.applyStyles()
            self.refreshIcon()
            self.updateThemeOptionStyles()
            if self.is_dark_theme:
                self.set_btn_icon(self.theme_btn,"./icons/sun.svg")
            else:
                self.set_btn_icon(self.theme_btn,"./icons/moon.svg")
            self.dimAdjacentMonths()
            self.styleCalendarHeader()
            self.habits_thread=getHabitWorker(self.db)
            self.habits_thread.fetched.connect(self.habitFetched)
            self.habits_thread.finished.connect(self.habits_thread.deleteLater)
            self.habits_thread.start()
        else:
            print(f"DB Failed Error: {error}")
            QMessageBox.critical(self,"Database error",f"Could not open the database:\n{error}")
    def loadNote(self):
        self.note_thread=getNoteWorker(self.db)
        self.note_thread.fetched.connect(self.noteFetched)
        self.note_thread.finished.connect(self.note_thread.deleteLater)
        self.note_thread.finished.connect(self.loadStreak)
        self.note_thread.start()
    def habitFetched(self,success,error,habitlist):
        if success:
            self.habit_list.clear()
            self.habits=habitlist
            for habit_id,habit,created_at in habitlist:
                item=QListWidgetItem(f"● {habit}")
                item.setData(Qt.UserRole,habit_id)
                self.habit_list.addItem(item)
            self.buildHabitTable()
            self.loadCompletions()
        else:
            print(f"Error couldn't Load Habits:{error}")
    def habitAdded(self,success,error,habit_id,habit_name):
        self.add_habit.setEnabled(True)
        if success:
            item=QListWidgetItem(f"● {habit_name}")
            item.setData(Qt.UserRole,habit_id)
            self.habit_list.addItem(item)
            self.habits.append((habit_id,habit_name,QDate.currentDate().toPyDate()))
            self.markDirty()
            self.buildHabitTable()
            self.loadCompletions()
            self.habit_name.clear()
        else:
            self.habit_error.setText(f"Error: {error}")
            self.habit_error.setVisible(True)
    def habitDeleted(self,success,error,habit_id):
        self.delete_habit.setEnabled(True)
        if success:
            for i in range(self.habit_list.count()):
                if self.habit_list.item(i).data(Qt.UserRole)==habit_id:
                    self.habit_list.takeItem(i)
                    break
            self.habit_list.clearSelection()
            self.habit_list.setCurrentItem(None)
            self.habits=[h for h in self.habits if h[0]!=habit_id]
            self.markDirty()
            self.buildHabitTable()
            self.loadCompletions()
        else:
            self.habit_error.setText(f"Error: {error}")
            self.habit_error.setVisible(True)
    def noteSaved(self,success,error):
        self.save_btn.setEnabled(True)
        if not success:
            print(f"Error saving note: {error}")
    def completionsFetched(self,success,error,rows):
        if not success:
            print(f"Error loading Completions:{error}")
            return
        habit_id_to_row={habit_id:row for row,(habit_id,_,_)in enumerate(self.habits)}
        self.month_completions:set={}
        for habit_id,log_date,completed in rows:
            if habit_id not in habit_id_to_row:
                continue
            row=habit_id_to_row[habit_id]
            col=log_date.day-1
            container=self.task_table.cellWidget(row,col)
            if container:
                chk_box=container.findChild(QCheckBox)
                if chk_box and completed:
                    chk_box.blockSignals(True)
                    chk_box.setChecked(True)
                    chk_box.blockSignals(False)
            if completed:
                self.month_completions.setdefault(log_date,set()).add(habit_id)
        self.updateStats()
    def styleCalendarHeader(self):
        weekDay_Format=QTextCharFormat()
        if self.is_dark_theme:
            weekDay_Format.setForeground(QColor("#FF8A3D"))
        else:
            weekDay_Format.setForeground(QColor("#D94B24"))
        for day in[Qt.Monday,Qt.Tuesday,Qt.Wednesday,Qt.Thursday,Qt.Friday]:
            self.calendar.setWeekdayTextFormat(day,weekDay_Format)
    def dimAdjacentMonths(self):
        current_month=self.calendar.monthShown()
        current_year=self.calendar.yearShown()
        dim_format=QTextCharFormat()
        dim_format.setForeground(QColor("#4A4A4A"))
        normal_format=QTextCharFormat()
        if self.is_dark_theme:
            normal_format.setForeground(QColor("#FF8A3D"))
        else:
            normal_format.setForeground(QColor("#D94B24"))
        first_of_month=QDate(current_year,current_month,1)
        grid_start=first_of_month.addDays(-(first_of_month.dayOfWeek()-1))
        for i in range(42):
            date=grid_start.addDays(i)
            if date.month()!=current_month:
                self.calendar.setDateTextFormat(date,dim_format)
            else:
                self.calendar.setDateTextFormat(date,normal_format)
    def initUI(self):
        vbox=QVBoxLayout()
        vbox.setContentsMargins(0,0,0,0)
        vbox.setSpacing(0)
        self.buildIconRail()
        self.buildNavOverlay()
        self.stack=QStackedWidget()
        self.homePage=QWidget()
        #main hbox for 3 frames
        self.hbox=QHBoxLayout()
        #creating frames
        self.left_frame=QFrame()
        self.central_frame=QFrame()
        self.right_frame=QFrame()
        #adding frames to hbox
        self.hbox.addWidget(self.left_frame,1)
        self.hbox.addWidget(self.central_frame,3)
        self.hbox.addWidget(self.right_frame,1)
        self.hbox.setSpacing(20)
        self.hbox.setContentsMargins(20,20,20,20)
        #building layouts and adding to respective frames
        self.buildLeftLayout()
        self.buildCentralLayout()
        self.buildRightLayout()
        self.homePage.setLayout(self.hbox)
        self.statPage=self.buildStatsPage()
        self.streakPage=self.buildStreakPage()
        self.settingPage=self.buildSettingPage()
        self.stack.addWidget(self.homePage)
        self.stack.addWidget(self.statPage)
        self.stack.addWidget(self.streakPage)
        self.stack.addWidget(self.settingPage)

        main_row=QHBoxLayout()
        main_row.setSpacing(0)
        main_row.setContentsMargins(0,0,0,0)
        main_row.addWidget(self.icon_rail)
        main_row.addWidget(self.stack,1)

        self.buildBottombar()

        vbox.addLayout(main_row,1)
        vbox.addWidget(self.bottom_bar)
        self.setLayout(vbox)
        #styling
        self.setObjectnames()
        self.applyStyles()
        self.updateThemeOptionStyles()
        self.refreshIcon()
        self.updateStats()
    def buildNavOverlay(self):
        self.nav_overlay=QFrame(self)
        self.nav_overlay.setObjectName("navOverlay")
        self.nav_overlay.setMouseTracking(True)
        self.nav_overlay.leaveEvent=lambda e: self.closeNavOverlay()
        overlay_layout=QVBoxLayout()
        overlay_layout.setContentsMargins(10,20,10,20)
        overlay_layout.setSpacing(10)
        overlay_layout.setAlignment(Qt.AlignTop)
        self.nav_home=self.buildNavButton("home.svg","Home")
        self.nav_stats=self.buildNavButton("bar.svg","Stats")
        self.nav_streak=self.buildNavButton("hot-icon.svg","Streak")
        self.nav_setting=self.buildNavButton("setting.svg","Settings")

        self.nav_home.clicked.connect(lambda:self.switchPage(0))
        self.nav_stats.clicked.connect(lambda:self.switchPage(1))
        self.nav_streak.clicked.connect(lambda:self.switchPage(2))
        self.nav_setting.clicked.connect(lambda:self.switchPage(3))

        overlay_layout.addWidget(self.nav_home)
        overlay_layout.addWidget(self.nav_stats)
        overlay_layout.addWidget(self.nav_streak)
        overlay_layout.addStretch()
        overlay_layout.addWidget(self.nav_setting)
        self.nav_overlay.setLayout(overlay_layout)
        self.nav_overlay.setGeometry(0,0,60,600)
        self.overlay_anim=QPropertyAnimation(self.nav_overlay,b"geometry")
        self.overlay_anim.setDuration(200)
        self.overlay_anim.setEasingCurve(QEasingCurve.OutCubic)
        self.overlay_anim.finished.connect(self.overlay_anim_finished)
    def openNavOverlay(self):
        self.nav_overlay.raise_()
        self.nav_overlay.show()
        start=self.nav_overlay.geometry()
        end=QRect(0,0,220,self.height()-self.bottom_bar.height())
        self.overlay_anim.stop()
        self.overlay_anim.setStartValue(start)
        self.overlay_anim.setEndValue(end)
        self.overlay_anim.start()
    def closeNavOverlay(self):
        start=self.nav_overlay.geometry()
        end=QRect(0,0,60,self.height()-self.bottom_bar.height())
        self.overlay_anim.stop()
        self.overlay_anim.setStartValue(start)
        self.overlay_anim.setEndValue(end)
        self.overlay_anim.start()
    def overlay_anim_finished(self):
        if self.nav_overlay.width()<=60:
            self.nav_overlay.hide()
    def markDirty(self):
        self.streak_dirty=True
        self.sp_dirty=True
    def switchPage(self,index):
        self.stack.setCurrentIndex(index)
        self.closeNavOverlay()
        if index==1 and self.sp_dirty and self.db_ready:
            self.sp_dirty=False
            self.loadStatsPageData()
        if index==2 and self.streak_dirty and self.db_ready:
            self.streak_dirty=False
            self.loadStreakPageData()
    def buildNavButton(self,icon_file,label_text):
        btn=QPushButton(f"   {label_text}")
        btn.setObjectName("navBtn")
        suffix="" if self.is_dark_theme else "L"
        name,ext=icon_file.rsplit(".",1)
        themed_icon=f"{name}{suffix}.{ext}"
        self.set_btn_icon(btn,f"./icons/{themed_icon}",30)
        btn.setFixedHeight(44)
        btn.setCursor(Qt.PointingHandCursor)
        return btn
    def buildIconRail(self):
        self.icon_rail=QFrame()
        self.icon_rail.setObjectName("iconRail")
        self.icon_rail.setFixedWidth(60)
        rail_layout=QVBoxLayout()
        rail_layout.setContentsMargins(0,20,0,20)
        rail_layout.setSpacing(10)
        rail_layout.setAlignment(Qt.AlignTop)
        self.rail_home=self.buildIconOnlyButton("home.svg")
        self.rail_stats=self.buildIconOnlyButton("bar.svg")
        self.rail_streak=self.buildIconOnlyButton("hot-icon.svg")
        self.rail_setting=self.buildIconOnlyButton("setting.svg")

        rail_layout.addWidget(self.rail_home)
        rail_layout.addWidget(self.rail_stats)
        rail_layout.addWidget(self.rail_streak)
        rail_layout.addStretch()
        rail_layout.addWidget(self.rail_setting)
        self.icon_rail.setLayout(rail_layout)
        self.icon_rail.setMouseTracking(True)
        self.icon_rail.enterEvent=lambda e:self.openNavOverlay()
    def buildIconOnlyButton(self,icon_file):
        btn=QPushButton()
        btn.setObjectName("railBtn")
        self.set_btn_icon(btn,f"./icons/{icon_file}",20)
        btn.setFixedSize(44,44)
        btn.setCursor(Qt.PointingHandCursor)
        return btn
    def onHabitsReordered(self):
        new_ids=[]
        for i in range(self.habit_list.count()):
            item=self.habit_list.item(i)
            habit_id=item.data(Qt.UserRole)
            new_ids.append(habit_id)
        id_to_habit={h[0]:h for h in self.habits}
        self.habits=[id_to_habit[hid] for hid in new_ids]
        self.reorder_thread=updateOrderWorker(self.db,new_ids)
        self.reorder_thread.completed.connect(self.orderSaved)
        self.reorder_thread.finished.connect(self.reorder_thread.deleteLater)
        self.reorder_thread.start()
        self.buildHabitTable()
        self.loadCompletions()
    def orderSaved(self,sucess,error):
        if not sucess:
            print(f"error Saving Habit order {error}")
    def onRenameHabit(self,item:QListWidgetItem):
        habit_id=item.data(Qt.UserRole)
        old_name=item.text().replace("● ","").strip()
        dialog=QInputDialog(self)
        dialog.setWindowTitle("Rename Habit")
        dialog.setLabelText("Enter New Name: ")
        dialog.setTextValue(old_name)
        dialog.setFixedSize(400,180)
        ok=dialog.exec_()
        new_name=dialog.textValue()
        if not ok:
            return
        new_name=new_name.strip()
        if not new_name:
            self.habit_error.setText("Habit name cannot be empty")
            self.habit_error.setVisible(True)
            return
        if new_name == old_name:
            return
        for _,existing,_ in self.habits:
            if existing.lower() == new_name.lower():
                self.habit_error.setText(f"A habit with {new_name} already Exists")
                self.habit_error.setVisible(True)
                return
        self.rename_thread=updateHabitWorker(self.db,habit_id,new_name)
        self.rename_thread.completed.connect(self.habitRenamed)
        self.rename_thread.finished.connect(self.rename_thread.deleteLater)
        self.rename_thread.start()
    def habitRenamed(self,success,error,habit_id,new_name):
        if not success:
            self.habit_error.setText(f"Error: {error}")
            self.habit_error.setVisible(True)
            return
        self.markDirty()
        self.habit_error.setVisible(False)
        updated_Habits=[]
        for hid,name,created_at in self.habits:
            if hid == habit_id:
                updated_Habits.append((hid,new_name,created_at))
            else:
                updated_Habits.append((hid,name,created_at))
        self.habits=updated_Habits
        for i in range(self.habit_list.count()):
            item = self.habit_list.item(i)
            if item.data(Qt.UserRole) == habit_id:
                item.setText(f"● {new_name}")
                break
        self.buildHabitTable()
        self.loadCompletions()
    def buildLeftLayout(self):
        self.left_layout=QVBoxLayout()
        #habit header
        self.habit_header = QHBoxLayout()
        self.habit_header.setSpacing(8)
        self.habit_icon=self.seticon("./icons/habit.svg",28)    
        self.habit_label=QLabel("Habits List")
        self.habit_header.addWidget(self.habit_icon)
        self.habit_header.addWidget(self.habit_label)
        self.habit_header.addStretch()
        #the habit list
        self.habit_list=QListWidget()
        self.habit_list.setDragDropMode(QListWidget.InternalMove)
        self.habit_list.setDefaultDropAction(Qt.MoveAction)
        self.habit_list.model().rowsMoved.connect(self.onHabitsReordered)
        self.habit_list.itemDoubleClicked.connect(self.onRenameHabit)
        self.add_habit=QPushButton("Add Habit")
        self.set_btn_icon(self.add_habit,"./icons/add.svg")
        self.add_habit.clicked.connect(self.addHabit)
        self.habit_name=QLineEdit()
        self.habit_name.setPlaceholderText("Enter a habit: ")
        self.habit_name.returnPressed.connect(self.addHabit)
        self.habit_error=QLabel("")
        self.habit_error.setObjectName("errorLabel")
        self.habit_error.setVisible(False)
        self.delete_habit=QPushButton("Delete Habit")
        self.set_btn_icon(self.delete_habit,"./icons/del.svg")
        self.delete_habit.clicked.connect(self.deleteHabit)
        self.add_habit.setCursor(Qt.PointingHandCursor)
        self.delete_habit.setCursor(Qt.PointingHandCursor)
        #the left layout
        self.left_layout.addLayout(self.habit_header)
        self.left_layout.addWidget(self.habit_list)
        self.left_layout.addWidget(self.habit_name)
        self.left_layout.addWidget(self.habit_error)
        self.left_layout.addWidget(self.add_habit)
        self.left_layout.addWidget(self.delete_habit)
        self.left_frame.setLayout(self.left_layout)
    def buildCentralLayout(self):
        self.central_layout=QVBoxLayout()
        #3 frames
        self.header_frame=QFrame()
        self.task_frame=QFrame()
        self.notes_frame=QFrame()
        #header frame HBox
        self.header_layout=QHBoxLayout()
        self.today_label=QLabel("Today")
        self.date_label=QLabel(QDate.currentDate().toString("dddd, d MMMM yyyy"))
        self.date_icon=self.seticon("./icons/calendar.svg",60)
        #left header and left text
        self.left_header=QHBoxLayout()
        self.left_text=QVBoxLayout()
        self.left_text.addWidget(self.today_label)
        self.left_text.addWidget(self.date_label)
        self.left_header.addWidget(self.date_icon)
        self.left_header.addLayout(self.left_text)
        #right header and progress bar
        self.right_header=QVBoxLayout()
        self.right_header.setAlignment(Qt.AlignRight)
        self.progress_layout=QHBoxLayout()
        self.progress_layout.setAlignment(Qt.AlignRight)
        self.finished_label=QLabel("")
        self.progress_bar=QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedWidth(220)
        self.progress_bar.setFixedHeight(12)
        self.percent_label=QLabel("")
        self.progress_layout.addWidget(self.progress_bar)
        self.progress_layout.addWidget(self.percent_label)
        self.right_header.addWidget(self.finished_label)
        self.right_header.addLayout(self.progress_layout)
        #adding right and left header to header layout 
        self.header_layout.addLayout(self.left_header)
        self.header_layout.addStretch()
        self.header_layout.addLayout(self.right_header)
        #task layout
        self.task_layout=QVBoxLayout()
        self.task_header=QHBoxLayout()
        self.task_header.addSpacing(8)    
        self.task_icon=self.seticon("./icons/tasks.svg",35)
        self.task_label=QLabel("Progression of Habits")
        self.task_header.addWidget(self.task_icon)
        self.task_header.addWidget(self.task_label)
        self.task_header.addStretch()
        self.task_layout.addLayout(self.task_header)
        #the habit table
        self.table_layout=QHBoxLayout()
        self.habit_table=QTableWidget()
        self.habit_table.setMinimumWidth(180)
        self.habit_table.setMaximumWidth(180)
        self.habit_table.setFocusPolicy(Qt.NoFocus)
        self.habit_table.verticalHeader().setVisible(False)
        self.habit_table.horizontalHeader().setStretchLastSection(True)
        self.habit_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.habit_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff) 
        self.habits=[]     
        self.habit_table.setColumnWidth(0,180)
        self.habit_table.setSelectionMode(QTableWidget.NoSelection)
        self.habit_table.setSelectionBehavior(QTableWidget.SelectItems)
        #task_table
        self.task_table=QTableWidget()             
        self.task_table.verticalHeader().setVisible(False)      
        self.task_table.setEditTriggers(QTableWidget.NoEditTriggers)
        #syncronised scrolling
        self.task_table.verticalScrollBar().valueChanged.connect(
            self.habit_table.verticalScrollBar().setValue
        )
        self.habit_table.verticalScrollBar().valueChanged.connect(
            self.task_table.verticalScrollBar().setValue
        ) 
        self.table_layout.setSpacing(0)
        self.table_layout.setContentsMargins(0,0,0,0)
        self.table_layout.addWidget(self.habit_table)
        self.table_layout.addWidget(self.task_table)
        self.task_layout.addLayout(self.table_layout,1)
        #notes layout
        self.notes_layout=QVBoxLayout()
        self.notes_layout.setContentsMargins(15,15,15,15)
        self.note_hbox=QHBoxLayout()    
        self.note_icon=self.seticon("./icons/notebook-pen-icon.svg",28)
        self.notes_header=QLabel("Today's Notes")
        self.note_hbox.setSpacing(8)
        self.note_hbox.addWidget(self.note_icon)
        self.note_hbox.addWidget(self.notes_header)
        self.note_hbox.addStretch()
        self.notes_layout.addLayout(self.note_hbox)
        self.notes_box=QTextEdit()
        self.notes_box.setPlaceholderText("What's on your mind today...")
        self.notes_layout.addWidget(self.notes_box)
        self.save_btn=QPushButton(" Save Changes")
        self.set_btn_icon(self.save_btn,"./icons/save.svg")
        self.save_btn.setFixedWidth(225)
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.notes_layout.addWidget(self.save_btn,alignment=Qt.AlignRight)
        self.save_btn.clicked.connect(self.saveNote)
        #setting layouts to frame
        self.header_frame.setLayout(self.header_layout)
        self.task_frame.setLayout(self.task_layout)
        self.notes_frame.setLayout(self.notes_layout)
        #adding the layout to centralframe
        self.central_layout.addWidget(self.header_frame,1)
        self.central_layout.addWidget(self.task_frame,3)
        self.central_layout.addWidget(self.notes_frame,2)
        self.central_frame.setLayout(self.central_layout)
    def buildRightLayout(self):
        self.right_layout=QVBoxLayout()
        #calendar frame
        self.calendar_frame=QFrame()
        self.calendar_layout=QVBoxLayout()
        self.calendar_header=QHBoxLayout()
        self.calendar_header.setSpacing(8)    
        self.calendar_icon=self.seticon("./icons/cal icon.svg",35)
        self.calendar_label=QLabel("Calendar")
        self.calendar_header.addWidget(self.calendar_icon)
        self.calendar_header.addWidget(self.calendar_label)
        self.calendar_header.addStretch()
        self.calendar=QCalendarWidget()
        self.calendar.currentPageChanged.connect(self.updateTable)
        self.prev_btn=self.calendar.findChild(QToolButton,"qt_calendar_prevmonth")
        self.next_btn=self.calendar.findChild(QToolButton,"qt_calendar_nextmonth")
        self.prev_btn.setIcon(QIcon("./icons/left_chevron.svg"))
        self.next_btn.setIcon(QIcon("./icons/right_chevron.svg"))
        self.prev_btn.setIconSize(QSize(18,18))
        self.next_btn.setIconSize(QSize(18,18))
        self.calendar.setGridVisible(False)
        self.calendar.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.calendar.setFirstDayOfWeek(Qt.Monday)
        self.calendar.setMaximumHeight(260)
        self.calendar_layout.addLayout(self.calendar_header)
        self.calendar_layout.addWidget(self.calendar)
        self.calendar_frame.setLayout(self.calendar_layout)
        #stats frame
        self.stats_frame=QFrame() 
        self.statvbox=QVBoxLayout() 
        self.stats_header=QHBoxLayout()
        self.stats_header.addSpacing(8)
        if self.is_dark_theme:
            self.stats_icon=self.seticon("./icons/bar.svg",35)
        else:
            self.stats_icon=self.seticon("./icons/barL.svg",35)
        self.stats_label=QLabel("Stats")
        self.stats_header.addWidget(self.stats_icon)
        self.stats_header.addWidget(self.stats_label)
        self.stats_header.addStretch()
        self.stats_layout=QGridLayout()
        self.completion_label=QLabel("Completion Rate")
        self.completion_value=QLabel("")
        self.completion_value.setAlignment(Qt.AlignRight)
        self.completed_label=QLabel("Completed Today")
        self.completed_value=QLabel("")
        self.completed_value.setAlignment(Qt.AlignRight)
        self.total_label=QLabel("Total Habits")
        self.total_value=QLabel("")
        self.total_value.setAlignment(Qt.AlignRight)
        self.streak_label=QLabel("Current Streak")
        self.streak_value=QLabel("")
        self.streak_value.setAlignment(Qt.AlignRight)
        self.stats_layout.addWidget(self.completion_label,0,0)
        self.stats_layout.addWidget(self.completion_value,0,1)
        self.stats_layout.addWidget(self.completed_label,1,0)
        self.stats_layout.addWidget(self.completed_value,1,1)
        self.stats_layout.addWidget(self.total_label,2,0)
        self.stats_layout.addWidget(self.total_value,2,1)
        self.stats_layout.addWidget(self.streak_label,3,0)
        self.stats_layout.addWidget(self.streak_value,3,1)
        self.stats_layout.setVerticalSpacing(12)
        self.stats_layout.setHorizontalSpacing(25)
        self.stats_layout.setColumnStretch(0,3)
        self.stats_layout.setColumnStretch(1,1)
        self.statvbox.addLayout(self.stats_header)
        self.statvbox.addLayout(self.stats_layout)
        self.stats_frame.setLayout(self.statvbox)
        #streak frame.
        self.streak_frame=QFrame()
        self.streak_layout=QVBoxLayout()
        self.streak_header=QLabel("🔥 Current Streak")
        self.days_layout=QHBoxLayout()
        self.days_layout.addStretch()
        self.days_label=QLabel("days")
        self.streak_days=QLabel("")
        self.days_layout.addWidget(self.streak_days)
        self.days_layout.addWidget(self.days_label)
        self.days_layout.addStretch()
        self.keep_label=QLabel("""        Consistency Beats Intensity""")
        self.streak_layout.addWidget(self.streak_header)
        self.streak_layout.addLayout(self.days_layout)
        self.streak_layout.addWidget(self.keep_label)
        self.streak_frame.setLayout(self.streak_layout)
        #the right layout
        self.right_layout.addWidget(self.calendar_frame)
        self.right_layout.addWidget(self.stats_frame)
        self.right_layout.addWidget(self.streak_frame)
        self.right_layout.addStretch()
        self.right_frame.setLayout(self.right_layout)
    def setObjectnames(self):
        #setting object names for styling
        self.central_frame.setObjectName("centerFrame")
        self.add_habit.setObjectName("add_habit")
        self.delete_habit.setObjectName("delete_habit")
        self.calendar_label.setObjectName("calendar_label")
        self.habit_label.setObjectName("habit_label")
        for i in [self.completion_label,self.completed_label,
                  self.total_label,self.streak_label]:
            i.setObjectName("statName")
        for i in [self.completed_value,
                  self.total_value]:
            i.setObjectName("statValue")
        for i in[self.habit_label,self.calendar_label,self.stats_label]:
            i.setObjectName("sideHeaders")
        for i in [self.streak_frame,self.stats_frame,self.calendar_frame,
                  self.header_frame,self.task_frame,self.notes_frame]:
            i.setObjectName("inner_frames")
        self.completion_value.setObjectName("progress")
        self.streak_value.setObjectName("streak")
        self.streak_days.setObjectName("streakDays")
        self.days_label.setObjectName("daysLabel")
        self.keep_label.setObjectName("keepLabel")
        self.percent_label.setObjectName("percentLabel")
        self.finished_label.setObjectName("finishedLabel")
        self.date_label.setObjectName("dateLabel")
        self.today_label.setObjectName("todayLabel")
        self.save_btn.setObjectName("saveBtn")
        self.notes_header.setObjectName("notesHeader")
    def applyStyles(self):
        if self.is_dark_theme:
            self.applyDarkTheme()
        else:
            self.applyLightTheme()
    def applyLightTheme(self):
        #light theme styling
        self.setStyleSheet(get_light_stylesheet())
    def applyDarkTheme(self):
        # dark theme styling
        self.setStyleSheet(get_dark_stylesheet())
    def seticon(self,path:str,size:int):
        label=QLabel()
        label.setPixmap(QIcon(path).pixmap(size,size))
        return label 
    def update_icon(self,label:QLabel,path:str,size:int):
        label.setPixmap(QIcon(path).pixmap(size,size))
    def refreshIcon(self):
        suffix="" if self.is_dark_theme else "L"
        self.update_icon(self.habit_icon,f"./icons/habit{suffix}.svg",28)
        self.update_icon(self.task_icon,f"./icons/tasks{suffix}.svg",35)
        self.update_icon(self.note_icon,f"./icons/notebook-pen-icon{suffix}.svg",28)
        self.update_icon(self.calendar_icon,f"./icons/cal icon{suffix}.svg",35)
        self.prev_btn.setIcon(QIcon(f"./icons/left_chevron{suffix}.svg"))
        self.next_btn.setIcon(QIcon(f"./icons/right_chevron{suffix}.svg"))
        self.export_btn.setIcon(QIcon(f"./icons/import{suffix}.svg"))
        self.github_btn.setIcon(QIcon(f"./icons/github{suffix}.svg"))
        self.update_icon(self.stats_icon,f"./icons/bar{suffix}.svg",35)  
        self.set_btn_icon(self.rail_home,f"./icons/home{suffix}.svg",30)
        self.set_btn_icon(self.rail_stats,f"./icons/bar{suffix}.svg",30)
        self.set_btn_icon(self.rail_setting,f"./icons/setting{suffix}.svg",30)
        self.set_btn_icon(self.nav_home,f"./icons/home{suffix}.svg",30)
        self.set_btn_icon(self.nav_stats,f"./icons/bar{suffix}.svg",30)
        self.set_btn_icon(self.nav_setting,f"./icons/setting{suffix}.svg",30)
        self.update_icon(self.appearance_icon,f"./icons/theme{suffix}.svg",22)
        self.update_icon(self.data_icon,f"./icons/data{suffix}.svg",22)
        self.update_icon(self.about_icon,f"./icons/info{suffix}.svg",22)
        self.update_icon(self.longest_streak_card.icon_circle,f"./icons/trophy{suffix}.svg",22)
        self.update_icon(self.best_week_card.icon_circle,f"./icons/medal{suffix}.svg",22)
        self.update_icon(self.attention_card.icon_circle,f"./icons/info{suffix}.svg",22)
        for label,name in self.sp_icons:
            self.update_icon(label,f"./icons/{name}{suffix}.svg",26)
    def set_btn_icon(self,button:QPushButton,path:str,size=22):
        button.setIcon(QIcon(path))
        button.setIconSize(QSize(size,size))
    def loadStreak(self):
        self.streak_thread=getCompleteDaysWorker(self.db)
        self.streak_thread.fetched.connect(self.streakFetched)
        self.streak_thread.finished.connect(self.streak_thread.deleteLater)
        self.streak_thread.start()
    def streakFetched(self,success,error,dates):
        if not success:
            print(f"Error Loading Streak: {error}")
            self.completed_dates=[]
        else: 
            self.completed_dates=dates
        streak=self.calculateStreak(self.completed_dates)
        self.streak_value.setText(f"{streak} Days")
        self.streak_days.setText(f"{streak}")
        self.db_ready=True
    def updateTable(self):
        self.styleCalendarHeader()
        self.dimAdjacentMonths()
        if not self.db_ready:
            return
        year=self.calendar.yearShown()
        month=self.calendar.monthShown()
        self.buildHabitTable(year,month)
        self.loadDisplayedCompletions(year,month)
    def loadDisplayedCompletions(self,year,month):
        self.display_completion_thread=getCompletionsWorker(self.db,year,month)
        self.display_completion_thread.fetched.connect(self.displayCompletions)
        self.display_completion_thread.finished.connect(
            self.display_completion_thread.deleteLater
        )
        self.display_completion_thread.start()
    def displayCompletions(self,success,error,rows):
        if not success:
            print(f"Error loading displayed Completions : {error}")
            return
        habit_id_to_row={habit_id:row for row,(habit_id,_,_) in enumerate(self.habits)}
        for habit_id,log_date,completed in rows:
            if habit_id not in habit_id_to_row: continue
            row=habit_id_to_row[habit_id]
            col=log_date.day-1
            container=self.task_table.cellWidget(row,col)
            if container:
                chk_box=container.findChild(QCheckBox)
                if chk_box and completed:
                    chk_box.blockSignals(True)
                    chk_box.setChecked(True)
                    chk_box.blockSignals(False)
    def buildHabitTable(self,year=None,month=None):
        if year is None or month is None:
            date=QDate.currentDate()
            year=date.year()
            month=date.month()
        date=QDate(year,month,1)
        days=date.daysInMonth()
        real_today=QDate.currentDate()
        self.habit_table.setColumnCount(1)
        self.habit_table.setRowCount(len(self.habits))
        self.habit_table.setEditTriggers(QTableWidget.NoEditTriggers)
        header=["Habits"]
        self.habit_table.setHorizontalHeaderLabels(header)
        for row,(habit_id,habit,_) in enumerate(self.habits):
            item=QTableWidgetItem(habit)
            item.setData(Qt.UserRole,habit_id)
            self.habit_table.setItem(row,0,item)
        self.task_table.setColumnCount(days)
        self.task_table.setRowCount(len(self.habits))
        headers=[str(i) for i in range(1,days+1)]
        self.task_table.setHorizontalHeaderLabels(headers)
        today=QDate.currentDate().day()-1
        today_qdate=QDate().currentDate()
        for row,(habit_id,habit_name,created_at) in enumerate(self.habits):
            for col in range(days):
                chk_box=QCheckBox()
                chk_box.setFixedSize(22,22)
                col_date=QDate(date.year(),date.month(),col+1).toPyDate()
                if col_date<created_at:
                    chk_box.setEnabled(False)
                    chk_box.setProperty("before_creation",True)
                elif col_date== today_qdate:
                    chk_box.setCursor(Qt.PointingHandCursor)
                    chk_box.stateChanged.connect(
                        lambda state,hid=habit_id,d=col_date:self.onHabitToggled(hid,d,state)
                    )
                else:
                    chk_box.setEnabled(False)
                    if col_date > today_qdate:
                        chk_box.setProperty("future",True)
                containter=QWidget()
                layout=QHBoxLayout((containter))
                layout.setContentsMargins(0,0,0,0)
                layout.setSpacing(0)
                layout.addStretch()
                layout.addWidget(chk_box)
                layout.addStretch()
                if col_date==today_qdate:
                    containter.setStyleSheet("""background-color:rgba(59,130,246,30);""")
                self.task_table.setCellWidget(row,col,containter)
        for col in range(days):
            self.task_table.setColumnWidth(col,32)
        header=self.task_table.horizontalHeader()
        for i in range(days):
            header.setSectionResizeMode(i,QHeaderView.Fixed)
        for row in range(len(self.habits)):
            self.habit_table.setRowHeight(row,32)
            self.task_table.setRowHeight(row,32)
        if len(self.habits) > 0 and year == real_today.year() and month==real_today.month():
            self.task_table.scrollTo(self.task_table.model().index(0,real_today.day()-1)
                                 , QTableWidget.PositionAtCenter )
        self.task_table.horizontalHeader().setDefaultAlignment(Qt.AlignCenter)
    def loadCompletions(self):
        today=QDate.currentDate()
        self.completions_thread=getCompletionsWorker(self.db,today.year(),today.month())
        self.completions_thread.fetched.connect(self.completionsFetched)
        self.completions_thread.finished.connect(self.completions_thread.deleteLater)
        self.completions_thread.finished.connect(self.loadNote)
        self.completions_thread.start()
    def addHabit(self):
        habit=self.habit_name.text().strip()
        if not habit:
            self.habit_error.setText("Habit Name should not be empty")
            self.habit_error.setVisible(True)
            return
        elif len(habit)>50:
            self.habit_error.setText("Habit name should not exceed 50 characters")
            self.habit_error.setVisible(True)
            return
        for _,habit_name,_ in self.habits:
            if habit_name.lower()==habit.lower():
                self.habit_error.setText(f"{habit} already exists")
                self.habit_error.setVisible(True)
                return
        self.habit_error.setVisible(False)
        self.add_habit.setEnabled(False)
        self.add_habit_thread=addHabitWorker(self.db,habit)
        self.add_habit_thread.completed.connect(self.habitAdded)
        self.add_habit_thread.finished.connect(self.add_habit_thread.deleteLater)
        self.add_habit_thread.start()
    def deleteHabit(self):
        current_item=self.habit_list.currentItem()
        if current_item is None:
            self.habit_error.setText("Select a habit to delete")
            self.habit_error.setVisible(True)
            return
        self.habit_error.setVisible(False)
        self.delete_habit.setEnabled(False)
        habitID=current_item.data(Qt.UserRole)
        self.delete_habit_thread=deleteHabitWorker(self.db,habitID)
        self.delete_habit_thread.deleted.connect(self.habitDeleted)
        self.delete_habit_thread.finished.connect(self.delete_habit_thread.deleteLater)
        self.delete_habit_thread.start()
    def saveNote(self):
        note_text=self.notes_box.toPlainText().strip()
        self.save_btn.setEnabled(False)
        self.save_note_thread=saveNoteWorker(self.db,note_text)
        self.save_note_thread.completed.connect(self.noteSaved)
        self.save_note_thread.finished.connect(self.save_note_thread.deleteLater)
        self.save_note_thread.start()
    def noteFetched(self,success,error,notes_text):
        if success:
            self.notes_box.setPlainText(notes_text)
        else: print(f"Error loading note {error}")
    def onHabitToggled(self,habit_id,date,state):
        chk_box:QCheckBox=self.sender()
        h_scroll=self.task_table.horizontalScrollBar().value()
        v_scroll=self.task_table.verticalScrollBar().value()
        chk_box.setEnabled(False)
        def restore_scroll():
            self.task_table.horizontalScrollBar().setValue(h_scroll)
            self.task_table.verticalScrollBar().setValue(v_scroll)
        QTimer.singleShot(0,restore_scroll)
        completed=(state==Qt.Checked)
        self.mark_thread=markCompleteWorker(self.db,habit_id,date,completed)
        self.mark_thread.completed.connect(
            lambda success,error,t=self.mark_thread,hid=habit_id,d=date,c=completed:
              self.habitMarked(chk_box,t,success,error,h_scroll,v_scroll,hid,d,c)
            )
        self.mark_thread.finished.connect(self.mark_thread.deleteLater)
        self.mark_thread.finished.connect(self.loadStreak)
        self.mark_thread.start()
        if not hasattr(self,"mark_threads"):
            self.mark_threads=[]
        self.mark_threads.append(self.mark_thread)
    def habitMarked(self,chk_box:QCheckBox,thread,success,error,h_scroll,v_scroll,
                    habit_id,date,completed):
        chk_box.setEnabled(True)
        if not success:
            print(f"Error saving completion: {error}")
        else:
            day_set=self.month_completions.setdefault(date,set())
            self.markDirty()
            if completed:
                day_set.add(habit_id)
            else:
                day_set.discard(habit_id)
            self.updateStats()
        self.mark_threads.remove(thread)
        def restore_scroll():
            self.task_table.horizontalScrollBar().setValue(h_scroll)
            self.task_table.verticalScrollBar().setValue(v_scroll)
        QTimer.singleShot(0,restore_scroll)
    def updateStats(self):
        total=len(self.habits)
        today=QDate.currentDate().toPyDate()
        completed_today=len(self.month_completions.get(today,set()))
        percent=int(round(completed_today*100/total)) if total else 0
        self.finished_label.setText(f"{completed_today}/{total} Completed")
        self.progress_bar.setValue(percent)
        self.percent_label.setText(f"{percent}%") 
        self.completion_value.setText(f"{percent}%")
        self.completed_value.setText(f"{completed_today}")
        self.total_value.setText(f"{total}")
    def calculateStreak(self,completed_dates):
        if not completed_dates:
            return 0
        completed_set=set(completed_dates)
        today=QDate.currentDate().toPyDate()
        day = today if today in completed_set else today-timedelta(days=1)
        streak=0
        while day in completed_set:
            streak+=1
            day=day - timedelta(days=1)
        return streak 
    def buildBottombar(self):
        self.bottom_bar = QFrame()
        self.bottom_bar.setObjectName("bottomBar")
        self.bottom_bar.setFixedHeight(36)
        bar_layout=QHBoxLayout()
        bar_layout.setContentsMargins(15,0,15,0)
        self.bottom_icon=self.seticon("./icons/calendar.svg",35)
        self.app_label=QLabel("    Daily Tracker  •  Stay Consistent, Achieve Greatness!")
        self.app_label.setObjectName("bottomBarText")
        self.theme_btn=QPushButton()
        self.theme_btn.setObjectName("themeToggleBtn")
        self.theme_btn.setFixedSize(40,40)
        self.set_btn_icon(self.theme_btn,"./icons/sun.svg",18)
        self.theme_btn.setCursor(Qt.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggleTheme)

        self.clock_label=QLabel()
        self.clock_label.setObjectName("bottomBarText")
        bar_layout.addWidget(self.bottom_icon)
        bar_layout.addWidget(self.app_label)
        bar_layout.addStretch()
        bar_layout.addWidget(self.theme_btn)
        bar_layout.addWidget(self.clock_label)
        self.bottom_bar.setLayout(bar_layout)
    def toggleTheme(self):
        self.is_dark_theme=not self.is_dark_theme
        if self.is_dark_theme:
            self.set_btn_icon(self.theme_btn,"./icons/sun.svg")
        else:
            self.set_btn_icon(self.theme_btn,"./icons/moon.svg")
        self.applyStyles()
        self.dimAdjacentMonths()
        self.refreshIcon()
        self.styleCalendarHeader()
        self.db.save_setting("theme","dark" if self.is_dark_theme else "light")
        result=getattr(self,"streak_result",None)
        if result:
            self.redrawStreak()
        self.updateThemeOptionStyles()
        r=self.sp_result
        if r:
            self.drawStatsCharts(r)
    def buildSettingPage(self):
        page=QWidget()
        outer=QVBoxLayout()
        outer.setContentsMargins(40,30,40,30)
        outer.setSpacing(20)
        outer.setAlignment(Qt.AlignTop)
        title=QLabel("Settings")
        title.setObjectName("settingsLabel")
        themetitle=QLabel("Customize your Daily Tracker experience")
        themetitle.setObjectName("settingsSubtitle")
        outer.addWidget(title)
        outer.addWidget(themetitle)
        apperance_card,self.appearance_icon=self.buildSettingsCard("theme.svg","Appearance")
        theme_row=QHBoxLayout()
        theme_txt=QVBoxLayout()
        theme_label=QLabel("Theme")
        theme_label.setObjectName("settingRowTitle")
        theme_desc=QLabel("Choose your preffered appearance")
        theme_desc.setObjectName("settingRowDesc")
        theme_txt.addWidget(theme_label)
        theme_txt.addWidget(theme_desc)
        self.dark_option=QPushButton(" Dark")
        self.dark_option.setObjectName("themeOption")
        self.set_btn_icon(self.dark_option,"./icons/moon.svg",18)
        self.dark_option.clicked.connect(lambda: self.setThemeFromSettings(True))
        self.light_option=QPushButton(" Light")
        self.light_option.setObjectName("themeOption")
        self.set_btn_icon(self.light_option,"./icons/sun.svg",18)
        self.light_option.clicked.connect(lambda: self.setThemeFromSettings(False))
        theme_row.addLayout(theme_txt)
        theme_row.addStretch()
        theme_row.addWidget(self.dark_option)
        theme_row.addWidget(self.light_option)
        apperance_card.layout().addLayout(theme_row)

        data_card,self.data_icon=self.buildSettingsCard("data.svg","Data")
        export_row=QHBoxLayout()
        export_text=QVBoxLayout()
        export_label=QLabel("Export Data")
        export_label.setObjectName("settingRowTitle")
        export_desc=QLabel("Export your habit history and progress as a CSV file.")
        export_desc.setObjectName("settingRowDesc")
        export_text.addWidget(export_label)
        export_text.addWidget(export_desc)
        self.export_btn=QPushButton("  Export CSV")
        self.export_icon="./icons/import.svg"
        self.set_btn_icon(self.export_btn,self.export_icon,18)
        self.export_btn.setObjectName("exportBtn")
        self.export_btn.setCursor(Qt.PointingHandCursor)
        export_row.addLayout(export_text)
        export_row.addStretch()
        export_row.addWidget(self.export_btn)
        self.export_btn.clicked.connect(self.exportCSV)
        data_card.layout().addLayout(export_row)

        self.about_card,self.about_icon=self.buildSettingsCard("info.svg","About")
        about_row=QHBoxLayout()
        about_icon=self.seticon("./icons/calendar.svg",50)
        about_text=QVBoxLayout()
        app_name=QLabel("Daily Tracker")
        app_name.setObjectName("aboutTitle")
        version_label=QLabel("Version 1.0.9")
        version_label.setObjectName("versionBadge")
        stack_label=QLabel("Built with Python • PyQt5 • SQLite")
        stack_label.setObjectName("settingRowDesc")
        about_text.addWidget(app_name)
        about_text.addWidget(version_label)
        about_text.addWidget(stack_label)
        self.github_btn=QPushButton("  View on GitHub")
        self.github_icon="./icons/github.svg"
        self.set_btn_icon(self.github_btn,self.github_icon,18)
        self.github_btn.clicked.connect(self.openGitHub)
        self.github_btn.setObjectName("githubBtn")
        self.github_btn.setCursor(Qt.PointingHandCursor)
        about_row.addWidget(about_icon)
        about_row.addLayout(about_text)
        about_row.addStretch()
        about_row.addWidget(self.github_btn)
        tagline=QLabel("Stay Consistent, Achieve Greatness!")
        tagline.setObjectName("settingRowDesc")
        self.about_card.layout().addLayout(about_row)
        self.about_card.layout().addWidget(tagline)
        outer.addWidget(apperance_card)
        outer.addWidget(data_card)
        outer.addWidget(self.about_card)
        outer.addStretch()
        self.scroll_wrap=QWidget()
        self.scroll_wrap.setLayout(outer)
        page.setLayout(QVBoxLayout())
        page.layout().setContentsMargins(0,0,0,0)
        page.layout().addWidget(self.scroll_wrap)
        return page
    def setThemeFromSettings(self,want_dark:bool):
        if want_dark != self.is_dark_theme:
            self.toggleTheme()
    def updateThemeOptionStyles(self):
        self.dark_option.setProperty("active",self.is_dark_theme)
        self.light_option.setProperty("active",not self.is_dark_theme)
        for b in (self.dark_option,self.light_option):
            b.style().unpolish(b)
            b.style().polish(b)
    def buildSettingsCard(self,icon_file,title_text):
        card=QFrame()
        card.setObjectName("settingsCard")
        layout=QVBoxLayout()
        header=QHBoxLayout()
        icon=self.seticon(f"./icons/{icon_file}",22)
        label=QLabel(title_text)
        label.setObjectName("cardTitle")
        header.addWidget(icon)
        header.addWidget(label)
        header.addStretch()
        layout.addLayout(header)
        card.setLayout(layout)
        return card,icon
    def openGitHub(self):
        import webbrowser
        webbrowser.open("https://github.com/Nigil-Vignesh-S-R/daily-tracker")
    def startWarmup(self):
        self.warmup_thread=WarmupWorker()
        self.warmup_thread.finished.connect(self.warmup_thread.deleteLater)
        self.warmup_thread.start()
    def buildStreakPage(self):
        page=QWidget()
        outer=QVBoxLayout()
        outer.setContentsMargins(40,24,40,16)
        outer.setSpacing(12)
        head=QHBoxLayout()
        titles=QVBoxLayout()
        titles.setSpacing(2)
        title=QLabel("Streak")
        title.setObjectName("settingsTitle")
        subtitle=QLabel("Track your consistency, discover insights, and keep going.")
        subtitle.setObjectName("settingsSubtitle")
        self.streak_error=QLabel("")
        self.streak_error.setObjectName("errorLabel")
        self.streak_error.setVisible(False)
        titles.addWidget(title)
        titles.addWidget(subtitle)
        titles.addWidget(self.streak_error)
        self.range_box=QComboBox()
        self.range_box.setCursor(Qt.PointingHandCursor)
        self.range_box.setFixedWidth(170)
        self.range_box.addItems(["Last 4 Weeks","Last 8 Weeks","Last 12 Weeks","This Year","All Time"])
        self.range_box.setCurrentText("Last 8 Weeks")
        self.range_box.currentTextChanged.connect(self.onRangeChanged)
        head.addLayout(titles)
        head.addStretch()
        head.addWidget(self.range_box,0,Qt.AlignTop)
        outer.addLayout(head)
        cards=QHBoxLayout()
        cards.setSpacing(16)
        self.longest_streak_card=self.buildStatCard("trophy.svg","Longest Streak (All Habits)","— Days","")
        self.best_week_card=self.buildStatCard("medal.svg","Best Week","—","")
        self.attention_card=self.buildStatCard("info.svg","Needs Attention","—","")
        for card in (self.longest_streak_card,self.best_week_card,self.attention_card):
            cards.addWidget(card)
        outer.addLayout(cards)
        cal_box,self.cal_prev,self.cal_label,self.cal_next=self.buildSwitcher(self.changeCalMonth,84)
        weekly_card,_=self.buildChartCard("weekly","bargraph","Weekly Consistency",
            "Completion rate for each weekday: this week vs last week")
        cal_card,_=self.buildChartCard("heat","cal Icon","Consistency Calendar",
            "Daily completion at a glance",extra=cal_box)
        self.heatmap=HeatmapCalendar()
        self.sp_holders["heat"].addWidget(self.heatmap)
        mid=QHBoxLayout()
        mid.setSpacing(16)
        mid.addWidget(weekly_card,3)
        mid.addWidget(cal_card,2)
        outer.addLayout(mid,3)
        perf_card,self.perf_sub=self.buildChartCard("perf","bar","Habit Performance",
            "Completion rate over the selected range")
        outer.addWidget(perf_card,2)
        page.setLayout(outer)
        return page
    def onRangeChanged(self,_text):
        self.applyRange()
    def applyRange(self):
        r=self.streak_result
        if not r:
            return
        rg=r["ranges"][self.range_box.currentText()]
        perf=rg["perf"]
        if not perf:
            self.attention_card.value_label.setText("—")
            self.attention_card.sub_label.setText("No habits yet")
        elif perf[-1][1]>=80:
            self.attention_card.value_label.setText("All on track")
            self.attention_card.sub_label.setText("Every habit is at 80% or more")
        else:
            name,pct=perf[-1]
            self.attention_card.value_label.setText(name if len(name)<=14 else name[:13]+"…")
            self.attention_card.sub_label.setText(f"{pct}% completion")
        self.perf_sub.setText(f"Overall {rg['overall']}% over the selected range  •  "
                            f"strongest day {rg['best_dow']}  •  weakest day {rg['worst_dow']}")
        self.populatePerf(perf)
    def populatePerf(self,perf):
        holder=self.sp_holders["perf"]
        self.clearLayout(holder)
        p=self.pal()
        grid=QGridLayout()
        grid.setHorizontalSpacing(28)
        grid.setVerticalSpacing(8)
        shown=perf[:10]
        per_col=(len(shown)+1)//2
        for i,(name,pct) in enumerate(shown):
            col=(i//per_col)*3
            row=i%per_col
            level=p["HEAT_HIGH"] if pct>=80 else p["HEAT_MID"] if pct>=50 else p["HEAT_LOW"]
            label=QLabel(name)
            label.setObjectName("settingRowTitle")
            label.setFixedWidth(150)
            bar=RoundedBar(pct,100,fill=level,track=p["TRACK"])
            value=QLabel(f"{pct}%")
            value.setObjectName("settingRowDesc")
            value.setFixedWidth(44)
            value.setAlignment(Qt.AlignVCenter|Qt.AlignRight)
            grid.addWidget(label,row,col)
            grid.addWidget(bar,row,col+1)
            grid.addWidget(value,row,col+2)
        grid.setColumnStretch(1,1)
        grid.setColumnStretch(4,1)
        holder.addLayout(grid)
        holder.addStretch()
    def changeCalMonth(self,delta):
        r=self.streak_result
        if not r:
            return
        i=r["months"].index(self.cal_month)+delta
        if 0<=i<len(r["months"]):
            self.cal_month=r["months"][i]
            self.refreshStreakNav()
            self.drawHeatmap()
    def refreshStreakNav(self):
        r=self.streak_result
        i=r["months"].index(self.cal_month)
        self.cal_label.setText(f"{calendar.month_abbr[self.cal_month[1]]} {self.cal_month[0]}")
        self.cal_prev.setEnabled(i>0)
        self.cal_next.setEnabled(i<len(r["months"])-1)
    def drawHeatmap(self):
        r=self.streak_result
        if r:
            self.heatmap.setData(self.cal_month,r["cal"][self.cal_month],self.pal(),
                                QDate.currentDate().toPyDate())
    def redrawStreak(self):
        r=self.streak_result
        if r:
            self.drawWeekly(r["week"])
            self.drawHeatmap()
            self.applyRange()
    def streakStatsReady(self,success,error,result):
        if not success:
            self.showStreakError(error)
            self.streak_dirty=True
            return
        self.streak_error.setVisible(False)
        self.streak_result=result
        for msg in result.get("errors",[]):
            print("streak page:",msg)
        self.longest_streak_card.value_label.setText(f"{result['best_len']} Days")
        if result["best_start"] and result["best_end"]:
            self.longest_streak_card.sub_label.setText(
                f"{result['best_start'].strftime('%d %b %Y')} – {result['best_end'].strftime('%d %b %Y')}")
        if result["week_start"] and result["week_end"]:
            span=f"{result['week_start'].strftime('%d %b')} – {result['week_end'].strftime('%d %b %Y')}"
            self.best_week_card.value_label.setText(f"{result['rate']}%")
            self.best_week_card.sub_label.setText(f"Completion Rate\n{span}")
        if self.cal_month not in result["cal"]:
            self.cal_month=result["months"][-1]
        self.refreshStreakNav()
        self.redrawStreak()
    def pal(self):
        return DARK if self.is_dark_theme else LIGHT
    def drawWeekly(self,w):
        from matplotlib.patches import Patch
        fig,canvas=self.getSpFigure("weekly")
        p=self.pal()
        c=self.chartColors()
        fig.clear()
        fig.patch.set_facecolor(c["bg"])
        ax=fig.add_subplot(111)
        self.styleAxes(ax,c)
        ax.set_ylim(0,120)
        ax.set_yticks(range(0,101,20))
        ax.set_yticklabels([f"{v}%" for v in range(0,101,20)])
        bw=0.34
        for i in range(7):
            if w["prev"][i] is not None:
                ax.bar(i-bw/2-0.02,w["prev"][i],bw,color=p["BLUE"])
            v=w["cur"][i]
            if v is None:
                continue
            ax.bar(i+bw/2+0.02,v,bw,color=c["accent"])
            mark=None
            if v>=80:
                mark=("\u2713",p["GREEN"])
            elif v<50 and i<w["today_idx"]:        # only flag days that are already over
                mark=("!",p["RED"])
            if mark:
                ax.text(i+bw/2+0.02,v+9,mark[0],ha="center",va="center",fontsize=8,
                        fontweight="bold",color="white",
                        bbox=dict(boxstyle="circle,pad=0.3",facecolor=mark[1],edgecolor="none"))
        ax.set_xticks(range(7))
        ax.set_xticklabels(["Mon","Tue","Wed","Thu","Fri","Sat","Sun"])
        ax.legend(handles=[Patch(color=p["BLUE"],label="Previous Week"),
                        Patch(color=c["accent"],label="Current Week")],
                loc="lower right",bbox_to_anchor=(1.0,1.0),ncol=2,frameon=False,
                fontsize=9,labelcolor=c["text"])
        fig.tight_layout()
        canvas.draw()
    def clearLayout(self,layout):
        while layout.count():
            item=layout.takeAt(0)
            widget=item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
            elif item.layout() is not None:
                self.clearLayout(item.layout())
    def buildStatCard(self,icon_file,title_text,value_text,sub_text):
        card=QFrame()
        card.setObjectName("statCardBig")
        layout=QVBoxLayout()
        header=QHBoxLayout()
        icon_circle=QLabel()
        icon_circle.setObjectName("statCardIconCircle")
        icon_circle.setFixedSize(44,44)
        icon_circle.setAlignment(Qt.AlignCenter)
        suffix="" if self.is_dark_theme else "L"
        name,ext=icon_file.rsplit(".",1)
        themed_icon=f"{name}{suffix}.{ext}"
        pix=QIcon(f"./icons/{themed_icon}").pixmap(22,22)
        icon_circle.setPixmap(pix)
        title_label=QLabel(title_text)
        title_label.setObjectName("statCardTitle")
        header.addWidget(icon_circle)
        header.addWidget(title_label)
        header.addStretch()
        value_label=QLabel(value_text)
        value_label.setObjectName("statCardValue")
        sub_label=QLabel(sub_text)
        sub_label.setObjectName("statCardSub")
        layout.addLayout(header)
        layout.addWidget(value_label)
        layout.addWidget(sub_label)
        card.setLayout(layout)
        card.value_label=value_label
        card.sub_label=sub_label
        card.icon_circle=icon_circle
        return card
    def loadStreakPageData(self):
        self.streak_logs_thread=getLogsWorker(self.db)
        self.streak_logs_thread.fetched.connect(self.streakLogsFetched)
        self.streak_logs_thread.finished.connect(self.streak_logs_thread.deleteLater)
        self.streak_logs_thread.start()
    def streakLogsFetched(self,success,error,rows):
        if not success:
            print(f"Error loading streak page data: {error}")
            self.streak_dirty=True
            return
        self.streak_rows=rows
        #self.stats_thread=StreakStatsWorker(rows,self.habits)
        #self.stats_thread.fetched.connect(self.streakStatsReady)
        #self.stats_thread.finished.connect(self.stats_thread.deleteLater)
        #self.stats_thread.start()
    def exportCSV(self):
        path,_=QFileDialog.getSaveFileName(self,"Export CSV","daily_tracker_export.csv","CSV Files (*.csv)")
        if not path:
            return
        self.export_path=path
        self.export_btn.setEnabled(False)
        self.export_thread=getLogsWorker(self.db)
        self.export_thread.fetched.connect(self.csvReady)
        self.export_thread.finished.connect(self.export_thread.deleteLater)
        self.export_thread.start()
    def csvReady(self,success,error,rows):
        self.export_btn.setEnabled(True)
        if not success:
            QMessageBox.warning(self,"Export failed",str(error))
            return
        try:
            with open(self.export_path,"w",newline="",encoding="utf-8") as f:
                w=csv.writer(f)
                w.writerow(["Date","Habit","Completed"])
                for _,habit_name,log_date,completed in sorted(rows,key=lambda r:r[2]):
                    w.writerow([log_date,habit_name,"Yes" if completed else "No"])
            QMessageBox.information(self,"Export complete",f"Saved to:\n{self.export_path}")
        except OSError as e:
            QMessageBox.warning(self,"Export failed",f"Could not write the file:\n{e}\n\nIf it's open in Excel, close it and try again.")
    def buildStatsPage(self):
        self.sp_icons=[]
        self.sp_holders={}
        self.sp_figs={}
        self.sp_canvases={}
        year_box,self.year_prev,self.year_label,self.year_next=self.buildSwitcher(self.changeYear,56)
        month_box,self.month_prev,self.month_label,self.month_next=self.buildSwitcher(self.changeMonth,84)
        page=QWidget()
        outer=QVBoxLayout()
        outer.setContentsMargins(40,30,40,30)
        outer.setSpacing(20)
        header_layout=QVBoxLayout()
        header_layout.setSpacing(2)
        title=QLabel("Stats")
        title.setObjectName("settingsTitle")
        subtitle=QLabel("Insights into your habit journey")
        subtitle.setObjectName("settingsSubtitle")
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        outer.addLayout(header_layout)
        top=QHBoxLayout()
        top.setSpacing(16)
        donut_card,self.sp_donut_sub=self.buildChartCard("donut","tasks","Daily Completion (Today)","")
        monthly_card,_=self.buildChartCard("monthly","bar","Monthly Completion (%)",
            "Completion rate for each month of the selected year",extra=year_box)
        top.addWidget(donut_card,2)
        top.addWidget(monthly_card,3)
        bottom=QHBoxLayout()
        bottom.setSpacing(16)
        daily_card,_=self.buildChartCard("worm","bargraph","Daily Completion Rate (%)",
            "Your completion rate for every day of the selected month",extra=month_box)
        best_card=self.buildBestHabitCard()
        bottom.addWidget(daily_card,3)
        bottom.addWidget(best_card,2)
        outer.addLayout(top,1)
        outer.addLayout(bottom,1)
        page.setLayout(outer)
        return page
    def buildChartCard(self,key,icon_name,title_text,sub_text,extra=None):
        card=QFrame()
        card.setObjectName("statsCard")
        layout=QVBoxLayout()
        layout.setSpacing(8)
        header=QHBoxLayout()
        icon=self.seticon(f"./icons/{icon_name}.svg",26)
        self.sp_icons.append((icon,icon_name))
        title=QLabel(title_text)
        title.setObjectName("cardTitle")
        header.addWidget(icon)
        header.addWidget(title)
        header.addStretch()
        if extra is not None:
            header.addWidget(extra)
        sub=QLabel(sub_text)
        sub.setObjectName("settingRowDesc")
        holder=QVBoxLayout()
        self.sp_holders[key]=holder
        layout.addLayout(header)
        layout.addWidget(sub)
        layout.addLayout(holder,1)
        card.setLayout(layout)
        return card,sub
    def buildBestHabitCard(self):
        card=QFrame()
        card.setObjectName("statsCard")
        layout=QVBoxLayout()
        layout.setSpacing(8)
        header=QHBoxLayout()
        icon=self.seticon("./icons/trophy.svg",26)
        self.sp_icons.append((icon,"trophy"))
        title=QLabel("Best Performing Habit")
        title.setObjectName("cardTitle")
        header.addWidget(icon)
        header.addWidget(title)
        header.addStretch()
        self.sp_best_name=QLabel("—")
        self.sp_best_name.setObjectName("statCardValue")
        self.sp_best_pct=QLabel("")
        self.sp_best_pct.setObjectName("streakDays")
        self.sp_best_sub=QLabel("completion rate this month")
        self.sp_best_sub.setObjectName("settingRowDesc")
        self.sp_best_msg=QLabel("Keep it up! You're doing great.")
        self.sp_best_msg.setObjectName("statCardSub")
        layout.addLayout(header)
        layout.addStretch()
        layout.addWidget(self.sp_best_name)
        layout.addWidget(self.sp_best_pct)
        layout.addWidget(self.sp_best_sub)
        layout.addStretch()
        layout.addWidget(self.sp_best_msg)
        card.setLayout(layout)
        return card
    def loadStatsPageData(self):
        self.sp_logs_thread=getLogsWorker(self.db)
        self.sp_logs_thread.fetched.connect(self.statsRowsFetched)
        self.sp_logs_thread.finished.connect(self.sp_logs_thread.deleteLater)
        self.sp_logs_thread.start()
    def statsRowsFetched(self,success,error,rows):
        if not success:
            print(f"Error loading stats page data: {error}")
            self.sp_dirty=True
            return
        self.sp_thread=StatsPageWorker(rows,self.habits,QDate.currentDate().toPyDate())
        self.sp_thread.fetched.connect(self.statsPageReady)
        self.sp_thread.finished.connect(self.sp_thread.deleteLater)
        self.sp_thread.start()
    def statsPageReady(self,success,error,result):
        if not success:
            print(f"Error computing stats page: {error}")
            self.sp_dirty=True
            return
        self.sp_result=result
        self.sp_donut_sub.setText(result["today"].strftime("%d %b %Y"))
        best=result["best"]
        if best:
            self.sp_best_name.setText(best[0])
            self.sp_best_pct.setText(f"{best[1]}%")
            self.sp_best_sub.setText("completion rate this month")
        else:
            self.sp_best_name.setText("—")
            self.sp_best_pct.setText("")
            self.sp_best_sub.setText("No data yet")
        if self.sp_year not in result["monthly"]:
            self.sp_year=result["years"][-1]
        if self.sp_month not in result["daily"]:
            self.sp_month=result["months"][-1]
        self.refreshNav()
        self.drawStatsCharts(result)
    def chartColors(self):
        if self.is_dark_theme:
            return {"bg":"#212227","text":"#C5C5C5","strong":"#F5F5F5","accent":"#FF8A3D",
                    "good":"#22A04B","bad":"#DC3545","grid":"#333333"}
        return {"bg":"#E4EBF4","text":"#4B4B4B","strong":"#1E1E1E","accent":"#D94B24",
                "good":"#34A853","bad":"#EA4335","grid":"#E0E0E0"}
    def getSpFigure(self,key):
        if key not in self.sp_canvases:
            from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
            from matplotlib.figure import Figure
            fig=Figure(figsize=(4,3))
            canvas=FigureCanvas(fig)
            canvas.setStyleSheet("background:transparent;")
            self.sp_holders[key].addWidget(canvas)
            self.sp_figs[key]=fig
            self.sp_canvases[key]=canvas
        return self.sp_figs[key],self.sp_canvases[key]
    def styleAxes(self,ax,c,percent=True):
        ax.set_facecolor(c["bg"])
        ax.tick_params(colors=c["text"],labelsize=8)
        for side in ("top","right"):
            ax.spines[side].set_visible(False)
        for side in ("left","bottom"):
            ax.spines[side].set_color(c["grid"])
        if percent:
            ax.set_ylim(0,110)
            ax.set_yticks([0,25,50,75,100])
            ax.set_yticklabels([f"{v}%" for v in (0,25,50,75,100)])
        ax.yaxis.grid(True,linestyle="--",color=c["grid"])
        ax.set_axisbelow(True)
    def drawStatsCharts(self,r):
        self.drawDonut(r["done"],r["total"])
        self.drawMonthly(r["monthly"].get(self.sp_year,[None]*12))
        self.drawWorm(r["daily"].get(self.sp_month,[]),self.sp_month)
    def drawDonut(self,done,total):
        from matplotlib.patches import Patch
        fig,canvas=self.getSpFigure("donut")
        c=self.chartColors()
        fig.clear()
        fig.patch.set_facecolor(c["bg"])
        ax=fig.add_subplot(111)
        ax.set_facecolor(c["bg"])
        ring={"width":0.38,"edgecolor":c["bg"],"linewidth":2}
        if total>0:
            ax.pie([done,total-done],colors=[c["good"],c["bad"]],startangle=90,
                counterclock=False,wedgeprops=ring)
        else:
            ax.pie([1],colors=[c["grid"]],startangle=90,wedgeprops=ring)
        ax.text(0,0.08,str(total),ha="center",va="center",fontsize=22,
                fontweight="bold",color=c["strong"])
        ax.text(0,-0.2,"Total Habits",ha="center",va="center",fontsize=9,color=c["text"])
        ax.set_aspect("equal")
        ax.legend(handles=[Patch(color=c["good"],label=f"Completed ({done})"),
                        Patch(color=c["bad"],label=f"Not Completed ({total-done})")],
                loc="upper center",bbox_to_anchor=(0.5,0.0),ncol=2,frameon=False,
                labelcolor=c["text"],fontsize=9)
        fig.tight_layout()
        canvas.draw()
    def drawMonthly(self,values):
        fig,canvas=self.getSpFigure("monthly")
        c=self.chartColors()
        fig.clear()
        fig.patch.set_facecolor(c["bg"])
        ax=fig.add_subplot(111)
        self.styleAxes(ax,c)
        xs=list(range(12))
        for x,v in zip(xs,values):
            if v is None:
                continue
            ax.bar(x,v,color=c["accent"],width=0.62)
            ax.text(x,v+2,f"{v}%",ha="center",va="bottom",fontsize=8,color=c["strong"])
        ax.set_xticks(xs)
        ax.set_xticklabels([calendar.month_abbr[m] for m in range(1,13)])
        fig.tight_layout()
        canvas.draw()
    def drawWorm(self,rates,ym):
        fig,canvas=self.getSpFigure("worm")
        c=self.chartColors()
        fig.clear()
        fig.patch.set_facecolor(c["bg"])
        ax=fig.add_subplot(111)
        self.styleAxes(ax,c)
        days=calendar.monthrange(*ym)[1]
        pts=[(d,v) for d,v in enumerate(rates,start=1) if v is not None]
        if pts:
            xs=[p[0] for p in pts]
            ys=[p[1] for p in pts]
            ax.fill_between(xs,ys,color=c["accent"],alpha=0.14)
            ax.plot(xs,ys,color=c["accent"],linewidth=2.4,solid_capstyle="round",solid_joinstyle="round")
            ax.scatter(xs,ys,color=c["accent"],s=16,zorder=4)
            avg=sum(ys)/len(ys)
            ax.axhline(avg,color=c["text"],linewidth=1,linestyle="--",alpha=0.55)
            ax.text(days+0.4,avg+3,f"avg {avg:.0f}%",ha="right",va="bottom",fontsize=8,
                    color=c["text"],bbox=dict(facecolor=c["bg"],edgecolor="none",pad=1.5))
            best_i=max(range(len(ys)),key=lambda i:ys[i])
            for i in {best_i,len(ys)-1}:                       # label the best day and the latest day
                ax.annotate(f"{ys[i]}%",(xs[i],ys[i]),textcoords="offset points",
                            xytext=(0,9),ha="center",fontsize=8,color=c["strong"])
            ax.scatter([xs[-1]],[ys[-1]],color=c["accent"],s=52,zorder=5)
        ax.set_xlim(0.5,days+0.5)
        ax.set_xticks([1]+list(range(5,days+1,5)))
        fig.tight_layout()
        canvas.draw()
    def updateClock(self):
        self.clock_label.setText(QTime.currentTime().toString("hh:mm AP"))
        today=QDate.currentDate()
        if today!=self.last_day:
            self.last_day=today
            self.date_label.setText(today.toString("dddd, d MMMM yyyy"))
            self.markDirty()
            self.buildHabitTable()
            self.loadCompletions()
    def closeEvent(self,event):
        try:
            self.db.close_connection()
        except Exception:
            pass
        event.accept()
    def buildYearSwitcher(self):
        box=QWidget()
        box.setObjectName("barSection")               # transparent, so it blends into the card
        row=QHBoxLayout(box)
        row.setContentsMargins(0,0,0,0)
        row.setSpacing(6)
        self.year_prev=QPushButton("‹")
        self.year_next=QPushButton("›")
        for b in (self.year_prev,self.year_next):
            b.setObjectName("yearBtn")
            b.setFixedSize(28,28)
            b.setCursor(Qt.PointingHandCursor)
            b.setEnabled(False)
        self.year_label=QLabel(str(self.sp_year))
        self.year_label.setObjectName("yearLabel")
        self.year_label.setAlignment(Qt.AlignCenter)
        self.year_label.setMinimumWidth(48)
        self.year_prev.clicked.connect(lambda: self.changeYear(-1))
        self.year_next.clicked.connect(lambda: self.changeYear(1))
        row.addWidget(self.year_prev)
        row.addWidget(self.year_label)
        row.addWidget(self.year_next)
        return box
    def changeYear(self,delta):
        r=self.sp_result
        if not r:
            return
        y=self.sp_year+delta
        if r["years"][0]<=y<=r["years"][-1]:
            self.sp_year=y
            self.refreshNav()
            self.drawMonthly(r["monthly"][y])
    def changeMonth(self,delta):
        r=self.sp_result
        if not r:
            return
        i=r["months"].index(self.sp_month)+delta
        if 0<=i<len(r["months"]):
            self.sp_month=r["months"][i]
            self.refreshNav()
            self.drawWorm(r["daily"][self.sp_month],self.sp_month)
    def refreshNav(self):
        r=self.sp_result
        self.year_label.setText(str(self.sp_year))
        self.year_prev.setEnabled(self.sp_year>r["years"][0])
        self.year_next.setEnabled(self.sp_year<r["years"][-1])
        i=r["months"].index(self.sp_month)
        self.month_label.setText(f"{calendar.month_abbr[self.sp_month[1]]} {self.sp_month[0]}")
        self.month_prev.setEnabled(i>0)
        self.month_next.setEnabled(i<len(r["months"])-1)
    def buildSwitcher(self,on_step,width=56):
        box=QWidget()
        box.setObjectName("barSection")               # transparent, blends into the card
        row=QHBoxLayout(box)
        row.setContentsMargins(0,0,0,0)
        row.setSpacing(6)
        prev=QPushButton("‹")
        nxt=QPushButton("›")
        for b in (prev,nxt):
            b.setObjectName("yearBtn")
            b.setFixedSize(28,28)
            b.setCursor(Qt.PointingHandCursor)
            b.setEnabled(False)
        label=QLabel("")
        label.setObjectName("yearLabel")
        label.setAlignment(Qt.AlignCenter)
        label.setMinimumWidth(width)
        prev.clicked.connect(lambda: on_step(-1))
        nxt.clicked.connect(lambda: on_step(1))
        row.addWidget(prev)
        row.addWidget(label)
        row.addWidget(nxt)
        return box,prev,label,nxt
    def showStreakError(self,text):
        print(text)
        lines=text.strip().splitlines()
        self.streak_error.setText("Couldn't load streak data: "+(lines[-1] if lines else "unknown error"))
        self.streak_error.setVisible(True)
    def streakLogsFetched(self,success,error,rows):
        if not success:
            self.showStreakError(error)
            self.streak_dirty=True
            return
        self.streak_rows=rows
        self.stats_thread=StreakPageWorker(rows,self.habits)
        self.stats_thread.fetched.connect(self.streakStatsReady)
        self.stats_thread.finished.connect(self.stats_thread.deleteLater)
        self.stats_thread.start()
if __name__ == "__main__":
    def log_exception(t,v,tb):
        import traceback,datetime
        with open(os.path.join(os.path.expanduser("~"),"dailytracker_error.log"),"a",encoding="utf-8") as f:
            f.write(f"\n[{datetime.datetime.now()}]\n")
            traceback.print_exception(t,v,tb,file=f)
        traceback.print_exception(t,v,tb)
    sys.excepthook=log_exception
    app=QApplication(sys.argv)
    window = DailyTracker()
    window.show()
    sys.exit(app.exec_()) 