import React from 'react';
import { DetailPanel, SectionLabel } from '../DetailPanel.jsx';
import { DepartmentProfile } from './DepartmentProfile.jsx';
import { Icon } from '../../../components/core/Icon.jsx';
import { programs, phdProgramMeta, facultyDirectory, departmentDetails } from '../../../data/asietContent.js';

function ProgramCard({ icon, label, detail, onClick }) {
  const [hover, setHover] = React.useState(false);
  const [press, setPress] = React.useState(false);
  const lift = hover || press;

  return (
    <button
      onClick={onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); setPress(false); }}
      onPointerDown={() => setPress(true)}
      onPointerUp={() => setPress(false)}
      onPointerCancel={() => setPress(false)}
      style={{
        display: 'flex', alignItems: 'center', gap: 16, padding: '20px 22px', width: '100%', textAlign: 'left',
        background: lift ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
        border: `1px solid ${lift ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
        borderRadius: 20, cursor: 'pointer',
        boxShadow: lift ? 'var(--punch-shadow-card-hover)' : '0 2px 8px rgba(0,0,0,0.05)',
        transform: press ? 'scale(0.98)' : 'scale(1)',
        transition: 'all 0.18s var(--punch-ease)',
      }}
    >
      {icon && (
        <span style={{
          flex: 'none', width: 44, height: 44, borderRadius: 12,
          background: lift ? 'var(--punch-surface)' : 'var(--punch-turquoise-soft)',
          display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
        }}>
          <Icon name={icon} size={22} color="var(--punch-turquoise)" />
        </span>
      )}
      <div style={{ minWidth: 0, flex: 1 }}>
        <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 17, fontWeight: 600, color: 'var(--punch-text)' }}>{label}</div>
        {detail && <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 14, color: 'var(--punch-text-secondary)', marginTop: 4, lineHeight: 1.5 }}>{detail}</div>}
      </div>
      <span style={{
        flex: 'none', display: 'inline-flex',
        transform: lift ? 'translateX(4px)' : 'translateX(0)',
        transition: 'transform 0.18s var(--punch-ease)',
      }}>
        <Icon name="chevron-right" size={20} color={lift ? 'var(--punch-turquoise-text)' : 'var(--punch-text-muted)'} />
      </span>
    </button>
  );
}

function PhdChip({ label, onClick }) {
  const [hover, setHover] = React.useState(false);
  const [press, setPress] = React.useState(false);
  const lift = hover || press;

  return (
    <button
      onClick={onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); setPress(false); }}
      onPointerDown={() => setPress(true)}
      onPointerUp={() => setPress(false)}
      onPointerCancel={() => setPress(false)}
      style={{
        display: 'inline-flex', alignItems: 'center', gap: 8, minHeight: 44, padding: '12px 18px',
        background: lift ? 'var(--punch-turquoise-tint)' : 'var(--punch-turquoise-soft)',
        border: `1px solid ${lift ? 'var(--punch-turquoise-ring)' : 'transparent'}`,
        borderRadius: 'var(--punch-radius-pill)', cursor: 'pointer',
        fontFamily: 'var(--punch-font-body)', fontSize: 14, fontWeight: 600, color: 'var(--punch-turquoise-text)',
        transform: press ? 'scale(0.97)' : 'scale(1)',
        transition: 'all 0.18s var(--punch-ease)',
      }}
    >
      <span>{label}</span>
      <Icon name="chevron-right" size={16} color="var(--punch-turquoise-text)" />
    </button>
  );
}

function FacultyAvatar({ photo, name, size = 52, fallbackBg = 'var(--punch-turquoise-soft)' }) {
  const [imgError, setImgError] = React.useState(false);

  if (photo && !imgError) {
    return (
      <span style={{
        flex: 'none', width: size, height: size, borderRadius: 12, overflow: 'hidden',
        border: '1px solid var(--punch-border)', background: fallbackBg, display: 'inline-flex',
      }}>
        <img
          src={photo}
          alt={name}
          loading="lazy"
          onError={() => setImgError(true)}
          style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'top center', display: 'block' }}
        />
      </span>
    );
  }

  return (
    <span style={{
      flex: 'none', width: size, height: size, borderRadius: 12,
      background: fallbackBg, display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
    }}>
      <Icon name="user" size={Math.round(size * 0.48)} color="var(--punch-turquoise-deep)" />
    </span>
  );
}

function ProgramDetailPage({ program, onBack, onAskPunch }) {
  const dept = facultyDirectory.find((d) => d.key === program.deptKey);
  const detail = departmentDetails[program.deptKey];
  const hodMember = dept?.members.find((m) => m.name === dept.hod);

  return (
    <DetailPanel
      title={program.title}
      subtitle={dept ? `${program.levelLabel} · Department of ${dept.name}` : program.levelLabel}
      icon={program.icon}
      backLabel="Academics"
      onBack={onBack}
      onAskPunch={onAskPunch}
    >
      {detail && <DepartmentProfile name={dept?.name || program.title} detail={detail} />}

      {dept && (
        <>
          <SectionLabel>FACULTY</SectionLabel>
          <div style={{
            display: 'flex', alignItems: 'center', gap: 16, padding: '18px 22px',
            background: 'var(--punch-turquoise-soft)', borderRadius: 20, marginBottom: 16,
          }}>
            <FacultyAvatar photo={hodMember?.photo} name={dept.hod} size={64} fallbackBg="var(--punch-surface)" />
            <div>
              <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 17, fontWeight: 700, color: 'var(--punch-text)' }}>{dept.hod}</div>
              <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 14, color: 'var(--punch-turquoise-text)', marginTop: 2 }}>
                {hodMember?.designation ? `${hodMember.designation} · ${dept.name}` : `Head of Department · ${dept.name}`}
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {dept.members.filter((m) => m.name !== dept.hod).map((m) => (
              <div key={m.name} style={{
                display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16,
                padding: '12px 18px', background: 'var(--punch-surface)', border: '1px solid var(--punch-border)', borderRadius: 14,
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 14, minWidth: 0 }}>
                  <FacultyAvatar photo={m.photo} name={m.name} size={52} />
                  <span style={{ fontFamily: 'var(--punch-font-body)', fontSize: 15, fontWeight: 600, color: 'var(--punch-text)' }}>{m.name}</span>
                </div>
                <span style={{ fontFamily: 'var(--punch-font-body)', fontSize: 13, color: 'var(--punch-text-muted)', textAlign: 'right' }}>{m.designation}</span>
              </div>
            ))}
          </div>
        </>
      )}
    </DetailPanel>
  );
}

export function AcademicsPanel({ onBack, onAskPunch }) {
  const [selectedProgram, setSelectedProgram] = React.useState(null);
  const [closingProgram, setClosingProgram] = React.useState(null);

  const openProgram = (program) => {
    setClosingProgram(null);
    setSelectedProgram(program);
  };

  const closeProgram = () => {
    if (selectedProgram) setClosingProgram(selectedProgram);
    setSelectedProgram(null);
  };

  // Backstop in case prefers-reduced-motion disables the exit animation.
  React.useEffect(() => {
    if (!closingProgram) return;
    const t = setTimeout(() => setClosingProgram(null), 450);
    return () => clearTimeout(t);
  }, [closingProgram]);

  const activeProgram = selectedProgram || closingProgram;
  const isClosing = !selectedProgram && !!closingProgram;

  return (
    <div style={{ width: 1080, height: 1920, position: 'relative', overflow: 'hidden' }}>
      <div className="punch-layer" style={{ zIndex: 1 }}>
        <DetailPanel title="Academics & Programs" subtitle="UG · PG · Business School · PhD" icon="graduation-cap" onBack={onBack} onAskPunch={onAskPunch}>
          <SectionLabel>B.TECH (UNDERGRADUATE)</SectionLabel>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
            {programs.ug.map((p) => (
              <ProgramCard
                key={p.name}
                icon={p.icon}
                label={p.name}
                detail={p.code}
                onClick={() => openProgram({
                  id: `ug-${p.code}`,
                  title: `B.Tech ${p.name}`,
                  levelLabel: `Undergraduate · ${p.code}`,
                  icon: p.icon,
                  deptKey: p.deptKey,
                })}
              />
            ))}
          </div>

          <SectionLabel>M.TECH (POSTGRADUATE)</SectionLabel>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
            {programs.pg.map((p) => (
              <ProgramCard
                key={p.name}
                icon={p.icon}
                label={p.name}
                detail={p.code}
                onClick={() => openProgram({
                  id: `pg-${p.name}`,
                  title: `M.Tech ${p.name}`,
                  levelLabel: 'Postgraduate · M.Tech',
                  icon: p.icon,
                  deptKey: p.deptKey,
                })}
              />
            ))}
          </div>

          <SectionLabel>BUSINESS SCHOOL</SectionLabel>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
            {programs.business.map((p) => (
              <ProgramCard
                key={p.name}
                icon={p.icon}
                label={p.name}
                detail={p.code}
                onClick={() => openProgram({
                  id: `biz-${p.code}`,
                  title: p.name,
                  levelLabel: `Business School · ${p.code}`,
                  icon: p.icon,
                  deptKey: p.deptKey,
                })}
              />
            ))}
          </div>

          <SectionLabel>PhD PROGRAMS</SectionLabel>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            {programs.phd.map((p) => {
              const meta = phdProgramMeta[p] || {};
              return (
                <PhdChip
                  key={p}
                  label={p}
                  onClick={() => openProgram({
                    id: `phd-${p}`,
                    title: `Ph.D in ${p}`,
                    levelLabel: 'Doctoral Research · PhD',
                    icon: meta.icon || 'graduation-cap',
                    deptKey: meta.deptKey,
                  })}
                />
              );
            })}
          </div>
        </DetailPanel>
      </div>

      {activeProgram && (
        <div
          key={activeProgram.id}
          className="punch-layer"
          style={{
            zIndex: 2,
            animation: `${isClosing ? 'slideDownOut 0.36s' : 'slideUpIn 0.42s'} cubic-bezier(0.4,0,0.2,1) both`,
            pointerEvents: isClosing ? 'none' : 'auto',
          }}
          onAnimationEnd={isClosing ? () => setClosingProgram(null) : undefined}
        >
          <ProgramDetailPage
            program={activeProgram}
            onBack={closeProgram}
            onAskPunch={onAskPunch}
          />
        </div>
      )}
    </div>
  );
}
