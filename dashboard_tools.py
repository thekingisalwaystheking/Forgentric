"""Offline natural-language task extraction and dashboard data helpers."""
from datetime import date, timedelta
import re

WIDGETS = {
    "today": ("Daily plan", "Scheduled tasks and quick completion"),
    "weekly": ("Weekly progress", "Interactive task creation and completion chart"),
    "score": ("Growth & score", "Current completion score and growth points"),
    "map": ("Project map", "Explore your projects in a visual network"),
    "workload": ("Workload mix", "Task status and open priority distribution"),
    "activity": ("Activity heatmap", "Four weeks of recorded project activity"),
    "projects": ("Project atlas", "Progress across active projects"),
    "team": ("Team pulse", "Progress and deadlines across team workspaces"),
    "focus": ("Focus time", "Log development sessions"),
    "goals": ("Milestones", "Long-term project goals"),
    "upcoming": ("Coming up", "Upcoming and overdue deadlines"),
    "assigned": ("Assigned to you", "Open tasks assigned to you"),
    "recent": ("Recently added", "Latest tasks across your projects"),
}
DEFAULT_WIDGETS = list(WIDGETS)
VERBS = r"(?:add|create|schedule|plan|work|build|fix|update|finish|test|design|review|write|implement|complete|prepare|research|check|polish|debug|refactor|deploy|start|study|make|develop|record|edit|publish|draft|learn|read|ship|call|email|upload)"
DAY_NAMES = ["monday","tuesday","wednesday","thursday","friday","saturday","sunday"]

def parse_command(command, projects, today):
    """Extract common task instructions; leave ambiguous project choices unselected."""
    if not command.strip() or len(command) > 1200:
        raise ValueError("Enter a task command of up to 1,200 characters.")
    parts = re.split(r"\s*[;\n]+\s*|\s*,\s*(?="+VERBS+r"\b)|\s+(?:and then|then|and)\s+(?="+VERBS+r"\b)", command.strip(), flags=re.I)
    drafts = []
    if len(parts) > 12:
        raise ValueError("Create up to 12 tasks at once.")
    for part in parts:
        title = part.strip(" ,.")
        if not title: continue
        title = re.sub(r"^(?:please\s+)?(?:add|create|schedule|remind me to)\s+(?:a\s+task\s+(?:to\s+)?)?", "", title, flags=re.I)
        due, at = "", ""
        iso = re.search(r"\b\d{4}-\d{2}-\d{2}\b", title)
        if iso:
            try: due = date.fromisoformat(iso.group()).isoformat()
            except ValueError: raise ValueError("One of the dates is invalid.")
            title = title[:iso.start()] + title[iso.end():]
        rel = re.search(r"\b(today|tomorrow)(?:\s+(morning|afternoon|evening))?\b|\b(this morning|this afternoon|this evening|tonight|next week|(?:next |on |by )(?:"+"|".join(DAY_NAMES)+r")|in \d{1,3} days?)\b",title,re.I)
        if rel:
            word=(rel.group(1) or rel.group(3)).lower()
            part_of_day=(rel.group(2) or word.replace("this ","")).lower()
            if not due:
                offset=1 if word=="tomorrow" else 7 if word=="next week" else 0
                if word.startswith("in "): offset=int(word.split()[1])
                elif word.split()[-1] in DAY_NAMES:
                    offset=(DAY_NAMES.index(word.split()[-1])-today.weekday()) % 7
                    if word.startswith("next ") and offset==0: offset=7
                due=(today+timedelta(days=offset)).isoformat()
            at={"morning":"09:00","afternoon":"13:00","evening":"18:00","tonight":"19:00"}.get(part_of_day,"")
            title=title[:rel.start()]+title[rel.end():]
        time_match = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b|\bat\s+(\d{1,2}):(\d{2})\b", title, re.I)
        if time_match:
            h,m,period,h24,m24 = time_match.groups()
            hour,minute = int(h or h24),int(m or m24 or 0)
            if period:
                if not 1<=hour<=12: raise ValueError("One of the times is invalid.")
                hour = hour%12 + (12 if period.lower()=="pm" else 0)
            if hour>23 or minute>59: raise ValueError("One of the times is invalid.")
            at = f"{hour:02d}:{minute:02d}"
            due = due or today.isoformat()
            title = title[:time_match.start()] + title[time_match.end():]
        priority = "medium"
        priority_match = re.search(r"\b(high|medium|low) priority\b|\b(urgent)\b",title,re.I)
        if priority_match:
            priority = (priority_match.group(1) or "high").lower()
            title = title[:priority_match.start()] + title[priority_match.end():]
        title = re.sub(r"\b(?:on|by|at|for)\s*$", "", title, flags=re.I)
        title = re.sub(r"\s+", " ", title).strip(" ,.-")
        matches = [p for p in projects if re.search(r"(?<!\w)"+re.escape(p["title"])+r"(?!\w)", part, re.I)]
        if not matches:
            words=set(re.findall(r"[\w-]+",part.casefold()))
            common={"project","game","world","app","system","website","ui","development","the","and"}
            matches=[p for p in projects if any(len(token)>=5 and token not in common and token in words for token in re.findall(r"[\w-]+",p["title"].casefold()))]
        # A named project is a suggestion, not permission. The save endpoint rechecks it.
        project_id = matches[0]["id"] if len(matches)==1 else projects[0]["id"] if len(projects)==1 else ""
        if not title or len(title)>160:
            raise ValueError("Each task needs a title of 1–160 characters.")
        drafts.append(dict(title=title[0].upper()+title[1:], project_id=project_id, due_date=due, scheduled_time=at, priority=priority))
    if not drafts: raise ValueError("No tasks were found in that command.")
    return drafts

def valid_time(value):
    value = (value or "").strip()
    if value and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError("Use a valid time in HH:MM format.")
    return value or None

def weekly_data(active, today, days=7):
    start = today-timedelta(days=days-1)
    week = []
    for i in range(days):
        day = start+timedelta(days=i)
        key = day.isoformat()
        week.append(dict(day=key,label=day.strftime("%a"),number=day.day,
            created=sum(t["created_at"][:10]==key for t in active),
            completed=sum(bool(t["completed_at"]) and t["completed_at"][:10]==key for t in active),
            due=sum(t["due_date"]==key and t["status"]!="done" for t in active)))
    return week
