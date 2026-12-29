import {
  ALargeSmall, Accessibility, ArrowBigUp, ArrowLeft, Award, BadgeCheck, BatteryCharging, BookOpen, Bot,
  BrainCircuit, Briefcase, Building2, Bus, Calendar, Check, CheckCircle2, ChevronDown, ChevronLeft, ChevronRight,
  ClipboardList, Clock, Cog, Compass, Cpu, Database, Delete, Dumbbell, FileBadge, FlaskConical, FolderKanban,
  GraduationCap, Hammer, Handshake, HeartPulse, Image, Landmark, Laptop, Lightbulb, Mail, MapPin,
  MessageSquareWarning, Mic, Microchip, Network, PartyPopper, Phone, PhoneCall, Radio, Rocket, Search, Send,
  ShieldAlert, ShieldCheck, Sparkles, Stethoscope, Target, Trophy, User, Users, Utensils, Volume2, VolumeX, X, Zap,
} from 'lucide-react';
import './Icon.css';
import { GlassArt } from './GlassArt.jsx';

// Explicit map (not `import * as Icons`) so unused lucide icons get tree-shaken
// out of the production bundle — keep this list in sync with every icon name
// used across asietContent.js and the components.
const ICONS = {
  'text-size': ALargeSmall, 'volume-2': Volume2, 'volume-x': VolumeX,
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

// Plain arrows are just the arrow, in black, with no teal tile behind it.
const PLAIN_ARROWS = new Set(['arrow-left', 'arrow-big-up', 'chevron-left', 'chevron-right', 'chevron-down']);

/**
 * Icon — every icon in the kiosk, in the layered frosted-glass style: a solid
 * teal shape at the back and a see-through frosted one in front that carries the
 * white symbol (drawn in GlassArt.jsx).
 *
 * `size` is the size of the symbol asked for and `tile` the space the artwork
 * fills; pass `tile` where it has to fill a particular box or button. A white
 * `color` means the icon sits on a teal or dark surface and gets a white version.
 * Arrows (PLAIN_ARROWS) are the exception: a flat black symbol, or white on dark.
 * `anim` applies one of the brand icon keyframes: iconFloat | sparkleTwinkle | iconWiggle.
 */
export function Icon({ name, size = 24, tile, color = 'currentColor', anim, className = '', style = {} }) {
  const Glyph = ICONS[name];
  const box = tile ?? Math.round(size + Math.max(8, size * 0.5));
  const onDark = /^#fff(fff)?$/i.test(color);

  const animStyle = anim
    ? { animation: `${anim} ${anim === 'sparkleTwinkle' ? '3s' : '3.2s'} ease-in-out infinite` }
    : {};

  if (Glyph && PLAIN_ARROWS.has(name)) {
    return (
      <span className={`pi pi-plain ${className}`} aria-hidden="true" style={{ width: box, height: box, ...animStyle, ...style }}>
        <Glyph size={Math.round(size * 1.15)} color={onDark ? '#FFFFFF' : '#000000'} strokeWidth={2.75} />
      </span>
    );
  }

  return (
    <span className={`pi ${className}`} aria-hidden="true" style={{ width: box, height: box, ...animStyle, ...style }}>
      {Glyph && <GlassArt name={name} Glyph={Glyph} box={box} onDark={onDark} />}
    </span>
  );
}
