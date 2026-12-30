import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import areaCenters from './area-centers.json';
import 'leaflet/dist/leaflet.css';
import { type Home, type Filters, hasPoint, photo, price, dateLabel, canonicalArea, areaLabel, directionsLink, API_BASE_URL } from './api';
import { type Text, translations } from './i18n';
import { Icon } from './icons';
import { AdvertSources } from './AdvertSources';
import { ListingFeatures } from './ListingFeatures';

export const emptyFilters: Filters = { area:'', type:'', min:'', max:'', beds:'' };
export const types = ['apartment', 'condominium', 'house'] as const;
export const typeLabel = (value: string, t: Text) => types.includes(value as typeof types[number])
  ? t[value as typeof types[number]] : t.unknown;
export const title = (h: Home, t: Text) =>
  [h.bedrooms != null ? String(h.bedrooms) + ' ' + t.bedrooms : '', typeLabel(h.property_type, t),
    h.area ? areaLabel(h.area,t === translations.am ? 'am' : 'en') : ''].filter(Boolean).join(' · ');
export function matches(h: Home, f: Filters) {
  return (!f.area || h.area?.toLowerCase().includes(canonicalArea(f.area).toLowerCase())) &&
    (!f.type || h.property_type?.toLowerCase() === f.type) &&
    (!f.beds || h.bedrooms === Number(f.beds)) &&
    (!f.min || (h.price_amount != null && h.price_amount >= Number(f.min))) &&
    (!f.max || (h.price_amount != null && h.price_amount <= Number(f.max)));
}
export function PropertyPhoto({ home, t }: { home: Home; t: Text }) {
  const [failed, setFailed] = useState(false);
  const src = photo(home.photo_url);
  useEffect(() => { setFailed(false); }, [src]);
  return src && !failed ? <img className="mb-property-photo" src={src} alt="" loading="lazy" onError={() => setFailed(true)} />
    : <div className="mb-photo-empty"><Icon name="image" size={30}/><span>{t.photoMissing}</span></div>;
}
export function PropertyCard({ home: h, t, saved, onSave, onOpen }:
  { home: Home; t: Text; saved: boolean; onSave: () => void; onOpen: () => void }) {
  return <article className="mb-property-card" onClick={onOpen}>
    <button className="mb-card-main" type="button" aria-label={t.viewDetails + ': ' + title(h,t)} onClick={e => { e.stopPropagation(); onOpen(); }}>
      <PropertyPhoto home={h} t={t}/>
      <span className="mb-card-body"><strong>{title(h,t)}</strong><span className="mb-muted mb-inline"><Icon name="pin" size={17}/>{h.area ? areaLabel(h.area,t === translations.am ? 'am' : 'en') : t.unknown}</span></span>
    </button>
    <button className={'mb-heart' + (saved ? ' is-saved' : '')} type="button" aria-label={saved ? t.unsave : t.save}
      aria-pressed={saved} onClick={e => { e.stopPropagation(); onSave(); }}><Icon name="heart"/></button>
    <div className="mb-card-extra">
      <div className="mb-facts">
        <span><Icon name="bed" size={18}/>{h.bedrooms ?? '—'} {t.bedrooms}</span>
        <span><Icon name="bath" size={18}/>{h.bathrooms ?? '—'} {t.bathrooms}</span>
      </div>
      <div className="mb-card-bottom"><strong className="mb-price">{price(h.price_amount)}</strong></div>
      <AdvertSources adverts={h.adverts?.length ? h.adverts : [{source_url:h.source_url,price_amount:h.price_amount,currency:h.currency}]} t={t}/>
    </div>
  </article>;
}
type AreaCenter = { latitude: number; longitude: number; label: string };
function areaCenter(area?: string | null): { name: string; point: AreaCenter } | undefined {
  if (!area) return undefined;
  const value = area.trim().toLowerCase();
  const centers: Record<string,AreaCenter> = areaCenters;
  const name = Object.keys(centers).sort((a,b) => b.length-a.length)
    .find(key => value === key || value.startsWith(key + ' '));
  return name ? { name, point: centers[name] } : undefined;
}
export function PropertyMap({ homes, t, onOpen, single = false }:
  { homes: Home[]; t: Text; onOpen: (h: Home) => void; single?: boolean }) {
  const container = useRef<HTMLDivElement>(null);
  const openRef = useRef(onOpen);
  const [tileError, setTileError] = useState(false);
  useEffect(() => { openRef.current = onOpen; }, [onOpen]);
  const points = homes.filter(hasPoint);
  const approximate = single && !points.length ? (areaCenter(homes[0]?.area) || areaCenter(homes[0]?.sub_city)) : undefined;
  const showMap = points.length > 0 || single;
  const pointKey = JSON.stringify(points.map(h => [h.latitude,h.longitude,h.source_url,h.area,h.price_amount]));
  const areaKey = approximate ? JSON.stringify(approximate) : '';
  useEffect(() => {
    if (!container.current || !showMap) return;
    setTileError(false);
    const map = L.map(container.current, { scrollWheelZoom:false });
    const tiles = L.tileLayer(API_BASE_URL + '/api/v1/map-tiles/{z}/{x}/{y}.png', {
      attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>', maxZoom:19
    }).addTo(map);
    tiles.on('tileerror', () => setTileError(true));
    tiles.on('tileload', () => setTileError(false));
    const icon = L.divIcon({ className:'mb-map-pin', html:'<span>⌂</span>', iconSize:[34,34], iconAnchor:[17,34] });
    const bounds: L.LatLngExpression[] = [];
    points.forEach(h => {
      const point: L.LatLngExpression = [h.latitude!, h.longitude!];
      bounds.push(point);
      const popup = document.createElement('div');
      const label = document.createElement('p');
      label.textContent = (h.area || '') + ' · ' + price(h.price_amount);
      const button = document.createElement('button');
      button.textContent = t.viewDetails;
      button.addEventListener('click', () => openRef.current(h));
      popup.append(label,button);
      L.marker(point, { icon }).addTo(map).bindPopup(popup);
    });
    if (bounds.length === 1) map.setView(bounds[0], 16);
    else if (bounds.length > 1) map.fitBounds(L.latLngBounds(bounds), { padding:[25,25], maxZoom:14 });
    else if (approximate) {
      const center: L.LatLngExpression = [approximate.point.latitude,approximate.point.longitude];
      L.circle(center, { radius:1200, color:'#684936', fillOpacity:0.12 }).addTo(map)
        .bindPopup('Approximate area only');
      map.setView(center, 13);
    } else map.setView([8.9822541,38.8383871], 10);
    const timer = window.setTimeout(() => map.invalidateSize(), 100);
    return () => { window.clearTimeout(timer); map.remove(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pointKey, areaKey, showMap, t]);
  if (!showMap) return <div className="mb-empty"><Icon name="map" size={24}/><p>{t.mapHomeMissing}</p></div>;
  return <div>
    {single && !points.length && <p className="mb-muted">{approximate
      ? 'Approximate area: ' + approximate.name + '. The circle does not mark the property.'
      : 'Exact location unavailable. Showing a general Addis Ababa area map.'}</p>}
    <div className="mb-map" ref={container} aria-label={single ? t.map : t.mapHome}/>
    {tileError && <p role="status">Map tiles could not load. Use the directions link below.</p>}
    {single && homes[0] && (homes[0].area || points.length > 0) && <p><a className="mb-btn mb-secondary" href={directionsLink(homes[0])}
      target="_blank" rel="noreferrer">{points.length ? 'Get directions' : 'Directions to area'} ↗</a></p>}
  </div>;
}
export function PropertyDetails({ home: h, t, saved, onSave, onFilter, onOpen }:
  { home: Home; t: Text; saved: boolean; onSave: () => void; onFilter: (f: Partial<Filters>) => void; onOpen: (h: Home) => void }) {
  const rows: [string,string | number][] = [
    [t.bedrooms,h.bedrooms ?? t.unknown], [t.bathrooms,h.bathrooms ?? t.unknown],
    ...((h.property_type === 'apartment' || h.property_type === 'condominium') && h.floor != null ? [[t.floor,h.floor] as [string,number]] : []),
    ...(h.size_m2 != null ? [[t.size,String(h.size_m2) + ' m²'] as [string,string]] : [])
  ];
  return <section className="mb-detail">
    <nav className="mb-breadcrumb" aria-label={t.home}>
      <button onClick={() => onFilter({})}>{t.brand}</button> / 
      <button onClick={() => onFilter({type:h.property_type})}>{typeLabel(h.property_type,t)}</button> /
      <button onClick={() => onFilter({area:h.area || ''})}>{h.area ? areaLabel(h.area,t === translations.am ? 'am' : 'en') : t.unknown}</button>
    </nav>
    <div className="mb-detail-photo"><PropertyPhoto home={h} t={t}/>
      <button className={'mb-heart' + (saved ? ' is-saved' : '')} aria-label={saved ? t.unsave : t.save}
        aria-pressed={saved} onClick={onSave}><Icon name="heart"/></button>
    </div>
    <div className="mb-detail-layout">
      <div className="mb-detail-content">
        <h1>{title(h,t)}</h1>
        <p className="mb-inline mb-muted"><Icon name="pin"/>{h.area ? areaLabel(h.area,t === translations.am ? 'am' : 'en') : t.unknown}</p>
        <h2>{t.details}</h2>
        <dl className="mb-detail-facts">{rows.map(([label,value]) => <div key={label}><dt className="mb-inline">
          {label === t.bedrooms && <Icon name="bed" size={18}/>} {label === t.bathrooms && <Icon name="bath" size={18}/>}
          {label === t.floor && <Icon name="building" size={18}/>} {label}</dt><dd>{value}</dd></div>)}</dl>
        <ListingFeatures features={h.features} t={t}/>
        {h.captured_at && <p className="mb-muted">{t.updated}: {dateLabel(h.captured_at)}</p>}
        <h2>{t.map}</h2><PropertyMap homes={[h]} t={t} onOpen={onOpen} single/>
        <section className="mb-panel"><AdvertSources adverts={h.adverts?.length ? h.adverts :
          [{source_url:h.source_url,price_amount:h.price_amount,currency:h.currency}]} t={t}/></section>

      </div>
      <aside className="mb-detail-summary">
        <span className="mb-muted">{t.price}</span>
        <p className="mb-price mb-large">{price(h.price_amount)} <small>{t.monthly}</small></p>
      </aside>
    </div>
  </section>;
}
