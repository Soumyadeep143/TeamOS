import Nav from "./components/Nav";
import DemoWorkspace from "./components/DemoWorkspace";
import { Architecture, Features, Footer, Gallery, Install, Limits, Pillars, StatusBand } from "./components/Sections";
import { useReveal } from "./lib/useReveal";

export default function App() {
  useReveal();

  return (
    <>
      <Nav />
      <main id="main">
        <section className="hero" id="top">
          <div className="shell">
            <div className="hero__grid">
              <div>
                <span className="hero__badge">
                  <span className="dot" aria-hidden="true" />
                  Manifest V3 side panel, open source
                </span>
                <h1>
                  The browser is where the work happens. <span>TeamOS keeps the team in it.</span>
                </h1>
                <p className="lede">
                  A Chrome side panel that shows what teammates are researching right now, keeps every page and highlight
                  they share in one feed, and tracks the sprint checklist beside it. No new workspace to move into.
                </p>
                <div className="hero__cta">
                  <a className="btn btn--primary" href="#demo">
                    Try the workspace demo
                  </a>
                  <a
                    className="btn btn--ghost"
                    href="https://github.com/Soumyadeep143/TeamOS"
                    target="_blank"
                    rel="noreferrer noopener"
                  >
                    Read the source
                  </a>
                </div>
                <dl className="hero__meta">
                  <div>
                    <dt>Panel tabs</dt>
                    <dd>8, each on a route</dd>
                  </div>
                  <div>
                    <dt>Screenshots</dt>
                    <dd>Real captures</dd>
                  </div>
                  <div>
                    <dt>Install</dt>
                    <dd>Unpacked build</dd>
                  </div>
                </dl>
              </div>

              <div className="hero__shot">
                <div className="shot-frame">
                  <img
                    src="/shots/02-dashboard.png"
                    alt="The TeamOS side panel open on its Home tab, showing two members online, 50 percent sprint progress and a recent discovery"
                    width={430}
                    height={880}
                    fetchPriority="high"
                  />
                  <div className="hero__chip">
                    <span className="dot" aria-hidden="true" />
                    <span>
                      <strong>John Doe</strong> is reading the Q3 teardown
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <StatusBand />
        <Pillars />

        <section id="demo">
          <div className="shell">
            <div className="section-head reveal">
              <p className="eyebrow">Live demonstration</p>
              <h2>Share something, watch the feed and the sprint answer</h2>
              <p className="lede">
                This runs in your browser with sample data and the same rules the backend applies: a duplicate check
                before anything is added, and progress recalculated from checklists. It is a demonstration of the
                workspace, not the extension itself.
              </p>
            </div>
            <div className="reveal">
              <DemoWorkspace />
            </div>
          </div>
        </section>

        <Features />
        <Architecture />
        <Gallery />
        <Install />
        <Limits />
      </main>
      <Footer />
    </>
  );
}
