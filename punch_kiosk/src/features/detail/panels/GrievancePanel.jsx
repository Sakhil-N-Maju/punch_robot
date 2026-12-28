import React from 'react';
import { DetailPanel, SectionLabel, InfoCard } from '../DetailPanel.jsx';
import { Icon } from '../../../components/core/Icon.jsx';
import { OnScreenKeyboard } from '../../chat/OnScreenKeyboard.jsx';
import { grievance, contact } from '../../../data/asietContent.js';

const STORAGE_KEY = 'punch_kiosk_grievances';
const FIELD_ORDER = ['studentInfo', 'department', 'description'];
const API_URL =
  (typeof import.meta !== 'undefined' && import.meta.env
    && import.meta.env.VITE_GRIEVANCE_API_URL) || null;

function createTicketId() {
  const d = new Date();
  const stamp = [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, '0'),
    String(d.getDate()).padStart(2, '0'),
  ].join('');
  const rand = String(Math.floor(1000 + Math.random() * 9000));
  return `GRV-${stamp}-${rand}`;
}

function saveLocally(ticket) {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    const list = raw ? JSON.parse(raw) : [];
    const next = Array.isArray(list) ? [ticket, ...list].slice(0, 100) : [ticket];
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    return true;
  } catch {
    return false;
  }
}

// On the robot, Kiosk/deploy/serve.py keeps a copy staff can read.
async function sendToEndpoint(ticket) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 5000);
  try {
    const res = await fetch(API_URL || '/api/grievance', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(ticket),
      signal: controller.signal,
    });
    return res.ok;
  } catch {
    return false;
  } finally {
    window.clearTimeout(timer);
  }
}

function CategoryGrid({ selectedKey, onSelect }) {
  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 12 }}>
      {grievance.categories.map((cat) => {
        const active = selectedKey === cat.key;
        return (
          <button
            key={cat.key}
            type="button"
            onClick={() => onSelect(cat.key)}
            aria-pressed={active}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 12,
              padding: '16px 18px',
              minHeight: 80,
              borderRadius: 16,
              background: active ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
              border: `1.5px solid ${active ? 'var(--punch-turquoise-deep)' : 'var(--punch-border)'}`,
              boxShadow: active ? '0 4px 14px rgba(13,148,136,0.12)' : '0 2px 6px rgba(0,0,0,0.04)',
              cursor: 'pointer',
              textAlign: 'left',
              transition: 'all 0.16s var(--punch-ease)',
            }}
          >
            <span style={{
              width: 38, height: 38, borderRadius: 10, flex: 'none',
              background: active ? 'var(--punch-turquoise-deep)' : 'var(--punch-turquoise-soft)',
              display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
            }}>
              <Icon name={cat.icon} size={20} tile={38} color={active ? '#FFFFFF' : 'var(--punch-turquoise-text)'} />
            </span>
            <span style={{
              fontFamily: 'var(--punch-font-body)', fontSize: 18, fontWeight: active ? 600 : 500,
              color: active ? 'var(--punch-turquoise-text)' : 'var(--punch-text)',
            }}>
              {cat.label}
            </span>
          </button>
        );
      })}
    </div>
  );
}

function KioskInput({
  id, label, hint, value, placeholder, multiline = false, active = false,
  error = false, onFocus, onChange, inputRef,
}) {
  const sharedStyle = {
    width: '100%',
    padding: '18px 20px',
    borderRadius: 16,
    border: `1.5px solid ${error ? 'var(--punch-status-bad)' : active ? 'var(--punch-turquoise-deep)' : 'var(--punch-border)'}`,
    background: active ? '#FFFFFF' : 'var(--punch-fill-neutral)',
    fontFamily: 'var(--punch-font-body)',
    fontSize: 20,
    color: 'var(--punch-text)',
    outline: 'none',
    resize: 'none',
    transition: 'border-color 0.15s ease, background 0.15s ease',
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 12 }}>
        <label htmlFor={id} style={{ fontFamily: 'var(--punch-font-display)', fontSize: 18, fontWeight: 600, color: 'var(--punch-text)' }}>
          {label}
        </label>
        {hint && (
          <span style={{ fontFamily: 'var(--punch-font-body)', fontSize: 14, color: 'var(--punch-text-muted)' }}>
            {hint}
          </span>
        )}
      </div>
      {multiline ? (
        <textarea
          ref={inputRef}
          id={id}
          rows={4}
          value={value}
          placeholder={placeholder}
          onFocus={onFocus}
          onClick={onFocus}
          onChange={(e) => onChange(e.target.value)}
          style={{ ...sharedStyle, lineHeight: 1.5 }}
        />
      ) : (
        <input
          ref={inputRef}
          id={id}
          type="text"
          value={value}
          placeholder={placeholder}
          onFocus={onFocus}
          onClick={onFocus}
          onChange={(e) => onChange(e.target.value)}
          style={{ ...sharedStyle, minHeight: 68 }}
        />
      )}
    </div>
  );
}

