import pandas as pd
import datetime as dt
import bisect
import calendar
from collections import defaultdict
def buildDataFrame(rows):
    df=pd.DataFrame(rows,columns=["habit_id","habit_name","date","completed"])
    df['date']=pd.to_datetime(df['date'])
    return df
def longestStreak(df):
    completed_days=sorted(df[df['completed']]['date'].dt.date.unique())
    if not completed_days:
        return 0,None,None
    best_len,best_start,best_end=1,completed_days[0],completed_days[0]
    cur_len,cur_start=1,completed_days[0]
    for i in range(1,len(completed_days)):
        if (completed_days[i]-completed_days[i-1]).days==1:
            cur_len+=1
        else:
            cur_len,cur_start=1,completed_days[i]
        if cur_len>best_len:
            best_len,best_start,best_end=cur_len,cur_start,completed_days[i]
    return best_len,best_start,best_end
def best_day(df,habits):
    import pandas as pd
    habits_df=pd.DataFrame(habits,columns=["habit_id","habit_name","created_at"])
    habits_df["created_at"]=pd.to_datetime(habits_df["created_at"])
    done=df[df["completed"]].groupby("date").size()
    if done.empty:
        return None,0,0
    results=[]
    for date in done.index:
        total_active=(habits_df["created_at"]<=date).sum()
        results.append((date,done[date],total_active))
    best_date,best_done,best_total=max(results,key=lambda r:(r[1],r[1]/r[2] if r[2] else 0))
    return best_date.date(),int(best_done),int(best_total)
def best_week(df,habits):
    import pandas as pd
    habits_df=pd.DataFrame(habits,columns=["habit_id","habit_name","created_at"])
    habits_df["created_at"]=pd.to_datetime(habits_df["created_at"])
    done=df[df["completed"]].groupby("date").size()
    if done.empty:
        return None,None,0
    full_range=pd.date_range(done.index.min(),done.index.max(),freq="D")
    done=done.reindex(full_range,fill_value=0)
    best_done,best_rate,best_start,best_end=-1,-1,None,None
    for end_date in full_range:
        start_date=end_date-pd.Timedelta(days=6)
        week_done=done[(done.index>=start_date)&(done.index<=end_date)].sum()
        active_per_day=[(habits_df["created_at"]<=d).sum() for d in pd.date_range(start_date,end_date,freq="D")]
        week_total=sum(active_per_day)
        if week_total==0:
            continue
        rate=week_done/week_total
        if (week_done>best_done) or (week_done==best_done and rate>best_rate):
            best_done,best_rate,best_start,best_end=week_done,rate,start_date,end_date
    if best_start is None:
        return None,None,0
    return best_start.date(),best_end.date(),round(best_rate*100)
def longest_streak_by_habit(df):
    results=[]
    for habit_id,habit_df in df.groupby("habit_id"):
        habit_name=habit_df["habit_name"].iloc[0]
        completed_days=sorted(habit_df[habit_df["completed"]]["date"].dt.date.unique())
        total_completed=len(completed_days)
        if not completed_days:
            results.append((habit_name,0,None,None,0))
            continue
        best_len,best_start,best_end=1,completed_days[0],completed_days[0]
        cur_len,cur_start=1,completed_days[0]
        for i in range(1,len(completed_days)):
            if (completed_days[i]-completed_days[i-1]).days==1:
                cur_len+=1
            else:
                cur_len,cur_start=1,completed_days[i]
            if cur_len>best_len:
                best_len,best_start,best_end=cur_len,cur_start,completed_days[i]
        results.append((habit_name,best_len,best_start,best_end,total_completed))
    return sorted(results,key=lambda r:r[1],reverse=True)
def streak_progress_over_time(df):
    completed_days=sorted(df[df["completed"]]["date"].dt.date.unique())
    if not completed_days:
        return [],[]
    full_range=pd.date_range(completed_days[0],completed_days[-1],freq="D").date
    completed_set=set(completed_days)
    streak=0
    xs,ys=[],[]
    for d in full_range:
        if d in completed_set:
            streak+=1
        else:
            streak=0
        xs.append(d)
        ys.append(streak)
    return xs,ys
