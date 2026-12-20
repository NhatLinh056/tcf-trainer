const LICENCES: Record<string, { name: string; url: string }> = {
  'CC0-1.0': { name: 'CC0', url: 'https://creativecommons.org/publicdomain/zero/1.0/deed.fr' },
  'CC-BY-4.0': { name: 'CC BY 4.0', url: 'https://creativecommons.org/licenses/by/4.0/deed.fr' },
  'CC-BY-SA-4.0': { name: 'CC BY-SA 4.0', url: 'https://creativecommons.org/licenses/by-sa/4.0/deed.fr' },
}

/** Readable name and deed link of a content licence id such as "CC-BY-SA-4.0". */
export function licenceInfo(id: string): { name: string; url: string | null } {
  return LICENCES[id] ?? { name: id, url: null }
}