function TicketReceipt({ ticket, onReset }) {
  return (
    <div style={{
      padding: '32px 34px',
      borderRadius: 24,
      background: 'var(--punch-turquoise-soft)',
      border: '1.5px solid var(--punch-turquoise-ring)',
      display: 'flex',
      flexDirection: 'column',
      gap: 18,
      animation: 'fadeInUp 0.28s ease both',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
        <span style={{
          width: 56, height: 56, borderRadius: '50%', flex: 'none',
          background: 'var(--punch-gradient-deep)',
          display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
        }}>
          <Icon name="check" size={28} tile={56} round color="#FFFFFF" />
        </span>
        <div>
          <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, fontWeight: 700, letterSpacing: '1.5px', color: 'var(--punch-turquoise-text)' }}>
            GRIEVANCE RECORDED · {ticket.id}
          </div>
          <h2 style={{ fontFamily: 'var(--punch-font-display)', fontSize: 24, fontWeight: 700, color: 'var(--punch-text)', margin: '4px 0 0' }}>
            Thank you — your report has been logged
          </h2>
        </div>
      </div>

      <div style={{
        padding: '18px 20px',
        borderRadius: 16,
        background: 'var(--punch-surface)',
        border: '1px solid var(--punch-border)',
        display: 'grid',
        gridTemplateColumns: '1fr 1fr',
        gap: 14,
      }}>
        <div>
          <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, color: 'var(--punch-text-muted)' }}>CATEGORY</div>
          <div style={{ fontSize: 15, fontWeight: 600, color: 'var(--punch-text)', marginTop: 4 }}>{ticket.categoryLabel}</div>
        </div>
        <div>
          <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, color: 'var(--punch-text-muted)' }}>DELIVERY</div>
          <div style={{ fontSize: 15, fontWeight: 600, color: 'var(--punch-turquoise-text)', marginTop: 4 }}>
            {ticket.remoteSent ? 'Sent to Grievance Desk' : 'Saved on Kiosk Log'}
          </div>
        </div>
        {ticket.studentInfo && (
          <div>
            <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, color: 'var(--punch-text-muted)' }}>STUDENT</div>
            <div style={{ fontSize: 14, color: 'var(--punch-text-secondary)', marginTop: 4 }}>{ticket.studentInfo}</div>
          </div>
        )}
        {ticket.department && (
          <div>
            <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, color: 'var(--punch-text-muted)' }}>DEPARTMENT</div>
            <div style={{ fontSize: 14, color: 'var(--punch-text-secondary)', marginTop: 4 }}>{ticket.department}</div>
          </div>
        )}
        <div style={{ gridColumn: '1 / -1' }}>
          <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, color: 'var(--punch-text-muted)' }}>SUMMARY</div>
          <div style={{ fontSize: 14, color: 'var(--punch-text-secondary)', marginTop: 4, lineHeight: 1.5 }}>{ticket.description}</div>
        </div>
      </div>

      <div style={{ fontSize: 14, color: 'var(--punch-text-secondary)', lineHeight: 1.55 }}>
        Note your reference ID <strong>{ticket.id}</strong>. For official tracking or urgent follow-up, email{' '}
        <strong>{grievance.email}</strong> or submit through <strong>{grievance.portal}</strong>.
      </div>

      <div>
        <button
          type="button"
          onClick={onReset}
          style={{
            padding: '14px 24px',
            minHeight: 68,
            borderRadius: 14,
            border: 'none',
            background: 'var(--punch-gradient-deep)',
            color: '#FFFFFF',
            fontFamily: 'var(--punch-font-display)',
            fontSize: 15,
            fontWeight: 600,
            cursor: 'pointer',
          }}
        >
          Report Another Issue
        </button>
      </div>
    </div>
  );
}

