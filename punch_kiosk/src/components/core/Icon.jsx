import {
  Accessibility, ArrowBigUp, ArrowLeft, Award, BadgeCheck, BatteryCharging, BookOpen, Bot,
  BrainCircuit, Briefcase, Building2, Bus, Calendar, Check, CheckCircle2, ChevronDown, ChevronLeft, ChevronRight,
  ClipboardList, Clock, Cog, Compass, Cpu, Database, Delete, Dumbbell, FileBadge, FlaskConical, FolderKanban,
  GraduationCap, Hammer, Handshake, HeartPulse, Image, Landmark, Laptop, Lightbulb, Mail, MapPin,
  MessageSquareWarning, Mic, Microchip, Network, PartyPopper, Phone, PhoneCall, Radio, Rocket, Search, Send,
  ShieldAlert, ShieldCheck, Sparkles, Stethoscope, Target, Trophy, User, Users, Utensils, X, Zap,
} from 'lucide-react';
import './Icon.css';

// Explicit map (not `import * as Icons`) so unused lucide icons get tree-shaken
// out of the production bundle — keep this list in sync with every icon name
// used across asietContent.js and the components.
const ICONS = {
  accessibility: Accessibility, 'arrow-big-up': ArrowBigUp, 'arrow-left': ArrowLeft,
  award: Award, 'badge-check': BadgeCheck, 'battery-charging': BatteryCharging,
  'book-open': BookOpen, bot: Bot, 'brain-circuit': BrainCircuit, briefcase: Briefcase,
  'building-2': Building2, bus: Bus, calendar: Calendar, check: Check, 'check-circle-2': CheckCircle2,
  'chevron-down': ChevronDown, 'chevron-left': ChevronLeft, 'chevron-right': ChevronRight, 'clipboard-list': ClipboardList,
  clock: Clock, cog: Cog, compass: Compass, cpu: Cpu, database: Database, delete: Delete, dumbbell: Dumbbell,
  'file-badge': FileBadge, 'flask-conical': FlaskConical, 'folder-kanban': FolderKanban,
  'graduation-cap': GraduationCap, hammer: Hammer, handshake: Handshake, 'heart-pulse': HeartPulse,
  image: Image, landmark: Landmark, laptop: Laptop, lightbulb: Lightbulb, mail: Mail, 'map-pin': MapPin,
  'message-square-warning': MessageSquareWarning, mic: Mic, microchip: Microchip, network: Network, 'party-popper': PartyPopper, phone: Phone,
  'phone-call': PhoneCall, radio: Radio, rocket: Rocket, search: Search, send: Send,
  'shield-alert': ShieldAlert, 'shield-check': ShieldCheck, sparkles: Sparkles, stethoscope: Stethoscope, target: Target,
  trophy: Trophy, user: User, users: Users, utensils: Utensils, x: X, zap: Zap,
};

/**
 * Icon — every icon in the kiosk: a Lucide outline drawn as a teal glass tube on
 * a clear glass tile (styles in Icon.css).
 *
 * `size` is the size of the symbol. `tile` is the size of the glass around it;
 * pass it where the icon has to fill a particular box or button. `round` makes
 * the glass a circle. A white `color` means it sits on a teal or dark surface:
 * the symbol is white there.
 * `anim` applies one of the brand icon keyframes: iconFloat | sparkleTwinkle | iconWiggle.
 */
export function Icon({ name, size = 24, tile, round = false, color = 'currentColor', strokeWidth = 2, anim, className = '', style = {} }) {
  const Component = ICONS[name];
  const box = tile ?? Math.round(size + Math.max(8, size * 0.5));
  const bright = /^#fff(fff)?$/i.test(color);
  const small = size < 18;

  const animStyle = anim
    ? { animation: `${anim} ${anim === 'sparkleTwinkle' ? '3s' : '3.2s'} ease-in-out infinite` }
    : {};

  if (!Component) {
    return <span className={className} style={{ display: 'inline-flex', width: box, height: box, ...style }} />;
  }

  return (
    <span
      className={`pi${round ? ' pi-round' : ''}${bright ? ' pi-bright' : ''}${box < 30 ? ' pi-small' : ''} ${className}`}
      aria-hidden="true"
      style={{ width: box, height: box, ...style }}
    >
      <span className="pi-glyph" style={{ width: size, height: size, ...animStyle }}>
        <Component className="pi-tube" size={size} strokeWidth={small ? Math.max(strokeWidth, 2.4) : 2.7} />
        {/* a darker line down the middle gives the outline its hollow, glassy look */}
        {!small && <Component className="pi-core" size={size} strokeWidth={0.8} />}
      </span>
    </span>
  );
}
