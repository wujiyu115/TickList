# -*- coding: utf-8 -*-

from typing import Dict, List, Optional
from datetime import datetime

class User:
    """用户模型"""
    def __init__(self, id: str, username: str, password: str, email: str = '', role_group: str = 'user'):
        self.id = id
        self.username = username
        self.password = password  # 加密后的密码
        self.email = email
        self.role_group = role_group  # 用户组
        self.created_at = datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'username': self.username,
            'password': self.password,
            'email': self.email,
            'role_group': self.role_group,
            'created_at': self.created_at.isoformat()
        }
    
    def get_name(self) -> str:
        return self.username


class Task:
    """任务模型"""
    def __init__(
        self,
        id: str,
        title: str,
        user_id: str,
        description: str = '',
        content: str = '',
        status: str = 'pending',
        priority: int = 0,
        child_ids: Optional[List[str]] = None,
        list_id: Optional[str] = None,
        start_time: Optional[datetime] = None,
        due_date: Optional[datetime] = None,
        reminder_time: Optional[datetime] = None,
        is_pinned: bool = False,
        tags: Optional[List[str]] = None,
        order: int = 0,
        push_due_notify: bool = False
    ):
        self.id = id
        self.title = title
        self.description = description
        self.content = content  # 检查事项 JSON 字符串
        self.status = status  # pending, in_progress, completed
        self.priority = priority  # 0-4 (0=无, 1=红旗, 2=黄旗, 3=蓝旗, 4=灰旗)
        self.child_ids = child_ids or []
        self.list_id = list_id
        self.user_id = user_id
        self.start_time = start_time
        self.due_date = due_date
        self.reminder_time = reminder_time
        self.is_pinned = is_pinned
        self.tags = tags or []
        self.order = order
        self.push_due_notify = push_due_notify
        self.pomodoro_count = 0       # 累计番茄数
        self.focus_duration = 0        # 累计专注秒数
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
        self.completed_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'content': self.content,
            'status': self.status,
            'priority': self.priority,
            'child_ids': self.child_ids,
            'list_id': self.list_id,
            'user_id': self.user_id,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'due_date': self.due_date.isoformat() if self.due_date else None,
            'reminder_time': self.reminder_time.isoformat() if self.reminder_time else None,
            'is_pinned': self.is_pinned,
            'tags': self.tags,
            'order': self.order,
            'push_due_notify': self.push_due_notify,
            'pomodoro_count': self.pomodoro_count,
            'focus_duration': self.focus_duration,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }
    
    def update_status(self, status: str):
        """更新任务状态"""
        self.status = status
        self.updated_at = datetime.now()
        if status == 'completed':
            self.completed_at = datetime.now()
        elif self.completed_at:
            self.completed_at = None
    
    def update(self, **kwargs):
        """更新任务属性"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()


class FocusSession:
    """专注记录模型"""
    def __init__(
        self,
        id: str = "",
        user_id: str = "",
        task_id: Optional[str] = None,
        type: str = "pomodoro",  # "pomodoro" / "stopwatch"
        duration: int = 0,
        started_at: str = "",
        ended_at: str = "",
        created_at: Optional[datetime] = None,
        client_session_id: Optional[str] = None
    ):
        self.id = id
        self.user_id = user_id
        self.task_id = task_id
        self.type = type
        self.duration = duration
        self.started_at = started_at
        self.ended_at = ended_at
        self.created_at = created_at or datetime.now()
        self.client_session_id = client_session_id
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'user_id': self.user_id,
            'task_id': self.task_id,
            'type': self.type,
            'duration': self.duration,
            'started_at': self.started_at,
            'ended_at': self.ended_at,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            'client_session_id': self.client_session_id,
        }


class TaskStatistics:
    """任务统计模型"""
    def __init__(
        self,
        user_id: str,
        date: datetime,
        total_tasks: int = 0,
        completed_tasks: int = 0,
        pending_tasks: int = 0,
        in_progress_tasks: int = 0
    ):
        self.user_id = user_id
        self.date = date
        self.total_tasks = total_tasks
        self.completed_tasks = completed_tasks
        self.pending_tasks = pending_tasks
        self.in_progress_tasks = in_progress_tasks
        self.completion_rate = (
            (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
        )
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'user_id': self.user_id,
            'date': self.date.isoformat() if isinstance(self.date, datetime) else self.date,
            'total_tasks': self.total_tasks,
            'completed_tasks': self.completed_tasks,
            'pending_tasks': self.pending_tasks,
            'in_progress_tasks': self.in_progress_tasks,
            'completion_rate': round(self.completion_rate, 2),
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }


class Countdown:
    """倒数日模型"""
    def __init__(
        self,
        id: str,
        title: str,
        target_date: datetime,
        user_id: str,
        category: str = 'custom',
        is_pinned: bool = False,
        color: str = '',
        repeat_annually: bool = False,
        note: str = '',
        push_due_notify: bool = False,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self.id = id
        self.title = title
        self.target_date = target_date
        self.user_id = user_id
        self.category = category  # birthday/anniversary/holiday/custom
        self.is_pinned = is_pinned
        self.color = color
        self.repeat_annually = repeat_annually
        self.note = note
        self.push_due_notify = push_due_notify
        self.created_at = created_at or datetime.now()
        self.updated_at = updated_at or datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'title': self.title,
            'target_date': self.target_date.isoformat() if isinstance(self.target_date, datetime) else self.target_date,
            'user_id': self.user_id,
            'category': self.category,
            'is_pinned': self.is_pinned,
            'color': self.color,
            'repeat_annually': self.repeat_annually,
            'note': self.note,
            'push_due_notify': self.push_due_notify,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            'updated_at': self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at,
        }

    def update(self, **kwargs):
        """更新倒数日属性"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()


