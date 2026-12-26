import React from 'react';
import { DetailPanel } from '../DetailPanel.jsx';
import { OnScreenKeyboard } from '../../chat/OnScreenKeyboard.jsx';

/**
 * Copy bundled @fontsource font-face rules from the host document into the
 * embedded same-origin Campus Map iframe so it renders with Sora / Plus Jakarta
 * Sans / JetBrains Mono offline without external Google Fonts requests.
 */
function syncHostFontsToIframe(iframe) {
  try {
    const doc = iframe?.contentDocument;
    if (!doc?.head || doc.getElementById('punch-host-fonts')) return;
    const holder = doc.createElement('div');
    holder.id = 'punch-host-fonts';
    document.querySelectorAll('style, link[rel="stylesheet"]').forEach((node) => {
      if (node.tagName === 'LINK') {
        const href = node.getAttribute('href') || '';
        if (!href.includes('assets/')) return;
        const link = doc.createElement('link');
        link.rel = 'stylesheet';
        link.href = node.href;
        holder.appendChild(link);
      } else if (node.textContent?.includes('@font-face')) {
        const style = doc.createElement('style');
        style.textContent = node.textContent;
        holder.appendChild(style);
      }
    });
    if (holder.childNodes.length > 0) doc.head.appendChild(holder);
  } catch {
    // Non-fatal: map falls back cleanly to system fonts if cross-origin/unavailable.
  }
}

export function MapPanel({ onBack, onAskPunch, target }) {
  const iframeRef = React.useRef(null);
  const [keyboardOpen, setKeyboardOpen] = React.useState(false);
  const [searchValue, setSearchValue] = React.useState('');

  React.useEffect(() => {
    const onMessage = (e) => {
      if (e.origin !== window.location.origin || !e.data) return;
      if (e.data.type === 'campus-map:search-focus') {
        setSearchValue(typeof e.data.value === 'string' ? e.data.value : '');
        setKeyboardOpen(true);
      } else if (e.data.type === 'campus-map:search-blur') {
        setSearchValue(typeof e.data.value === 'string' ? e.data.value : '');
        setKeyboardOpen(false);
      }
    };
    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, []);

  const updateMapSearch = (next) => {
    setSearchValue(next);
    iframeRef.current?.contentWindow?.postMessage(
      { type: 'campus-map:set-search', value: next },
      window.location.origin,
    );
  };

  const closeKeyboard = () => {
    setKeyboardOpen(false);
    iframeRef.current?.contentWindow?.postMessage(
      { type: 'campus-map:close-search' },
      window.location.origin,
    );
  };

  return (
    <DetailPanel
      title="Campus Map"
      subtitle="3D interactive navigation · ASIET, Kalady"
      icon="map-pin"
      onBack={onBack}
      onAskPunch={onAskPunch}
      fullBleed
    >
      <iframe
        ref={iframeRef}
        title="ASIET 3D Campus Map"
        src="/campus-map/index.html?embed=1"
        onLoad={() => {
          syncHostFontsToIframe(iframeRef.current);
          if (target) {
            iframeRef.current?.contentWindow?.postMessage(
              { type: 'campus-map:go-to', floor: target.floor, room: target.room, block: target.block },
              window.location.origin,
            );
          }
        }}
        style={{
          width: '100%',
          flex: 1,
          minHeight: 0,
          border: 'none',
          display: 'block',
          background: 'var(--punch-bg)',
        }}
      />

      {keyboardOpen && (
        <OnScreenKeyboard
          value={searchValue}
          onChange={updateMapSearch}
          onEnter={closeKeyboard}
          onClose={closeKeyboard}
          enterLabel="Done"
          enterAriaLabel="Done searching"
        />
      )}
    </DetailPanel>
  );
}
