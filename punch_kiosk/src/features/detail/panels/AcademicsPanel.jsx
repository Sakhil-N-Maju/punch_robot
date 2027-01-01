import React from 'react';
import { DetailPanel, SectionLabel } from '../DetailPanel.jsx';
import { PhotoLightbox } from '../../../components/core/PhotoLightbox.jsx';
import { DepartmentProfile, DepartmentWork } from './DepartmentProfile.jsx';
import { Icon } from '../../../components/core/Icon.jsx';
import { PhotoThumb } from '../../../components/core/PhotoThumb.jsx';
import { PANEL_PHOTOS, PROGRAM_PHOTOS } from '../../../data/photos.js';
import { programs, phdProgramMeta, facultyDirectory, departmentDetails } from '../../../data/asietContent.js';

function ProgramCard({ icon, image, label, detail, onClick }) {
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
        display: 'flex', alignItems: 'center', gap: 16, padding: '12px 18px 12px 12px', width: '100%', textAlign: 'left',
        background: lift ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
        border: `1px solid ${lift ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
        borderRadius: 20, cursor: 'pointer',
        boxShadow: lift ? 'var(--punch-shadow-card-hover)' : '0 2px 8px rgba(0,0,0,0.05)',
        transform: press ? 'scale(0.98)' : 'scale(1)',
        transition: 'all 0.18s var(--punch-ease)',
      }}
    >
      <PhotoThumb src={image} icon={icon} width={104} height={82} radius={14} />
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
        display: 'inline-flex', alignItems: 'center', gap: 8, minHeight: 68, padding: '12px 22px',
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

function FacultyPortrait({ photo, name, featured = false }) {
  const [imgError, setImgError] = React.useState(false);

  return (
    <span style={{
      width: '100%',
      aspectRatio: '4 / 3',
      borderRadius: featured ? 16 : 14,
      overflow: 'hidden',
      border: '1px solid var(--punch-border)',
      background: featured ? 'var(--punch-surface)' : 'var(--punch-turquoise-soft)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
    }}>
      {photo && !imgError ? (
        <img
          src={photo}
          alt={name}
          loading="lazy"
          onError={() => setImgError(true)}
          style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: 'top center', display: 'block' }}
        />
      ) : (
        <Icon name="user" size={featured ? 64 : 48} color="var(--punch-turquoise-deep)" />
      )}
    </span>
  );
}

function FacultyCard({ photo, name, designation, featured = false }) {
  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      textAlign: 'center',
      width: featured ? 380 : '100%',
      maxWidth: '100%',
      padding: featured ? 18 : 14,
      borderRadius: featured ? 24 : 20,
      background: featured ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
      border: featured ? '1.5px solid var(--punch-turquoise-ring)' : '1px solid var(--punch-border)',
      boxShadow: featured ? '0 4px 16px rgba(13,148,136,0.10)' : '0 2px 8px rgba(0,0,0,0.05)',
    }}>
      <FacultyPortrait photo={photo} name={name} featured={featured} />
      <div style={{
        fontFamily: 'var(--punch-font-display)',
        fontSize: featured ? 19 : 16,
        fontWeight: 700,
        color: 'var(--punch-text)',
        marginTop: featured ? 14 : 12,
        lineHeight: 1.3,
      }}>
        {name}
      </div>
      {designation && (
        <div style={{
          fontFamily: 'var(--punch-font-body)',
          fontSize: featured ? 14 : 13,
          fontWeight: featured ? 500 : 400,
          color: featured ? 'var(--punch-turquoise-text)' : 'var(--punch-text-secondary)',
          marginTop: 4,
          lineHeight: 1.4,
        }}>
          {designation}
        </div>
      )}
    </div>
  );
}

function ProgramDetailPage({ program, onBack, onAskPunch }) {
  const dept = facultyDirectory.find((d) => d.key === program.deptKey);
  const detail = departmentDetails[program.deptKey];
  const hodMember = dept?.members.find((m) => m.name === dept.hod);
  const otherMembers = dept ? dept.members.filter((m) => m.name !== dept.hod) : [];

  const [lightbox, setLightbox] = React.useState(null);

  return (
    <>
    <DetailPanel
      title={program.title}
      subtitle={dept ? `${program.levelLabel} · Department of ${dept.name}` : program.levelLabel}
      icon={program.icon}
      image={program.image}
      backLabel="Academics"
      onBack={onBack}
      onAskPunch={onAskPunch}
    >
      {detail && <DepartmentProfile detail={detail} />}

      {dept && (
        <>
          <SectionLabel>FACULTY</SectionLabel>
          <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 24 }}>
            <FacultyCard
              featured
              photo={hodMember?.photo}
              name={dept.hod}
              designation={hodMember?.designation ? `${hodMember.designation} · ${dept.name}` : `Head of Department · ${dept.name}`}
            />
          </div>

          {otherMembers.length > 0 && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 18, alignItems: 'stretch' }}>
              {otherMembers.map((m) => (
                <FacultyCard
                  key={m.name}
                  photo={m.photo}
                  name={m.name}
                  designation={m.designation}
                />
              ))}
            </div>
          )}
        </>
      )}

      <DepartmentWork deptKey={program.deptKey} onOpenPhotos={(photos, start) => setLightbox({ photos, start })} />
    </DetailPanel>
    {lightbox && <PhotoLightbox {...lightbox} onClose={() => setLightbox(null)} />}
    </>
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
        <DetailPanel title="Academics & Programs" subtitle="UG · PG · Business School · PhD" icon="graduation-cap" image={PANEL_PHOTOS.academics} onBack={onBack} onAskPunch={onAskPunch}>
          <SectionLabel>B.TECH (UNDERGRADUATE)</SectionLabel>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
            {programs.ug.map((p) => (
              <ProgramCard
                key={p.name}
                icon={p.icon}
                image={PROGRAM_PHOTOS.ug[p.code]}
                label={p.name}
                detail={p.code}
                onClick={() => openProgram({
                  id: `ug-${p.code}`,
                  title: `B.Tech ${p.name}`,
                  levelLabel: `Undergraduate · ${p.code}`,
                  icon: p.icon,
                  image: PROGRAM_PHOTOS.ug[p.code],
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
                image={PROGRAM_PHOTOS.pg[p.name]}
                label={p.name}
                detail={p.code}
                onClick={() => openProgram({
                  id: `pg-${p.name}`,
                  title: `M.Tech ${p.name}`,
                  levelLabel: 'Postgraduate · M.Tech',
                  icon: p.icon,
                  image: PROGRAM_PHOTOS.pg[p.name],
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
                image={PROGRAM_PHOTOS.business[p.code]}
                label={p.name}
                detail={p.code}
                onClick={() => openProgram({
                  id: `biz-${p.code}`,
                  title: p.name,
                  levelLabel: `Business School · ${p.code}`,
                  icon: p.icon,
                  image: PROGRAM_PHOTOS.business[p.code],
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
