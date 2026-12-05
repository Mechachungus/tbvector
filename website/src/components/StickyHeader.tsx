import { SITE_META } from '../content';

export function StickyHeader() {
  return (
    <header className="site-header">
      <div className="container header-inner">
        <a href="#hero" className="brand-link">
          <span className="brand-dot" aria-hidden="true" />
          <span className="brand-name">{SITE_META.brand}</span>
        </a>
        <nav aria-label="Section navigation" className="header-nav">
          {SITE_META.navLinks.map((link) => (
            <a key={link.href} href={link.href} className="nav-link">
              {link.label}
            </a>
          ))}
        </nav>
      </div>
    </header>
  );
}
