import { describe, expect, it } from "vitest";
import { summariseProgress } from "../src/lib/progress";
import type { Task } from "../src/lib/types";

const tasks: Task[] = [
  {
    id: "t1",
    title: "Feed v2",
    assignee: "u1",
    checklist: [
      { title: "a", completed: true },
      { title: "b", completed: true },
      { title: "c", completed: false }
    ]
  },
  {
    id: "t2",
    title: "Presence audit",
    assignee: "u2",
    checklist: [
      { title: "d", completed: true },
      { title: "e", completed: true }
    ]
  },
  {
    id: "t3",
    title: "Empty states",
    assignee: "u1",
    checklist: []
  }
];

describe("summariseProgress", () => {
  it("counts a task with no checklist as one unfinished item", () => {
    const summary = summariseProgress(tasks, ["u1", "u2"]);
    expect(summary.sprintProgress).toBe(67); // 4 of 6 items
    expect(summary.totalTasks).toBe(3);
    expect(summary.completedTasks).toBe(1);
  });

  it("computes per-member progress from assigned tasks", () => {
    const summary = summariseProgress(tasks, ["u1", "u2", "u3"]);
    expect(summary.memberProgress.u1).toBe(50); // 2 of 4
    expect(summary.memberProgress.u2).toBe(100); // 2 of 2
    expect(summary.memberProgress.u3).toBe(0);
  });

  it("treats a fully checked task as completed", () => {
    const summary = summariseProgress(tasks, []);
    expect(summary.completedTasks).toBe(1);
  });

  it("returns zeros for an empty sprint, matching the backend's early return", () => {
    expect(summariseProgress([], ["u1"])).toEqual({
      sprintProgress: 0,
      totalTasks: 0,
      completedTasks: 0,
      memberProgress: {}
    });
  });
});