class TaskList:
    """清单模型"""
    def __init__(
        self,
        id: str,
        name: str,
        user_id: str,
        type: str = 'list',  # 'folder' | 'list'
        parent_id: Optional[str] = None,
        color: str = '#1677ff',
        font_color: Optional[str] = None,
        order: int = 0,
        is_archived: bool = False,
        is_pinned: bool = False,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self.id = id
        self.name = name
        self.user_id = user_id
        self.type = type
        self.parent_id = parent_id
        self.color = color
        self.font_color = font_color
        self.order = order
        self.is_archived = is_archived
        self.is_pinned = is_pinned
        self.created_at = created_at or datetime.now()
        self.updated_at = updated_at or datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'name': self.name,
            'user_id': self.user_id,
            'type': self.type,
            'parent_id': self.parent_id,
            'color': self.color,
            'font_color': self.font_color,
            'order': self.order,
            'is_archived': self.is_archived,
            'is_pinned': self.is_pinned,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            'updated_at': self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at,
        }

    def update(self, **kwargs):
        """更新清单属性"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()


class Tag:
    """标签模型"""
    def __init__(
        self,
        id: str,
        name: str,
        user_id: str,
        color: str = '#1677ff',
        created_at: Optional[datetime] = None
    ):
        self.id = id
        self.name = name
        self.user_id = user_id
        self.color = color
        self.created_at = created_at or datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'name': self.name,
            'user_id': self.user_id,
            'color': self.color,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
        }


class Filter:
    """过滤器模型"""
    def __init__(
        self,
        id: str,
        name: str,
        user_id: str,
        conditions: Dict = None,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self.id = id
        self.name = name
        self.user_id = user_id
        self.conditions = conditions or {}
        # conditions 结构示例:
        # {
        #   "list_id": "xxx",        # 清单ID，None表示所有
        #   "tags": ["tag1"],         # 标签列表
        #   "date_range": "today",    # 日期范围: today/week/month/all
        #   "priority": [1, 2],       # 优先级列表
        #   "status": "pending",      # 状态
        #   "keyword": "搜索词",      # 内容包含
        # }
        self.created_at = created_at or datetime.now()
        self.updated_at = updated_at or datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'name': self.name,
            'user_id': self.user_id,
            'conditions': self.conditions,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            'updated_at': self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at,
        }
    
    def update(self, **kwargs):
        """更新过滤器属性"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()