def compute_stats_page(rows,habits,today):
    created=sorted(h[2] for h in habits)
    def active_on(day):
        return bisect.bisect_right(created,day)
    done_by_day=defaultdict(int)
    habit_days=defaultdict(set)
    for habit_id,_name,day,completed in rows:
        if completed:
            done_by_day[day]+=1
            habit_days[habit_id].add(day)
    # donut: today
    total=active_on(today)
    done=min(done_by_day.get(today,0),total)
    first_day=min([today]+[h[2] for h in habits]+list(done_by_day))
    # monthly completion (%) for every month of every year that has data
    years=list(range(first_day.year,today.year+1))
    monthly={}
    for y in years:
        vals=[]
        for m in range(1,13):
            first=dt.date(y,m,1)
            if first>today:
                vals.append(None)
                continue
            last=min(dt.date(y,m,calendar.monthrange(y,m)[1]),today)
            possible=achieved=0
            day=first
            while day<=last:
                possible+=active_on(day)
                achieved+=done_by_day.get(day,0)
                day+=dt.timedelta(days=1)
            vals.append(min(100,round(achieved*100/possible)) if possible else None)
        monthly[y]=vals
    # daily completion rate (%) for every month, for the worm chart
    daily={}
    months=[]
    y,m=first_day.year,first_day.month
    while (y,m)<=(today.year,today.month):
        vals=[]
        for d in range(1,calendar.monthrange(y,m)[1]+1):
            day=dt.date(y,m,d)
            if day>today:
                break
            active=active_on(day)
            vals.append(min(100,round(done_by_day.get(day,0)*100/active)) if active else None)
        daily[(y,m)]=vals
        months.append((y,m))
        y,m=(y+1,1) if m==12 else (y,m+1)
    # best habit this month
    month_start=today.replace(day=1)
    best=None
    for habit_id,name,created_at in habits:
        start=max(created_at,month_start)
        days=(today-start).days+1
        if days<=0:
            continue
        d=sum(1 for x in habit_days.get(habit_id,()) if start<=x<=today)
        rate=d/days
        if best is None or (rate,d)>(best[0],best[1]):
            best=(rate,d,name)
    return {"today":today,"total":total,"done":done,"years":years,"monthly":monthly,
            "months":months,"daily":daily,
            "best":(best[2],round(best[0]*100)) if best else None}
RANGES=[("Last 4 Weeks",28),("Last 8 Weeks",56),("Last 12 Weeks",84),("This Year","year"),("All Time",None)]
def compute_streak_page(rows,habits,today):
    created=sorted(h[2] for h in habits)
    def active_on(day):
        return bisect.bisect_right(created,day)
    done_by_day=defaultdict(int)
    habit_days=defaultdict(set)
    for habit_id,_name,day,completed in rows:
        if completed:
            done_by_day[day]+=1
            habit_days[habit_id].add(day)
    first_day=min([today]+[h[2] for h in habits]+list(done_by_day))
    def cell(day):                      # (done, active) for one day, or None
        active=active_on(day)
        return (min(done_by_day.get(day,0),active),active) if active and day<=today else None
    def pct(day):
        c=cell(day)
        return round(c[0]*100/c[1]) if c else None
    # weekly consistency: this week vs last week, Monday to Sunday
    monday=today-dt.timedelta(days=today.weekday())
    week={"cur":[pct(monday+dt.timedelta(days=i)) for i in range(7)],
          "prev":[pct(monday-dt.timedelta(days=7-i)) for i in range(7)],
          "today_idx":today.weekday()}
    # calendar heatmap: every month from the first habit to now
    cal,months={},[]
    y,m=first_day.year,first_day.month
    while (y,m)<=(today.year,today.month):
        cal[(y,m)]=[cell(dt.date(y,m,d)) for d in range(1,calendar.monthrange(y,m)[1]+1)]
        months.append((y,m))
        y,m=(y+1,1) if m==12 else (y,m+1)
    # everything the range dropdown controls
    ranges={}
    for label,span in RANGES:
        if span=="year":
            start=dt.date(today.year,1,1)
        elif span is None:
            start=first_day
        else:
            start=today-dt.timedelta(days=span-1)
        start=max(start,first_day)
        perf=[]
        for habit_id,name,created_at in habits:
            s=max(created_at,start)
            days=(today-s).days+1
            if days<=0:
                continue
            d=sum(1 for x in habit_days.get(habit_id,()) if s<=x<=today)
            perf.append((name,round(d*100/days)))
        perf.sort(key=lambda p:(-p[1],p[0]))
        done=possible=0
        dow_done=[0]*7
        dow_poss=[0]*7
        day=start
        while day<=today:
            active=active_on(day)
            if active:
                n=min(done_by_day.get(day,0),active)
                done+=n
                possible+=active
                dow_done[day.weekday()]+=n
                dow_poss[day.weekday()]+=active
            day+=dt.timedelta(days=1)
        dow=[(dow_done[i]/dow_poss[i],i) for i in range(7) if dow_poss[i]]
        ranges[label]={"perf":perf,
                       "overall":round(done*100/possible) if possible else 0,
                       "best_dow":calendar.day_name[max(dow)[1]] if len(dow)>1 else "-",
                       "worst_dow":calendar.day_name[min(dow)[1]] if len(dow)>1 else "-"}
    return {"week":week,"cal":cal,"months":months,"ranges":ranges,
            "habits_tracked":len(habits),"range_labels":[l for l,_ in RANGES]}