/**
 * GrievancePanel — student grievance & issue reporting panel with category
 * selection, touch keyboard support, ticket receipt, and official ASIET
 * Grievance Redressal Cell channels.
 */
export function GrievancePanel({ onBack, onAskPunch }) {
  const [category, setCategory] = React.useState(grievance.categories[0].key);
  const [form, setForm] = React.useState({ studentInfo: '', department: '', description: '' });
  const [activeField, setActiveField] = React.useState(null);
  const [errorMsg, setErrorMsg] = React.useState('');
  const [submitting, setSubmitting] = React.useState(false);
  const [submittedTicket, setSubmittedTicket] = React.useState(null);

  const fieldRefs = {
    studentInfo: React.useRef(null),
    department: React.useRef(null),
    description: React.useRef(null),
  };

  const focusField = (name) => {
    setActiveField(name);
    window.setTimeout(() => {
      fieldRefs[name]?.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 60);
  };

  const updateField = (name, value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    if (name === 'description' && errorMsg && value.trim()) setErrorMsg('');
  };

  const handleKeyboardEnter = () => {
    const idx = FIELD_ORDER.indexOf(activeField);
    if (idx >= 0 && idx < FIELD_ORDER.length - 1) {
      const next = FIELD_ORDER[idx + 1];
      fieldRefs[next]?.current?.focus();
      focusField(next);
      return;
    }
    setActiveField(null);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const summary = form.description.trim();
    if (!summary) {
      setErrorMsg('Please describe the issue before submitting your report.');
      focusField('description');
      return;
    }
    setSubmitting(true);
    setActiveField(null);
    const selectedCategory = grievance.categories.find((c) => c.key === category) || grievance.categories[0];
    const ticket = {
      id: createTicketId(),
      createdAt: new Date().toISOString(),
      category: selectedCategory.key,
      categoryLabel: selectedCategory.label,
      studentInfo: form.studentInfo.trim(),
      department: form.department.trim(),
      description: summary,
    };
    saveLocally(ticket);
    const stored = await sendToEndpoint(ticket);
    // Only a configured endpoint counts as reaching the Grievance Desk.
    const remoteSent = Boolean(API_URL) && stored;
    setSubmittedTicket({ ...ticket, remoteSent });
    setSubmitting(false);
  };

  const handleReset = () => {
    setSubmittedTicket(null);
    setCategory(grievance.categories[0].key);
    setForm({ studentInfo: '', department: '', description: '' });
    setErrorMsg('');
    setActiveField(null);
  };

  return (
    <DetailPanel
      title="Student Grievance"
      subtitle="Report campus issues · ASIET Support"
      icon="message-square-warning"
      onBack={onBack}
      onAskPunch={onAskPunch}
      fullBleed
    >
      <div className="punch-panel-body" style={{ flex: 1, overflowY: 'auto', padding: '36px 56px 56px' }}>
        {submittedTicket ? (
          <TicketReceipt ticket={submittedTicket} onReset={handleReset} />
        ) : (
          <form onSubmit={handleSubmit}>
            <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, fontWeight: 700, letterSpacing: '2px', color: 'var(--punch-text-muted)', marginBottom: 16 }}>
              1. SELECT ISSUE CATEGORY
            </div>
            <div style={{ marginBottom: 8 }}>
              <CategoryGrid selectedKey={category} onSelect={setCategory} />
            </div>

            <SectionLabel>2. STUDENT DETAILS & ISSUE DESCRIPTION</SectionLabel>
            <div style={{
              padding: '26px 28px',
              borderRadius: 24,
              background: 'var(--punch-surface)',
              border: '1px solid var(--punch-border)',
              boxShadow: '0 2px 10px rgba(0,0,0,0.04)',
              display: 'flex',
              flexDirection: 'column',
              gap: 18,
            }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
                <KioskInput
                  id="grievance-student"
                  inputRef={fieldRefs.studentInfo}
                  label="Name & Register No."
                  hint="Recommended by SGRC"
                  value={form.studentInfo}
                  placeholder="e.g. Arjun Menon · ASI24CS014"
                  active={activeField === 'studentInfo'}
                  onFocus={() => focusField('studentInfo')}
                  onChange={(v) => updateField('studentInfo', v)}
                />
                <KioskInput
                  id="grievance-dept"
                  inputRef={fieldRefs.department}
                  label="Department / Semester"
                  hint="Optional"
                  value={form.department}
                  placeholder="e.g. CSE · S5"
                  active={activeField === 'department'}
                  onFocus={() => focusField('department')}
                  onChange={(v) => updateField('department', v)}
                />
              </div>

              <KioskInput
                id="grievance-desc"
                inputRef={fieldRefs.description}
                label="Describe Your Issue *"
                hint="Tap to type using touch keyboard"
                multiline
                value={form.description}
                placeholder="Share classroom/lab/hostel location, date, and details..."
                active={activeField === 'description'}
                error={Boolean(errorMsg)}
                onFocus={() => focusField('description')}
                onChange={(v) => updateField('description', v)}
              />

              {errorMsg && (
                <div role="alert" style={{ fontSize: 14, fontWeight: 500, color: 'var(--punch-status-bad)' }}>
                  {errorMsg}
                </div>
              )}

              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16, paddingTop: 4 }}>
                <span style={{ fontSize: 13, color: 'var(--punch-text-muted)', lineHeight: 1.45, maxWidth: 520 }}>
                  {grievance.note}
                </span>
                <div style={{ display: 'flex', gap: 12, flex: 'none' }}>
                  <button
                    type="button"
                    onClick={handleReset}
                    style={{
                      padding: '14px 26px',
                      minHeight: 68,
                      borderRadius: 14,
                      border: '1px solid var(--punch-border)',
                      background: 'var(--punch-fill-neutral)',
                      color: 'var(--punch-text-secondary)',
                      fontFamily: 'var(--punch-font-body)',
                      fontSize: 18,
                      fontWeight: 600,
                      cursor: 'pointer',
                    }}
                  >
                    Clear
                  </button>
                  <button
                    type="submit"
                    disabled={submitting}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 10,
                      padding: '14px 30px',
                      minHeight: 68,
                      borderRadius: 14,
                      border: 'none',
                      background: 'var(--punch-gradient-deep)',
                      color: '#FFFFFF',
                      fontFamily: 'var(--punch-font-display)',
                      fontSize: 18,
                      fontWeight: 600,
                      cursor: submitting ? 'wait' : 'pointer',
                      opacity: submitting ? 0.75 : 1,
                    }}
                  >
                    <Icon name="send" size={18} color="#FFFFFF" />
                    {submitting ? 'Submitting...' : 'Submit Grievance'}
                  </button>
                </div>
              </div>
            </div>
          </form>
        )}

        <SectionLabel>OFFICIAL GRIEVANCE CHANNELS</SectionLabel>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
          <InfoCard icon="mail" label={grievance.email} detail="Student Grievance Redressal Cell (SGRC)" />
          <InfoCard icon="laptop" label={grievance.portal} detail="Online grievance submission on ETlab" />
          <InfoCard icon="phone" label="1800-180-5522" detail="National AICTE/UGC Anti-Ragging Helpline (24×7 Toll-Free)" />
          <InfoCard icon="phone" label="+91 94477 10028" detail="Prof. Gomathy S · ASIET Anti-Ragging Coordinator" />
          <InfoCard icon="phone" label={contact.phones[0]} detail="ASIET Main Office / Reception Desk" />
          <InfoCard icon="shield-check" label={grievance.chairman} detail="Chairman, Student Grievance Redressal Cell" />
        </div>

        <SectionLabel>STATUTORY SUPPORT COMMITTEES</SectionLabel>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
          {grievance.committees.map((c) => (
            <InfoCard key={c.name} icon="shield-alert" label={c.name} detail={c.detail} />
          ))}
        </div>
      </div>

      {activeField && (
        <OnScreenKeyboard
          value={form[activeField]}
          onChange={(v) => updateField(activeField, v)}
          onEnter={handleKeyboardEnter}
          onClose={() => setActiveField(null)}
          enterLabel={activeField === 'description' ? 'Done' : 'Next'}
          enterIcon="check"
          enterAriaLabel={activeField === 'description' ? 'Done typing' : 'Next field'}
        />
      )}
    </DetailPanel>
  );
}
