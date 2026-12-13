const REPO = "https://github.com/Soumyadeep143/TeamOS";

const STATUS = [
  {
    tone: "ok",
    title: "Builds from source",
    body: "pnpm install and plasmo build produce chrome-mv3-prod. Verified on the commit this page ships with."
  },
  {
    tone: "ok",
    title: "Workspace-scoped auth",
    body: "Every route requires a bearer token and a workspace the caller belongs to. Reading another workspace's feed, tasks or members answers 403, and a test proves it."
  },
  {
    tone: "warn",
    title: "Not in the Chrome Web Store",
    body: "There is no listing. You install it by loading the unpacked build, and this page says so rather than implying a store link."
  },
  {
    tone: "warn",
    title: "AI tab needs a model key",
    body: "The prompt path is wired end to end. Without an LLM key the run logs a failure instead of inventing research."
  }
] as const;

const PILLARS = [
  {
    icon: "◉",
    title: "Presence, without the standup",
    body: "A background worker watches the active tab and reports what each teammate is reading. The panel shows who is online, busy or idle, and the page behind the activity.",
    shot: "/shots/03-team.png",
    alt: "TeamOS side panel showing teammate presence cards with online, busy and idle states",
    code: "apps/extension/src/background/index.ts"
  },
  {
    icon: "◈",
    title: "One shared context feed",
    body: "Share a page, a highlight or a document. Each entry keeps the summary, the source URL and who surfaced it, so a teammate can pick the thread up without asking.",
    shot: "/shots/04-feed.png",
    alt: "TeamOS context feed with shared pages, a highlight and a document, each with a summary and author",
    code: "sidepanel/Feed.tsx"
  },
  {
    icon: "▣",
    title: "Sprint state beside the work",
    body: "Checklists roll up to sprint progress and per-member progress using the same rule the backend runs, so the number next to the work matches the number the team sees.",
    shot: "/shots/05-tasks.png",
    alt: "TeamOS task list with progress bars for three sprint tasks",
    code: "apps/backend/app/services/progress_service.py"
  }
];

const FEATURES = [
  { tab: "Home", body: "Workspace overview: members online, sprint percentage, task counts and the newest shares." },
  { tab: "Team", body: "Presence cards with status, current activity and availability windows per member." },
  { tab: "Feed", body: "Shared pages, highlights and documents, newest first, with author and summary." },
  { tab: "Tasks", body: "Sprint tasks with checklists and progress, recalculated on every change." },
  { tab: "AI Agent", body: "Prompt box that hands work to the Browser Use engine and streams its log lines back over the socket." },
  { tab: "Graph", body: "Knowledge graph of people, sites, topics and technologies pulled from what the team shared." },
  { tab: "Search", body: "Search across everything the workspace has captured, not just the tab you are on." },
  { tab: "Timeline", body: "Chronological record of shares, presence changes and task updates in the workspace." }
];

const GALLERY = [
  { src: "/shots/02-dashboard.png", title: "Home", caption: "Workspace overview with live member count and sprint progress." },
  { src: "/shots/03-team.png", title: "Team", caption: "Presence cards: online, busy and idle, with what each person is reading." },
  { src: "/shots/04-feed.png", title: "Feed", caption: "Pages, highlights and documents shared into one list." },
  { src: "/shots/05-tasks.png", title: "Tasks", caption: "Checklist progress per task, rolled up to the sprint." },
  { src: "/shots/07-knowledge.png", title: "Graph", caption: "Entities and relationships built from shared context." },
  { src: "/shots/09-timeline.png", title: "Timeline", caption: "The workspace record, in order." }
];

