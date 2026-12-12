import React from 'react';
import { Icon } from '../../components/core/Icon.jsx';

const ROWS_LETTERS = ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'];
const ROWS_NUMBERS = ['1234567890', "-/:;()$&@\"", '.,?!\'#%^*'];

const REPEAT_DELAY_MS = 420;
const REPEAT_INTERVAL_MS = 65;

/**
 * Key — one keyboard key with instant pointer press feedback (touchscreens
 * never hover, and synthesized mouse events arrive too late to feel tactile).
 * Set `repeat` for keys (like Backspace) that should repeat while held down.
 */
function Key({ onPress, flexGrow = 1, active = false, repeat = false, ariaLabel, children }) {
  const [press, setPress] = React.useState(false);
  const onPressRef = React.useRef(onPress);
  onPressRef.current = onPress;

  const repeatDelayRef = React.useRef(null);
  const repeatIntervalRef = React.useRef(null);
  const pointerHandledRef = React.useRef(false);

  const stopRepeat = React.useCallback(() => {
    setPress(false);
    if (repeatDelayRef.current) {
      clearTimeout(repeatDelayRef.current);
      repeatDelayRef.current = null;
    }
    if (repeatIntervalRef.current) {
      clearInterval(repeatIntervalRef.current);
      repeatIntervalRef.current = null;
    }
  }, []);

  React.useEffect(() => stopRepeat, [stopRepeat]);

  const handlePointerDown = () => {
    setPress(true);
    if (!repeat) return;
    stopRepeat();
    setPress(true);
    pointerHandledRef.current = true;
    onPressRef.current();
    repeatDelayRef.current = setTimeout(() => {
      repeatIntervalRef.current = setInterval(() => onPressRef.current(), REPEAT_INTERVAL_MS);
    }, REPEAT_DELAY_MS);
  };

  const handleClick = () => {
    if (repeat && pointerHandledRef.current) {
      pointerHandledRef.current = false;
      return;
    }
    onPressRef.current();
  };

  return (
    <button
      onClick={handleClick}
      aria-label={ariaLabel}
      onPointerDown={handlePointerDown}
      onPointerUp={stopRepeat}
      onPointerCancel={stopRepeat}
      onPointerLeave={stopRepeat}
      style={{
        flex: flexGrow, height: 60, display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
        // Active (shift on / enter): #0D9488 keeps the white glyph >=3:1.
        background: active ? 'var(--punch-turquoise-deep)' : press ? 'var(--punch-turquoise-tint)' : 'var(--punch-surface)',
        border: active ? 'none' : `1px solid ${press ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
        borderRadius: 12,
        fontFamily: 'var(--punch-font-body)', fontSize: 19, fontWeight: 500,
        color: active ? '#FFFFFF' : 'var(--punch-text)',
        cursor: 'pointer', userSelect: 'none', boxShadow: '0 1px 3px rgba(0,0,0,0.04)',
        transform: press ? 'scale(0.94)' : 'scale(1)',
        transition: 'transform 0.08s ease, background 0.08s ease',
      }}
    >
      {children}
    </button>
  );
}

/**
 * OnScreenKeyboard — touch QWERTY for the chat input. Most kiosk touchscreens
 * have no physical keyboard, and a locked-down kiosk browser may not reliably
 * surface the OS soft keyboard, so this ships an in-app one instead.
 */
export function OnScreenKeyboard({ value, onChange, onEnter, onClose, enterLabel = null, enterIcon = 'send', enterAriaLabel = 'Send' }) {
  const [shift, setShift] = React.useState(false);
  const [numeric, setNumeric] = React.useState(false);
  const valueRef = React.useRef(value);
  valueRef.current = value;

  const press = (ch) => {
    onChange(value + (shift && !numeric ? ch.toUpperCase() : ch));
    // Standard soft-keyboard behavior: shift applies to one letter.
    if (shift) setShift(false);
  };
  const backspace = () => {
    const next = valueRef.current.slice(0, -1);
    valueRef.current = next;
    onChange(next);
  };
  const space = () => onChange(value + ' ');

  const rows = numeric ? ROWS_NUMBERS : ROWS_LETTERS;

  return (
    <div style={{
      position: 'relative', flex: 'none', width: '100%', zIndex: 10,
      background: 'var(--punch-fill-neutral)', borderTop: '1px solid var(--punch-border)', padding: '8px 32px 24px',
      boxShadow: '0 -8px 24px rgba(0,0,0,0.08)', animation: 'fadeInUp 0.2s ease',
    }}>
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 4 }}>
        {/* 44x44 minimum touch target for the dismiss control */}
        <button onClick={onClose} aria-label="Hide keyboard" style={{
          width: 44, height: 44, display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
          background: 'none', border: 'none', cursor: 'pointer', color: 'var(--punch-text-muted)',
        }}>
          <Icon name="chevron-down" size={22} color="var(--punch-text-muted)" />
        </button>
      </div>

      {rows.map((row, i) => (
        <div key={i} style={{ display: 'flex', gap: 8, marginBottom: 8, paddingLeft: i === 1 ? 20 : 0, paddingRight: i === 1 ? 20 : 0 }}>
          {i === 2 && !numeric && (
            <Key flexGrow={1.5} active={shift} ariaLabel="Shift" onPress={() => setShift((s) => !s)}>
              <Icon name="arrow-big-up" size={18} color={shift ? '#FFFFFF' : 'var(--punch-text-secondary)'} />
            </Key>
          )}
          {row.split('').map((ch) => (
            <Key key={ch} onPress={() => press(ch)}>
              {shift && !numeric ? ch.toUpperCase() : ch}
            </Key>
          ))}
          {i === 2 && (
            <Key flexGrow={1.5} repeat ariaLabel="Backspace" onPress={backspace}>
              <Icon name="delete" size={18} color="var(--punch-text-secondary)" />
            </Key>
          )}
        </div>
      ))}

      <div style={{ display: 'flex', gap: 8 }}>
        <Key flexGrow={1.6} ariaLabel={numeric ? 'Letters' : 'Numbers'} onPress={() => setNumeric((n) => !n)}>
          <span style={{ fontSize: 15, fontWeight: 600 }}>{numeric ? 'ABC' : '123'}</span>
        </Key>
        <Key flexGrow={5} ariaLabel="Space" onPress={space}>space</Key>
        <Key flexGrow={1.8} active ariaLabel={enterAriaLabel} onPress={onEnter}>
          {enterLabel
            ? <span style={{ fontSize: 16, fontWeight: 700 }}>{enterLabel}</span>
            : <Icon name={enterIcon} size={18} color="#FFFFFF" />}
        </Key>
      </div>
    </div>
  );
}
