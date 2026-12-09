import { lazy, Suspense } from 'react';
import { StickyHeader } from './components/StickyHeader';
import { HeroSection } from './components/HeroSection';
import { HowToUseSection } from './components/HowToUseSection';
import { BusinessSection } from './components/BusinessSection';
import { MakingOfSection } from './components/MakingOfSection';
import { CreditsFooter } from './components/CreditsFooter';

const ScrollExplodeSection = lazy(() =>
  import('./components/ScrollExplodeSection').then((m) => ({ default: m.ScrollExplodeSection }))
);
const InteractiveDemoSection = lazy(() =>
  import('./components/InteractiveDemoSection').then((m) => ({ default: m.InteractiveDemoSection }))
);
const ExplorerSection = lazy(() =>
  import('./components/ExplorerSection').then((m) => ({ default: m.ExplorerSection }))
);

export default function App() {
  return (
    <div className="app-shell">
      <a href="#hero" className="skip-link">
        Skip to content
      </a>
      <StickyHeader />
      <main>
        <HeroSection />
        <Suspense fallback={<div className="section-pad container stage-loading">Loading 3D tour…</div>}>
          <ScrollExplodeSection />
        </Suspense>
        <Suspense fallback={<div className="section-pad container stage-loading">Loading interactive 3D demo…</div>}>
          <InteractiveDemoSection />
        </Suspense>
        <HowToUseSection />
        <Suspense fallback={<div className="section-pad container stage-loading">Loading 3D explorer…</div>}>
          <ExplorerSection />
        </Suspense>
        <BusinessSection />
        <MakingOfSection />
      </main>
      <CreditsFooter />
    </div>
  );
}