const LIMITS = [
  {
    title: "No store listing.",
    body: "The extension is not published anywhere it can be installed from in one click. Installing means cloning, building and loading the unpacked directory."
  },
  {
    title: "The backend store is in memory.",
    body: "Restart the FastAPI service and the workspace is gone. docker-compose defines Postgres and Redis, but the running service does not use them yet."
  },
  {
    title: "Duplicate detection is word overlap, not embeddings.",
    body: "hydra_service computes cosine similarity over word counts and flags a match at 0.8. It is a stand-in with the interface a vector store would fill."
  },
  {
    title: "Accounts come from Supabase Auth, and no project is configured yet.",
    body: "The backend verifies Supabase tokens against the project's JWKS, but until a project exists a clone runs in local mode, where the backend mints development tokens for loopback clients only. Panel sign-in through Supabase is the next step."
  },
  {
    title: "Shares made while offline are lost.",
    body: "The socket reconnects with backoff and refetches on reconnect, so nothing is missed while reading. But a share submitted while the backend is down fails in the panel rather than queueing for later."
  },
  {
    title: "The AI engine needs a key.",
    body: "apps/ai-engine runs Planner, BrowserAgent and Summarizer in process. Without a model key the run fails and the panel logs the failure."
  },
  {
    title: "The panel is built for a side panel width.",
    body: "All eight tabs fit without scrolling down to a 340px panel, but at that width the labels are 9px and the icons carry the navigation. The panel has no phone layout, and below 340px it is untested."
  },
  {
    title: "Screenshots are stored on disk with a retention window.",
    body: "A shared screenshot is written to a private directory (0600), served through a five-minute signed URL bound to its workspace, and deleted after seven days or when the share is deleted. There is no object store yet, so the files live on the host running the backend."
  },
  {
    title: "Screenshots come from a local run.",
    body: "Chromium 131, 430x880 viewport, extension loaded unpacked, backend seeded through its own API. The interactive demo on this page is separate sample data and says so."
  }
];

function Code({ children }: { children: string }) {
  return (
    <pre className="code">
      <code>{children}</code>
    </pre>
  );
}

