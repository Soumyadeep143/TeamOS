import React, { useCallback, useEffect, useState } from "react";
import { addComment, createTask, listComments, listTasks, updateTask } from "@teamos/sdk";
import type { Task, TaskComment } from "@teamos/types";
import { useWorkspaceSocket } from "../hooks/useWorkspaceSocket";
import { readStoredSession } from "../session";

const TASK_EVENTS = new Set(["TASK_CREATED", "TASK_UPDATED", "TASK_COMPLETED", "PROGRESS_UPDATED"]);

/**
 * Due dates arrive as plain ISO dates, not timestamps, because "due Thursday" means the
 * whole of Thursday wherever you are reading it. "Today" and "tomorrow" are spelled out
 * since those are what people actually scan for.
 */
export function formatDueDate(dueDate: string): string {
  const [year, month, day] = dueDate.split("-").map(Number);
  const due = new Date(year, month - 1, day);
  const today = new Date();
  const startOfToday = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const days = Math.round((due.getTime() - startOfToday.getTime()) / 86400000);

  if (days === 0) return "Due today";
  if (days === 1) return "Due tomorrow";
  if (days === -1) return "Due yesterday";
  const label = due.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  return days < 0 ? `Was due ${label}` : `Due ${label}`;
}

export function Tasks() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [newTaskTitle, setNewTaskTitle] = useState("");
  const [newTaskDueDate, setNewTaskDueDate] = useState("");
  const [expandedTaskId, setExpandedTaskId] = useState<string | null>(null);
  const [comments, setComments] = useState<Record<string, TaskComment[]>>({});
  const [commentDraft, setCommentDraft] = useState("");
  const [commentError, setCommentError] = useState<string | null>(null);
  const [currentUserId, setCurrentUserId] = useState<string | null>(null);

  useEffect(() => {
    // A new task is assigned to whoever is signed in, not to a fixed id.
    readStoredSession().then((session) => setCurrentUserId(session?.userId ?? null));
  }, []);

  const fetchTasks = useCallback(async () => {
    try {
      const data = await listTasks();
      setTasks(data);
    } catch (error) {
      console.error("Error fetching tasks:", error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchTasks();
    // Safety-net poll in case the WebSocket drops (FR-67 auto-reconnect).
    const interval = setInterval(fetchTasks, 15000);
    return () => clearInterval(interval);
  }, [fetchTasks]);

  useWorkspaceSocket((message) => {
    if (TASK_EVENTS.has(message.event)) {
      fetchTasks();
    }
  });

  const handleCreateTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTaskTitle.trim()) return;

    try {
      await createTask({
        title: newTaskTitle,
        assignee: currentUserId ?? undefined,
        checklist: [],
        // Empty means no date, which is different from "due today".
        due_date: newTaskDueDate || null
      });
      setNewTaskTitle("");
      setNewTaskDueDate("");
      fetchTasks();
    } catch (error) {
      console.error("Error creating task:", error);
    }
  };

  const handleToggleChecklist = async (taskId: string, itemIdx: number) => {
    // Find task in local state
    const task = tasks.find((t) => t.task_id === taskId);
    if (!task) return;

    // Deep copy checklist
    const updatedChecklist = task.checklist.map((item, idx) => {
      if (idx === itemIdx) {
        return { ...item, completed: !item.completed };
      }
      return item;
    });

    try {
      // Optimistically update local state
      setTasks((prev) =>
        prev.map((t) => {
          if (t.task_id === taskId) {
            // Recalculate progress for local display
            const total = updatedChecklist.length;
            const completed = updatedChecklist.filter((c) => c.completed).length;
            const localProgress = total > 0 ? Math.round((completed / total) * 100) : 0;
            return {
              ...t,
              checklist: updatedChecklist,
              progress: localProgress,
              status: localProgress === 100 ? "completed" : localProgress > 0 ? "in-progress" : "todo"
            };
          }
          return t;
        })
      );

      const updatedTask = await updateTask(taskId, { checklist: updatedChecklist });
      // Sync with actual backend values
      setTasks((prev) => prev.map((t) => (t.task_id === taskId ? updatedTask : t)));
    } catch (error) {
      console.error("Error updating task:", error);
      fetchTasks(); // rollback on error
    }
  };

  const addChecklistItem = async (taskId: string, itemTitle: string) => {
    if (!itemTitle.trim()) return;
    const task = tasks.find((t) => t.task_id === taskId);
    if (!task) return;

    const updatedChecklist = [...task.checklist, { title: itemTitle, completed: false }];

    try {
      await updateTask(taskId, { checklist: updatedChecklist });
      fetchTasks();
    } catch (error) {
      console.error("Error adding checklist item:", error);
    }
  };

  const loadComments = useCallback(async (taskId: string) => {
    try {
      const found = await listComments(taskId);
      setComments((prev) => ({ ...prev, [taskId]: found }));
    } catch (error) {
      console.error("Error loading comments:", error);
    }
  }, []);

  const toggleExpand = (taskId: string) => {
    const next = expandedTaskId === taskId ? null : taskId;
    setExpandedTaskId(next);
    setCommentDraft("");
    setCommentError(null);
    if (next) loadComments(next);
  };

  const handleAddComment = async (taskId: string) => {
    const body = commentDraft.trim();
    if (!body) return;
    try {
      await addComment(taskId, body);
      setCommentDraft("");
      setCommentError(null);
      await loadComments(taskId);
    } catch (error) {
      setCommentError(error instanceof Error ? error.message : "Could not post that comment.");
    }
  };

  if (loading && tasks.length === 0) {
    return <div style={{ color: "#94a3b8", textAlign: "center", padding: "16px" }}>Loading tasks...</div>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
      {/* Create Task Form: title on its own row, date and button below, so nothing
          overflows a 430px panel or a narrower one. */}
      <form onSubmit={handleCreateTask} style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
        <input
          type="text"
          value={newTaskTitle}
          onChange={(e) => setNewTaskTitle(e.target.value)}
          placeholder="Add new task title..."
          style={{
            width: "100%",
            boxSizing: "border-box",
            backgroundColor: "#1e293b",
            color: "white",
            border: "1px solid #334155",
            borderRadius: "6px",
            padding: "8px 12px",
            fontSize: "13px"
          }}
        />
        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          <input
            type="date"
            value={newTaskDueDate}
            onChange={(e) => setNewTaskDueDate(e.target.value)}
            aria-label="Due date for the new task"
            style={{
              flex: "1 1 auto",
              minWidth: 0,
              backgroundColor: "#1e293b",
              color: "#e2e8f0",
              border: "1px solid #334155",
              borderRadius: "6px",
              padding: "8px 10px",
              fontSize: "12px",
              colorScheme: "dark"
            }}
          />
          <button
            type="submit"
            style={{
              flex: "0 0 auto",
              backgroundColor: "#3b82f6",
              color: "white",
              border: "none",
              borderRadius: "6px",
              padding: "8px 16px",
              fontSize: "12px",
              fontWeight: 600,
              cursor: "pointer"
            }}>
            Create
          </button>
        </div>
      </form>

      {/* Task List */}
      <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
        {tasks.map((task) => {
          const isExpanded = expandedTaskId === task.task_id;
          const statusColors: Record<string, string> = {
            todo: "#cbd5e1",
            "in-progress": "#f59e0b",
            completed: "#10b981"
          };
          const currentStatusColor = statusColors[task.status] || "#cbd5e1";

          return (
            <div
              key={task.task_id}
              style={{
                backgroundColor: "#1e293b",
                borderRadius: "8px",
                border: "1px solid #334155",
                overflow: "hidden"
              }}>
              {/* Task Header */}
              <div
                onClick={() => toggleExpand(task.task_id)}
                style={{
                  padding: "12px",
                  cursor: "pointer",
                  display: "flex",
                  flexDirection: "column",
                  gap: "6px",
                  userSelect: "none"
                }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "8px" }}>
                  <span style={{ fontSize: "14px", fontWeight: 600, color: "#f8fafc" }}>{task.title}</span>
                  <span style={{ fontSize: "12px", fontWeight: 700, color: "#3b82f6" }}>{task.progress}%</span>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px" }}>
                  <span style={{ fontSize: "11px", color: currentStatusColor }}>
                    ● {task.status.toUpperCase()}
                  </span>
                  <span style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                    {task.due_date ? (
                      <span
                        style={{
                          fontSize: "11px",
                          fontWeight: task.overdue ? 700 : 500,
                          color: task.overdue ? "#fca5a5" : "#94a3b8",
                          backgroundColor: task.overdue ? "rgba(239,68,68,0.12)" : "transparent",
                          border: task.overdue ? "1px solid rgba(239,68,68,0.4)" : "1px solid transparent",
                          borderRadius: "999px",
                          padding: task.overdue ? "1px 8px" : "1px 0"
                        }}
                        title={task.overdue ? "Past its due date and not completed" : undefined}>
                        {formatDueDate(task.due_date)}
                      </span>
                    ) : null}
                    <span style={{ fontSize: "11px", color: "#64748b" }}>
                      {task.checklist.length} items
                    </span>
                  </span>
                </div>
                {/* Progress bar */}
                <div style={{ width: "100%", height: "4px", backgroundColor: "#334155", borderRadius: "2px", overflow: "hidden", marginTop: "4px" }}>
                  <div style={{ width: `${task.progress}%`, height: "100%", backgroundColor: currentStatusColor, borderRadius: "2px" }} />
                </div>
              </div>

              {/* Task Expanded Checklist */}
              {isExpanded && (
                <div style={{ padding: "12px", backgroundColor: "#0f172a", borderTop: "1px solid #334155" }}>
                  <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                    {task.checklist.map((item, idx) => (
                      <label
                        key={idx}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: "8px",
                          fontSize: "13px",
                          color: item.completed ? "#64748b" : "#f1f5f9",
                          textDecoration: item.completed ? "line-through" : "none",
                          cursor: "pointer"
                        }}>
                        <input
                          type="checkbox"
                          checked={item.completed}
                          onChange={() => handleToggleChecklist(task.task_id, idx)}
                          style={{ cursor: "pointer" }}
                        />
                        {item.title}
                      </label>
                    ))}

                    {/* Add Checklist Item Box */}
                    <input
                      type="text"
                      placeholder="Add sub-task & press enter..."
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          addChecklistItem(task.task_id, e.currentTarget.value);
                          e.currentTarget.value = "";
                        }
                      }}
                      style={{
                        backgroundColor: "#1e293b",
                        color: "white",
                        border: "1px solid #334155",
                        borderRadius: "4px",
                        padding: "6px 8px",
                        fontSize: "12px",
                        marginTop: "4px"
                      }}
                    />

                    {/* Comments: the discussion about this task, oldest first. */}
                    <div style={{ borderTop: "1px solid #1e293b", marginTop: "8px", paddingTop: "8px" }}>
                      <div style={{ fontSize: "11px", color: "#64748b", marginBottom: "6px" }}>
                        {(comments[task.task_id]?.length ?? 0) === 0
                          ? "No comments yet"
                          : `${comments[task.task_id].length} comment${comments[task.task_id].length === 1 ? "" : "s"}`}
                      </div>
                      {(comments[task.task_id] ?? []).map((comment) => (
                        <div key={comment.comment_id} style={{ marginBottom: "6px" }}>
                          <div style={{ fontSize: "11px", color: "#38bdf8", fontWeight: 600 }}>
                            {comment.author_id}
                          </div>
                          <div style={{ fontSize: "12px", color: "#e2e8f0", lineHeight: 1.4 }}>{comment.body}</div>
                        </div>
                      ))}
                      <div style={{ display: "flex", gap: "6px", marginTop: "6px" }}>
                        <input
                          type="text"
                          value={expandedTaskId === task.task_id ? commentDraft : ""}
                          onChange={(e) => setCommentDraft(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") {
                              e.preventDefault();
                              handleAddComment(task.task_id);
                            }
                          }}
                          placeholder="Add a comment..."
                          aria-label={`Comment on ${task.title}`}
                          style={{
                            flex: "1 1 auto",
                            minWidth: 0,
                            backgroundColor: "#1e293b",
                            color: "white",
                            border: "1px solid #334155",
                            borderRadius: "4px",
                            padding: "6px 8px",
                            fontSize: "12px"
                          }}
                        />
                        <button
                          type="button"
                          onClick={() => handleAddComment(task.task_id)}
                          style={{
                            flex: "0 0 auto",
                            backgroundColor: "#334155",
                            color: "#e2e8f0",
                            border: "none",
                            borderRadius: "4px",
                            padding: "6px 10px",
                            fontSize: "11px",
                            fontWeight: 600,
                            cursor: "pointer"
                          }}>
                          Post
                        </button>
                      </div>
                      {commentError ? (
                        <p role="alert" style={{ fontSize: "11px", color: "#fca5a5", margin: "6px 0 0" }}>
                          {commentError}
                        </p>
                      ) : null}
                    </div>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
