import React from 'react';
import { Icon } from '../../components/core/Icon.jsx';
import { Tag } from '../../components/feedback/Tag.jsx';

/**
 * DetailPanel — shared full-screen shell for the Quick Access drill-down
 * views (Academics, Campus Life, About, Events, Admissions). Header matches
 * the chat header so navigating between panels and chat feels like one app.
 */
export function DetailPanel({ title, subtitle, icon, onBack, backLabel = 'Home', onAskPunch, fullBleed = false, children }) {
  return (
    <div style={{
      width: 1080, height: 1920, background: 'var(--punch-bg)', display: 'flex', flexDirection: 'column',
      overflow: 'hidden', fontFamily: 'var(--punch-font-body)', position: 'relative',
    }}>
      <header style={{
        height: 144, flex: 'none', display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '0 40px', borderBottom: '1px solid var(--punch-border)', background: 'var(--punch-surface)', zIndex: 2,
      }}>
        {/* minHeight 48: comfortably above the 44px touch-target floor */}
        <button onClick={onBack} style={{ display: 'inline-flex', alignItems: 'center', gap: 8, background: 'none', border: 'none', cursor: 'pointer', padding: '12px 16px 12px 8px', minHeight: 48, borderRadius: 12 }}>
          <Icon name="arrow-left" size={22} color="var(--punch-text-secondary)" />
          <span style={{ fontFamily: 'var(--punch-font-body)', fontSize: 16, fontWeight: 500, color: 'var(--punch-text-secondary)' }}>{backLabel}</span>
        </button>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <span style={{ width: 52, height: 52, borderRadius: '50%', background: 'var(--punch-turquoise-soft)', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}>
            <Icon name={icon} size={26} color="var(--punch-turquoise)" />
          </span>
          <div>
            <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 24, fontWeight: 700, color: 'var(--punch-text)' }}>{title}</div>
            {subtitle && <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 13, color: 'var(--punch-text-muted)' }}>{subtitle}</div>}
          </div>
        </div>
        {/* Padded to a >=44px hit area — the bare Tag was ~30px tall */}
        <button onClick={() => onAskPunch?.()} style={{ display: 'inline-flex', alignItems: 'center', background: 'none', border: 'none', cursor: 'pointer', padding: '8px 0 8px 12px', minHeight: 48 }}>
          <Tag variant="turquoise" icon={<Icon name="sparkles" size={13} color="var(--punch-turquoise-text)" />} style={{ padding: '10px 16px' }}>Ask Punch</Tag>
        </button>
      </header>

      <div style={fullBleed ? { flex: 1, overflow: 'hidden', position: 'relative', display: 'flex', flexDirection: 'column' } : { flex: 1, overflowY: 'auto', padding: '40px 56px 64px' }}>
        {children}
      </div>
    </div>
  );
}

export function SectionLabel({ children }) {
  return (
    <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, fontWeight: 700, letterSpacing: '2px', color: 'var(--punch-text-muted)', marginBottom: 16, marginTop: 40 }}>
      {children}
    </div>
  );
}

export function InfoCard({ icon, label, detail, style = {} }) {
  return (
    <div style={{
      display: 'flex', alignItems: 'flex-start', gap: 16, padding: '20px 22px',
      background: 'var(--punch-surface)', border: '1px solid var(--punch-border)', borderRadius: 20,
      boxShadow: '0 2px 8px rgba(0,0,0,0.05)', ...style,
    }}>
      {icon && (
        <span style={{ flex: 'none', width: 44, height: 44, borderRadius: 12, background: 'var(--punch-turquoise-soft)', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}>
          <Icon name={icon} size={22} color="var(--punch-turquoise)" />
        </span>
      )}
      <div style={{ minWidth: 0 }}>
        <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 17, fontWeight: 600, color: 'var(--punch-text)' }}>{label}</div>
        {detail && <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 14, color: 'var(--punch-text-secondary)', marginTop: 4, lineHeight: 1.5 }}>{detail}</div>}
      </div>
    </div>
  );
}

export function PillList({ items }) {
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
      {items.map((item) => (
        <span key={item} style={{
          padding: '10px 18px', background: 'var(--punch-fill-neutral)', border: '1px solid var(--punch-border)', borderRadius: 'var(--punch-radius-pill)',
          fontFamily: 'var(--punch-font-body)', fontSize: 14, fontWeight: 500, color: 'var(--punch-text-secondary)',
        }}>{item}</span>
      ))}
    </div>
  );
}
