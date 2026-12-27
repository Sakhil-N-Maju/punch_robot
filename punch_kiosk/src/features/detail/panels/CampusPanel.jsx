import React from 'react';
import { DetailPanel, SectionLabel, InfoCard, PillList } from '../DetailPanel.jsx';
import { Button } from '../../../components/core/Button.jsx';
import { Icon } from '../../../components/core/Icon.jsx';
import {
  facilities, innovationCenters, campusActivities, clubs, clubDetails, ieee,
  socialService, socialServiceDetails, studentSupport, studentSupportDetails,
} from '../../../data/asietContent.js';

function FacilityPhotoCard({ item, icon = 'image', onClick }) {
  const [hover, setHover] = React.useState(false);
  const [press, setPress] = React.useState(false);
  const [imgError, setImgError] = React.useState(false);
  const lift = hover || press;
  const count = item.gallery?.length || 0;

  return (
    <button
      onClick={onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); setPress(false); }}
      onPointerDown={() => setPress(true)}
      onPointerUp={() => setPress(false)}
      onPointerCancel={() => setPress(false)}
      style={{
        display: 'flex',
        flexDirection: 'column',
        textAlign: 'left',
        padding: 0,
        overflow: 'hidden',
        background: lift ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
        border: `1px solid ${lift ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
        borderRadius: 22,
        cursor: 'pointer',
        boxShadow: lift ? 'var(--punch-shadow-card-hover)' : 'var(--punch-shadow-card)',
        transform: press ? 'scale(0.98)' : 'scale(1)',
        transition: 'all 0.18s var(--punch-ease)',
      }}
    >
      <div style={{ position: 'relative', width: '100%', height: 210, background: 'var(--punch-turquoise-soft)', overflow: 'hidden' }}>
        {item.cover && !imgError ? (
          <img
            src={item.cover}
            alt={item.label}
            loading="lazy"
            onError={() => setImgError(true)}
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'cover',
              display: 'block',
              transform: lift ? 'scale(1.03)' : 'scale(1)',
              transition: 'transform 0.35s var(--punch-ease)',
            }}
          />
        ) : (
          <div style={{ width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <Icon name={item.icon || icon} size={46} tile={84} color="var(--punch-turquoise)" />
          </div>
        )}
        {count > 0 && (
          <span style={{
            position: 'absolute', right: 12, bottom: 12,
            display: 'inline-flex', alignItems: 'center', gap: 6,
            padding: '6px 12px', borderRadius: 999,
            background: 'rgba(10,10,10,0.72)', color: '#FFFFFF',
            fontFamily: 'var(--punch-font-mono)', fontSize: 11, fontWeight: 700, letterSpacing: '0.5px',
          }}>
            <Icon name="image" size={13} color="#FFFFFF" />
            {count === 1 ? '1 photo' : `${count} photos`}
          </span>
        )}
      </div>

      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 14, padding: '18px 20px', flex: 1, width: '100%' }}>
        <span style={{
          flex: 'none', width: 42, height: 42, borderRadius: 12,
          background: lift ? 'var(--punch-surface)' : 'var(--punch-turquoise-soft)',
          display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
        }}>
          <Icon name={item.icon || icon} size={23} tile={42} color="var(--punch-turquoise)" />
        </span>
        <div style={{ minWidth: 0, flex: 1 }}>
          <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 17, fontWeight: 700, color: 'var(--punch-text)' }}>
            {item.label}
          </div>
          {item.detail && (
            <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 13.5, color: 'var(--punch-text-secondary)', marginTop: 4, lineHeight: 1.45 }}>
              {item.detail}
            </div>
          )}
          <div style={{
            display: 'inline-flex', alignItems: 'center', gap: 4, marginTop: 10,
            fontFamily: 'var(--punch-font-body)', fontSize: 13, fontWeight: 600, color: 'var(--punch-turquoise-text)',
          }}>
            View gallery <Icon name="chevron-right" size={15} color="var(--punch-turquoise-text)" />
          </div>
        </div>
      </div>
    </button>
  );
}

function PhotoLightbox({ photos, index, title, onChangeIndex, onClose }) {
  const total = photos.length;
  const src = photos[index];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`${title} photo ${index + 1} of ${total}`}
      onClick={onClose}
      style={{
        position: 'absolute', inset: 0, zIndex: 20,
        background: 'rgba(10,10,10,0.92)',
        display: 'flex', flexDirection: 'column', justifyContent: 'space-between',
        padding: '40px 44px 48px',
        animation: 'fadeInUp 0.2s var(--punch-ease)',
      }}
    >
      <div onClick={(e) => e.stopPropagation()} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div>
          <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 22, fontWeight: 700, color: '#FFFFFF' }}>{title}</div>
          <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 13, color: '#D4D4D4', marginTop: 4 }}>
            PHOTO {index + 1} OF {total}
          </div>
        </div>
        <button
          onClick={onClose}
          aria-label="Close photo"
          style={{
            width: 56, height: 56, borderRadius: '50%',
            background: 'rgba(255,255,255,0.14)', border: '1px solid rgba(255,255,255,0.22)',
            display: 'inline-flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer',
          }}
        >
          <Icon name="x" size={26} color="#FFFFFF" />
        </button>
      </div>

      <div
        onClick={(e) => e.stopPropagation()}
        style={{ flex: 1, minHeight: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '24px 0' }}
      >
        <img
          src={src}
          alt={`${title} (${index + 1})`}
          style={{ maxWidth: '100%', maxHeight: '100%', objectFit: 'contain', borderRadius: 18, boxShadow: '0 20px 60px rgba(0,0,0,0.5)' }}
        />
      </div>

      {total > 1 ? (
        <div onClick={(e) => e.stopPropagation()} style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 20 }}>
          <button
            onClick={() => onChangeIndex((index - 1 + total) % total)}
            aria-label="Previous photo"
            style={{
              minWidth: 140, height: 56, padding: '0 22px', borderRadius: 16,
              background: 'rgba(255,255,255,0.14)', border: '1px solid rgba(255,255,255,0.24)',
              color: '#FFFFFF', fontFamily: 'var(--punch-font-body)', fontSize: 16, fontWeight: 600,
              display: 'inline-flex', alignItems: 'center', justifyContent: 'center', gap: 8, cursor: 'pointer',
            }}
          >
            <Icon name="chevron-left" size={20} color="#FFFFFF" /> Previous
          </button>
          <button
            onClick={() => onChangeIndex((index + 1) % total)}
            aria-label="Next photo"
            style={{
              minWidth: 140, height: 56, padding: '0 22px', borderRadius: 16,
              background: 'var(--punch-turquoise-deep)', border: 'none',
              color: '#FFFFFF', fontFamily: 'var(--punch-font-body)', fontSize: 16, fontWeight: 600,
              display: 'inline-flex', alignItems: 'center', justifyContent: 'center', gap: 8, cursor: 'pointer',
            }}
          >
            Next <Icon name="chevron-right" size={20} color="#FFFFFF" />
          </button>
        </div>
      ) : (
        <div style={{ height: 56 }} />
      )}
    </div>
  );
}

function DirectoryItemCard({ item, onClick }) {
  const [hover, setHover] = React.useState(false);
  const [press, setPress] = React.useState(false);
  const [imgErr, setImgErr] = React.useState(false);
  const lift = hover || press;

  return (
    <button
      type="button"
      onClick={onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); setPress(false); }}
      onPointerDown={() => setPress(true)}
      onPointerUp={() => setPress(false)}
      onPointerCancel={() => setPress(false)}
      style={{
        display: 'flex', alignItems: 'center', gap: 14, width: '100%', textAlign: 'left',
        padding: '14px 16px', minHeight: 76,
        background: lift ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
        border: `1px solid ${lift ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
        borderRadius: 18, cursor: 'pointer',
        boxShadow: lift ? 'var(--punch-shadow-card-hover)' : '0 2px 6px rgba(0,0,0,0.04)',
        transform: press ? 'scale(0.98)' : 'scale(1)',
        transition: 'all 0.16s var(--punch-ease)',
      }}
    >
      <span style={{
        flex: 'none', width: 56, height: 56, borderRadius: 12, overflow: 'hidden',
        border: '1px solid var(--punch-border-light)',
        background: item.cover && !imgErr ? '#FFFFFF' : (lift ? 'var(--punch-surface)' : 'var(--punch-turquoise-soft)'),
        display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
        padding: item.contain && item.cover && !imgErr ? 4 : 0,
      }}>
        {item.cover && !imgErr ? (
          <img
            src={item.cover}
            alt={item.label}
            loading="lazy"
            onError={() => setImgErr(true)}
            style={{ width: '100%', height: '100%', objectFit: item.contain ? 'contain' : 'cover', display: 'block', borderRadius: 8 }}
          />
        ) : (
          <Icon name={item.icon || 'sparkles'} size={24} color="var(--punch-turquoise)" />
        )}
      </span>
      <div style={{ minWidth: 0, flex: 1 }}>
        <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 15.5, fontWeight: 700, color: 'var(--punch-text)' }}>
          {item.label}
        </div>
        {item.detail && (
          <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 12.5, color: 'var(--punch-text-secondary)', marginTop: 3, lineHeight: 1.4 }}>
            {item.detail}
          </div>
        )}
      </div>
      <Icon name="chevron-right" size={18} color={lift ? 'var(--punch-turquoise-text)' : 'var(--punch-text-muted)'} />
    </button>
  );
}

