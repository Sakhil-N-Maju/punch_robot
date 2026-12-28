import React from 'react';
import { PANEL_PHOTOS } from '../../../data/photos.js';
import { DetailPanel, SectionLabel, InfoCard } from '../DetailPanel.jsx';
import { Icon } from '../../../components/core/Icon.jsx';
import { placement } from '../../../data/asietContent.js';

function CleanImage({ src, alt, height, fit = 'cover', bg = 'var(--punch-surface)', radius = 14, icon = 'image' }) {
  const [failed, setFailed] = React.useState(false);

  if (!src || failed) {
    return (
      <div style={{
        width: '100%', height, borderRadius: radius, background: 'var(--punch-turquoise-soft)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
      }}>
        <Icon name={icon} size={32} color="var(--punch-turquoise)" />
      </div>
    );
  }

  return (
    <div style={{
      width: '100%', height, borderRadius: radius, background: bg, overflow: 'hidden',
      display: 'flex', alignItems: 'center', justifyContent: 'center',
    }}>
      <img
        src={src}
        alt={alt}
        loading="lazy"
        onError={() => setFailed(true)}
        style={{
          width: '100%',
          height: '100%',
          objectFit: fit,
          objectPosition: fit === 'cover' ? 'top center' : 'center',
          display: 'block',
        }}
      />
    </div>
  );
}

function DriveCard({ drive }) {
  return (
    <div style={{
      display: 'flex', flexDirection: 'column', overflow: 'hidden',
      background: 'var(--punch-surface)', border: '1px solid var(--punch-border)',
      borderRadius: 20, boxShadow: '0 2px 8px rgba(0,0,0,0.05)',
    }}>
      <div style={{ padding: '14px 16px', background: '#FFFFFF', borderBottom: '1px solid var(--punch-border-light)' }}>
        <CleanImage src={drive.image} alt={drive.company} height={150} fit="contain" bg="#FFFFFF" radius={10} icon="briefcase" />
      </div>
      <div style={{ padding: '16px 18px', flex: 1, display: 'flex', flexDirection: 'column', gap: 6 }}>
        <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 16, fontWeight: 700, color: 'var(--punch-text)', lineHeight: 1.35 }}>
          {drive.company}
        </div>
        <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 13.5, color: 'var(--punch-text-secondary)', lineHeight: 1.45 }}>
          {drive.eligible}
        </div>
        <div style={{
          marginTop: 'auto', paddingTop: 6,
          display: 'inline-flex', alignItems: 'center', gap: 6,
          fontFamily: 'var(--punch-font-mono)', fontSize: 11.5, fontWeight: 700, color: 'var(--punch-turquoise-text)',
        }}>
          <Icon name="calendar" size={13} color="var(--punch-turquoise-text)" />
          {drive.date}
        </div>
      </div>
    </div>
  );
}

function TeamMemberCard({ member, featured = false }) {
  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      textAlign: 'center',
      width: featured ? 360 : '100%',
      maxWidth: '100%',
      padding: featured ? 18 : 14,
      borderRadius: featured ? 24 : 20,
      background: featured ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
      border: featured ? '1.5px solid var(--punch-turquoise-ring)' : '1px solid var(--punch-border)',
      boxShadow: featured ? '0 4px 16px rgba(13,148,136,0.10)' : '0 2px 8px rgba(0,0,0,0.05)',
    }}>
      <div style={{
        width: '100%',
        aspectRatio: '4 / 3',
        borderRadius: featured ? 16 : 14,
        overflow: 'hidden',
        border: '1px solid var(--punch-border)',
        background: featured ? 'var(--punch-surface)' : 'var(--punch-turquoise-soft)',
      }}>
        <CleanImage src={member.photo} alt={member.name} height="100%" fit="cover" bg="transparent" radius={0} icon="user" />
      </div>
      <div style={{
        fontFamily: 'var(--punch-font-display)',
        fontSize: featured ? 19 : 16,
        fontWeight: 700,
        color: 'var(--punch-text)',
        marginTop: featured ? 14 : 12,
        lineHeight: 1.3,
      }}>
        {member.name}
      </div>
      <div style={{
        fontFamily: 'var(--punch-font-body)',
        fontSize: featured ? 14 : 13,
        fontWeight: featured ? 500 : 400,
        color: featured ? 'var(--punch-turquoise-text)' : 'var(--punch-text-secondary)',
        marginTop: 4,
        lineHeight: 1.4,
      }}>
        {member.role}
      </div>
    </div>
  );
}

