import { type Language, type Text } from './i18n';

export function HomeHero({ lang, t }: { lang:Language; t:Text }) {
  const am = lang === 'am';
  function browse() {
    document.getElementById('rental-listings')?.scrollIntoView({behavior:'smooth',block:'start'});
  }
  return <section className="mb-architecture-hero">
    <div className="mb-architecture-copy">
      <p className="mb-hero-kicker">{am ? 'አዲስ አበባ · የኪራይ ቤቶች' : 'ADDIS ABABA · RENTAL DISCOVERY'}</p>
      <h1>{am ? 'የሚስማማዎትን ቤት' : 'Find a home'} <em>{am ? 'ያግኙ።' : 'with confidence.'}</em></h1>
      <p>{t.searchText}</p>
      <button className="mb-hero-button" onClick={browse}>{t.browseHomes} <span aria-hidden="true">↗</span></button>
    </div>
    <div className="mb-tower-art" aria-hidden="true"><span className="mb-cloud mb-cloud-one"/><span className="mb-cloud mb-cloud-two"/>
      <img src="/architecture-tower.svg" alt=""/></div>
    <div className="mb-hero-index" aria-hidden="true">MB / 01</div>
  </section>;
}