function FacilityGalleryPage({ item, onBack, onAskPunch }) {
  const [lightboxIdx, setLightboxIdx] = React.useState(null);
  const photos = item.gallery || [];

  return (
    <div style={{ width: 1080, height: 1920, position: 'relative' }}>
      <DetailPanel
        title={item.label}
        subtitle={photos.length > 0 ? `${photos.length} ${photos.length === 1 ? 'photo' : 'photos'} · Campus Life` : (item.detail || 'Campus Life')}
        icon={item.icon || 'image'}
        backLabel="Campus Life"
        onBack={onBack}
        onAskPunch={onAskPunch}
      >
        {item.summary && (
          <div style={{
            padding: '22px 26px', background: 'var(--punch-gradient-empty-icon)',
            border: '1px solid var(--punch-turquoise-ring)', borderRadius: 20,
          }}>
            <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 16, color: 'var(--punch-text)', lineHeight: 1.6 }}>
              {item.summary}
            </div>
          </div>
        )}

        {Array.isArray(item.highlights) && item.highlights.length > 0 && (
          <>
            <SectionLabel>KEY HIGHLIGHTS</SectionLabel>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              {item.highlights.map((h) => (
                <InfoCard key={h} icon="check-circle-2" label={h} />
              ))}
            </div>
          </>
        )}

        {photos.length > 0 && (
          <>
            <SectionLabel>PHOTO GALLERY ({photos.length})</SectionLabel>
            <div style={{
              display: 'grid',
              gridTemplateColumns: photos.length === 1 ? '1fr' : '1fr 1fr',
              gap: 16,
            }}>
              {photos.map((src, i) => (
                <button
                  key={src}
                  onClick={() => setLightboxIdx(i)}
                  aria-label={`View ${item.label} photo ${i + 1}`}
                  style={{
                    padding: item.contain ? 16 : 0, overflow: 'hidden', borderRadius: 18,
                    border: '1px solid var(--punch-border)', background: item.contain ? '#FFFFFF' : 'var(--punch-fill-neutral)',
                    cursor: 'pointer', boxShadow: 'var(--punch-shadow-card)',
                    height: photos.length === 1 ? 420 : 280,
                  }}
                >
                  <img
                    src={src}
                    alt={`${item.label} photo ${i + 1}`}
                    loading="lazy"
                    style={{ width: '100%', height: '100%', objectFit: item.contain ? 'contain' : 'cover', display: 'block', borderRadius: item.contain ? 10 : 0 }}
                  />
                </button>
              ))}
            </div>
          </>
        )}
      </DetailPanel>

      {lightboxIdx !== null && photos.length > 0 && (
        <PhotoLightbox
          photos={photos}
          index={lightboxIdx}
          title={item.label}
          onChangeIndex={setLightboxIdx}
          onClose={() => setLightboxIdx(null)}
        />
      )}
    </div>
  );
}

