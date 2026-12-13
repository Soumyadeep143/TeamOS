import { useEffect, useState } from "react";

const LINKS = [
  { href: "#what", label: "What it is" },
  { href: "#demo", label: "Demo" },
  { href: "#features", label: "Features" },
  { href: "#architecture", label: "Architecture" },
  { href: "#install", label: "Install" },
  { href: "#limits", label: "Limits" }
];

export default function Nav() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <header className="nav" data-scrolled={scrolled}>
      <div className="shell">
        <div className="nav__inner">
          <a className="brand" href="#top">
            <span className="brand__mark" aria-hidden="true">
              T
            </span>
            <span>
              TeamOS
              <span className="brand__sub">browser workspace</span>
            </span>
          </a>

          <nav className="nav__links" aria-label="Sections">
            {LINKS.map((link) => (
              <a key={link.href} href={link.href}>
                {link.label}
              </a>
            ))}
          </nav>

          <div className="nav__actions">
            <a
              className="btn btn--ghost btn--sm"
              href="https://github.com/Soumyadeep143/TeamOS"
              target="_blank"
              rel="noreferrer noopener"
            >
              Source
            </a>
            <a className="btn btn--primary btn--sm" href="#demo">
              Try the demo
            </a>
            <button
              type="button"
              className="nav__toggle"
              aria-expanded={open}
              aria-controls="nav-mobile"
              onClick={() => setOpen((value) => !value)}
            >
              <span aria-hidden="true" />
              <span className="sr-only">{open ? "Close menu" : "Open menu"}</span>
            </button>
          </div>
        </div>

        <div className="nav__mobile" id="nav-mobile" hidden={!open}>
          {LINKS.map((link) => (
            <a key={link.href} href={link.href} onClick={() => setOpen(false)}>
              {link.label}
            </a>
          ))}
          <a href="https://github.com/Soumyadeep143/TeamOS" target="_blank" rel="noreferrer noopener">
            GitHub repository
          </a>
        </div>
      </div>
    </header>
  );
}
