import { addLocale, useLocale as selectCatalog } from 'ttag'

type Catalog = Parameters<typeof addLocale>[1]

const catalogs = import.meta.glob<Catalog>(
  '../../../locales/*/dashboard.json',
  {
    eager: true,
    import: 'default',
  },
)
const locales = new Map(
  Object.entries(catalogs).flatMap(([path, catalog]) => {
    const locale = path.split('/').at(-2)
    return locale && locale !== 'en' ? [[locale, catalog] as const] : []
  }),
)

export const SUPPORTED_LOCALES: ReadonlyArray<string> = [
  'en',
  ...[...locales.keys()].sort(),
]

export function activateLocale(locale: string): void {
  const catalog = locales.get(locale)
  if (catalog) addLocale(locale, catalog)
  selectCatalog(locale)
}
