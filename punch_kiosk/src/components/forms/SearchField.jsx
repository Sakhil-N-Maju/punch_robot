import React from 'react';
import { Icon } from '../core/Icon.jsx';

/**
 * SearchField — the rounded-full text field used in the Home assistant bar and
 * the chat input bar. Leading search icon (omit with showIcon=false for chat).
 */
export function SearchField({
  placeholder = 'Ask anything about ASIET...',
  value,
  onChange,
  onFocus,
  onBlur,
  onClick,
  onKeyDown,
  showIcon = true,
  height = 76,
  readOnly = false,
  inputRef,
  style = {},
}) {
  const ownRef = React.useRef(null);
  const ref = inputRef || ownRef;
  const [focus, setFocus] = React.useState(false);
  const [hover, setHover] = React.useState(false);
  const active = focus || hover;

  return (
    <div
      // The whole pill is the target, not just the line of text inside it.
      onClick={(e) => { ref.current?.focus(); onClick?.(e); }}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 12,
        height,
        padding: showIcon ? '0 24px 0 20px' : '0 24px',
        background: 'var(--punch-surface)',
        border: `1.5px solid ${active ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
        borderRadius: 'var(--punch-radius-pill)',
        boxShadow: focus ? '0 0 0 4px rgba(20,184,166,0.15)' : 'none',
        cursor: readOnly ? 'pointer' : 'text',
        transition: 'all 0.2s var(--punch-ease)',
        ...style,
      }}
    >
      {showIcon && <Icon name="search" size={24} color="var(--punch-icon-muted)" />}
      <input
        ref={ref}
        type="text"
        value={value}
        readOnly={readOnly}
        placeholder={placeholder}
        onChange={onChange ? (e) => onChange(e.target.value) : undefined}
        onKeyDown={onKeyDown}
        onFocus={() => { setFocus(true); onFocus && onFocus(); }}
        onBlur={() => { setFocus(false); onBlur && onBlur(); }}
        style={{
          flex: 1,
          height: '100%',
          border: 'none',
          outline: 'none',
          background: 'transparent',
          fontFamily: 'var(--punch-font-body)',
          fontSize: 20,
          color: 'var(--punch-text)',
          minWidth: 0,
          pointerEvents: readOnly ? 'none' : 'auto',
        }}
      />
    </div>
  );
}
