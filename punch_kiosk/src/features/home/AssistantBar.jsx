import React from 'react';
import { StatusDot } from '../../components/feedback/StatusDot.jsx';
import { SearchField } from '../../components/forms/SearchField.jsx';
import { IconButton } from '../../components/core/IconButton.jsx';
import { PunchAvatar } from '../../components/core/PunchAvatar.jsx';

const PAD_X = 56;

export function AssistantBar({ value, onChange, onFocus, onSubmit, onMic, solid = false }) {
  return (
    <footer style={{
      height: 192, flex: 'none', display: 'flex', alignItems: 'center', gap: 24, padding: `0 ${PAD_X}px`,
      background: solid ? 'var(--punch-surface)' : 'var(--punch-glass-bg)',
      backdropFilter: solid ? 'none' : 'blur(12px)', WebkitBackdropFilter: solid ? 'none' : 'blur(12px)',
      borderTop: '1px solid var(--punch-border)',
      boxShadow: '0 -1px 0 var(--punch-border), 0 -4px 20px rgba(0,0,0,0.03)',
      position: 'relative', zIndex: 2,
    }}>
      <div style={{ width: 268, flex: 'none', display: 'flex', alignItems: 'center', gap: 14 }}>
        <PunchAvatar
          size={58}
          style={{
            border: '2px solid rgba(20, 184, 166, 0.28)',
            boxShadow: '0 4px 12px rgba(20, 184, 166, 0.14)',
          }}
        />
        <div>
          {/* #0F766E: 11px label needs AA contrast; brand #14B8A6 is 2.5:1 on white */}
          <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, fontWeight: 800, letterSpacing: '2.5px', color: 'var(--punch-turquoise-text)' }}>PUNCH</div>
          <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 20, fontWeight: 600, color: 'var(--punch-text)', margin: '4px 0 6px' }}>Your AI Receptionist</div>
          <StatusDot label="Ready to help" />
        </div>
      </div>
      <div style={{ flex: 1 }}>
        <SearchField
          placeholder="Ask anything about ASIET..."
          value={value}
          onChange={onChange}
          onFocus={onFocus}
          onKeyDown={(e) => { if (e.key === 'Enter') onSubmit(value); }}
        />
      </div>
      <IconButton icon="mic" size={80} pulse ariaLabel="Voice input" onClick={onMic} style={{ flex: 'none' }} />
    </footer>
  );
}
