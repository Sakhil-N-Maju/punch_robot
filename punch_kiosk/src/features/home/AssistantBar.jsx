import React from 'react';
import { SearchField } from '../../components/forms/SearchField.jsx';
import { IconButton } from '../../components/core/IconButton.jsx';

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