class UserSettings:
    """用户设置模型"""
    def __init__(
        self,
        user_id: str,
        # 外观设置
        theme: str = "default",                    # 配色方案: default/blue/green/purple/orange/rose/dark/midnight
        language: str = "zh-CN",                   # 语言: zh-CN/en-US
        # 任务默认设置
        default_view: str = "tasks",               # 默认视图: tasks/calendar/statistics/pomodoro
        default_task_view: str = "list",           # 默认任务视图模式: list/kanban
        default_priority: int = 0,                 # 默认优先级: 0-4
        default_list_id: Optional[str] = None,     # 默认清单ID
        # 日期与时间
        week_start_day: int = 1,                   # 周起始日: 0=周日, 1=周一
        date_format: str = "MM-DD",                # 日期格式: MM-DD/DD-MM/YYYY-MM-DD
        time_format: str = "24h",                  # 时间格式: 24h/12h
        timezone: str = "Asia/Shanghai",           # 时区
        # 番茄钟设置
        pomodoro_duration: int = 25,               # 番茄钟时长（分钟）
        short_break_duration: int = 5,             # 短休息时长
        long_break_duration: int = 15,             # 长休息时长
        pomodoro_auto_start: bool = False,         # 是否自动开始下一个
        focus_min_duration: int = 5,               # 最短专注时长（分钟）
        # 通知设置
        notification_enabled: bool = True,         # 是否启用通知
        notification_sound: bool = True,           # 是否播放提示音
        # 推送设置
        push_enabled: bool = False,                # 全局推送开关
        push_channels: str = "[]",                 # 推送渠道配置 JSON 字符串
        push_interval: int = 30,                   # 推送检查间隔（分钟）
        push_batch_size: int = 5,                  # 每次推送合并的最大条数
        # 时间戳
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self.user_id = user_id
        # 外观设置
        self.theme = theme
        self.language = language
        # 任务默认设置
        self.default_view = default_view
        self.default_task_view = default_task_view
        self.default_priority = default_priority
        self.default_list_id = default_list_id
        # 日期与时间
        self.week_start_day = week_start_day
        self.date_format = date_format
        self.time_format = time_format
        self.timezone = timezone
        # 番茄钟设置
        self.pomodoro_duration = pomodoro_duration
        self.short_break_duration = short_break_duration
        self.long_break_duration = long_break_duration
        self.pomodoro_auto_start = pomodoro_auto_start
        self.focus_min_duration = focus_min_duration
        # 通知设置
        self.notification_enabled = notification_enabled
        self.notification_sound = notification_sound
        # 推送设置
        self.push_enabled = push_enabled
        self.push_channels = push_channels
        self.push_interval = push_interval
        self.push_batch_size = push_batch_size
        # 时间戳
        self.created_at = created_at or datetime.now()
        self.updated_at = updated_at or datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'user_id': self.user_id,
            'theme': self.theme,
            'language': self.language,
            'default_view': self.default_view,
            'default_task_view': self.default_task_view,
            'default_priority': self.default_priority,
            'default_list_id': self.default_list_id,
            'week_start_day': self.week_start_day,
            'date_format': self.date_format,
            'time_format': self.time_format,
            'timezone': self.timezone,
            'pomodoro_duration': self.pomodoro_duration,
            'short_break_duration': self.short_break_duration,
            'long_break_duration': self.long_break_duration,
            'pomodoro_auto_start': self.pomodoro_auto_start,
            'focus_min_duration': self.focus_min_duration,
            'notification_enabled': self.notification_enabled,
            'notification_sound': self.notification_sound,
            'push_enabled': self.push_enabled,
            'push_channels': self.push_channels,
            'push_interval': self.push_interval,
            'push_batch_size': self.push_batch_size,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            'updated_at': self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at,
        }
    
    def update(self, **kwargs):
        """更新用户设置属性"""
        for key, value in kwargs.items():
            if hasattr(self, key) and key != 'user_id':  # 不允许修改 user_id
                setattr(self, key, value)
        self.updated_at = datetime.now()
    
    @staticmethod
    def get_default_settings(user_id: str) -> Dict:
        """获取默认设置字典"""
        return UserSettings(user_id=user_id).to_dict()

