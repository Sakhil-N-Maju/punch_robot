import React from 'react';
import { Icon } from '../core/Icon.jsx';

/**
 * MessageBubble — a chat bubble. User bubbles are right-aligned turquoise
 * gradient; Punch bubbles are left-aligned white with a sparkles avatar.
 * Set typing to render the 3-dot typing indicator instead of text.
 */
export function MessageBubble({ role = 'punch', text, typing = false, style = {} }) {
  const isUser = role === 'user';

  const avatar = !isUser && (
    <span
      style={{
        flex: 'none', width: 36, height: 36, borderRadius: '50%',
        background: 'var(--punch-gradient-avatar)',
        display: 'inline-flex', alignItems: 'center', justifyContent: 'center', marginTop: 2,
      }}
    >
      <Icon name="sparkles" size={18} color="var(--punch-turquoise)" anim="sparkleTwinkle" />
    </span>
  );

  const bubbleBase = {
    fontFamily: 'var(--punch-font-body)',
    // --punch-chat-text-scale is set by ChatFrame's root (accessibility
    // "larger text" toggle) -- defaults to 1 (normal size) so this bubble
    // still renders correctly if ever used somewhere that doesn't set it.
    fontSize: 'calc(17px * var(--punch-chat-text-scale, 1))',
    lineHeight: 1.55,
    animation: 'fadeInUp 0.4s var(--punch-ease)',
    whiteSpace: 'pre-wrap',
  };

  const userBubble = {
    ...bubbleBase,
    // Deep teal gradient: white 17px text needs >=4.5:1; the old
    // #14B8A6 light end was ~2.5:1.
    background: 'var(--punch-gradient-user-bubble)',
    color: '#FFFFFF',
    borderRadius: '20px 20px 4px 20px',
    padding: '16px 22px',
    maxWidth: '75%',
  };

  const punchBubble = {
    ...bubbleBase,
    background: 'var(--punch-surface)',
    color: 'var(--punch-text)',
    border: '1px solid var(--punch-border)',
    borderRadius: '20px 20px 20px 4px',
    padding: typing ? '20px 22px' : '18px 22px',
    maxWidth: '82%',
  };

  return (
    <div style={{ display: 'flex', gap: 10, justifyContent: isUser ? 'flex-end' : 'flex-start', alignItems: 'flex-start', ...style }}>
      {avatar}
      <div style={isUser ? userBubble : punchBubble}>
        {typing ? (
          <span style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
            {[0, 1, 2].map((i) => (
              <span key={i} style={{
                width: 8, height: 8, borderRadius: '50%', background: 'var(--punch-icon-muted)', display: 'inline-block',
                animation: `typingDot 1.4s ease-in-out ${i * 0.2}s infinite`,
              }} />
            ))}
          </span>
        ) : text}
      </div>
    </div>
  );
}