export function StatusBand() {
  return (
    <section className="status" aria-label="Current status">
      <div className="shell">
        <div className="status__grid">
          {STATUS.map((item) => (
            <div className="status__item" key={item.title}>
              <span className={`tick${item.tone === "warn" ? " tick--warn" : ""}`} aria-hidden="true">
                {item.tone === "warn" ? "!" : "✓"}
              </span>
              <div>
                <strong>{item.title}</strong>
                <p>{item.body}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Pillars() {
  return (
    <section id="what">
      <div className="shell">
        <div className="section-head reveal">
          <p className="eyebrow">What it does</p>
          <h2>Three things happen in the browser, and TeamOS keeps all three</h2>
          <p className="lede">
            The extension is a side panel with eight tabs. These three carry the product: who is looking at what, what the
            team has decided to keep, and how far the sprint has actually moved.
          </p>
        </div>
        <div className="grid grid--3">
          {PILLARS.map((pillar) => (
            <article className="card pillar reveal" key={pillar.title}>
              <h3>
                <span className="pillar__icon" aria-hidden="true">
                  {pillar.icon}
                </span>
                {pillar.title}
              </h3>
              <p>{pillar.body}</p>
              <p>
                <code>{pillar.code}</code>
              </p>
              <img className="pillar__shot" src={pillar.shot} alt={pillar.alt} loading="lazy" width={430} height={880} />
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Features() {
  return (
    <section id="features">
      <div className="shell">
        <div className="section-head reveal">
          <p className="eyebrow">Inside the panel</p>
          <h2>Eight tabs, each backed by a route</h2>
          <p className="lede">
            Every tab reads from the FastAPI service or the WebSocket stream. Nothing here is a decorative button: if a
            panel has no data it shows an empty state instead of filler.
          </p>
        </div>
        <div className="grid grid--4">
          {FEATURES.map((feature) => (
            <article className="card feature reveal" key={feature.tab}>
              <span className="feature__k">tab</span>
              <h3>{feature.tab}</h3>
              <p>{feature.body}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Architecture() {
  return (
    <section id="architecture">
      <div className="shell">
        <div className="section-head reveal">
          <p className="eyebrow">How it is put together</p>
          <h2>A side panel, a service, and a socket</h2>
          <p className="lede">
            The extension talks REST for reads and writes and keeps a WebSocket open for events, so a share from one
            member appears in another member's panel without a refresh.
          </p>
        </div>
        <div className="arch">
          <div className="arch__diagram reveal">
            <svg viewBox="0 0 560 320" role="img" aria-labelledby="arch-title arch-desc">
              <title id="arch-title">TeamOS architecture</title>
              <desc id="arch-desc">
                Two browser tabs feed a Plasmo extension side panel. The side panel calls a FastAPI service over REST and
                holds a WebSocket for events. The service reads and writes an in-memory store, with Postgres, Redis and a
                vector index defined in docker-compose and the architecture notes.
              </desc>
              <defs>
                <linearGradient id="g1" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.22" />
                  <stop offset="100%" stopColor="#6366f1" stopOpacity="0.16" />
                </linearGradient>
                <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M0 0 L10 5 L0 10 z" fill="rgba(56,189,248,0.8)" />
                </marker>
              </defs>
              <g fill="url(#g1)" stroke="rgba(148,163,184,0.35)">
                <rect x="8" y="18" width="150" height="60" rx="10" />
                <rect x="8" y="104" width="150" height="60" rx="10" />
                <rect x="196" y="18" width="160" height="146" rx="12" />
                <rect x="396" y="18" width="156" height="146" rx="12" />
                <rect x="196" y="212" width="356" height="90" rx="12" />
              </g>
              <g fill="#e8eef8" fontSize="13" fontFamily="Inter, sans-serif" fontWeight="600">
                <text x="24" y="44">Browser tab</text>
                <text x="24" y="130">Browser tab</text>
                <text x="212" y="44">Side panel</text>
                <text x="412" y="44">FastAPI</text>
                <text x="212" y="238">Store and services</text>
              </g>
              <g fill="#97a6bf" fontSize="11" fontFamily="Inter, sans-serif">
                <text x="24" y="62">active tab title + url</text>
                <text x="24" y="148">context menu share</text>
                <text x="212" y="62">React 19, Zustand</text>
                <text x="212" y="80">8 tabs, 1 socket</text>
                <text x="212" y="98">REST via SDK</text>
                <text x="412" y="62">REST routes</text>
                <text x="412" y="80">WebSocket fan-out</text>
                <text x="412" y="98">Pydantic v2</text>
                <text x="412" y="116">duplicate + progress</text>
                <text x="212" y="258">in-memory store today</text>
                <text x="212" y="276">Postgres and Redis in docker-compose</text>
                <text x="212" y="294">cosine index standing in for a vector DB</text>
              </g>
              <g stroke="rgba(56,189,248,0.6)" strokeWidth="1.5" fill="none" markerEnd="url(#arrow)">
                <path d="M158 48 H196" />
                <path d="M158 134 H176 V90 H196" />
                <path d="M356 90 H396" />
                <path d="M474 164 V212" />
              </g>
            </svg>
          </div>
          <div className="reveal">
            <ul className="arch__list">
              <li>
                <code>apps/extension</code>: Plasmo Manifest V3 build, React 19, a background worker for presence and
                context menu shares, and the side panel UI.
              </li>
              <li>
                <code>apps/backend</code>: FastAPI with routers for workspace, members, context, tasks, progress,
                notifications, timeline, AI and a WebSocket endpoint.
              </li>
              <li>
                <code>packages/sdk</code>: one typed client the panel uses for every call, so a route change surfaces as a
                type error rather than a broken panel.
              </li>
              <li>
                <code>apps/dashboard</code>: a Vite dashboard for the same data outside the browser extension.
              </li>
              <li>
                <code>infra/docker</code>: compose file with Postgres, Redis and the service, ready for the day the store
                stops being in memory.
              </li>
            </ul>
          </div>
        </div>
      </div>
    </section>
  );
}

export function Gallery() {
  return (
    <section id="gallery">
      <div className="shell">
        <div className="section-head reveal">
          <p className="eyebrow">Real captures</p>
          <h2>Screenshots from the extension, not renders</h2>
          <p className="lede">
            Each image below is a screenshot of the built extension running in Chromium against the local backend. The
            popup and the panel are the shipped components.
          </p>
        </div>
        <div className="gallery">
          {GALLERY.map((shot) => (
            <figure className="reveal" key={shot.src}>
              <img src={shot.src} alt={`${shot.title} tab of the TeamOS side panel`} loading="lazy" width={430} height={880} />
              <figcaption>
                <strong>{shot.title}</strong>
                {shot.caption}
              </figcaption>
            </figure>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Install() {
  return (
    <section id="install">
      <div className="shell">
        <div className="section-head reveal">
          <p className="eyebrow">Install</p>
          <h2>Load the unpacked build</h2>
          <p className="lede">
            Four steps, then point Chrome at the build directory. This is the only install path that exists today.
          </p>
        </div>
        <div className="grid grid--2">
          <div className="card reveal">
            <h3>1. Build the extension</h3>
            <Code>{`git clone https://github.com/Soumyadeep143/TeamOS.git
cd TeamOS
pnpm install
pnpm --filter @teamos/extension build`}</Code>
            <h3 style={{ marginTop: "1.2rem" }}>2. Load it in Chrome</h3>
            <p style={{ fontSize: "0.9rem" }}>
              Open <code style={{ fontFamily: "var(--mono)" }}>chrome://extensions</code>, switch on Developer mode, choose
              Load unpacked, and select <code style={{ fontFamily: "var(--mono)" }}>apps/extension/build/chrome-mv3-prod</code>.
            </p>
          </div>
          <div className="card reveal">
            <h3>3. Run the backend</h3>
            <Code>{`cd apps/backend
pip install fastapi uvicorn
uvicorn app.main:app --port 8000`}</Code>
            <h3 style={{ marginTop: "1.2rem" }}>4. Open the panel</h3>
            <p style={{ fontSize: "0.9rem" }}>
              Click the TeamOS toolbar icon, then Open Side Panel. The panel reads from{" "}
              <code style={{ fontFamily: "var(--mono)" }}>http://localhost:8000</code> by default; set{" "}
              <code style={{ fontFamily: "var(--mono)" }}>API_BASE_URL</code> at build time to point somewhere else.
            </p>
            <div className="notice">
              <strong>No store listing exists.</strong> If this page ever shows a store badge, it is wrong. Installing means
              the four steps above.
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export function Limits() {
  return (
    <section id="limits">
      <div className="shell">
        <div className="section-head reveal">
          <p className="eyebrow">What it does not do</p>
          <h2>Known limits, stated on the page</h2>
          <p className="lede">
            A browser extension that moves team context around should be honest about where the edges are. These are the
            current ones.
          </p>
        </div>
        <ul className="limits">
          {LIMITS.map((limit) => (
            <li className="reveal" key={limit.title}>
              <strong>{limit.title}</strong> {limit.body}
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

export function Footer() {
  return (
    <footer className="footer">
      <div className="shell">
        <div className="footer__grid">
          <div>
            <a className="brand" href="#top">
              <span className="brand__mark" aria-hidden="true">
                T
              </span>
              <span>
                TeamOS
                <span className="brand__sub">browser workspace</span>
              </span>
            </a>
            <p style={{ marginTop: "0.9rem", fontSize: "0.86rem", maxWidth: "26rem" }}>
              A Chrome side panel that keeps team context in the browser where the work happens. Manifest V3, React and a
              FastAPI service.
            </p>
          </div>
          <div>
            <h3>Project</h3>
            <ul>
              <li>
                <a href={REPO} target="_blank" rel="noreferrer noopener">
                  GitHub repository
                </a>
              </li>
              <li>
                <a href={`${REPO}/blob/main/docs/ARCHITECTURE.md`} target="_blank" rel="noreferrer noopener">
                  Architecture notes
                </a>
              </li>
              <li>
                <a href={`${REPO}/blob/main/docs/prddoc.txt`} target="_blank" rel="noreferrer noopener">
                  Product requirements
                </a>
              </li>
              <li>
                <a href="#install">Install steps</a>
              </li>
            </ul>
          </div>
          <div>
            <h3>On this page</h3>
            <ul>
              <li>
                <a href="#demo">Workspace demo</a>
              </li>
              <li>
                <a href="#gallery">Screenshots</a>
              </li>
              <li>
                <a href="#limits">Known limits</a>
              </li>
            </ul>
          </div>
        </div>
        <p className="footer__legal">
          Screenshots are captures of the extension running against its local backend. The demonstration uses sample data
          in your browser. Built with React, TypeScript and Vite; the extension is Plasmo on Manifest V3.
        </p>
      </div>
    </footer>
  );
}
