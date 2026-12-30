import { price, safeLink } from './api';
import { type Text } from './i18n';

export type Advert = {
  source_url: string; source?: string; source_code?: string;
  price_amount: number | null; currency: string; mention_count?: number;
};

export function AdvertSources({ adverts, t }: { adverts: Advert[]; t: Text }) {
  const links = adverts.filter(a => safeLink(a.source_url));
  const mentions = links.reduce((n,a) => n + (a.mention_count || 1), 0);
  if (!links.length) return null;
  return <section className="mb-advert-sources">
    <p className="mb-muted">{t.sourceVisit}</p>
    <strong className="mb-listed-count">{t.listed.charAt(0).toUpperCase() + t.listed.slice(1)} {mentions} {t.times}</strong>
    <ul>{links.map(a => <li key={a.source_url}>
      <a href={safeLink(a.source_url)} target="_blank" rel="noreferrer" onClick={e => e.stopPropagation()}>
        {new URL(a.source_url).hostname.replace(/^www\./,'')} · {price(a.price_amount,a.currency)} ↗
      </a>{links.length > 1 && <> · {t.listed} {a.mention_count || 1} {t.times}</>}
    </li>)}</ul>
  </section>;
}
