import { useState, useEffect, useRef } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Sidebar } from '../components/app/Sidebar';
import { Icon } from '../components/app/Icons';
import { Logo } from '../components/primitives/Logo';
import { useModalFocus } from '../components/primitives/Bits';
import { useMediaQuery } from '../lib/hooks';

export function Workspace() {
  const isNarrow = useMediaQuery('(max-width: 900px)');
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const { pathname } = useLocation();
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setDrawer(false);
  }, [pathname]);

  useEffect(() => {
    document.body.style.overflow = drawer ? 'hidden' : '';
    return () => {
      document.body.style.overflow = '';
    };
  }, [drawer]);

  /* The narrow-screen navigation is a modal panel: focus moves into it,
     stays there, Escape closes it, and focus returns to the menu button. */
  useModalFocus(panel, drawer, () => setDrawer(false), 'first');

  return (
    <div className="bl-ws" data-collapsed={collapsed}>
      <a className="bl-skip" href="#main">
        Skip to content
      </a>
      {!isNarrow && (
        <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((c) => !c)} />
      )}

      {isNarrow && (
        <>
          <header className="bl-ws__bar">
            <button
              className="bl-ws__menu"
              onClick={() => setDrawer(true)}
              aria-label="Open navigation"
              aria-expanded={drawer}
            >
              <Icon.Menu />
            </button>
            <Logo size={19} />
            <span />
          </header>
          {drawer && (
            <div className="bl-ws__drawer">
              <button
                className="bl-ws__scrim"
                onClick={() => setDrawer(false)}
                aria-label="Close navigation"
                tabIndex={-1}
              />
              <div
                className="bl-ws__drawerpanel"
                ref={panel}
                role="dialog"
                aria-modal="true"
                aria-label="Navigation"
              >
                <Sidebar
                  collapsed={false}
                  onToggle={() => setDrawer(false)}
                  onNavigate={() => setDrawer(false)}
                />
              </div>
            </div>
          )}
        </>
      )}

      {/* the scroll container: focusable so a keyboard can scroll a page
          that has no controls of its own (Model Health) */}
      <main className="bl-ws__main" id="main" tabIndex={0}>
        <Outlet />
      </main>
    </div>
  );
}
