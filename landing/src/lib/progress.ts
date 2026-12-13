import type { Task } from "./types";

export interface ProgressSummary {
  sprintProgress: number;
  totalTasks: number;
  completedTasks: number;
  memberProgress: Record<string, number>;
}

/**
 * Browser port of apps/backend/app/services/progress_service.py. Sprint progress
 * is the share of checklist items completed across every task; a task with no
 * checklist counts as one item. Member progress is the same ratio over the tasks
 * assigned to that member.
 */
export function summariseProgress(tasks: Task[], memberIds: string[]): ProgressSummary {
  if (tasks.length === 0) {
    return { sprintProgress: 0, totalTasks: 0, completedTasks: 0, memberProgress: {} };
  }

  let totalItems = 0;
  let completedItems = 0;
  let completedTasks = 0;

  for (const task of tasks) {
    if (task.checklist.length === 0) {
      totalItems += 1;
      if (taskCompleted(task)) completedItems += 1;
    } else {
      totalItems += task.checklist.length;
      completedItems += task.checklist.filter((item) => item.completed).length;
    }
    if (taskCompleted(task)) completedTasks += 1;
  }

  const memberProgress: Record<string, number> = {};
  for (const memberId of memberIds) {
    const owned = tasks.filter((task) => task.assignee === memberId);
    if (owned.length === 0) {
      memberProgress[memberId] = 0;
      continue;
    }
    let memberTotal = 0;
    let memberDone = 0;
    for (const task of owned) {
      if (task.checklist.length === 0) {
        memberTotal += 1;
        if (taskCompleted(task)) memberDone += 1;
      } else {
        memberTotal += task.checklist.length;
        memberDone += task.checklist.filter((item) => item.completed).length;
      }
    }
    memberProgress[memberId] = memberTotal === 0 ? 0 : Math.round((memberDone / memberTotal) * 100);
  }

  return {
    sprintProgress: totalItems === 0 ? 0 : Math.round((completedItems / totalItems) * 100),
    totalTasks: tasks.length,
    completedTasks,
    memberProgress
  };
}

function taskCompleted(task: Task): boolean {
  return task.checklist.length > 0 && task.checklist.every((item) => item.completed);
}
