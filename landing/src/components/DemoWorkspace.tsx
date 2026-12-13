import { useMemo, useState } from "react";
import { addItem, filterFeed, mergeInto, relativeTime, sortFeed } from "../lib/feed";
import { summariseProgress } from "../lib/progress";
import { findDuplicate } from "../lib/similarity";
import { MEMBERS, SAMPLES, SEED_CONTEXTS, SEED_TASKS } from "../data/demo";
import type { ContextItem, Task } from "../lib/types";

const NOW = Date.now();
const START = sortFeed(SEED_CONTEXTS.map((item) => ({ ...item, createdAt: NOW - item.createdAt })));

interface Pending {
  text: string;
  match: { id: string; title: string; score: number; reason: string };
}

function isUrl(value: string): boolean {
  return /^https?:\/\//i.test(value.trim());
}

function titleFromUrl(value: string): string {
  try {
    const url = new URL(value.trim());
    return url.hostname.replace(/^www\./, "") + (url.pathname === "/" ? "" : url.pathname);
  } catch {
    return "Shared link";
  }
}

export default function DemoWorkspace() {
  const [feed, setFeed] = useState<ContextItem[]>(START);
  const [tasks, setTasks] = useState<Task[]>(SEED_TASKS);
  const [draft, setDraft] = useState("");
  const [query, setQuery] = useState("");
  const [memberId, setMemberId] = useState<string | null>(null);
  const [pending, setPending] = useState<Pending | null>(null);
  const [announcement, setAnnouncement] = useState("Demonstration ready.");

  const progress = useMemo(
    () => summariseProgress(tasks, MEMBERS.map((member) => member.id)),
    [tasks]
  );
  const visible = useMemo(() => filterFeed(feed, { memberId, query }), [feed, memberId, query]);

  const memberName = (id: string) => MEMBERS.find((member) => member.id === id)?.name ?? id;

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!text) return;

    const url = isUrl(text);
    const sameUrl = url ? feed.find((item) => item.url && item.url.toLowerCase() === text.toLowerCase()) : undefined;
    if (sameUrl) {
      setPending({
        text,
        match: { id: sameUrl.id, title: sameUrl.title, score: 1, reason: "the same URL is already in the feed" }
      });
      return;
    }
    const match = findDuplicate(text, feed.map((item) => ({ id: item.id, title: item.title, summary: item.summary })));
    if (match) {
      setPending({
        text,
        match: { ...match, reason: `${Math.round(match.score * 100)}% word overlap with a shared item` }
      });
      return;
    }
    commit(text);
  }

  function commit(text: string) {
    const url = isUrl(text);
    const item: ContextItem = {
      id: `ctx-${Math.random().toString(36).slice(2, 9)}`,
      type: url ? "page" : "highlight",
      title: url ? titleFromUrl(text) : text.slice(0, 64) + (text.length > 64 ? "..." : ""),
      url: url ? text.trim() : undefined,
      summary: url ? "Shared link. The demo does not fetch the page, the extension would store its summary." : text,
      authorId: "user-1",
      createdAt: Date.now(),
      mentions: 1,
      contributors: ["user-1"]
    };
    setFeed((current) => addItem(current, item));
    setDraft("");
    setPending(null);
    setAnnouncement(`Shared "${item.title}" to the workspace feed.`);
  }

  function handleMerge() {
    if (!pending) return;
    setFeed((current) => mergeInto(current, pending.match.id, "user-1"));
    setAnnouncement(`Merged into "${pending.match.title}". Mention count went up by one.`);
    setDraft("");
    setPending(null);
  }

  function toggleChecklist(taskId: string, index: number) {
    setTasks((current) =>
      current.map((task) =>
        task.id === taskId
          ? {
              ...task,
              checklist: task.checklist.map((item, i) => (i === index ? { ...item, completed: !item.completed } : item))
            }
          : task
      )
    );
    setAnnouncement("Checklist updated. Sprint progress recalculated.");
  }

  function reset() {
    setFeed(START);
    setTasks(SEED_TASKS);
    setDraft("");
    setQuery("");
    setMemberId(null);
    setPending(null);
    setAnnouncement("Demo reset to the seeded workspace.");
  }

  return (
    <div className="demo">
      <div className="demo__bar">
        <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", flexWrap: "wrap" }}>
          <span className="demo__badge">Demonstration</span>
          <span className="demo__title">TeamOS workspace, running in this page</span>
        </div>
        <button type="button" className="btn btn--ghost btn--sm" onClick={reset}>
          Reset demo
        </button>
      </div>

      <div className="demo__body">
        <div className="demo__side">
          <div>
            <p className="demo__label">Presence</p>
            <div style={{ display: "grid", gap: "0.15rem" }}>
              {MEMBERS.map((member) => (
                <button
                  key={member.id}
                  type="button"
                  className="member"
                  aria-pressed={memberId === member.id}
                  onClick={() => setMemberId(memberId === member.id ? null : member.id)}
                >
                  <span className="member__avatar" aria-hidden="true">
                    {member.initials}
                  </span>
                  <span>
                    <span className="member__name">
                      <span
                        className={`dot${member.status === "busy" ? " dot--busy" : member.status === "idle" ? " dot--idle" : ""}`}
                        aria-hidden="true"
                      />
                      {member.name}
                      <span className="sr-only">, {member.status}</span>
                    </span>
                    <span className="member__act">{member.activity}</span>
                  </span>
                </button>
              ))}
            </div>
            {memberId && (
              <button type="button" className="btn btn--ghost btn--sm" style={{ marginTop: "0.4rem" }} onClick={() => setMemberId(null)}>
                Show everyone
              </button>
            )}
          </div>

          <div>
            <p className="demo__label">Sprint</p>
            <div className="stat">
              <span>Progress</span>
              <strong>{progress.sprintProgress}%</strong>
            </div>
            <div className="bar" role="img" aria-label={`Sprint progress ${progress.sprintProgress} percent`}>
              <span style={{ width: `${progress.sprintProgress}%` }} />
            </div>
            <div className="stat" style={{ marginTop: "0.5rem" }}>
              <span>
                {progress.completedTasks} of {progress.totalTasks} tasks complete
              </span>
            </div>
            <div className="progress-list" style={{ marginTop: "0.5rem" }}>
              {MEMBERS.map((member) => (
                <div className="progress-row" key={member.id}>
                  <div className="progress-row__top">
                    <span>{member.name}</span>
                    <span>{progress.memberProgress[member.id] ?? 0}%</span>
                  </div>
                  <div className="bar">
                    <span style={{ width: `${progress.memberProgress[member.id] ?? 0}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div>
            <p className="demo__label">Checklists</p>
            <div style={{ display: "grid", gap: "0.5rem" }}>
              {tasks.map((task) => (
                <fieldset key={task.id} style={{ border: "1px solid var(--line)", borderRadius: "9px", padding: "0.5rem 0.6rem", margin: 0 }}>
                  <legend style={{ fontSize: "0.72rem", color: "var(--muted)", padding: "0 0.25rem" }}>{task.title}</legend>
                  {task.checklist.map((item, index) => (
                    <label
                      key={item.title}
                      style={{ display: "flex", gap: "0.45rem", alignItems: "center", fontSize: "0.74rem", color: "var(--muted)", padding: "0.12rem 0" }}
                    >
                      <input
                        type="checkbox"
                        checked={item.completed}
                        onChange={() => toggleChecklist(task.id, index)}
                        style={{ accentColor: "#38bdf8", width: "14px", height: "14px" }}
                      />
                      <span style={{ textDecoration: item.completed ? "line-through" : "none" }}>{item.title}</span>
                    </label>
                  ))}
                </fieldset>
              ))}
            </div>
          </div>
        </div>

        <div className="demo__main">
          <form className="composer" onSubmit={handleSubmit}>
            <label className="demo__label" htmlFor="demo-share">
              Share to the feed
            </label>
            <textarea
              id="demo-share"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Paste a URL or type a note the team should keep..."
              aria-describedby="demo-share-hint"
            />
            <div className="composer__row">
              <span className="composer__hint" id="demo-share-hint">
                Duplicate check runs before anything is added.
              </span>
              <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                <button type="button" className="btn btn--ghost btn--sm" onClick={() => setDraft(SAMPLES.duplicate)}>
                  Try a duplicate
                </button>
                <button type="button" className="btn btn--ghost btn--sm" onClick={() => setDraft(SAMPLES.fresh)}>
                  Try a new note
                </button>
                <button type="submit" className="btn btn--primary btn--sm">
                  Share
                </button>
              </div>
            </div>
          </form>

          {pending && (
            <div className="dup" role="alert">
              <span>
                <strong>Similar item found.</strong> {pending.match.reason}: "{pending.match.title}".
              </span>
              <div className="dup__actions">
                <button type="button" className="btn btn--primary btn--sm" onClick={handleMerge}>
                  Merge into existing
                </button>
                <button type="button" className="btn btn--ghost btn--sm" onClick={() => commit(pending.text)}>
                  Share anyway
                </button>
                <button
                  type="button"
                  className="btn btn--ghost btn--sm"
                  onClick={() => {
                    setPending(null);
                    setAnnouncement("Share cancelled.");
                  }}
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          <div>
            <label className="demo__label" htmlFor="demo-search">
              Search the feed
            </label>
            <input
              id="demo-search"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search titles, notes and URLs"
              style={{
                width: "100%",
                minHeight: "40px",
                background: "rgba(2, 8, 23, 0.7)",
                border: "1px solid var(--line-strong)",
                borderRadius: "9px",
                color: "var(--text)",
                padding: "0.5rem 0.7rem",
                font: "inherit",
                fontSize: "0.86rem"
              }}
            />
          </div>

          <div className="feed">
            {visible.length === 0 && (
              <p className="feed__empty">
                Nothing matches{memberId ? ` ${memberName(memberId)}'s shares` : ""}
                {query ? ` and "${query}"` : ""}. Clear the filter or share something new.
              </p>
            )}
            {visible.map((item) => (
              <article className="feed__item" key={item.id}>
                <div className="feed__top">
                  <h3 className="feed__title">
                    {item.url ? (
                      <a href={item.url} target="_blank" rel="noreferrer noopener">
                        {item.title}
                      </a>
                    ) : (
                      item.title
                    )}
                  </h3>
                  <span className="feed__type">{item.type}</span>
                </div>
                <p className="feed__summary">{item.summary}</p>
                <div className="feed__foot">
                  <span>
                    {item.contributors.map(memberName).join(", ")}
                    {item.mentions > 1 ? ` · ${item.mentions} mentions` : ""}
                  </span>
                  <span>{relativeTime(item.createdAt, Date.now())}</span>
                </div>
              </article>
            ))}
          </div>
        </div>
      </div>

      <div className="demo__foot">
        <span>
          Demonstration only. It runs the backend's duplicate rule (cosine similarity, 0.8 threshold) and progress rule in your browser with sample data.
        </span>
        <span aria-live="polite" role="status">
          {announcement}
        </span>
      </div>
    </div>
  );
}
