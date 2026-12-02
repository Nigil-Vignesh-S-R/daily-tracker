from PyQt5.QtCore import QThread,pyqtSignal
from backend import Database
class DBConnectWorker(QThread):
    connected=pyqtSignal(bool,str)
    def __init__(self,db:Database):
        super().__init__()
        self.db=db
    def run(self):
        try:
            self.db.connect()
            self.connected.emit(True,"")
        except Exception as e:
            self.connected.emit(False,str(e))
class addHabitWorker(QThread):
    completed=pyqtSignal(bool,str,int,str)
    def __init__(self,db:Database,habit_name):
        super().__init__()
        self.db=db
        self.habitName=habit_name
    def run(self):
        try:
            new_id=self.db.add_habit(self.habitName)
            if new_id:
                self.completed.emit(True,"",new_id,self.habitName)
            else:
                self.completed.emit(False,"Failed to add Habit",0,self.habitName)
        except Exception as e:
            self.completed.emit(False,str(e),0,self.habitName)
class getHabitWorker(QThread):
    fetched=pyqtSignal(bool,str,list)
    def __init__(self,db:Database):
        super().__init__()
        self.db=db
    def run(self):
        try:
            habits=self.db.get_habits()
            self.fetched.emit(True,"",habits)
        except Exception as e:
            self.fetched.emit(False,str(e),[])
class deleteHabitWorker(QThread):
    deleted=pyqtSignal(bool,str,int)
    def __init__(self,db:Database,habit_id):
        super().__init__()
        self.db=db
        self.habitID=habit_id
    def run(self):
        try:
            success=self.db.delete_habit(self.habitID)
            if success:
                self.deleted.emit(True,"",self.habitID)
            else:
                self.deleted.emit(False,"Failed to delete habit",self.habitID)
        except Exception as e:
            self.deleted.emit(False,str(e),self.habitID)
class saveNoteWorker(QThread):
    completed=pyqtSignal(bool,str)
    def __init__(self,db:Database,notes_text):
        super().__init__()
        self.db=db
        self.notes_text=notes_text
    def run(self):
        try:
            success=self.db.save_note(self.notes_text)
            if success:
                self.completed.emit(True,"")
            else:
                self.completed.emit(False,"Failed to save note")
        except Exception as e:
            self.completed.emit(False,str(e))
class getNoteWorker(QThread):
    fetched=pyqtSignal(bool,str,str)
    def __init__(self,db:Database):
        super().__init__()
        self.db=db
    def run(self):
        try:
            note_text=self.db.get_note()
            self.fetched.emit(True,"",note_text)
        except Exception as e:
            self.fetched.emit(False,str(e),"")
class markCompleteWorker(QThread):
    completed=pyqtSignal(bool,str)
    def __init__(self,db:Database,habit_id,log_date,is_completed):
        super().__init__()
        self.db=db
        self.habitID=habit_id
        self.logDate=log_date
        self.isCompleted=is_completed
    def run(self):
        try:
            success=self.db.mark_completed(self.habitID,self.isCompleted,self.logDate)
            if success:
                self.completed.emit(True,"")
            else:
                self.completed.emit(False,"Failed to Save Completion")
        except Exception as e :
            self.completed.emit(False,str(e))
class getCompletionsWorker(QThread):
    fetched=pyqtSignal(bool,str,list)
    def __init__(self,db:Database,year,month):
        super().__init__()
        self.db=db
        self.year=year
        self.month=month
    def run(self):
        try:
            rows=self.db.get_month_completion(self.year,self.month)
            self.fetched.emit(True,"",rows)
        except Exception as e:
            self.fetched.emit(False,str(e),[])
class getCompleteDaysWorker(QThread):
    fetched=pyqtSignal(bool,str, list)
    def __init__(self,db:Database):
        super().__init__()
        self.db=db
    def run(self):
        try:
            dates=self.db.get_completed_dates()
            self.fetched.emit(True,"",dates)
        except Exception as e:
            self.fetched.emit(False,str(e),[])
class updateOrderWorker(QThread):
    completed=pyqtSignal(bool,str)
    def __init__(self,db:Database,ordered_ids):
        super().__init__()
        self.db=db
        self.ordered_ids=ordered_ids
    def run(self):
        try:
            success=self.db.update_habit_order(self.ordered_ids)
            if success:
                self.completed.emit(True,"")
            else:
                self.completed.emit(False,"Failed to save Habit order")
        except Exception as e:
            self.completed.emit(False,str(e))
class updateHabitWorker(QThread):
    completed=pyqtSignal(bool,str,int,str)
    def __init__(self,db:Database,habit_id,new_name):
        super().__init__()
        self.db=db
        self.habit_id=habit_id
        self.new_name=new_name
    def run(self):
        try:
            success=self.db.update_habits(self.new_name,self.habit_id)
            if success:
                self.completed.emit(True,"",self.habit_id,self.new_name)
            else:
                self.completed.emit(False,"Failed to rename Habit (name may already exist)",self.habit_id,self.new_name)
        except Exception as e:
            self.completed.emit(False,str(e),self.habit_id,self.new_name)
class getLogsWorker(QThread):
    fetched=pyqtSignal(bool,str,list)
    def __init__(self,db:Database):
        super().__init__()
        self.db=db
    def run(self):
        try:
            rows=self.db.get_logs()
            self.fetched.emit(True,"",rows)
        except Exception as e:
            self.fetched.emit(False,str(e),[])
class StreakStatsWorker(QThread):
    fetched=pyqtSignal(bool,str,dict)
    def __init__(self,rows,habits):
        super().__init__()
        self.rows=rows
        self.habits=habits
    def run(self):
        try:
            if not self.rows:
                self.fetched.emit(True,"",{"best_len":0,"best_start":None,"best_end":None,
                "day":None,"done":0,"total":0,"week_start":None,"week_end":None,
                "rate":0,"xs":[],"ys":[],"habit_result":[]})
                return
            import stats
            df=stats.buildDataFrame(self.rows)
            best_len,best_start,best_end=stats.longestStreak(df)
            day,done,total=stats.best_day(df,self.habits)
            week_start,week_end,rate=stats.best_week(df,self.habits)
            xs,ys=stats.streak_progress_over_time(df)
            habit_result=stats.longest_streak_by_habit(df)
            r={"best_len":best_len,"best_start":best_start,"best_end":best_end,
            "day":day,"done":done,"total":total,
            "week_start":week_start,"week_end":week_end,"rate":rate,
            "xs":xs,"ys":ys,"habit_result":habit_result}
            self.fetched.emit(True,"",r)
        except Exception as e:
            self.fetched.emit(False,str(e),{})
class WarmupWorker(QThread):
    def run(self):
        try:
            import numpy
            import pandas
            import matplotlib
            from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
            from matplotlib.figure import Figure
            import stats
        except Exception as e:
            print(f"Warmup failed: {e}")
class StatsPageWorker(QThread):
    fetched=pyqtSignal(bool,str,object)
    def __init__(self,rows,habits,today):
        super().__init__()
        self.rows=rows
        self.habits=habits
        self.today=today
    def run(self):
        try:
            import stats
            self.fetched.emit(True,"",stats.compute_stats_page(self.rows,self.habits,self.today))
        except Exception as e:
            self.fetched.emit(False,str(e),{})