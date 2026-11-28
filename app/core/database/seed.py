from datetime import datetime, timedelta, timezone

from sqlalchemy.engine import Connection

from app.common.workflow import STATUS_FLOW
from app.core.credentials import hash_password
from app.dao.auth import create_account
from app.dao.directory import insert_item
from app.models.work_item import defect_transitions, defects, projects, users


def seed_demo(connection: Connection) -> None:
    project_ids = [
        insert_item(connection, projects, {"name": name, "code": code})
        for name, code in [("用户中心", "UC"), ("数据平台", "DP"), ("移动应用", "APP")]
    ]
    user_ids = []
    for name, username in [("林晓", "lin.xiao"), ("陈昊", "chen.hao"), ("周岚", "zhou.lan"), ("许宁", "xu.ning")]:
        create_account(connection, username, hash_password(username))
        user_ids.append(insert_item(connection, users, {
            "name": name, "username": username, "email": username + "@example.com",
        }))
    samples = [
        ("个人资料页头像更新后未刷新", "上传新头像成功后，个人资料页仍显示旧头像。刷新浏览器后可看到新头像。", 1, 4, "测试环境", "closed"),
        ("应用切到后台后消息列表未更新", "应用退到后台并收到新消息后，返回消息列表仍需手动刷新。", 3, 3, "测试环境", "closed"),
        ("仪表盘日期筛选跨月时统计异常", "筛选范围跨月后，汇总值与明细合计不一致。", 2, 2, "预发布环境", "review"),
        ("邀请链接过期后提示不明确", "通过过期邀请链接访问注册页，提示未说明如何重新获取邀请。", 1, 4, "生产环境", "open"),
        ("消息详情返回时列表滚动位置丢失", "从列表中段打开消息详情，再返回列表，页面跳转到顶部。", 3, 3, "测试环境", "in_progress"),
        ("导出报表时日期列格式不一致", "导出按日汇总报表后，同一列同时出现日期文本和日期序号。", 2, 2, "预发布环境", "review"),
        ("部分页面在弱网下重复请求", "在弱网下打开消息页，可观察到同一分页请求重复发出。", 3, None, "开发环境", "open"),
        ("登录后首次进入首页出现空白", "新用户首次登录后，首页业务区显示空白，刷新后恢复。", 1, 1, "测试环境", "in_progress"),
    ]
    now = datetime.now(timezone.utc)
    for index, sample in enumerate(samples, start=1):
        title, actual_result, project, assignee, environment, status = sample
        created_at = now - timedelta(hours=(len(samples) - index) * 4 + 1)
        defect_id = insert_item(connection, defects, {
            "title": title,
            "actual_result": actual_result,
            "project_id": project_ids[project - 1],
            "assignee_id": user_ids[assignee - 1] if assignee is not None else None,
            "environment": environment,
            "status": status,
            "created_at": created_at,
            "updated_at": created_at,
        })
        previous = None
        for state in STATUS_FLOW:
            connection.execute(defect_transitions.insert().values(
                defect_id=defect_id, from_status=previous, to_status=state,
                actor="codex" if previous in ("open", "in_progress") else "ahern", created_at=created_at,
            ))
            if state == status:
                break
            previous = state
