import React from 'react';
import { DetailPanel, SectionLabel, InfoCard, PillList } from '../DetailPanel.jsx';
import { admissions, contact, programs } from '../../../data/asietContent.js';

export function AdmissionsPanel({ onBack, onAskPunch }) {
  return (
    <DetailPanel title="Admissions" subtitle="2026 counselling, eligibility, scholarships & how to apply" icon="clipboard-list" onBack={onBack} onAskPunch={onAskPunch}>
      <div style={{ padding: '24px 26px', background: 'var(--punch-turquoise-soft)', borderRadius: 20 }}>
        <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 20, fontWeight: 700, color: 'var(--punch-turquoise-text)' }}>{admissions.portal}</div>
        <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 14, color: 'var(--punch-text-secondary)', marginTop: 6 }}>
          Official admissions portal · Office hours: Mon–Sat, 8:50 AM – 4:00 PM
        </div>
      </div>

      <SectionLabel>HOW TO APPLY</SectionLabel>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {admissions.notes.map((n) => (
          <InfoCard key={n} icon="check-circle-2" label={n} />
        ))}
      </div>

      <SectionLabel>ELIGIBILITY & ENTRANCE CRITERIA</SectionLabel>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {admissions.eligibility.map((e) => (
          <InfoCard key={e.program} icon="graduation-cap" label={e.program} detail={e.detail} />
        ))}
      </div>

      <SectionLabel>SCHOLARSHIPS & FINANCIAL SUPPORT</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        {admissions.scholarships.map((s) => (
          <InfoCard key={s} icon="award" label={s} />
        ))}
      </div>

      <SectionLabel>HOSTEL ACCOMMODATION & FEES</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        <InfoCard
          icon="building-2"
          label="Boys Hostels (340 seats)"
          detail="Senior Boys (190) & 1st-Year Boys (150) · Non-AC joining total: ₹44,500 (incl. ₹8,000 refundable deposit) + ₹140/day mess · Chief Warden: +91 98476 64564"
        />
        <InfoCard
          icon="building-2"
          label="Ladies Hostel (300+ seats)"
          detail="AC & Non-AC 3/4/5-bed rooms · Non-AC total ₹44,500 / AC total ₹51,500 (incl. ₹8,000 refundable deposit) + ₹140/day mess · Chief Warden: +91 94469 44885"
        />
      </div>

      <SectionLabel>PROGRAMS OPEN FOR ADMISSION</SectionLabel>
      <PillList items={[...programs.ug.map((p) => p.name), ...programs.pg.map((p) => `M.Tech ${p.name}`), ...programs.business.map((p) => p.name)]} />

      <SectionLabel>TALK TO ADMISSIONS</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        {contact.lines.filter((l) => l.label.includes('Admission') || l.label.includes('Reception')).map((c) => (
          <InfoCard key={c.label} icon="phone" label={c.value} detail={c.label} />
        ))}
        <InfoCard icon="mail" label={contact.email} detail="Email the admissions office" />
      </div>
    </DetailPanel>
  );
}
