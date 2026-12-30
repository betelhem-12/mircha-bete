import { type Text, translations } from './i18n';

const labels: Record<string,[string,string]> = {
  furnished:['Furnished','የቤት ዕቃ ያለው'],
  balcony:['Balcony','በረንዳ'], elevator:['Elevator','ሊፍት'],
  parking:['Parking','የመኪና ማቆሚያ'], generator:['Generator','ጀነሬተር'],
  kitchen:['Kitchen','ወጥ ቤት'], laundry:['Laundry area','የልብስ ማጠቢያ'],
  garden:['Garden','የአትክልት ቦታ'], security:['Security','ጥበቃ'],
  water:['Water supply','የውሃ አቅርቦት']
};

export function ListingFeatures({ features, t }: { features?: string[]; t: Text }) {
  const items = (features || []).filter(f => Object.prototype.hasOwnProperty.call(labels,f));
  if (!items.length) return null;
  return <p className="mb-description">{items.map(f => labels[f][t === translations.am ? 1 : 0]).join(' · ')}</p>;
}
