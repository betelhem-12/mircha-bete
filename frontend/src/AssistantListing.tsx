import { useState } from 'react';
import { photo, price, safeLink } from './api';

export type AssistantListingData = {
  area?: string; sub_city?: string; property_type?: string; bedrooms?: number | null;
  bathrooms?: number | null; floor?: number | null; size_m2?: number | null;
  photo_url?: string | null; features?: string[]; price_amount?: number | null;
  currency?: string; captured_at?: string; advert_count?: number;
  adverts: { source_url: string; price_amount?: number | null; currency?: string; mention_count?: number }[];
};

export function AssistantListing({ home: h, index, am }: { home: AssistantListingData; index: number; am: boolean }) {
  const [failed, setFailed] = useState(false);
  const src = photo(h.photo_url);
  return <article className="mb-assistant-listing">
    {src && !failed ? <img src={src} alt={am ? 'የቤት ፎቶ' : 'Property photo'} loading="lazy" onError={() => setFailed(true)}/>
      : <div className="mb-assistant-no-photo">{am ? 'ፎቶ የለም' : 'Photo unavailable'}</div>}
    <div className="mb-assistant-listing-body">
      <strong>{index + 1}. {[h.property_type, h.area].filter(Boolean).join(' · ') || (am ? 'ቤት' : 'Property')}</strong>
      <b>{price(h.price_amount,h.currency)} {am ? 'በወር' : 'per month'}</b>
      <dl>
        {h.bedrooms != null && <div><dt>{am ? 'መኝታ' : 'Bedrooms'}</dt><dd>{h.bedrooms}</dd></div>}
        {h.bathrooms != null && <div><dt>{am ? 'መታጠቢያ' : 'Bathrooms'}</dt><dd>{h.bathrooms}</dd></div>}
        {h.size_m2 != null && <div><dt>{am ? 'መጠን' : 'Size'}</dt><dd>{h.size_m2} m²</dd></div>}
        {h.floor != null && <div><dt>{am ? 'ፎቅ' : 'Floor'}</dt><dd>{h.floor}</dd></div>}
        {h.sub_city && <div><dt>{am ? 'ክፍለ ከተማ' : 'Sub-city'}</dt><dd>{h.sub_city}</dd></div>}
        {h.captured_at && <div><dt>{am ? 'የተመዘገበበት' : 'Collected'}</dt><dd>{h.captured_at}</dd></div>}
      </dl>
      {!!h.features?.length && <p>{h.features.join(' · ')}</p>}
      <strong>{am ? 'የተዘረዘረበት ጊዜ' : 'Listed'} {h.advert_count || 1} {am ? '' : 'times'}</strong>
      <ul>{h.adverts.map((a,i) => {
        const url = safeLink(a.source_url);
        return url && <li key={i}><a href={url} target="_blank" rel="noreferrer">
          {new URL(url).hostname.replace(/^www\./,'')} · {price(a.price_amount,a.currency)} ↗
        </a>{(a.mention_count || 1) > 1 && ' × ' + a.mention_count}</li>;
      })}</ul>
    </div>
  </article>;
}
