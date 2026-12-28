import React from 'react';
import { Icon } from './Icon.jsx';
import { swapToFallback } from '../../data/photos.js';

function Thumb({ src, icon, width, height, radius, iconSize, round }) {
  const [failed, setFailed] = React.useState(false);
  const showPhoto = src && !failed;

  return (
    <span style={{
      flex: 'none', width, height, borderRadius: round ? '50%' : radius, overflow: 'hidden',
      display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
    }}>
      {showPhoto ? (
        <img src={src} alt="" draggable={false} onError={(e) => { if (!swapToFallback(e)) setFailed(true); }}
          style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }} />
      ) : (
        <Icon name={icon} size={iconSize} tile={Math.min(width, height, 52)} round={round} color="var(--punch-turquoise)" />
      )}
    </span>
  );
}

/** A photo where an icon used to be; falls back to the icon if there is no photo. */
export function PhotoThumb({ src, icon, width = 52, height = width, radius = 12, iconSize = 24, round = false }) {
  return <Thumb key={src || icon} src={src} icon={icon} width={width} height={height} radius={radius} iconSize={iconSize} round={round} />;
}
