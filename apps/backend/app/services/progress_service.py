from typing import Dict, Any
from app.core.store import db


class ProgressService:
    def get_progress_summary(self, workspace_id: str) -> Dict[str, Any]:
        """Aggregates sprint progress from every checklist item in the workspace (FR-33, FR-34)."""
        all_tasks = [t for t in db.tasks.values() if t["workspace_id"] == workspace_id]
        if not all_tasks:
            return {
                "sprint_progress": 0,
                "total_tasks": 0,
                "completed_tasks": 0,
                "individual_progress": {},
                "member_progress": {},
            }

        total_items = 0
        completed_items = 0
        completed_tasks = 0

        for task in all_tasks:
            if task["status"] == "completed":
                completed_tasks += 1
            if task["checklist"]:
                total_items += len(task["checklist"])
                completed_items += sum(1 for item in task["checklist"] if item["completed"])
            else:
                total_items += 1
                if task["status"] == "completed":
                    completed_items += 1

        sprint_progress = int((completed_items / total_items) * 100) if total_items else 0

        individual_progress: Dict[str, int] = {}
        for member in db.workspace_members(workspace_id):
            member_tasks = [t for t in all_tasks if t["assignee"] == member["user_id"]]
            if not member_tasks:
                member["progress"] = 0
                individual_progress[member["display_name"]] = 0
                continue
            m_total = 0
            m_done = 0
            for task in member_tasks:
                if task["checklist"]:
                    m_total += len(task["checklist"])
                    m_done += sum(1 for item in task["checklist"] if item["completed"])
                else:
                    m_total += 1
                    if task["status"] == "completed":
                        m_done += 1
            percent = int((m_done / m_total) * 100) if m_total else 0
            member["progress"] = percent
            individual_progress[member["display_name"]] = percent

        return {
            "sprint_progress": sprint_progress,
            "total_tasks": len(all_tasks),
            "completed_tasks": completed_tasks,
            # individual_progress is the key the panel has always read; member_progress
            # is the same mapping under the name the landing demo uses.
            "individual_progress": individual_progress,
            "member_progress": individual_progress,
        }
