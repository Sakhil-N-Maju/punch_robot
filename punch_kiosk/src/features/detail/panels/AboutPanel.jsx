import React from 'react';
import { PANEL_PHOTOS } from '../../../data/photos.js';
import { DetailPanel, SectionLabel, InfoCard, PillList } from '../DetailPanel.jsx';
import { Icon } from '../../../components/core/Icon.jsx';
import { institution, accreditations, leadership, contact, placement, helplines, campusFests } from '../../../data/asietContent.js';

function LeaderPortraitCard({ leader }) {
  const [imgErr, setImgErr] = React.useState(false);

  return (
    <div style={{
      display: 'flex', flexDirection: 'column', alignItems: 'center', textAlign: 'center',
      padding: 16, borderRadius: 20, background: 'var(--punch-surface)',
      border: '1px solid var(--punch-border)', boxShadow: '0 2px 8px rgba(0,0,0,0.05)',
    }}>
      <div style={{
        width: '100%', aspectRatio: '4 / 3', borderRadius: 14, overflow: 'hidden',
        background: 'var(--punch-turquoise-soft)', border: '1px solid var(--punch-border)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
      }}>
        {leader.photo && !imgErr ? (
          <img
            src={leader.photo}
            alt={leader.name}
            loading="lazy"
            onError={() => setImgErr(true)}
            style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'top center', display: 'block' }}
          />
        ) : (
          <Icon name="user" size={44} color="var(--punch-turquoise)" />
        )}
      </div>
      <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 16, fontWeight: 700, color: 'var(--punch-text)', marginTop: 12 }}>
        {leader.name}
      </div>
      <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 13, color: 'var(--punch-turquoise-text)', fontWeight: 500, marginTop: 4 }}>
        {leader.role}
      </div>
      {leader.phone && (
        <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, color: 'var(--punch-text-muted)', marginTop: 4 }}>
          {leader.phone}
        </div>
      )}
    </div>
  );
}

export function AboutPanel({ onBack, onAskPunch }) {
  return (
    <DetailPanel title="About & Directory" subtitle="Leadership, contacts, timings & campus helplines" icon="building-2" image={PANEL_PHOTOS.about} onBack={onBack} onAskPunch={onAskPunch}>
      <div style={{
        display: 'grid', gridTemplateColumns: '1.15fr 0.85fr', gap: 20, alignItems: 'center',
        padding: '24px 26px', background: 'var(--punch-turquoise-soft)',
        border: '1px solid var(--punch-turquoise-ring)', borderRadius: 24, marginBottom: 8,
      }}>
        <div>
          <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 20, fontWeight: 700, color: 'var(--punch-text)' }}>{institution.name}</div>
          <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 14, color: 'var(--punch-text-secondary)', marginTop: 8, lineHeight: 1.6 }}>
            Founded {institution.establishedDate} · {institution.trust} · {institution.affiliation}
          </div>
          <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 14, color: 'var(--punch-text-secondary)', marginTop: 8 }}>
            {institution.address}
          </div>
        </div>
        {institution.image && (
          <div style={{ height: 190, borderRadius: 16, overflow: 'hidden', border: '1px solid var(--punch-border)', background: '#FFFFFF' }}>
            <img src={institution.image} alt="ASIET Main Building" style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }} />
          </div>
        )}
      </div>

      <SectionLabel>WORKING HOURS & HOW TO REACH</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        <InfoCard icon="clock" label={institution.workingHours} detail="Official college working hours" />
        <InfoCard icon="compass" label="Kalady · Ernakulam" detail={institution.landmarks.join(' · ')} />
      </div>

      <SectionLabel>VISION & MISSION</SectionLabel>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <InfoCard icon="target" label="Institute Vision" detail={institution.vision} />
        {institution.mission.map((m) => (
          <InfoCard key={m} icon="check-circle-2" label={m} />
        ))}
      </div>

      <SectionLabel>ACCREDITATIONS</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        {accreditations.map((a) => (
          <InfoCard key={a.label} icon={a.icon} label={a.label} detail={a.detail} />
        ))}
      </div>

      <SectionLabel>LEADERSHIP</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 16 }}>
        {leadership.map((l) => (
          <LeaderPortraitCard key={l.name} leader={l} />
        ))}
      </div>

      <SectionLabel>TRAINING & PLACEMENT CELL</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        <InfoCard icon="briefcase" label={placement.dean} detail="Dean, Training & Placement Cell" />
        <InfoCard icon="user" label={placement.coordinator} detail="Placement-in-charge (B.Tech / M.Tech / MCA)" />
        <InfoCard icon="phone" label={`${placement.mobile} · ${placement.phone}`} detail="Placement Office contact" />
        <InfoCard icon="mail" label={placement.email} detail="70+ employability add-ons · BEC & OET prep" />
      </div>

      <SectionLabel>CONTACT & RECEPTION</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        {contact.lines.map((c) => (
          <InfoCard key={c.label} icon="phone" label={c.value} detail={c.label} />
        ))}
        <InfoCard icon="phone-call" label={contact.phones.join(' · ')} detail="Reception / general landline" />
        <InfoCard icon="mail" label={`${contact.email} · ${contact.principalEmail}`} detail="Official email" />
      </div>

      <SectionLabel>HELPLINES & HOSTEL WARDENS</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        {helplines.map((h) => (
          <InfoCard key={h.label} icon="shield-alert" label={`${h.value} — ${h.label}`} detail={h.detail} />
        ))}
      </div>

      <SectionLabel>FLAGSHIP FESTS & AWARDS</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        {campusFests.map((f) => (
          <InfoCard key={f.name} icon="sparkles" label={f.name} detail={f.detail} />
        ))}
      </div>

      <SectionLabel>ADI SANKARA TRUST INSTITUTIONS</SectionLabel>
      <PillList items={institution.sisterInstitutions} />
    </DetailPanel>
  );
}