class Counter:
    """计数器模型"""
    def __init__(
        self,
        id: str,
        title: str,
        user_id: str,
        initial_value: int = 0,
        current_value: int = 0,
        step: int = 1,
        target_value: Optional[int] = None,
        is_completed: bool = False,
        is_pinned: bool = False,
        color: str = '',
        note: str = '',
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self.id = id
        self.title = title
        self.user_id = user_id
        self.initial_value = initial_value
        self.current_value = current_value
        self.step = step
        self.target_value = target_value
        self.is_completed = is_completed
        self.is_pinned = is_pinned
        self.color = color
        self.note = note
        self.created_at = created_at or datetime.now()
        self.updated_at = updated_at or datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'title': self.title,
            'user_id': self.user_id,
            'initial_value': self.initial_value,
            'current_value': self.current_value,
            'step': self.step,
            'target_value': self.target_value,
            'is_completed': self.is_completed,
            'is_pinned': self.is_pinned,
            'color': self.color,
            'note': self.note,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            'updated_at': self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at,
        }

    def update(self, **kwargs):
        """更新计数器属性"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()

class CounterHistory:
    """计数器操作历史模型"""
    def __init__(
        self,
        id: str,
        counter_id: str,
        user_id: str,
        action: str,
        change_value: int,
        before_value: int,
        after_value: int,
        created_at: Optional[datetime] = None
    ):
        self.id = id
        self.counter_id = counter_id
        self.user_id = user_id
        self.action = action
        self.change_value = change_value
        self.before_value = before_value
        self.after_value = after_value
        self.created_at = created_at or datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'counter_id': self.counter_id,
            'user_id': self.user_id,
            'action': self.action,
            'change_value': self.change_value,
            'before_value': self.before_value,
            'after_value': self.after_value,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
        }

class NoteFolder:
    """笔记文件夹模型"""
    def __init__(
        self,
        id: str,
        name: str,
        user_id: str,
        parent_id: Optional[str] = None,
        color: str = '#1677ff',
        order: int = 0,
        password_hash: Optional[str] = None,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self.id = id
        self.name = name
        self.user_id = user_id
        self.parent_id = parent_id
        self.color = color
        self.order = order
        self.password_hash = password_hash
        self.created_at = created_at or datetime.now()
        self.updated_at = updated_at or datetime.now()
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'name': self.name,
            'user_id': self.user_id,
            'parent_id': self.parent_id,
            'color': self.color,
            'order': self.order,
            'password_hash': self.password_hash,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            'updated_at': self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at,
        }

    def update(self, **kwargs):
        """更新文件夹属性"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()

class Note:
    """笔记模型"""
    def __init__(
        self,
        id: str,
        title: str,
        user_id: str,
        content: str = '',
        folder_id: Optional[str] = None,
        is_pinned: bool = False,
        color: str = '',
        order: int = 0,
        tags: Optional[List[str]] = None,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self.id = id
        self.title = title
        self.content = content
        self.user_id = user_id
        self.folder_id = folder_id
        self.is_pinned = is_pinned
        self.color = color
        self.order = order
        self.tags = tags or []
        self.created_at = created_at or datetime.now()
        self.updated_at = updated_at or datetime.now()

    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'user_id': self.user_id,
            'folder_id': self.folder_id,
            'is_pinned': self.is_pinned,
            'color': self.color,
            'order': self.order,
            'tags': self.tags,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            'updated_at': self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at,
        }

    def update(self, **kwargs):
        """更新笔记属性"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()