/**
 * PlacementPanel — Training & Placement Cell overview, recent campus drives,
 * major recruiter logos, team portraits, and placement contact details.
 */
export function PlacementPanel({ onBack, onAskPunch }) {
  const lead = placement.team.find((m) => m.lead) || placement.team[0];
  const staff = placement.team.filter((m) => m !== lead);

  return (
    <DetailPanel title="Placements & Training" subtitle="Campus drives, recruiters & PPT Cell" icon="briefcase" image={PANEL_PHOTOS.placement} onBack={onBack} onAskPunch={onAskPunch}>
      <div style={{
        display: 'grid', gridTemplateColumns: '1.15fr 0.85fr', gap: 20, alignItems: 'center',
        padding: '24px 26px', background: 'var(--punch-turquoise-soft)',
        border: '1px solid var(--punch-turquoise-ring)', borderRadius: 24,
      }}>
        <div>
          <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, fontWeight: 700, letterSpacing: '1.5px', color: 'var(--punch-turquoise-text)' }}>
            PLACEMENT & PROFESSIONAL TRAINING CELL
          </div>
          <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 21, fontWeight: 700, color: 'var(--punch-text)', marginTop: 8, lineHeight: 1.3 }}>
            {placement.vision}
          </div>
          <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 14, color: 'var(--punch-text-secondary)', marginTop: 10, lineHeight: 1.55 }}>
            {placement.overview}
          </div>
        </div>
        <CleanImage src={placement.heroImage} alt="ASIET Training & Placement" height={200} fit="contain" bg="#FFFFFF" radius={16} icon="briefcase" />
      </div>

      <SectionLabel>TRAINING HIGHLIGHTS</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        {placement.highlights.map((h) => (
          <InfoCard key={h} icon="check-circle-2" label={h} />
        ))}
      </div>

      <SectionLabel>RECENT CAMPUS DRIVES</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
        {placement.drives.map((drive) => (
          <DriveCard key={drive.company} drive={drive} />
        ))}
      </div>

      <SectionLabel>MAJOR RECRUITERS</SectionLabel>
      <div style={{
        display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 14,
      }}>
        {placement.recruiterLogos.map((logo, idx) => (
          <div
            key={logo}
            style={{
              background: '#FFFFFF', border: '1px solid var(--punch-border)', borderRadius: 16,
              padding: 12, boxShadow: '0 2px 6px rgba(0,0,0,0.04)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}
          >
            <CleanImage src={logo} alt={`ASIET Major Recruiter ${idx + 1}`} height={76} fit="contain" bg="#FFFFFF" radius={8} icon="building-2" />
          </div>
        ))}
      </div>

      <SectionLabel>PLACEMENT CELL TEAM</SectionLabel>
      <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 22 }}>
        <TeamMemberCard member={lead} featured />
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 18 }}>
        {staff.map((m) => (
          <TeamMemberCard key={m.name} member={m} />
        ))}
      </div>

      <SectionLabel>CONTACT PLACEMENT CELL</SectionLabel>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        <InfoCard icon="user" label={placement.dean} detail="Dean, Training & Placement Cell (B.Tech / M.Tech / MCA / MBA)" />
        <InfoCard icon="user" label={placement.coordinator} detail="Assistant Professor (Spl. Grade) · B.Tech / M.Tech / MCA" />
        <InfoCard icon="phone" label={`${placement.mobile} · ${placement.phone}`} detail="Placement Cell direct phone & office line" />
        <InfoCard icon="mail" label={placement.email} detail={placement.alternateEmails.join(' · ')} />
      </div>
    </DetailPanel>
  );
}