export function CampusPanel({ onBack, onAskPunch, onOpenPanel }) {
  const [selectedItem, setSelectedItem] = React.useState(null);
  const [closingItem, setClosingItem] = React.useState(null);

  const openFacility = (item) => {
    setClosingItem(null);
    setSelectedItem(item);
  };

  const closeFacility = () => {
    if (selectedItem) setClosingItem(selectedItem);
    setSelectedItem(null);
  };

  React.useEffect(() => {
    if (!closingItem) return;
    const t = setTimeout(() => setClosingItem(null), 450);
    return () => clearTimeout(t);
  }, [closingItem]);

  const activeItem = selectedItem || closingItem;
  const isClosing = !selectedItem && !!closingItem;

  const photoInnovations = innovationCenters.filter((c) => c.gallery?.length);
  const otherInnovations = innovationCenters.filter((c) => !c.gallery?.length);

  return (
    <div style={{ width: 1080, height: 1920, position: 'relative', overflow: 'hidden' }}>
      <div className="punch-layer" style={{ zIndex: 1 }}>
        <DetailPanel title="Campus Life" subtitle="Facilities, galleries, innovation centers & student life" icon="map-pin" onBack={onBack} onAskPunch={onAskPunch}>
          {onOpenPanel && (
            <div style={{
              display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 20,
              padding: '22px 26px', background: 'var(--punch-gradient-empty-icon)',
              border: '1px solid var(--punch-turquoise-ring)', borderRadius: 20, marginBottom: 8,
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
                <span style={{
                  flex: 'none', width: 52, height: 52, borderRadius: 14, background: 'var(--punch-surface)',
                  display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
                }}>
                  <Icon name="compass" size={28} tile={52} color="var(--punch-turquoise)" />
                </span>
                <div>
                  <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 19, fontWeight: 700, color: 'var(--punch-text)' }}>
                    3D Campus Map & Walking Directions
                  </div>
                  <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 14, color: 'var(--punch-text-secondary)', marginTop: 4 }}>
                    Explore campus blocks, floor plans, and step-by-step routes from Punch
                  </div>
                </div>
              </div>
              <Button icon="map-pin" onClick={() => onOpenPanel('map')}>Open Map</Button>
            </div>
          )}

          <SectionLabel>FACILITIES & GALLERIES</SectionLabel>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
            {facilities.map((f) => (
              <FacilityPhotoCard key={f.label} item={f} onClick={() => openFacility(f)} />
            ))}
          </div>

          <SectionLabel>INNOVATION & RESEARCH CENTERS</SectionLabel>
          {photoInnovations.length > 0 && (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 14 }}>
              {photoInnovations.map((c) => (
                <FacilityPhotoCard key={c.label} item={c} icon="lightbulb" onClick={() => openFacility({ ...c, icon: 'lightbulb' })} />
              ))}
            </div>
          )}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
            {otherInnovations.map((c) => (
              <InfoCard key={c.label} icon="lightbulb" label={c.label} detail={c.detail} />
            ))}
          </div>

          <SectionLabel>CAMPUS FESTS, SPORTS & NSS</SectionLabel>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
            {campusActivities.map((a) => (
              <FacilityPhotoCard key={a.label} item={a} onClick={() => openFacility(a)} />
            ))}
          </div>

          <SectionLabel>IEEE STUDENT BRANCH (ASIET)</SectionLabel>
          <button
            type="button"
            onClick={() => openFacility(ieee)}
            style={{
              width: '100%', display: 'grid', gridTemplateColumns: '320px 1fr', textAlign: 'left',
              padding: 0, overflow: 'hidden', cursor: 'pointer',
              background: 'var(--punch-turquoise-soft)', border: '1px solid var(--punch-turquoise-ring)',
              borderRadius: 22, boxShadow: 'var(--punch-shadow-card)', marginBottom: 14,
            }}
          >
            <div style={{ position: 'relative', height: '100%', minHeight: 220, background: '#FFFFFF', padding: 10, borderRight: '1px solid var(--punch-border-light)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <img src={ieee.cover} alt={ieee.label} style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block', borderRadius: 12 }} />
              <span style={{
                position: 'absolute', right: 12, bottom: 12, display: 'inline-flex', alignItems: 'center', gap: 6,
                padding: '6px 12px', borderRadius: 999, background: 'rgba(10,10,10,0.72)', color: '#FFFFFF',
                fontFamily: 'var(--punch-font-mono)', fontSize: 11, fontWeight: 700,
              }}>
                <Icon name="image" size={13} color="#FFFFFF" />
                {`${ieee.gallery.length} photos`}
              </span>
            </div>
            <div style={{ padding: '20px 24px', display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, fontWeight: 700, letterSpacing: '1px', color: 'var(--punch-turquoise-text)' }}>
                {ieee.detail}
              </div>
              <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 19, fontWeight: 700, color: 'var(--punch-text)' }}>
                {ieee.label}
              </div>
              <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 13.5, color: 'var(--punch-text-secondary)', lineHeight: 1.5 }}>
                {ieee.summary}
              </div>
              <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 12.5, color: 'var(--punch-turquoise-text)', fontWeight: 600 }}>
                Branch Counselor: {ieee.counselor}
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 2 }}>
                {ieee.societies.map((s) => (
                  <span key={s} style={{
                    padding: '5px 10px', borderRadius: 999, background: 'var(--punch-surface)',
                    border: '1px solid var(--punch-border)', fontSize: 12, fontWeight: 500, color: 'var(--punch-text-secondary)',
                  }}>{s}</span>
                ))}
              </div>
              <div style={{ display: 'inline-flex', alignItems: 'center', gap: 4, marginTop: 4, fontSize: 13, fontWeight: 600, color: 'var(--punch-turquoise-text)' }}>
                View awards & gallery <Icon name="chevron-right" size={15} color="var(--punch-turquoise-text)" />
              </div>
            </div>
          </button>

          <SectionLabel>CLUBS & PROFESSIONAL ASSOCIATIONS</SectionLabel>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            {clubDetails.map((c) => (
              <DirectoryItemCard key={c.key} item={c} onClick={() => openFacility(c)} />
            ))}
          </div>

          <SectionLabel>SOCIAL SERVICE INITIATIVES</SectionLabel>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            {socialServiceDetails.map((s) => (
              <DirectoryItemCard key={s.key} item={s} onClick={() => openFacility(s)} />
            ))}
          </div>

          <SectionLabel>STUDENT SUPPORT</SectionLabel>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            {studentSupportDetails.map((s) => (
              <DirectoryItemCard key={s.key} item={s} onClick={() => openFacility(s)} />
            ))}
          </div>
        </DetailPanel>
      </div>

      {activeItem && (
        <div
          key={activeItem.key || activeItem.label}
          className="punch-layer"
          style={{
            zIndex: 2,
            animation: `${isClosing ? 'slideDownOut 0.36s' : 'slideUpIn 0.42s'} cubic-bezier(0.4,0,0.2,1) both`,
            pointerEvents: isClosing ? 'none' : 'auto',
          }}
          onAnimationEnd={isClosing ? () => setClosingItem(null) : undefined}
        >
          <FacilityGalleryPage
            item={activeItem}
            onBack={closeFacility}
            onAskPunch={onAskPunch}
          />
        </div>
      )}
    </div>
  );
}
